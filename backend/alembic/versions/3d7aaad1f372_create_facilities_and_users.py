"""create facilities and users

Revision ID: 3d7aaad1f372
Revises: 
Create Date: 2026-12-14 14:55:38.906206

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3d7aaad1f372'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "facilities",
        sa.Column("facility_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("county", sa.String(50), nullable=False),
    )
    op.create_table(
        "users",
        sa.Column("user_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column(
            "facility_id",
            sa.BigInteger(),
            sa.ForeignKey("facilities.facility_id"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('parent', 'provider')", name="ck_users_role"),
        sa.CheckConstraint(
            "role <> 'provider' OR facility_id IS NOT NULL",
            name="ck_users_provider_facility",
        ),
    )


def downgrade() -> None:
    op.drop_table("users")
    op.drop_table("facilities")
