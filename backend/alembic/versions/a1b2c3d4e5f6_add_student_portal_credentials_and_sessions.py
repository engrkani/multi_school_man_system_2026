"""add student portal credentials and sessions

Revision ID: a1b2c3d4e5f6
Revises: 4d0fe83a52c6
Create Date: 2026-11-21 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | Sequence[str] | None = "4d0fe83a52c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "student_portal_credentials",
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("access_id_hash", sa.String(length=255), nullable=False),
        sa.Column("issued_by_id", sa.Uuid(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["issued_by_id"],
            ["users.id"],
            name=op.f("fk_student_portal_credentials_issued_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name=op.f("fk_student_portal_credentials_school_id_schools"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name=op.f("fk_student_portal_credentials_student_id_students"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_student_portal_credentials")),
    )
    with op.batch_alter_table("student_portal_credentials", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_student_portal_credentials_school_id"),
            ["school_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_student_portal_credentials_student_id"),
            ["student_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_student_portal_credentials_school_student",
            ["school_id", "student_id"],
            unique=False,
        )

    op.create_table(
        "student_portal_sessions",
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("credential_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["credential_id"],
            ["student_portal_credentials.id"],
            name=op.f("fk_student_portal_sessions_credential_id_student_portal_credentials"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name=op.f("fk_student_portal_sessions_school_id_schools"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["student_id"],
            ["students.id"],
            name=op.f("fk_student_portal_sessions_student_id_students"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_student_portal_sessions")),
    )
    with op.batch_alter_table("student_portal_sessions", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_student_portal_sessions_credential_id"),
            ["credential_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_student_portal_sessions_school_id"),
            ["school_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_student_portal_sessions_student_id"),
            ["student_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_student_portal_sessions_student_expires",
            ["student_id", "expires_at"],
            unique=False,
        )
        batch_op.create_index(
            "ix_student_portal_sessions_token_hash",
            ["token_hash"],
            unique=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("student_portal_sessions", schema=None) as batch_op:
        batch_op.drop_index("ix_student_portal_sessions_token_hash")
        batch_op.drop_index("ix_student_portal_sessions_student_expires")
        batch_op.drop_index(batch_op.f("ix_student_portal_sessions_student_id"))
        batch_op.drop_index(batch_op.f("ix_student_portal_sessions_school_id"))
        batch_op.drop_index(batch_op.f("ix_student_portal_sessions_credential_id"))
    op.drop_table("student_portal_sessions")

    with op.batch_alter_table("student_portal_credentials", schema=None) as batch_op:
        batch_op.drop_index("ix_student_portal_credentials_school_student")
        batch_op.drop_index(batch_op.f("ix_student_portal_credentials_student_id"))
        batch_op.drop_index(batch_op.f("ix_student_portal_credentials_school_id"))
    op.drop_table("student_portal_credentials")
