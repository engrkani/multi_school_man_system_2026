"""add report history

Revision ID: f2e90acbce48
Revises: 0c24dcdcd6ce
Create Date: 2026-11-19 11:39:27.549909

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f2e90acbce48"
down_revision: str | Sequence[str] | None = "0c24dcdcd6ce"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "generated_reports",
        sa.Column("term_id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=True),
        sa.Column("class_arm_id", sa.Uuid(), nullable=True),
        sa.Column("generated_by_id", sa.Uuid(), nullable=False),
        sa.Column(
            "report_type",
            sa.Enum(
                "student",
                "class",
                name="report_type",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("student_count", sa.Integer(), nullable=False),
        sa.Column("pass_mark", sa.String(length=32), nullable=True),
        sa.Column("show_class_position", sa.Boolean(), nullable=False),
        sa.Column("show_subject_position", sa.Boolean(), nullable=False),
        sa.Column("show_attendance", sa.Boolean(), nullable=False),
        sa.Column("footer_note", sa.Text(), nullable=True),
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
        sa.CheckConstraint(
            "(report_type = 'student' AND enrollment_id IS NOT NULL)"
            " OR (report_type = 'class' AND enrollment_id IS NULL AND class_arm_id IS NOT NULL)",
            name=op.f("ck_generated_reports_report_target_valid"),
        ),
        sa.CheckConstraint(
            "student_count >= 1",
            name=op.f("ck_generated_reports_student_count_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["class_arm_id", "school_id"],
            ["class_arms.id", "class_arms.school_id"],
            name="fk_generated_reports_class_arm_school",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_generated_reports_enrollment_school",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["generated_by_id"],
            ["users.id"],
            name=op.f("fk_generated_reports_generated_by_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name=op.f("fk_generated_reports_school_id_schools"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_generated_reports_term_school",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_generated_reports")),
        sa.UniqueConstraint(
            "id",
            "school_id",
            name="uq_generated_reports_id_school_id",
        ),
    )
    with op.batch_alter_table("generated_reports", schema=None) as batch_op:
        batch_op.create_index(
            "ix_generated_reports_school_class_arm",
            ["school_id", "class_arm_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_generated_reports_school_created_at",
            ["school_id", "created_at"],
            unique=False,
        )
        batch_op.create_index(
            "ix_generated_reports_school_enrollment",
            ["school_id", "enrollment_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_generated_reports_school_id"),
            ["school_id"],
            unique=False,
        )
        batch_op.create_index(
            "ix_generated_reports_school_term",
            ["school_id", "term_id"],
            unique=False,
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("generated_reports", schema=None) as batch_op:
        batch_op.drop_index("ix_generated_reports_school_term")
        batch_op.drop_index(batch_op.f("ix_generated_reports_school_id"))
        batch_op.drop_index("ix_generated_reports_school_enrollment")
        batch_op.drop_index("ix_generated_reports_school_created_at")
        batch_op.drop_index("ix_generated_reports_school_class_arm")

    op.drop_table("generated_reports")
