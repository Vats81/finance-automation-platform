"""Finds businesses, reads the contact details they publish themselves, and scores them.

An email address is only ever taken from a page that was read, and is marked "published on website".
Nothing here says an address is verified.
"""

import re
from urllib.parse import urlsplit

from pydantic import BaseModel
from sqlalchemy import select

from app.growth.ai import AiError, untrusted
from app.growth.core import knowledge
from app.growth.domain.rules import FREE_MAIL, domain_of, ist
from app.growth.engine import Context, NotConfigured
from app.growth.leads import NewLead, add_lead, website_domain
from app.growth.models import GrowthCompanyModel, GrowthResearchModel
from app.growth.web import Page, WebError, is_blocked

_PREFERRED = ("info", "contact", "hello", "office", "admin", "ca", "support", "sales", "enquiry", "mail")
_NEVER = re.compile(r"^(no-?reply|donotreply|careers?|jobs?|hr|privacy|abuse|webmaster|example|test)@")


class Profile(BaseModel):
    company_name: str
    industry: str
    city: str
    contact_name: str
    role: str
    what_they_do: str
    size: str  # only as the site states it, such as "25 staff"


def best_email(emails: list[str], domain: str) -> str | None:
    """Their own domain first, then an ordinary free address they publish. Never another company's."""
    usable = [e for e in emails if not _NEVER.match(e)]
    own = [e for e in usable if domain_of(e) == domain]
    if not own:
        own = [e for e in usable if domain_of(e) in FREE_MAIL]
    if not own:
        return None
    return sorted(
        own, key=lambda e: _PREFERRED.index(e.split("@")[0]) if e.split("@")[0] in _PREFERRED else 99
    )[0]


def _contact_links(page: Page, domain: str) -> list[str]:
    found: list[str] = []
    for url, label in page.links:
        if website_domain(url) != domain:
            continue
        if re.search(r"contact|about|team", f"{urlsplit(url).path} {label}", re.I) and url not in found:
            found.append(url)
    return found[:2]


async def _profile(ctx: Context, pages: list[Page]) -> Profile | None:
    if not ctx.ai.available:
        return None
    text = "\n\n".join(p.text[:3000] for p in pages)
    system = (
        "You read a company's own website and report only what it states. Use an empty string for anything "
        "it does not say. contact_name must be a person named on the page.\n"
        + await knowledge(ctx.session, "target_profile", "feedback")
    )
    try:
        profile = await ctx.ai.structured(system, untrusted(text), Profile)
    except AiError as exc:
        ctx.step(f"AI reading skipped: {exc}")
        return None
    if profile.contact_name and profile.contact_name.lower() not in text.lower():
        profile.contact_name, profile.role = "", ""  # not on the page, so not used
    return profile


async def research_site(ctx: Context, url: str, segment: str, source: str) -> str:
    """Returns "added", "duplicate", "no_email" or "unreadable"."""
    domain = website_domain(url)
    if not domain or is_blocked(domain):
        return "unreadable"
    if await ctx.session.scalar(select(GrowthCompanyModel.id).where(GrowthCompanyModel.domain == domain)):
        return "duplicate"
    try:
        home = await ctx.web.fetch(url if "://" in url else f"https://{url}")
    except WebError as exc:
        ctx.step(f"{domain}: {exc}")
        return "unreadable"
    pages = [home]
    for link in _contact_links(home, domain):
        try:
            pages.append(await ctx.web.fetch(link))
        except WebError as exc:
            ctx.step(f"{domain}: {exc}")
    email = best_email([e for p in pages for e in p.emails], domain)
    if not email:
        ctx.step(f"{domain}: no contact email published")
        return "no_email"
    profile = await _profile(ctx, pages)
    name = (
        (profile.company_name if profile else "") or home.site_name or re.split(r"\s[|–—-]\s", home.title)[0]
    )
    lead = await add_lead(
        ctx.session,
        NewLead(
            email=email,
            company=name.strip() or domain,
            segment=segment,
            website=f"https://{domain}",
            contact_name=profile.contact_name if profile else "",
            role=profile.role if profile else "",
            industry=profile.industry if profile else "",
            location=profile.city if profile else "",
            size=profile.size if profile else "",
            context=(profile.what_they_do if profile else home.text[:500]),
        ),
        source=source,
        email_status="published_on_website",
        now=ctx.now,
        qualify_score=int(ctx.agent.config.get("qualify_score", 60)),
        source_urls=[p.url for p in pages if email in p.emails] or [home.url],
    )
    if lead is None:
        return "duplicate"
    ctx.session.add(
        GrowthResearchModel(
            kind="lead",
            subject=domain,
            title=f"{name[:200]}: website notes",
            summary=home.text[:1500],
            source_url=home.url,
            retrieved_at=ctx.now,
            confidence="medium",
            is_fact=True,
            content_hash=f"lead:{domain}"[:64],
        )
    )
    ctx.step(f"Added {domain} with score {lead.score}")
    return "added"


async def discover(ctx: Context) -> str:
    config = ctx.agent.config
    websites = [
        w.strip() for w in [*ctx.task.payload.get("websites", []), *config.get("websites", [])] if w.strip()
    ]
    queries = [q for q in config.get("queries", []) if q.strip()]
    if not ctx.web.enabled:
        raise NotConfigured("Web reading is switched off on this server.")
    if not websites and not (queries and ctx.web.can_search):
        raise NotConfigured(
            "Nothing to search. Add TAVILY_API_KEY on the server for web search, or list company websites "
            "in this agent's settings, or import leads from a file."
        )
    if ctx.web.can_search and queries:
        # a different pair of searches each day
        start = ist(ctx.now).date().toordinal() * 2 % len(queries)
        for query in (queries + queries)[start : start + min(2, len(queries))]:
            try:
                results = await ctx.web.search(query)
            except WebError as exc:
                ctx.step(str(exc))
                continue
            ctx.step(f'Searched "{query}": {len(results)} results')
            websites += [f"{urlsplit(r.url).scheme}://{urlsplit(r.url).netloc}" for r in results]

    limit = int(config.get("new_leads_per_run", 10))
    segment = str(config.get("segment", "firm"))
    counts = {"added": 0, "duplicate": 0, "no_email": 0, "unreadable": 0}
    for url in list(dict.fromkeys(websites))[:40]:
        if counts["added"] >= limit:
            break
        counts[await research_site(ctx, url, segment, "discovery")] += 1
    if counts["added"]:
        await ctx.hand_over("outreach", "prepare", f"outreach:prepare:{ist(ctx.now).date()}:after-discovery")
    return (
        f"{counts['added']} new leads, {counts['duplicate']} already known, "
        f"{counts['no_email']} without a published email, {counts['unreadable']} unreadable."
    )
