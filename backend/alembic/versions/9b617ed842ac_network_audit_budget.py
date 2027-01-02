"""Durable network inspection quotas, separate from Web observations.

Revision ID: 9b617ed842ac
Revises: 8d425b6a7f10
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "9b617ed842ac"
down_revision: str | None = "8d425b6a7f10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "environments",
        sa.Column("network_request_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "environments", sa.Column("network_next_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("environments", "network_next_at")
    op.drop_column("environments", "network_request_count")
