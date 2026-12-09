"""automation-services delivery: business details, clients and portal logins, projects, quotations, invoices

Only new tables; nothing existing changes.

Revision ID: 0039
Revises: 0038
Create Date: 2026-12-09

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0039"
down_revision: Union[str, None] = "0038"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _now_column(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def _uuid_pk() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def _fk(name: str, target: str, *, nullable: bool, ondelete: str = "CASCADE") -> sa.Column:
    return sa.Column(
        name, postgresql.UUID(as_uuid=True), sa.ForeignKey(target, ondelete=ondelete), nullable=nullable
    )


def upgrade() -> None:
    op.create_table(
        "service_business_profile",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("legal_name", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("address", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("gstin", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("pan", sa.String(length=20), nullable=False, server_default=""),
        sa.Column("payment_instructions", sa.String(length=1000), nullable=False, server_default=""),
        sa.Column("default_terms", sa.String(length=2000), nullable=False, server_default=""),
    )
    op.create_table(
        "service_clients",
        _uuid_pk(),
        sa.Column("company", sa.String(length=200), nullable=False),
        sa.Column("contact_name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("gstin", sa.String(length=20), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        _fk("lead_id", "service_leads.id", nullable=True, ondelete="SET NULL"),
        _now_column("created_at"),
        sa.UniqueConstraint("lead_id"),
    )
    op.create_table(
        "service_client_users",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        _fk("client_id", "service_clients.id", nullable=False),
        _now_column("created_at"),
    )
    op.create_index("ix_service_client_users_client_id", "service_client_users", ["client_id"])
    op.create_table(
        "service_projects",
        _uuid_pk(),
        _fk("client_id", "service_clients.id", nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("service_slug", sa.String(length=60), nullable=True),
        sa.Column("description", sa.String(length=3000), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="planned"),
        sa.Column("status_note", sa.String(length=1000), nullable=True),
        sa.Column("start_on", sa.Date(), nullable=True),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("fee_inr", sa.BigInteger(), nullable=True),
        _now_column("created_at"),
    )
    op.create_index("ix_service_projects_client_id", "service_projects", ["client_id"])
    op.create_table(
        "service_quotes",
        _uuid_pk(),
        sa.Column("number", sa.String(length=30), nullable=True),
        _fk("client_id", "service_clients.id", nullable=False),
        _fk("project_id", "service_projects.id", nullable=True, ondelete="SET NULL"),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("gst_percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("items", sa.JSON(), nullable=False),
        sa.Column("intro", sa.String(length=3000), nullable=True),
        sa.Column("terms", sa.String(length=3000), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        _now_column("created_at"),
        sa.UniqueConstraint("number", name="uq_service_quotes_number"),
    )
    op.create_index("ix_service_quotes_client_id", "service_quotes", ["client_id"])
    op.create_index("ix_service_quotes_status", "service_quotes", ["status"])
    op.create_table(
        "service_invoices",
        _uuid_pk(),
        sa.Column("number", sa.String(length=30), nullable=True),
        _fk("client_id", "service_clients.id", nullable=False),
        _fk("project_id", "service_projects.id", nullable=True, ondelete="SET NULL"),
        _fk("quote_id", "service_quotes.id", nullable=True, ondelete="SET NULL"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("issue_date", sa.Date(), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("gst_percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("items", sa.JSON(), nullable=False),
        sa.Column("notes", sa.String(length=2000), nullable=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
        _now_column("created_at"),
        sa.UniqueConstraint("number", name="uq_service_invoices_number"),
    )
    op.create_index("ix_service_invoices_client_id", "service_invoices", ["client_id"])
    op.create_index("ix_service_invoices_status", "service_invoices", ["status"])
    op.create_table(
        "service_payments",
        _uuid_pk(),
        _fk("invoice_id", "service_invoices.id", nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("method", sa.String(length=20), nullable=False),
        sa.Column("reference", sa.String(length=100), nullable=True),
        _now_column("created_at"),
    )
    op.create_index("ix_service_payments_invoice_id", "service_payments", ["invoice_id"])
    op.create_table(
        "service_events",
        _uuid_pk(),
        sa.Column("entity", sa.String(length=20), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("detail", sa.String(length=500), nullable=False),
        _now_column("created_at"),
    )
    op.create_index("ix_service_events_entity", "service_events", ["entity", "entity_id"])


def downgrade() -> None:
    for table in (
        "service_events",
        "service_payments",
        "service_invoices",
        "service_quotes",
        "service_projects",
        "service_client_users",
        "service_clients",
        "service_business_profile",
    ):
        op.drop_table(table)
