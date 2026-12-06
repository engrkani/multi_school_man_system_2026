import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import (
    AssessmentType,
    ResultStatus,
    enum_type,
)
from app.models.mixins import CreatedAtMixin, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.academic import AcademicTerm, Subject
    from app.models.enrollment import Enrollment
    from app.models.identity import User


class AssessmentComponent(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "assessment_components"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_assessment_components_id_school_id"),
        UniqueConstraint(
            "school_id",
            "code",
            name="uq_assessment_components_school_code",
        ),
        CheckConstraint("max_score > 0", name="max_score_positive"),
        CheckConstraint("sort_order >= 1", name="sort_order_positive"),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    component_type: Mapped[AssessmentType] = mapped_column(
        enum_type(AssessmentType, "assessment_type"),
        nullable=False,
    )
    max_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    result_scores: Mapped[list["ResultScore"]] = relationship(
        back_populates="component",
        foreign_keys="ResultScore.component_id",
    )


class GradingScale(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "grading_scales"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_grading_scales_id_school_id"),
        UniqueConstraint("school_id", "name", name="uq_grading_scales_school_name"),
        Index(
            "uq_grading_scales_school_default",
            "school_id",
            unique=True,
            sqlite_where=text("is_default = 1"),
            postgresql_where=text("is_default"),
        ),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    bands: Mapped[list["GradeBand"]] = relationship(
        back_populates="grading_scale",
        foreign_keys="GradeBand.grading_scale_id",
    )


class GradeBand(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "grade_bands"
    __table_args__ = (
        ForeignKeyConstraint(
            ["grading_scale_id", "school_id"],
            ["grading_scales.id", "grading_scales.school_id"],
            name="fk_grade_bands_grading_scale_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_grade_bands_id_school_id"),
        UniqueConstraint(
            "school_id",
            "grading_scale_id",
            "grade",
            name="uq_grade_bands_school_scale_grade",
        ),
        CheckConstraint(
            "min_score >= 0 AND max_score <= 100 AND min_score <= max_score",
            name="score_range_valid",
        ),
        CheckConstraint("sort_order >= 1", name="sort_order_positive"),
    )

    grading_scale_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    grade: Mapped[str] = mapped_column(String(10), nullable=False)
    min_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    max_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    remark: Mapped[str | None] = mapped_column(String(100))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    grading_scale: Mapped[GradingScale] = relationship(
        back_populates="bands",
        foreign_keys=[grading_scale_id],
    )


class Result(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_results_enrollment_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_results_term_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["subject_id", "school_id"],
            ["subjects.id", "subjects.school_id"],
            name="fk_results_subject_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_results_id_school_id"),
        UniqueConstraint(
            "school_id",
            "enrollment_id",
            "term_id",
            "subject_id",
            name="uq_results_school_enrollment_term_subject",
        ),
        CheckConstraint(
            "total_score IS NULL OR (total_score >= 0 AND total_score <= 100)",
            name="total_score_range",
        ),
        CheckConstraint(
            "subject_position IS NULL OR subject_position >= 1",
            name="subject_position_positive",
        ),
        Index("ix_results_school_term_subject", "school_id", "term_id", "subject_id"),
        Index("ix_results_school_enrollment", "school_id", "enrollment_id"),
    )

    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    term_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    status: Mapped[ResultStatus] = mapped_column(
        enum_type(ResultStatus, "result_status"),
        nullable=False,
        default=ResultStatus.DRAFT,
    )
    total_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    grade: Mapped[str | None] = mapped_column(String(10))
    grade_remark: Mapped[str | None] = mapped_column(String(100))
    subject_position: Mapped[int | None] = mapped_column(Integer)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    entered_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    submitted_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    published_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    enrollment: Mapped["Enrollment"] = relationship(
        back_populates="results",
        foreign_keys=[enrollment_id],
    )
    term: Mapped["AcademicTerm"] = relationship(
        back_populates="results",
        foreign_keys=[term_id],
    )
    subject: Mapped["Subject"] = relationship(
        back_populates="results",
        foreign_keys=[subject_id],
    )
    scores: Mapped[list["ResultScore"]] = relationship(
        back_populates="result",
        foreign_keys="ResultScore.result_id",
    )
    status_history: Mapped[list["ResultStatusHistory"]] = relationship(
        back_populates="result",
        foreign_keys="ResultStatusHistory.result_id",
    )
    entered_by: Mapped["User | None"] = relationship(foreign_keys=[entered_by_id])
    submitted_by: Mapped["User | None"] = relationship(foreign_keys=[submitted_by_id])
    verified_by: Mapped["User | None"] = relationship(foreign_keys=[verified_by_id])
    approved_by: Mapped["User | None"] = relationship(foreign_keys=[approved_by_id])
    published_by: Mapped["User | None"] = relationship(foreign_keys=[published_by_id])


class ResultScore(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "result_scores"
    __table_args__ = (
        ForeignKeyConstraint(
            ["result_id", "school_id"],
            ["results.id", "results.school_id"],
            name="fk_result_scores_result_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["component_id", "school_id"],
            ["assessment_components.id", "assessment_components.school_id"],
            name="fk_result_scores_component_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_result_scores_id_school_id"),
        UniqueConstraint(
            "school_id",
            "result_id",
            "component_id",
            name="uq_result_scores_school_result_component",
        ),
        CheckConstraint("score >= 0 AND score <= 100", name="score_range"),
        Index("ix_result_scores_school_component", "school_id", "component_id"),
    )

    result_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    component_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)

    result: Mapped[Result] = relationship(
        back_populates="scores",
        foreign_keys=[result_id],
    )
    component: Mapped[AssessmentComponent] = relationship(
        back_populates="result_scores",
        foreign_keys=[component_id],
    )


class ResultStatusHistory(UUIDPrimaryKeyMixin, TenantMixin, CreatedAtMixin, Base):
    __tablename__ = "result_status_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["result_id", "school_id"],
            ["results.id", "results.school_id"],
            name="fk_result_status_history_result_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_result_status_history_id_school_id"),
        Index(
            "ix_result_status_history_school_result_created",
            "school_id",
            "result_id",
            "created_at",
        ),
    )

    result_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    from_status: Mapped[ResultStatus | None] = mapped_column(
        enum_type(ResultStatus, "result_from_status"),
    )
    to_status: Mapped[ResultStatus] = mapped_column(
        enum_type(ResultStatus, "result_to_status"),
        nullable=False,
    )
    changed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    note: Mapped[str | None] = mapped_column(String(500))

    result: Mapped[Result] = relationship(
        back_populates="status_history",
        foreign_keys=[result_id],
    )
    changed_by: Mapped["User | None"] = relationship(foreign_keys=[changed_by_id])
