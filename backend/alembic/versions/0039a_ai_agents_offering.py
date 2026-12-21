"""add the AI agents service to the website's service list

Data only: one new row in service_offerings, so the page appears on the site and its price and timeline can be
edited (or the service hidden) in Admin like the others. Nothing existing changes except that end-to-end
automation moves one place down the list.

Revision ID: 0039a
Revises: 0039
Create Date: 2026-12-21

If Phase 3 is published after this, point its first migration's down_revision at "0039a" so there is one chain.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0039a"
down_revision: Union[str, None] = "0039"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SLUG = "ai-agents"


def upgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE service_offerings SET position = position + 1 "
            "WHERE slug = 'end-to-end-automation'"
        )
    )
    op.execute(
        sa.text(
            "INSERT INTO service_offerings (slug, name, starting_price_inr, timeline, is_published, position) "
            "VALUES (:slug, :name, 49999, '3-5 weeks', true, 7) ON CONFLICT (slug) DO NOTHING"
        ).bindparams(slug=SLUG, name="AI Agents for Business Tasks")
    )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM service_offerings WHERE slug = :slug").bindparams(slug=SLUG))
    op.execute(
        sa.text("UPDATE service_offerings SET position = position - 1 WHERE slug = 'end-to-end-automation'")
    )
