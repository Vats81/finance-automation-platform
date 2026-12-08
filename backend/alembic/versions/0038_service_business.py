"""the automation-services business: offerings (editable prices), enquiries and their history

Only new tables; nothing existing changes.

Revision ID: 0038
Revises: 0037
Create Date: 2026-12-08

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0038"
down_revision: Union[str, None] = "0037"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# slug, name, starting price in rupees, usual timeline
OFFERINGS = [
    ("workflow-automation", "Business Workflow Automation", 14999, "1-3 weeks"),
    ("excel-reporting-automation", "Excel and Reporting Automation", 14999, "1-2 weeks"),
    ("ai-document-processing", "AI Document Processing", 24999, "2-4 weeks"),
    ("power-bi-dashboards", "Power BI Dashboard Development", 24999, "2-3 weeks"),
    ("ai-chatbots", "AI Chatbot Development", 29999, "2-4 weeks"),
    ("crm-lead-automation", "CRM and Lead Automation", 29999, "2-4 weeks"),
    ("custom-ai-assistants", "Custom AI Assistants", 49999, "4-6 weeks"),
    ("end-to-end-automation", "End-to-End Business Automation", 99999, "8-12 weeks"),
]


def _now_column(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    offerings = op.create_table(
        "service_offerings",
        sa.Column("slug", sa.String(length=60), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("starting_price_inr", sa.Integer(), nullable=False),
        sa.Column("timeline", sa.String(length=60), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        _now_column("updated_at"),
    )
    op.bulk_insert(
        offerings,
        [
            {
                "slug": slug,
                "name": name,
                "starting_price_inr": price,
                "timeline": timeline,
                "is_published": True,
                "position": position,
            }
            for position, (slug, name, price, timeline) in enumerate(OFFERINGS)
        ],
    )
    op.create_table(
        "service_leads",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("company", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("industry", sa.String(length=30), nullable=False),
        sa.Column("company_size", sa.String(length=10), nullable=True),
        sa.Column("challenges", sa.String(length=3000), nullable=True),
        sa.Column("existing_tools", sa.String(length=500), nullable=True),
        sa.Column("services", sa.JSON(), nullable=False),
        sa.Column("budget", sa.String(length=20), nullable=True),
        sa.Column("timeline", sa.String(length=20), nullable=True),
        sa.Column("preferred_date", sa.Date(), nullable=True),
        sa.Column("preferred_slot", sa.String(length=20), nullable=True),
        sa.Column("source", sa.String(length=60), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="new"),
        sa.Column("score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("score_reasons", sa.JSON(), nullable=False),
        sa.Column("notes", sa.String(length=4000), nullable=True),
        sa.Column("follow_up_on", sa.Date(), nullable=True),
        sa.Column("estimated_value_inr", sa.Integer(), nullable=True),
        sa.Column("won_at", sa.DateTime(timezone=True), nullable=True),
        _now_column("consented_at"),
        _now_column("created_at"),
        _now_column("updated_at"),
    )
    op.create_index("ix_service_leads_email", "service_leads", ["email"])
    op.create_index("ix_service_leads_status", "service_leads", ["status"])
    op.create_index("ix_service_leads_created_at", "service_leads", ["created_at"])
    op.create_table(
        "service_lead_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "lead_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("service_leads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("detail", sa.String(length=500), nullable=False),
        _now_column("created_at"),
    )
    op.create_index("ix_service_lead_events_lead_id", "service_lead_events", ["lead_id"])


def downgrade() -> None:
    op.drop_table("service_lead_events")
    op.drop_table("service_leads")
    op.drop_table("service_offerings")
