"""outreach agent: prospects and settings

Revision ID: 0039b
Revises: 0039a
Create Date: 2026-12-26

If Phase 3 is published after this, point its first migration's down_revision at "0039b" so there is one chain.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0039b"
down_revision: Union[str, None] = "0039a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "outreach_prospects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("segment", sa.String(20), nullable=False),
        sa.Column("context", sa.String(500), nullable=False, server_default=""),
        sa.Column("unsubscribe_token", sa.String(64), nullable=False, unique=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="new"),
        sa.Column("subject", sa.String(300), nullable=True),
        sa.Column("first_claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("first_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("follow_up_claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("follow_up_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(300), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_outreach_prospects_status", "outreach_prospects", ["status"])
    op.create_table(
        "outreach_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("daily_limit", sa.Integer(), nullable=False),
        sa.Column("follow_up_days", sa.Integer(), nullable=False),
        sa.Column("use_ai", sa.Boolean(), nullable=False),
        sa.Column("sender_name", sa.String(100), nullable=False),
        sa.Column("templates", sa.JSON(), nullable=False),
    )
    op.execute(
        "INSERT INTO outreach_settings "
        "(id, enabled, daily_limit, follow_up_days, use_ai, sender_name, templates) "
        "VALUES (1, false, 8, 0, false, 'Finverlo', '{}')"
    )


def downgrade() -> None:
    op.drop_table("outreach_settings")
    op.drop_index("ix_outreach_prospects_status", table_name="outreach_prospects")
    op.drop_table("outreach_prospects")
