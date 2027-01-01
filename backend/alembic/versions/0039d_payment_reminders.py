"""payment reminders: what was sent, and each business's reminder days

Revision ID: 0039d
Revises: 0039c
Create Date: 2027-01-01

If Phase 3 is published after this, point its first migration's down_revision at "0039d" so there is one chain.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0039d"
down_revision: Union[str, None] = "0039c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _business_column(**kwargs: object) -> sa.Column:
    return sa.Column(
        "business_id",
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey("businesses.id", ondelete="CASCADE"),
        **kwargs,
    )


def upgrade() -> None:
    op.create_table(
        "payment_reminders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        _business_column(nullable=False),
        sa.Column("sale_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stage", sa.Integer(), nullable=False),
        sa.Column("channel", sa.String(10), nullable=False),
        sa.Column("sent_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("business_id", "sale_id", "stage", name="uq_payment_reminder_stage"),
    )
    op.create_index("ix_payment_reminders_business_id", "payment_reminders", ["business_id"])
    op.create_table(
        "payment_reminder_settings",
        _business_column(primary_key=True),
        sa.Column("credit_days", sa.Integer(), nullable=False),
        sa.Column("stage_days", sa.String(60), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("payment_reminder_settings")
    op.drop_index("ix_payment_reminders_business_id", table_name="payment_reminders")
    op.drop_table("payment_reminders")
