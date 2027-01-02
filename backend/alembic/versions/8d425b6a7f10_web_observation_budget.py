"""Persist shared per-environment Web Engine rate and volume limits.

Revision ID: 8d425b6a7f10
Revises: 6b719a3d82cf
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "8d425b6a7f10"
down_revision: str | None = "6b719a3d82cf"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "environments",
        sa.Column("web_request_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "environments", sa.Column("web_next_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("environments", "web_next_at")
    op.drop_column("environments", "web_request_count")
