"""add form master signature to verification links

Revision ID: c9d0e1f2a3b4
Revises: a7b8c9d0e1f2
Create Date: 2026-11-27 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9d0e1f2a3b4"
down_revision: str | None = "a7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("class_teacher_assignments") as batch_op:
        batch_op.add_column(sa.Column("signature_path", sa.String(length=500), nullable=True))
    with op.batch_alter_table("report_verification_links") as batch_op:
        batch_op.add_column(
            sa.Column("form_master_teacher_id_snapshot", sa.Uuid(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("form_master_name_snapshot", sa.String(length=200), nullable=True)
        )
        batch_op.add_column(
            sa.Column("form_master_signature_path_snapshot", sa.String(length=500), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("report_verification_links") as batch_op:
        batch_op.drop_column("form_master_signature_path_snapshot")
        batch_op.drop_column("form_master_name_snapshot")
        batch_op.drop_column("form_master_teacher_id_snapshot")
    with op.batch_alter_table("class_teacher_assignments") as batch_op:
        batch_op.drop_column("signature_path")
