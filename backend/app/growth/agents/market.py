"""Watches competitors' own pages and what people say, and keeps sourced notes.

Every finding records where and when it was read. Notes taken from a page are kept apart from
recommendations made by AI.
"""

import hashlib
import re
from urllib.parse import urlsplit

from pydantic import BaseModel
from sqlalchemy import select

from app.growth.ai import AiError, untrusted
from app.growth.core import knowledge
from app.growth.domain.rules import ist
from app.growth.engine import Context, NotConfigured
from app.growth.models import GrowthReportModel, GrowthResearchModel
from app.growth.web import WebError

_PRICE = re.compile(r"(₹|\$|\bRs\.?\s?\d|\bINR\b|per (month|year|user)|/\s?(month|year|mo|yr)\b)", re.I)


class Idea(BaseModel):
    area: str
    title: str
    recommendation: str


class Ideas(BaseModel):
    ideas: list[Idea]


async def _keep(
    ctx: Context,
    *,
    kind: str,
    subject: str,
    title: str,
    summary: str,
    url: str | None,
    confidence: str,
    fact: bool,
) -> bool:
    digest = hashlib.sha256(f"{kind}|{url}|{summary}".encode()).hexdigest()
    if await ctx.session.scalar(
        select(GrowthResearchModel.id).where(GrowthResearchModel.content_hash == digest)
    ):
        return False  # nothing changed since last time
    ctx.session.add(
        GrowthResearchModel(
            kind=kind,
            subject=subject[:200],
            title=title[:300],
            summary=summary[:4000],
            source_url=url,
            retrieved_at=ctx.now,
            confidence=confidence,
            is_fact=fact,
            content_hash=digest,
        )
    )
    await ctx.session.flush()
    return True


async def research(ctx: Context) -> str:
    competitors = [c for c in ctx.agent.config.get("competitors", []) if c.get("url")]
    topics = [t for t in ctx.agent.config.get("topics", []) if t.strip()]
    if not ctx.web.enabled:
        raise NotConfigured("Web reading is switched off on this server.")
    if not competitors and not (topics and ctx.web.can_search):
        raise NotConfigured("Add competitor pages in this agent's settings, or a TAVILY_API_KEY for topics.")

    read = changed = 0
    new_facts: list[str] = []
    for competitor in competitors[:12]:
        name, url = str(competitor.get("name") or urlsplit(competitor["url"]).netloc), str(competitor["url"])
        try:
            page = await ctx.web.fetch(url)
        except WebError as exc:
            ctx.step(f"{name}: {exc}")
            continue
        read += 1
        prices = list(dict.fromkeys(line.strip() for line in page.text.splitlines() if _PRICE.search(line)))[
            :15
        ]
        summary = "\n".join(prices) if prices else f"{page.title}\n{page.text[:600]}"
        kind = "competitor_pricing" if prices else "competitor"
        title = f"{name}: {'prices shown on their page' if prices else 'what their page says'}"
        if await _keep(
            ctx,
            kind=kind,
            subject=name,
            title=title,
            summary=summary,
            url=page.url,
            confidence="high" if prices else "medium",
            fact=True,
        ):
            changed += 1
            new_facts.append(f"{title}: {summary[:600]} [{page.url}]")

    searched = 0
    if ctx.web.can_search:
        for topic in topics[:4]:
            try:
                results = await ctx.web.search(topic, limit=5)
            except WebError as exc:
                ctx.step(str(exc))
                continue
            searched += 1
            for result in results:
                host = urlsplit(result.url).netloc
                if await _keep(
                    ctx,
                    kind="source_note",
                    subject=topic,
                    title=result.title or host,
                    summary=f"Reported by {host}: {result.snippet}",
                    url=result.url,
                    confidence="low",
                    fact=True,
                ):
                    changed += 1
                    new_facts.append(f"{result.title}: {result.snippet[:300]} [{result.url}]")

    if not read and not searched:
        raise RuntimeError("None of the pages or searches could be read.")

    ideas: list[Idea] = []
    if new_facts and ctx.ai.available:
        system = (
            "You advise Finverlo, a small Indian company selling bookkeeping software and Power BI and "
            "automation services. From the research notes, give up to five specific recommendations. area is "
            "one of: product, industry, marketing, positioning. For industry, title is the industry name. Do "
            "not state facts that are not in the notes.\n"
            + await knowledge(ctx.session, "product", "feature", "strategy", "feedback", "target_profile")
        )
        try:
            ideas = (await ctx.ai.structured(system, untrusted("\n\n".join(new_facts), 9000), Ideas)).ideas[
                :5
            ]
        except AiError as exc:
            ctx.step(f"AI recommendations skipped: {exc}")
    for idea in ideas:
        await _keep(
            ctx,
            kind="recommendation",
            subject=idea.area.lower(),
            title=idea.title,
            summary=idea.recommendation,
            url=None,
            confidence="low",
            fact=False,
        )

    year, week, _ = ist(ctx.now).isocalendar()
    key = f"market:{year}-W{week:02d}"
    lines = [
        f"Pages read: {read}. Searches: {searched}. New or changed notes: {changed}.",
        "",
        "What was read:",
    ]
    lines += [f"- {fact[:400]}" for fact in new_facts] or ["- Nothing has changed since the last check."]
    lines += ["", "Recommendations (AI suggestions, not verified facts):"]
    lines += [f"- [{i.area}] {i.title}: {i.recommendation}" for i in ideas] or [
        "- None. Recommendations need an AI provider and new research."
    ]
    report = (
        await ctx.session.execute(select(GrowthReportModel).where(GrowthReportModel.key == key))
    ).scalar_one_or_none()
    if report is None:
        ctx.session.add(
            GrowthReportModel(
                key=key,
                kind="market",
                title=f"Competitor analysis, week {week} of {year}",
                body="\n".join(lines),
                created_at=ctx.now,
            )
        )
    elif changed:
        report.body = f"{report.body}\n\n---\n\n" + "\n".join(lines)
    return f"Read {read} competitor pages and ran {searched} searches: {changed} new or changed notes."
