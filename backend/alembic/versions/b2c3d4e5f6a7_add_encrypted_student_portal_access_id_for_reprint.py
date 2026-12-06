"""add encrypted student portal access id for reprint

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-04-09 00:00:01.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b2c3d4e5f6a7"
down_revision: str | Sequence[str] | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "student_portal_credentials",
        sa.Column("access_id_encrypted", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("student_portal_credentials", "access_id_encrypted")
