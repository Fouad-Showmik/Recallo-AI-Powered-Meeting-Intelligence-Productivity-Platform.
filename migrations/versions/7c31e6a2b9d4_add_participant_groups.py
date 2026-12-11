"""add participant groups

Revision ID: 7c31e6a2b9d4
Revises: 66bedfcd098d
Create Date: 2026-12-11
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "7c31e6a2b9d4"
down_revision: Union[str, Sequence[str], None] = "66bedfcd098d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "participant_groups",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_id", "name", name="uq_participant_group_owner_name"),
    )
    op.create_index("ix_participant_groups_owner_id", "participant_groups", ["owner_id"], unique=False)

    op.create_table(
        "participant_group_members",
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("participant_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["group_id"], ["participant_groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["participant_id"], ["participants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("group_id", "participant_id"),
    )
    op.create_index(
        "ix_participant_group_members_participant_id",
        "participant_group_members",
        ["participant_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_participant_group_members_participant_id", table_name="participant_group_members")
    op.drop_table("participant_group_members")
    op.drop_index("ix_participant_groups_owner_id", table_name="participant_groups")
    op.drop_table("participant_groups")
