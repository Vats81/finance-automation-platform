"""The rules of the sales pipeline: the stages a lead moves through and how promising it looks."""

from dataclasses import dataclass
from enum import Enum


class LeadStatus(str, Enum):
    NEW = "new"
    CONTACTED = "contacted"
    DISCOVERY = "discovery"
    PROPOSAL_SENT = "proposal_sent"
    NEGOTIATION = "negotiation"
    WON = "won"
    LOST = "lost"
    PROJECT_INITIATED = "project_initiated"


S = LeadStatus
ALLOWED_MOVES: dict[LeadStatus, frozenset[LeadStatus]] = {
    S.NEW: frozenset({S.CONTACTED, S.DISCOVERY, S.LOST}),
    S.CONTACTED: frozenset({S.DISCOVERY, S.LOST}),
    S.DISCOVERY: frozenset({S.PROPOSAL_SENT, S.LOST}),
    S.PROPOSAL_SENT: frozenset({S.NEGOTIATION, S.WON, S.LOST}),
    S.NEGOTIATION: frozenset({S.PROPOSAL_SENT, S.WON, S.LOST}),
    S.WON: frozenset({S.PROJECT_INITIATED, S.LOST}),
    S.LOST: frozenset({S.CONTACTED}),
    S.PROJECT_INITIATED: frozenset(),
}

OPEN_STATUSES = frozenset({S.NEW, S.CONTACTED, S.DISCOVERY, S.PROPOSAL_SENT, S.NEGOTIATION})
CONVERTED_STATUSES = frozenset({S.WON, S.PROJECT_INITIATED})

# A lead at or above this score counts as qualified on the pipeline overview.
QUALIFIED_SCORE = 40
HOT_SCORE = 65

INDUSTRIES = (
    "accounting",
    "recruitment",
    "real_estate",
    "ecommerce",
    "sme",
    "manufacturing",
    "education",
    "it_consulting",
    "other",
)
COMPANY_SIZES = ("1-5", "6-20", "21-50", "51-200", "200+")
BUDGETS = ("under_25k", "25k_50k", "50k_1l", "1l_5l", "over_5l", "not_sure")
TIMELINES = ("asap", "1_3_months", "3_6_months", "exploring")
TIME_SLOTS = ("morning", "afternoon", "evening")

_BUDGET_POINTS = {"under_25k": 10, "25k_50k": 20, "50k_1l": 28, "1l_5l": 35, "over_5l": 40, "not_sure": 8}
_TIMELINE_POINTS = {"asap": 20, "1_3_months": 15, "3_6_months": 8, "exploring": 2}
_SIZE_POINTS = {"1-5": 5, "6-20": 10, "21-50": 15, "51-200": 15, "200+": 12}
_FREE_MAIL = frozenset(
    {"gmail.com", "yahoo.com", "yahoo.co.in", "outlook.com", "hotmail.com", "rediffmail.com", "icloud.com"}
)


@dataclass(frozen=True)
class LeadScore:
    score: int
    reasons: list[str]


def score_lead(
    *,
    email: str,
    phone: str | None,
    company_size: str | None,
    budget: str | None,
    timeline: str | None,
    services: list[str],
    challenges: str | None,
) -> LeadScore:
    """A plain points total out of 100, with the reason for each point so the owner can disagree with it."""
    parts: list[tuple[int, str]] = []
    if budget:
        parts.append((_BUDGET_POINTS.get(budget, 0), f"budget {budget}"))
    if timeline:
        parts.append((_TIMELINE_POINTS.get(timeline, 0), f"timeline {timeline}"))
    if company_size:
        parts.append((_SIZE_POINTS.get(company_size, 0), f"company size {company_size}"))
    if services:
        parts.append((min(len(services), 2) * 5, f"{len(services)} service(s) chosen"))
    if email.rsplit("@", 1)[-1].lower() not in _FREE_MAIL:
        parts.append((5, "work email domain"))
    if phone:
        parts.append((5, "phone given"))
    if challenges and len(challenges.split()) >= 12:
        parts.append((5, "problem described in detail"))
    return LeadScore(
        score=min(sum(points for points, _ in parts), 100),
        reasons=[f"+{points} {why}" for points, why in parts if points],
    )


def temperature(score: int) -> str:
    if score >= HOT_SCORE:
        return "hot"
    return "warm" if score >= QUALIFIED_SCORE else "cold"
