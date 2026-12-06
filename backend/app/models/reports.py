import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.enums import ReportType, enum_type
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class GeneratedReport(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "generated_reports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_generated_reports_term_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_generated_reports_enrollment_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["class_arm_id", "school_id"],
            ["class_arms.id", "class_arms.school_id"],
            name="fk_generated_reports_class_arm_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_generated_reports_id_school_id"),
        CheckConstraint("student_count >= 1", name="student_count_positive"),
        CheckConstraint(
            "(report_type = 'student' AND enrollment_id IS NOT NULL)"
            " OR (report_type = 'class' AND enrollment_id IS NULL AND class_arm_id IS NOT NULL)",
            name="report_target_valid",
        ),
        Index("ix_generated_reports_school_created_at", "school_id", "created_at"),
        Index("ix_generated_reports_school_term", "school_id", "term_id"),
        Index("ix_generated_reports_school_class_arm", "school_id", "class_arm_id"),
        Index("ix_generated_reports_school_enrollment", "school_id", "enrollment_id"),
    )

    term_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    enrollment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    class_arm_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    generated_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    report_type: Mapped[ReportType] = mapped_column(
        enum_type(ReportType, "report_type"),
        nullable=False,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    student_count: Mapped[int] = mapped_column(nullable=False)
    pass_mark: Mapped[str | None] = mapped_column(String(32))
    show_class_position: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    show_subject_position: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    show_attendance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    footer_note: Mapped[str | None] = mapped_column(Text)


class ReportVerificationLink(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "report_verification_links"
    __table_args__ = (
        ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_report_verification_links_term_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_report_verification_links_enrollment_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["class_arm_id", "school_id"],
            ["class_arms.id", "class_arms.school_id"],
            name="fk_report_verification_links_class_arm_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["generated_report_id", "school_id"],
            ["generated_reports.id", "generated_reports.school_id"],
            name="fk_report_verification_links_generated_report_school",
            ondelete="SET NULL",
        ),
        UniqueConstraint("reference_hash", name="uq_report_verification_links_reference_hash"),
        Index("ix_report_verification_links_school_created_at", "school_id", "created_at"),
    )

    reference_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    report_type: Mapped[ReportType] = mapped_column(
        enum_type(ReportType, "report_verification_report_type"),
        nullable=False,
    )
    term_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    class_arm_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    generated_report_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    principal_name_snapshot: Mapped[str | None] = mapped_column(String(200))
    principal_title_snapshot: Mapped[str | None] = mapped_column(String(100))
    principal_signature_path_snapshot: Mapped[str | None] = mapped_column(String(500))
    school_stamp_path_snapshot: Mapped[str | None] = mapped_column(String(500))
    form_master_teacher_id_snapshot: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    form_master_name_snapshot: Mapped[str | None] = mapped_column(String(200))
    form_master_signature_path_snapshot: Mapped[str | None] = mapped_column(String(500))
