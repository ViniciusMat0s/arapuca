"""Authorized target profiles; existing targets fail closed.

Revision ID: 6b719a3d82cf
Revises: 27658bb96bf9
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "6b719a3d82cf"
down_revision: str | None = "27658bb96bf9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("targets", sa.Column("profile_key", sa.String(64), nullable=True))
    op.add_column(
        "targets", sa.Column("protocol", sa.String(8), nullable=False, server_default="http")
    )
    op.add_column(
        "targets", sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.add_column(
        "campaigns", sa.Column("probe_count", sa.Integer(), nullable=False, server_default="0")
    )
    op.add_column(
        "campaigns",
        sa.Column("lab_authorized", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("campaigns", "lab_authorized")
    op.drop_column("campaigns", "probe_count")
    op.drop_column("targets", "enabled")
    op.drop_column("targets", "protocol")
    op.drop_column("targets", "profile_key")
