from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7b8c9d0e1f2"
down_revision: str | None = "e5f6a7b8c9d0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "report_verification_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("reference_hash", sa.String(length=64), nullable=False),
        sa.Column("report_type", sa.String(length=16), nullable=False),
        sa.Column("term_id", sa.Uuid(), nullable=False),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("class_arm_id", sa.Uuid(), nullable=False),
        sa.Column("generated_report_id", sa.Uuid(), nullable=True),
        sa.Column("principal_name_snapshot", sa.String(length=200), nullable=True),
        sa.Column("principal_title_snapshot", sa.String(length=100), nullable=True),
        sa.Column("principal_signature_path_snapshot", sa.String(length=500), nullable=True),
        sa.Column("school_stamp_path_snapshot", sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name=op.f("fk_report_verification_links_school_id_schools"),
        ),
        sa.ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_report_verification_links_term_school",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_report_verification_links_enrollment_school",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["class_arm_id", "school_id"],
            ["class_arms.id", "class_arms.school_id"],
            name="fk_report_verification_links_class_arm_school",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["generated_report_id", "school_id"],
            ["generated_reports.id", "generated_reports.school_id"],
            name="fk_report_verification_links_generated_report_school",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "reference_hash", name="uq_report_verification_links_reference_hash"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_report_verification_links_school_created_at",
        "report_verification_links",
        ["school_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_report_verification_links_school_created_at",
        table_name="report_verification_links",
    )
    op.drop_table("report_verification_links")
