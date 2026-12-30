"""Owner settings (one row) and the fixed definitions of the five agents."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.growth.models import GrowthAgentModel, GrowthSettingsModel

_TIME = r"^([01]\d|2[0-3]):[0-5]\d$"


class GrowthSettings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    emergency_stop: bool = False
    # ---- sending
    sender_domain: str = "finverlo.com"  # "" = any account; otherwise nothing is sent from another domain
    sender_name: str = Field(default="Finverlo", min_length=1, max_length=100)
    daily_send_limit: int = Field(default=20, ge=1, le=100)
    send_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])  # Monday is 0
    send_time: str = Field(default="07:00", pattern=_TIME)
    follow_up_1_days: int = Field(default=3, ge=1, le=60)  # business days after the first email
    follow_up_2_days: int = Field(default=7, ge=2, le=90)
    max_follow_ups: int = Field(default=2, ge=0, le=2)
    # ---- working hours (India)
    business_start: str = Field(default="09:00", pattern=_TIME)
    business_end: str = Field(default="18:00", pattern=_TIME)
    # ---- AI limits
    global_daily_budget_usd: float = Field(default=3.0, ge=0, le=1000)
    global_daily_tokens: int = Field(default=300_000, ge=0, le=100_000_000)
    approval_over_usd: float = Field(default=0.5, ge=0, le=100)  # one call dearer than this needs approval
    ai_calls_per_minute: int = Field(default=10, ge=1, le=600)
    fallback_provider: str = ""
    fallback_model: str = ""
    prices: dict[str, list[float]] = Field(default_factory=dict)  # model -> [input, output] USD per million
    usd_to_inr: float = Field(default=90.0, gt=0, le=1000)
    monthly_marketing_spend_inr: int = Field(default=0, ge=0, le=100_000_000)  # for acquisition cost
    # ---- reports and retention
    report_email: str = ""
    retention_days: int = Field(default=0, ge=0, le=3650)  # 0 = keep
    # ---- set by the mail connector, not by the owner
    connector_seen_at: str = ""
    connector_account: str = ""


async def load_settings(session: AsyncSession, *, lock: bool = False) -> GrowthSettings:
    query = select(GrowthSettingsModel).where(GrowthSettingsModel.id == 1)
    if lock:  # held until commit, so two runs can't claim the same email
        query = query.with_for_update()
    row = (await session.execute(query)).scalar_one_or_none()
    if row is None:
        row = GrowthSettingsModel(id=1, data={})
        session.add(row)
        await session.flush()
    return GrowthSettings(**row.data)


async def save_settings(session: AsyncSession, settings: GrowthSettings) -> None:
    row = await session.get(GrowthSettingsModel, 1)
    if row is None:
        session.add(GrowthSettingsModel(id=1, data=settings.model_dump()))
    else:
        row.data = settings.model_dump()


AgentKey = Literal["lead_generation", "outreach", "sales", "market_intelligence", "business_manager"]

AGENTS: dict[str, dict] = {
    "lead_generation": {
        "name": "Lead Generation Agent",
        "description": "Finds businesses that fit, reads their public contact details and scores them.",
        "tools": ["Web search", "Company website reader", "CSV and Excel import", "Lead scoring"],
        "schedule": {"type": "daily", "time": "06:00", "days": [0, 1, 2, 3, 4]},
        "config": {
            "queries": ["chartered accountant firm Bhopal", "bookkeeping services company India"],
            "websites": [],
            "segment": "firm",
            "new_leads_per_run": 10,
            "qualify_score": 60,
        },
        "approval_note": "Never contacts anyone. Qualified leads go to the Outreach Agent.",
    },
    "outreach": {
        "name": "Outreach Agent",
        "description": "Drafts personalised emails and follow-ups, and reads replies.",
        "tools": ["Email templates", "Gmail connector", "Suppression list", "Reply classification"],
        "schedule": {"type": "daily", "time": "07:00", "days": [0, 1, 2, 3, 4]},
        "config": {"personalise": False},
        "approval_note": "Draft-only until you switch it to approval or autonomous sending.",
    },
    "sales": {
        "name": "Sales Agent",
        "description": "Qualifies interested prospects, drafts replies and proposals, suggests next steps.",
        "tools": ["Sales pipeline", "Approved pricing", "Proposal writer", "Calendar via connector"],
        "schedule": {
            "type": "interval",
            "every_minutes": 30,
            "days": [0, 1, 2, 3, 4],
            "business_hours": True,
        },
        "config": {"stalled_after_days": 7},
        "approval_note": "Every reply, proposal, quotation and discount waits for your approval.",
    },
    "market_intelligence": {
        "name": "Market Intelligence Agent",
        "description": "Watches competitors and customer pain points and recommends where to go next.",
        "tools": ["Web search", "Website reader", "Research knowledge base"],
        "schedule": {"type": "daily", "time": "06:00", "days": [0]},
        "config": {
            "competitors": [
                {"name": "Zoho Books", "url": "https://www.zoho.com/in/books/pricing/"},
                {"name": "TallyPrime", "url": "https://tallysolutions.com/"},
                {"name": "Vyapar", "url": "https://vyaparapp.in/"},
                {"name": "myBillBook", "url": "https://mybillbook.in/"},
            ],
            "topics": [
                "accounting software problems India small business",
                "finance automation trends India",
            ],
        },
        "approval_note": "Research only. It changes nothing by itself.",
    },
    "business_manager": {
        "name": "Business Manager Agent",
        "description": "Watches the numbers and the other agents, sets priorities and writes reports.",
        "tools": ["KPI dashboard", "Task queue", "Action tracker", "Report email"],
        "schedule": {"type": "daily", "time": "08:00", "days": [0, 1, 2, 3, 4, 5, 6]},
        "config": {"min_waiting_leads": 40},
        "approval_note": "Cannot send anything or bypass another agent's approvals.",
    },
}


async def ensure_agents(session: AsyncSession) -> dict[str, GrowthAgentModel]:
    """The five agents, created with safe defaults the first time: switched off, draft only."""
    rows = {a.key: a for a in (await session.execute(select(GrowthAgentModel))).scalars()}
    for key, spec in AGENTS.items():
        if key not in rows:
            rows[key] = GrowthAgentModel(
                key=key,
                enabled=False,
                mode="draft",
                instructions="",
                provider="",
                model="",
                schedule=dict(spec["schedule"]),
                config=dict(spec["config"]),
                daily_run_limit=50 if key == "sales" else 10,
                daily_token_limit=100_000,
                daily_budget_usd=1.0,
            )
            session.add(rows[key])
    await session.flush()
    return rows
