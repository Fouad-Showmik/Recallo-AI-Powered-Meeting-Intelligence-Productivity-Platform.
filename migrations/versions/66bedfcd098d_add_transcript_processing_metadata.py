"""add transcript processing metadata

Revision ID: 66bedfcd098d
Revises: 58decc94bc0e
Create Date: 2026-12-08 18:29:17.816761

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "66bedfcd098d"
down_revision: Union[str, Sequence[str], None] = "58decc94bc0e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add transcript processing and retry metadata."""

    op.add_column(
        "transcripts",
        sa.Column(
            "processing_attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )

    op.add_column(
        "transcripts",
        sa.Column(
            "processing_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "transcripts",
        sa.Column(
            "processing_completed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "transcripts",
        sa.Column(
            "next_retry_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "transcripts",
        sa.Column(
            "processing_error",
            sa.Text(),
            nullable=True,
        ),
    )

    op.create_index(
        "ix_transcripts_processing_queue",
        "transcripts",
        [
            "processing_status",
            "next_retry_at",
            "received_at",
        ],
        unique=False,
    )


def downgrade() -> None:
    """Remove transcript processing and retry metadata."""

    op.drop_index(
        "ix_transcripts_processing_queue",
        table_name="transcripts",
    )

    op.drop_column("transcripts", "processing_error")
    op.drop_column("transcripts", "next_retry_at")
    op.drop_column("transcripts", "processing_completed_at")
    op.drop_column("transcripts", "processing_started_at")
    op.drop_column("transcripts", "processing_attempts")
