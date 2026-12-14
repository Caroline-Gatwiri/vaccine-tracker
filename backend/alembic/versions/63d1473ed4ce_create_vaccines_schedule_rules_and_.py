"""create vaccines schedule rules and children

Revision ID: 63d1473ed4ce
Revises: 3d7aaad1f372
Create Date: 2026-12-15 00:39:13.896609

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '63d1473ed4ce'
down_revision: Union[str, Sequence[str], None] = '3d7aaad1f372'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "vaccines",
        sa.Column("vaccine_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("code", sa.String(20), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("category", sa.String(12), nullable=False),
        sa.Column("disease", sa.String(150), nullable=True),
        sa.CheckConstraint(
            "category IN ('vaccine', 'supplement')", name="ck_vaccines_category"
        ),
    )
    op.create_table(
        "schedule_rules",
        sa.Column("rule_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("country_code", sa.CHAR(2), nullable=False),
        sa.Column(
            "vaccine_id",
            sa.BigInteger(),
            sa.ForeignKey("vaccines.vaccine_id"),
            nullable=False,
        ),
        sa.Column("dose_number", sa.SmallInteger(), nullable=False),
        sa.Column("due_offset_value", sa.SmallInteger(), nullable=False),
        sa.Column("due_offset_unit", sa.String(6), nullable=False),
        sa.Column("min_interval_days", sa.SmallInteger(), nullable=True),
        sa.Column("max_start_age_months", sa.SmallInteger(), nullable=True),
        sa.Column("coverage", sa.String(20), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("source_ref", sa.String(200), nullable=True),
        sa.CheckConstraint(
            "due_offset_unit IN ('weeks', 'months')", name="ck_rules_offset_unit"
        ),
        sa.CheckConstraint(
            "coverage IN ('national', 'selected_areas')", name="ck_rules_coverage"
        ),
        sa.CheckConstraint(
            "status IN ('confirmed', 'to_confirm')", name="ck_rules_status"
        ),
        sa.UniqueConstraint(
            "country_code", "vaccine_id", "dose_number", name="uq_rules_country_vaccine_dose"
        ),
    )
    op.create_table(
        "children",
        sa.Column("child_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column(
            "parent_id",
            sa.BigInteger(),
            sa.ForeignKey("users.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("sex", sa.String(10), nullable=True),
        sa.Column("country_code", sa.CHAR(2), nullable=False, server_default="KE"),
        sa.Column(
            "regional_vaccines_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("sex IN ('female', 'male')", name="ck_children_sex"),
    )


def downgrade() -> None:
    op.drop_table("children")
    op.drop_table("schedule_rules")
    op.drop_table("vaccines")
