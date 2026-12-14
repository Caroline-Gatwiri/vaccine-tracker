"""create records grants and audit log

Revision ID: b0321638795c
Revises: 63d1473ed4ce
Create Date: 2026-12-15 00:46:28.805894

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b0321638795c'
down_revision: Union[str, Sequence[str], None] = '63d1473ed4ce'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "vaccination_records",
        sa.Column("record_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column(
            "child_id",
            sa.BigInteger(),
            sa.ForeignKey("children.child_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "rule_id",
            sa.BigInteger(),
            sa.ForeignKey("schedule_rules.rule_id"),
            nullable=False,
        ),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="pending"),
        sa.Column("administered_date", sa.Date(), nullable=True),
        sa.Column(
            "recorded_by",
            sa.BigInteger(),
            sa.ForeignKey("users.user_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "facility_id",
            sa.BigInteger(),
            sa.ForeignKey("facilities.facility_id"),
            nullable=True,
        ),
        sa.Column("batch_number", sa.String(50), nullable=True),
        sa.Column("notes", sa.String(300), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'given', 'not_sure')", name="ck_records_status"
        ),
        sa.CheckConstraint(
            "status <> 'given' OR administered_date IS NOT NULL",
            name="ck_records_given_has_date",
        ),
        sa.UniqueConstraint("child_id", "rule_id", name="uq_records_child_rule"),
    )
    op.create_table(
        "access_grants",
        sa.Column("grant_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column(
            "child_id",
            sa.BigInteger(),
            sa.ForeignKey("children.child_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_by",
            sa.BigInteger(),
            sa.ForeignKey("users.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.CHAR(6), nullable=False),
        sa.Column(
            "provider_id",
            sa.BigInteger(),
            sa.ForeignKey("users.user_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("code ~ '^[0-9]{6}$'", name="ck_grants_code_digits"),
    )
    op.create_index(
        "uq_grants_unrevoked_code",
        "access_grants",
        ["code"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )
    op.create_table(
        "audit_log",
        sa.Column("log_id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.user_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "child_id",
            sa.BigInteger(),
            sa.ForeignKey("children.child_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("detail", sa.String(300), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("audit_log")
    op.drop_index("uq_grants_unrevoked_code", table_name="access_grants")
    op.drop_table("access_grants")
    op.drop_table("vaccination_records")
