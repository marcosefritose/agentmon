"""Add status and error columns to run_steps

Revision ID: 002_step_contract
Revises: 001_initial
Create Date: 2026-01-15

This migration adds:
- status column (ok/error/skipped) to track step execution status
- error column (JSONB) for structured error information

Backfill:
- Sets status='ok' for all existing steps (assuming they completed)
- Legacy step names are NOT migrated (UI shows both formats)
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "002_step_contract"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create step status enum
    step_status_enum = postgresql.ENUM(
        "ok", "error", "skipped", name="stepstatus", create_type=False
    )
    step_status_enum.create(op.get_bind(), checkfirst=True)

    # Add status column with default 'ok'
    op.add_column(
        "run_steps",
        sa.Column(
            "status",
            sa.Enum("ok", "error", "skipped", name="stepstatus"),
            server_default="ok",
            nullable=False,
        ),
    )

    # Add error column (JSONB for structured error info)
    op.add_column(
        "run_steps",
        sa.Column(
            "error",
            postgresql.JSONB(),
            nullable=True,
        ),
    )

    # Backfill: Update all existing steps to have status='ok'
    # (they are assumed to have completed successfully if they exist)
    op.execute("UPDATE run_steps SET status = 'ok' WHERE status IS NULL")

    # Create index for querying steps by status (useful for error analysis)
    op.create_index(
        "ix_run_steps_status",
        "run_steps",
        ["status"],
    )


def downgrade() -> None:
    # Drop index
    op.drop_index("ix_run_steps_status", table_name="run_steps")

    # Drop columns
    op.drop_column("run_steps", "error")
    op.drop_column("run_steps", "status")

    # Drop enum type
    step_status_enum = postgresql.ENUM("ok", "error", "skipped", name="stepstatus")
    step_status_enum.drop(op.get_bind(), checkfirst=True)
