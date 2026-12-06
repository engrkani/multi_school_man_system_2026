from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5f6a7b8c9d0"
down_revision: str | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "assessment_configs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("class_section", sa.String(length=32), nullable=True),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("term_id", sa.Uuid(), nullable=True),
        sa.Column("class_level_id", sa.Uuid(), nullable=True),
        sa.Column("grading_scale_id", sa.Uuid(), nullable=True),
        sa.Column("grading_mode", sa.String(length=16), nullable=False, server_default="numerical"),
        sa.Column(
            "minimum_passing_score",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            server_default="40.00",
        ),
        sa.Column(
            "max_obtainable_score",
            sa.Numeric(precision=6, scale=2),
            nullable=False,
            server_default="100.00",
        ),
        sa.Column("show_class_position", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("next_resumption_date", sa.Date(), nullable=True),
        sa.Column("principal_remark_title", sa.String(length=100), nullable=True),
        sa.ForeignKeyConstraint(
            ["school_id"], ["schools.id"], name=op.f("fk_assessment_configs_school_id_schools")
        ),
        sa.ForeignKeyConstraint(
            ["session_id", "school_id"],
            ["academic_sessions.id", "academic_sessions.school_id"],
            name="fk_assessment_configs_session_school",
        ),
        sa.ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_assessment_configs_term_school",
        ),
        sa.ForeignKeyConstraint(
            ["class_level_id", "school_id"],
            ["class_levels.id", "class_levels.school_id"],
            name="fk_assessment_configs_class_level_school",
        ),
        sa.ForeignKeyConstraint(
            ["grading_scale_id", "school_id"],
            ["grading_scales.id", "grading_scales.school_id"],
            name="fk_assessment_configs_grading_scale_school",
        ),
        sa.UniqueConstraint("id", "school_id", name="uq_assessment_configs_id_school_id"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assessment_configs")),
    )
    op.create_index(
        "ix_assessment_configs_scope",
        "assessment_configs",
        ["school_id", "session_id", "term_id", "class_section"],
        unique=False,
    )
    op.create_table(
        "assessment_config_components",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("assessment_config_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column(
            "component_type",
            sa.String(length=32),
            nullable=False,
            server_default="continuous_assessment",
        ),
        sa.Column("max_score", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name=op.f("fk_assessment_config_components_school_id_schools"),
        ),
        sa.ForeignKeyConstraint(
            ["assessment_config_id", "school_id"],
            ["assessment_configs.id", "assessment_configs.school_id"],
            name="fk_assessment_config_components_config_school",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assessment_config_components")),
    )
    op.create_index(
        "ix_assessment_config_components_config",
        "assessment_config_components",
        ["school_id", "assessment_config_id"],
        unique=False,
    )
    op.create_index(
        "uq_assessment_config_components_code",
        "assessment_config_components",
        ["school_id", "assessment_config_id", "code"],
        unique=True,
    )
    op.create_table(
        "performance_remark_templates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("assessment_config_id", sa.Uuid(), nullable=False),
        sa.Column("min_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("max_score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("remark", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(
            ["school_id"],
            ["schools.id"],
            name=op.f("fk_performance_remark_templates_school_id_schools"),
        ),
        sa.ForeignKeyConstraint(
            ["assessment_config_id", "school_id"],
            ["assessment_configs.id", "assessment_configs.school_id"],
            name="fk_performance_remark_templates_config_school",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_performance_remark_templates")),
    )
    op.create_index(
        "ix_performance_remark_templates_config",
        "performance_remark_templates",
        ["school_id", "assessment_config_id"],
        unique=False,
    )
    op.create_table(
        "student_term_outcomes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("enrollment_id", sa.Uuid(), nullable=False),
        sa.Column("term_id", sa.Uuid(), nullable=False),
        sa.Column("class_arm_id", sa.Uuid(), nullable=True),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column(
            "total_obtained",
            sa.Numeric(precision=8, scale=2),
            nullable=False,
            server_default="0.00",
        ),
        sa.Column(
            "total_obtainable",
            sa.Numeric(precision=8, scale=2),
            nullable=False,
            server_default="0.00",
        ),
        sa.Column(
            "percentage",
            sa.Numeric(precision=5, scale=2),
            nullable=False,
            server_default="0.00",
        ),
        sa.Column("overall_grade", sa.String(length=10), nullable=True),
        sa.Column("overall_grade_remark", sa.String(length=100), nullable=True),
        sa.Column("automatic_remark", sa.Text(), nullable=True),
        sa.Column("form_master_remark", sa.Text(), nullable=True),
        sa.Column("form_master_reviewed_by_id", sa.Uuid(), nullable=True),
        sa.Column("form_master_reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("principal_remark", sa.Text(), nullable=True),
        sa.Column("principal_remark_by_id", sa.Uuid(), nullable=True),
        sa.Column("principal_remark_at", sa.DateTime(), nullable=True),
        sa.Column("promotion_status", sa.String(length=32), nullable=True),
        sa.Column("next_resumption_date", sa.Date(), nullable=True),
        sa.Column("class_position", sa.Integer(), nullable=True),
        sa.Column("subjects_offered", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("subjects_passed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("subjects_failed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("grading_snapshot", sa.Text(), nullable=True),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(
            ["school_id"], ["schools.id"], name=op.f("fk_student_term_outcomes_school_id_schools")
        ),
        sa.ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_student_term_outcomes_enrollment_school",
        ),
        sa.ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_student_term_outcomes_term_school",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_student_term_outcomes")),
    )
    op.create_index(
        "uq_student_term_outcomes_enrollment_term",
        "student_term_outcomes",
        ["school_id", "enrollment_id", "term_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_student_term_outcomes_enrollment_term", table_name="student_term_outcomes")
    op.drop_table("student_term_outcomes")
    op.drop_index(
        "ix_performance_remark_templates_config", table_name="performance_remark_templates"
    )
    op.drop_table("performance_remark_templates")
    op.drop_index("uq_assessment_config_components_code", table_name="assessment_config_components")
    op.drop_index(
        "ix_assessment_config_components_config", table_name="assessment_config_components"
    )
    op.drop_table("assessment_config_components")
    op.drop_index("ix_assessment_configs_scope", table_name="assessment_configs")
    op.drop_table("assessment_configs")
