"""Adding leads: one place for scoring, duplicate checks and imports (pasted text, CSV or Excel)."""

import csv
import io
import re
import secrets
import zipfile
from dataclasses import dataclass
from datetime import datetime
from xml.etree import ElementTree

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.growth.core import activity, is_suppressed
from app.growth.domain.rules import EMAIL_RE, FREE_MAIL, SEGMENTS, domain_of, score_lead
from app.growth.models import GrowthCompanyModel, GrowthLeadModel

_SEGMENT_ALIASES = {
    "firm": "firm",
    "accountant": "firm",
    "bookkeeping": "firm",
    "shop": "shop",
    "services": "services",
    "automation": "services",
    "ad": "services",
    "fit": "services",
}
MAX_ROWS = 2000


@dataclass
class NewLead:
    email: str
    company: str = ""
    segment: str = "services"
    contact_name: str = ""
    role: str = ""
    website: str = ""
    industry: str = ""
    location: str = ""
    size: str = ""
    phone: str = ""
    context: str = ""


def website_domain(url: str) -> str | None:
    match = re.match(r"^(?:https?://)?(?:www\.)?([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)", url.strip())
    return match.group(1).lower() if match else None


async def add_lead(
    session: AsyncSession,
    new: NewLead,
    *,
    source: str,
    email_status: str,
    qualify_score: int,
    now: datetime,
    source_urls: list[str] | None = None,
) -> GrowthLeadModel | None:
    """Returns None for a duplicate, an invalid address or one that asked not to be written to."""
    email = new.email.strip().strip(".").lower()
    if not EMAIL_RE.fullmatch(email) or len(email) > 320 or await is_suppressed(session, email):
        return None
    if await session.scalar(select(GrowthLeadModel.id).where(GrowthLeadModel.email == email)):
        return None
    segment = new.segment if new.segment in SEGMENTS else "services"
    website = new.website.strip()
    domain = website_domain(website) if website else None
    if not domain and domain_of(email) not in FREE_MAIL:
        domain = domain_of(email)

    company = None
    if domain:
        company = (
            await session.execute(select(GrowthCompanyModel).where(GrowthCompanyModel.domain == domain))
        ).scalar_one_or_none()
    if company is None:
        company = GrowthCompanyModel(
            name=(new.company or domain or email)[:200],
            domain=domain,
            website=website[:500] or None,
            industry=new.industry[:100],
            location=new.location[:200],
            size=new.size[:50],
            created_at=now,
        )
        session.add(company)
        await session.flush()

    text = " ".join([new.company, new.industry, new.context, new.role])
    score, reasons, pains = score_lead(
        segment=segment,
        email=email,
        website_domain=company.domain if website or source == "discovery" else None,
        text=text,
        contact_name=new.contact_name,
        location=new.location or company.location,
    )
    lead = GrowthLeadModel(
        company_id=company.id,
        contact_name=new.contact_name[:200],
        role=new.role[:100],
        email=email,
        email_status=email_status,
        phone=new.phone[:30],
        segment=segment,
        source=source[:60],
        source_urls=source_urls or [],
        context=new.context[:1000],
        pain_points=pains,
        score=score,
        score_reasons=reasons,
        status="qualified" if score >= qualify_score else "new",
        unsubscribe_token=secrets.token_urlsafe(24),
        created_at=now,
        updated_at=now,
    )
    session.add(lead)
    await session.flush()
    activity(session, lead.id, "lead_added", source, f"Score {score}")
    return lead


# ------------------------------------------------------------------ reading files

_COLUMNS = {
    "email": ("email", "email address", "e-mail", "mail"),
    "company": ("company", "business", "firm", "organisation", "organization", "company name", "name"),
    "segment": ("segment", "type"),
    "contact_name": ("contact", "contact name", "person", "decision maker"),
    "role": ("role", "title", "designation"),
    "website": ("website", "url", "site"),
    "industry": ("industry", "sector"),
    "location": ("location", "city", "address"),
    "size": ("size", "employees"),
    "phone": ("phone", "mobile"),
    "context": ("context", "notes", "note", "about"),
}


def _from_table(rows: list[list[str]], default_segment: str) -> tuple[list[NewLead], int] | None:
    """A table whose first row names an email column. None if it has no such header."""
    header = [c.strip().lower() for c in rows[0]] if rows else []
    where = {
        field: next((header.index(a) for a in names if a in header), None)
        for field, names in _COLUMNS.items()
    }
    if where["email"] is None:
        return None
    leads, ignored = [], 0
    for row in rows[1:]:
        values = {f: row[i].strip() for f, i in where.items() if i is not None and i < len(row)}
        if not any(row):
            continue
        if not EMAIL_RE.fullmatch(values.get("email", "")):
            ignored += 1
            continue
        segment = _SEGMENT_ALIASES.get(values.pop("segment", "").lower(), default_segment)
        leads.append(NewLead(segment=segment, **values))
    return leads, ignored


def parse_lines(text: str, default_segment: str) -> tuple[list[NewLead], int]:
    """CSV with a header, or pasted lines such as `firm | Name | a@b.in | note`.

    Returns the leads and how many non-blank lines had no usable email address.
    """
    lines = [line for line in text.lstrip("\ufeff").splitlines() if line.strip()]
    if lines and "|" not in lines[0] and not EMAIL_RE.search(lines[0]):
        table = _from_table(list(csv.reader(lines)), default_segment)
        if table:
            return table[0][:MAX_ROWS], table[1]
    leads: list[NewLead] = []
    ignored = 0
    for line in lines[:MAX_ROWS]:
        separator = "|" if "|" in line else "\t" if "\t" in line else ","
        parts = [p.strip() for p in line.split(separator)]
        at = next((i for i, p in enumerate(parts) if EMAIL_RE.fullmatch(p)), None)
        if at is None:
            ignored += 1
            continue
        rest = [p for i, p in enumerate(parts) if i != at and p and not p.isdigit()]
        segment = default_segment
        for part in rest:
            if part.lower() in _SEGMENT_ALIASES:
                segment = _SEGMENT_ALIASES[part.lower()]
                rest.remove(part)
                break
        company = rest[0] if rest else ""
        leads.append(NewLead(email=parts[at], company=company, segment=segment, context=", ".join(rest[1:])))
    return leads, ignored


_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def parse_xlsx(content: bytes, default_segment: str) -> tuple[list[NewLead], int]:
    """The first worksheet of an .xlsx file, read with the standard library. Needs a header row."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as book:
            if sum(i.file_size for i in book.infolist()) > 30_000_000:
                raise ValueError("That spreadsheet is too large.")
            shared: list[str] = []
            if "xl/sharedStrings.xml" in book.namelist():
                for item in ElementTree.fromstring(book.read("xl/sharedStrings.xml")).iter(f"{_NS}si"):
                    shared.append("".join(t.text or "" for t in item.iter(f"{_NS}t")))
            sheets = sorted(n for n in book.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
            root = ElementTree.fromstring(book.read(sheets[0]))
    except (zipfile.BadZipFile, KeyError, IndexError, ElementTree.ParseError) as exc:
        raise ValueError("That file is not a readable .xlsx spreadsheet.") from exc

    rows: list[list[str]] = []
    for row in root.iter(f"{_NS}row"):
        cells: dict[int, str] = {}
        for position, cell in enumerate(row.iter(f"{_NS}c")):
            letters = re.match(r"[A-Z]+", cell.get("r", ""))
            column = position
            if letters:
                column = 0
                for letter in letters.group():
                    column = column * 26 + ord(letter) - 64
                column -= 1
            if cell.get("t") == "inlineStr":
                value = "".join(t.text or "" for t in cell.iter(f"{_NS}t"))
            else:
                value = cell.findtext(f"{_NS}v") or ""
                if cell.get("t") == "s" and value.isdigit():
                    value = shared[int(value)]
            if column < 100:
                cells[column] = value
        rows.append([cells.get(i, "") for i in range(max(cells, default=-1) + 1)])
        if len(rows) > MAX_ROWS:
            break
    table = _from_table(rows, default_segment)
    if table is None:
        raise ValueError("The first row needs a column called Email.")
    return table
