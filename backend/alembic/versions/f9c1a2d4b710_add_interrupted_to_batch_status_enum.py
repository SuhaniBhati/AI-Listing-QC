"""add_interrupted_to_batch_status_enum

Revision ID: f9c1a2d4b710
Revises: e815b07f73f6
Create Date: 2026-12-02 15:22:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'f9c1a2d4b710'
down_revision: Union[str, None] = 'e815b07f73f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE batch_status_enum ADD VALUE IF NOT EXISTS 'interrupted'")


def downgrade() -> None:
    op.execute("UPDATE batch_jobs SET status = 'failed' WHERE status = 'interrupted'")
    op.execute("ALTER TABLE batch_jobs ALTER COLUMN status DROP DEFAULT")
    op.execute("ALTER TYPE batch_status_enum RENAME TO batch_status_enum_old")
    op.execute("CREATE TYPE batch_status_enum AS ENUM ('pending', 'processing', 'completed', 'failed')")
    op.execute(
        "ALTER TABLE batch_jobs ALTER COLUMN status TYPE batch_status_enum "
        "USING status::text::batch_status_enum"
    )
    op.execute("ALTER TABLE batch_jobs ALTER COLUMN status SET DEFAULT 'pending'")
    op.execute("DROP TYPE batch_status_enum_old")
