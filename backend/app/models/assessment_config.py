import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class AssessmentConfig(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "assessment_configs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "school_id"],
            ["academic_sessions.id", "academic_sessions.school_id"],
            name="fk_assessment_configs_session_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_assessment_configs_term_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["class_level_id", "school_id"],
            ["class_levels.id", "class_levels.school_id"],
            name="fk_assessment_configs_class_level_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["grading_scale_id", "school_id"],
            ["grading_scales.id", "grading_scales.school_id"],
            name="fk_assessment_configs_grading_scale_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "id",
            "school_id",
            name="uq_assessment_configs_id_school_id",
        ),
        Index("ix_assessment_configs_scope", "school_id", "session_id", "term_id", "class_section"),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    class_section: Mapped[str | None] = mapped_column(String(32))
    session_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    term_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    class_level_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    grading_scale_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    grading_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="numerical")
    minimum_passing_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("40.00")
    )
    max_obtainable_score: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("100.00")
    )
    show_class_position: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    next_resumption_date: Mapped[date | None] = mapped_column(Date)
    principal_remark_title: Mapped[str | None] = mapped_column(String(100))


class AssessmentConfigComponent(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "assessment_config_components"
    __table_args__ = (
        ForeignKeyConstraint(
            ["assessment_config_id", "school_id"],
            ["assessment_configs.id", "assessment_configs.school_id"],
            name="fk_assessment_config_components_config_school",
            ondelete="CASCADE",
        ),
        Index("ix_assessment_config_components_config", "school_id", "assessment_config_id"),
        Index(
            "uq_assessment_config_components_code",
            "school_id",
            "assessment_config_id",
            "code",
            unique=True,
        ),
    )

    assessment_config_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    component_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="continuous_assessment"
    )
    max_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class PerformanceRemarkTemplate(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "performance_remark_templates"
    __table_args__ = (
        ForeignKeyConstraint(
            ["assessment_config_id", "school_id"],
            ["assessment_configs.id", "assessment_configs.school_id"],
            name="fk_performance_remark_templates_config_school",
            ondelete="CASCADE",
        ),
        Index("ix_performance_remark_templates_config", "school_id", "assessment_config_id"),
    )

    assessment_config_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    min_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    max_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    remark: Mapped[str] = mapped_column(Text, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class StudentTermOutcome(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "student_term_outcomes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_student_term_outcomes_enrollment_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_student_term_outcomes_term_school",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_student_term_outcomes_enrollment_term",
            "school_id",
            "enrollment_id",
            "term_id",
            unique=True,
        ),
    )

    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    term_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    class_arm_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    session_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    total_obtained: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), nullable=False, default=Decimal("0.00")
    )
    total_obtainable: Mapped[Decimal] = mapped_column(
        Numeric(8, 2), nullable=False, default=Decimal("0.00")
    )
    percentage: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    overall_grade: Mapped[str | None] = mapped_column(String(10))
    overall_grade_remark: Mapped[str | None] = mapped_column(String(100))
    automatic_remark: Mapped[str | None] = mapped_column(Text)
    form_master_remark: Mapped[str | None] = mapped_column(Text)
    form_master_reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    form_master_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    principal_remark: Mapped[str | None] = mapped_column(Text)
    principal_remark_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    principal_remark_at: Mapped[datetime | None] = mapped_column(DateTime)
    promotion_status: Mapped[str | None] = mapped_column(String(32))
    next_resumption_date: Mapped[date | None] = mapped_column(Date)
    class_position: Mapped[int | None] = mapped_column(Integer)
    subjects_offered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    subjects_passed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    subjects_failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    grading_snapshot: Mapped[str | None] = mapped_column(Text)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
