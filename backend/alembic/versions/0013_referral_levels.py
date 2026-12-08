"""referral levels: уровень (линия) начисления в многоуровневой программе

Revision ID: 0013
Revises: 0012
"""
from typing import Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "referral_payouts",
        sa.Column("level", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    op.drop_column("referral_payouts", "level")
