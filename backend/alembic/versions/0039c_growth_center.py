"""AI Growth Center: tables, and the first outreach agent's prospects carried over

Revision ID: 0039c
Revises: 0039b
Create Date: 2026-12-30

The outreach_prospects and outreach_settings tables are left as they are; their rows are copied, so who
was already written to, and who opted out, is remembered.

If Phase 3 is published later, point its first migration's down_revision at "0039c" (one chain).
"""

import uuid
from collections.abc import Sequence
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0039c"
down_revision: str | None = "0039b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_LEAD_STATUS = {
    "new": "qualified", "sent": "contacted", "replied": "replied", "opted_out": "opted_out",
    "bounced": "bounced", "failed": "new", "sending": "contacted",
}  # fmt: skip


def _table(table_name: str, **columns: sa.types.TypeEngine) -> sa.TableClause:
    return sa.table(table_name, *(sa.column(key, kind) for key, kind in columns.items()))


def _carry_wording() -> None:
    """The first agent's sender name and any saved wording for the first email."""
    bind = op.get_bind()
    old = _table("outreach_settings", sender_name=sa.String(), templates=sa.JSON())
    saved = bind.execute(sa.select(old)).mappings().first()
    if not saved:
        return
    if saved["sender_name"] and saved["sender_name"] != "Finverlo":
        settings = _table("growth_settings", id=sa.Integer(), data=sa.JSON())
        bind.execute(settings.insert().values(id=1, data={"sender_name": saved["sender_name"]}))
    templates = _table(
        "growth_templates", id=postgresql.UUID(as_uuid=True), segment=sa.String(), step=sa.Integer(),
        name=sa.String(), subject=sa.String(), body=sa.String(), active=sa.Boolean(),
        created_at=sa.DateTime(timezone=True),
    )  # fmt: skip
    for segment, text in (saved["templates"] or {}).items():
        if segment in ("firm", "shop", "services") and text.get("subject") and text.get("body"):
            bind.execute(
                templates.insert().values(
                    id=uuid.uuid4(), segment=segment, step=0, name="From your first agent",
                    subject=text["subject"][:200], body=text["body"], active=True,
                    created_at=datetime.now(timezone.utc),
                )
            )  # fmt: skip


def _carry_over() -> None:
    """Copy the first agent's prospects: nobody already written to is ever written to again."""
    bind = op.get_bind()
    uid, when = postgresql.UUID(as_uuid=True), sa.DateTime(timezone=True)
    words, number, listed = sa.String(), sa.Integer(), sa.JSON()
    old = _table(
        "outreach_prospects", email=words, name=words, segment=words, context=words, unsubscribe_token=words,
        status=words, subject=words, first_claimed_at=when, first_sent_at=when, follow_up_claimed_at=when,
        follow_up_sent_at=when, position=number, created_at=when,
    )  # fmt: skip
    prospects = bind.execute(sa.select(old).order_by(old.c.position)).mappings().all()
    if not prospects:
        return
    tables = {
        "growth_companies": _table(
            "growth_companies", id=uid, name=words, domain=words, industry=words, location=words, size=words,
            created_at=when,
        ),
        "growth_leads": _table(
            "growth_leads", id=uid, company_id=uid, contact_name=words, role=words, email=words,
            email_status=words, phone=words, segment=words, source=words, source_urls=listed, context=words,
            pain_points=listed, score=number, score_reasons=listed, status=words, unsubscribe_token=words,
            created_at=when, updated_at=when,
        ),
        "growth_messages": _table(
            "growth_messages", id=uid, lead_id=uid, direction=words, step=number, subject=words, body=words,
            status=words, idempotency_key=words, claimed_at=when, sent_at=when, created_at=when,
        ),
        "growth_suppressions": _table(
            "growth_suppressions", id=uid, value=words, reason=words, created_at=when
        ),
    }  # fmt: skip
    now = datetime.now(timezone.utc)
    companies: dict[str, uuid.UUID] = {}
    free = {
        "gmail.com",
        "yahoo.com",
        "yahoo.in",
        "yahoo.co.in",
        "outlook.com",
        "hotmail.com",
        "rediffmail.com",
    }
    for p in prospects:
        email = p["email"]
        domain = email.rsplit("@", 1)[-1]
        company_key = email if domain in free else domain
        company_id = companies.get(company_key)
        if company_id is None:
            company_id = companies[company_key] = uuid.uuid4()
            bind.execute(
                tables["growth_companies"].insert().values(
                    id=company_id, name=p["name"][:200], domain=None if domain in free else domain,
                    industry="", location="", size="", created_at=p["created_at"] or now,
                )
            )  # fmt: skip
        status = _LEAD_STATUS.get(p["status"], "new")
        if status == "qualified" and (p["first_sent_at"] or p["first_claimed_at"]):
            status = "contacted"
        lead_id = uuid.uuid4()
        bind.execute(
            tables["growth_leads"].insert().values(
                id=lead_id, company_id=company_id, contact_name="", role="", email=email,
                email_status="bounced" if status == "bounced" else "imported_unverified", phone="",
                segment=p["segment"], source="outreach_agent", source_urls=[], context=p["context"] or "",
                pain_points=[], score=60, status=status,
                score_reasons=["Carried over from your outreach list"],
                unsubscribe_token=p["unsubscribe_token"], created_at=p["created_at"] or now, updated_at=now,
            )
        )  # fmt: skip
        sends = [
            (0, p["first_sent_at"], p["first_claimed_at"]),
            (1, p["follow_up_sent_at"], p["follow_up_claimed_at"]),
        ]
        for step, sent_at, claimed_at in sends:
            if not (sent_at or claimed_at):
                continue
            bind.execute(
                tables["growth_messages"].insert().values(
                    id=uuid.uuid4(), lead_id=lead_id, direction="outbound", step=step,
                    subject=p["subject"] or "", body="", status="sent" if sent_at else "failed",
                    idempotency_key=f"{lead_id}:{step}", claimed_at=claimed_at, sent_at=sent_at,
                    created_at=claimed_at or sent_at or now,
                )
            )  # fmt: skip
        if status in ("opted_out", "bounced"):
            bind.execute(
                tables["growth_suppressions"]
                .insert()
                .values(id=uuid.uuid4(), value=email, reason=f"Carried over: {status}", created_at=now)
            )


def upgrade() -> None:
    op.create_table(
        "growth_actions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("dedupe_key", sa.String(200), nullable=False, unique=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("detail", sa.String(1000), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("source", sa.String(40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_actions_status", "growth_actions", ["status"])
    op.create_table(
        "growth_agents",
        sa.Column("key", sa.String(40), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("schedule", sa.JSON(), nullable=False),
        sa.Column("daily_run_limit", sa.Integer(), nullable=False),
        sa.Column("daily_token_limit", sa.Integer(), nullable=False),
        sa.Column("daily_budget_usd", sa.Float(), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "growth_ai_usage",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("agent_key", sa.String(40), nullable=False),
        sa.Column("provider", sa.String(30), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_ai_usage_agent_key", "growth_ai_usage", ["agent_key"])
    op.create_index("ix_growth_ai_usage_created_at", "growth_ai_usage", ["created_at"])
    op.create_table(
        "growth_approvals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("ref_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("requested_by", sa.String(40), nullable=False),
        sa.Column("decided_by", sa.String(60), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("note", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_approvals_created_at", "growth_approvals", ["created_at"])
    op.create_index("ix_growth_approvals_kind", "growth_approvals", ["kind"])
    op.create_index("ix_growth_approvals_ref_id", "growth_approvals", ["ref_id"])
    op.create_index("ix_growth_approvals_status", "growth_approvals", ["status"])
    op.create_table(
        "growth_audit",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor", sa.String(60), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("ref", sa.String(100), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_audit_created_at", "growth_audit", ["created_at"])
    op.create_table(
        "growth_campaigns",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("segment", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "growth_companies",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("domain", sa.String(200), nullable=True, unique=True),
        sa.Column("website", sa.String(500), nullable=True),
        sa.Column("industry", sa.String(100), nullable=False),
        sa.Column("location", sa.String(200), nullable=False),
        sa.Column("size", sa.String(50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "growth_memory",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("approved", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.String(60), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_memory_category", "growth_memory", ["category"])
    op.create_table(
        "growth_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.String(60), nullable=False, unique=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_reports_created_at", "growth_reports", ["created_at"])
    op.create_index("ix_growth_reports_kind", "growth_reports", ["kind"])
    op.create_table(
        "growth_research",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confidence", sa.String(10), nullable=False),
        sa.Column("is_fact", sa.Boolean(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False, unique=True),
    )
    op.create_index("ix_growth_research_kind", "growth_research", ["kind"])
    op.create_index("ix_growth_research_retrieved_at", "growth_research", ["retrieved_at"])
    op.create_table(
        "growth_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("data", sa.JSON(), nullable=False),
    )
    op.create_table(
        "growth_suppressions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("value", sa.String(320), nullable=False, unique=True),
        sa.Column("reason", sa.String(200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "growth_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("agent_key", sa.String(40), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("error", sa.String(1000), nullable=True),
        sa.Column("idempotency_key", sa.String(200), nullable=False, unique=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("depth", sa.Integer(), nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_growth_tasks_agent_key", "growth_tasks", ["agent_key"])
    op.create_index("ix_growth_tasks_created_at", "growth_tasks", ["created_at"])
    op.create_index("ix_growth_tasks_status", "growth_tasks", ["status"])
    op.create_table(
        "growth_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("segment", sa.String(20), nullable=False),
        sa.Column("step", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_templates_segment", "growth_templates", ["segment"])
    op.create_table(
        "growth_executions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "task_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("growth_tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_key", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("summary", sa.String(1000), nullable=False),
        sa.Column("steps", sa.JSON(), nullable=False),
        sa.Column("error", sa.String(1000), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_growth_executions_agent_key", "growth_executions", ["agent_key"])
    op.create_index("ix_growth_executions_started_at", "growth_executions", ["started_at"])
    op.create_index("ix_growth_executions_task_id", "growth_executions", ["task_id"])
    op.create_table(
        "growth_leads",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "company_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("growth_companies.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("contact_name", sa.String(200), nullable=False),
        sa.Column("role", sa.String(100), nullable=False),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("email_status", sa.String(30), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("segment", sa.String(20), nullable=False),
        sa.Column("source", sa.String(60), nullable=False),
        sa.Column("source_urls", sa.JSON(), nullable=False),
        sa.Column("context", sa.String(1000), nullable=False),
        sa.Column("pain_points", sa.JSON(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("score_reasons", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("unsubscribe_token", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_leads_company_id", "growth_leads", ["company_id"])
    op.create_index("ix_growth_leads_created_at", "growth_leads", ["created_at"])
    op.create_index("ix_growth_leads_score", "growth_leads", ["score"])
    op.create_index("ix_growth_leads_segment", "growth_leads", ["segment"])
    op.create_index("ix_growth_leads_status", "growth_leads", ["status"])
    op.create_table(
        "growth_activities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "lead_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("growth_leads.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("actor", sa.String(60), nullable=False),
        sa.Column("detail", sa.String(1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_activities_created_at", "growth_activities", ["created_at"])
    op.create_index("ix_growth_activities_kind", "growth_activities", ["kind"])
    op.create_index("ix_growth_activities_lead_id", "growth_activities", ["lead_id"])
    op.create_table(
        "growth_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "lead_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("growth_leads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "campaign_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("growth_campaigns.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("step", sa.Integer(), nullable=True),
        sa.Column("template_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("subject", sa.String(300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("category", sa.String(30), nullable=True),
        sa.Column("idempotency_key", sa.String(200), nullable=False, unique=True),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.String(300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_messages_campaign_id", "growth_messages", ["campaign_id"])
    op.create_index("ix_growth_messages_created_at", "growth_messages", ["created_at"])
    op.create_index("ix_growth_messages_lead_id", "growth_messages", ["lead_id"])
    op.create_index("ix_growth_messages_status", "growth_messages", ["status"])
    op.create_table(
        "growth_opportunities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "lead_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("growth_leads.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("stage", sa.String(30), nullable=False),
        sa.Column("value_inr", sa.Integer(), nullable=False),
        sa.Column("mrr_inr", sa.Integer(), nullable=False),
        sa.Column("plan", sa.String(100), nullable=False),
        sa.Column("requirements", sa.JSON(), nullable=False),
        sa.Column("next_action", sa.String(500), nullable=False),
        sa.Column("expected_close", sa.Date(), nullable=True),
        sa.Column("lost_reason", sa.String(500), nullable=False),
        sa.Column("demo_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("demo_event", sa.String(20), nullable=False),
        sa.Column("client_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_opportunities_stage", "growth_opportunities", ["stage"])
    op.create_table(
        "growth_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "opportunity_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("growth_opportunities.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("amount_inr", sa.Integer(), nullable=False),
        sa.Column("discount_pct", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_growth_documents_opportunity_id", "growth_documents", ["opportunity_id"])
    _carry_over()
    _carry_wording()


def downgrade() -> None:
    for name in reversed(
        [
            "growth_actions",
            "growth_agents",
            "growth_ai_usage",
            "growth_approvals",
            "growth_audit",
            "growth_campaigns",
            "growth_companies",
            "growth_memory",
            "growth_reports",
            "growth_research",
            "growth_settings",
            "growth_suppressions",
            "growth_tasks",
            "growth_templates",
            "growth_executions",
            "growth_leads",
            "growth_activities",
            "growth_messages",
            "growth_opportunities",
            "growth_documents",
        ]
    ):
        op.drop_table(name)
