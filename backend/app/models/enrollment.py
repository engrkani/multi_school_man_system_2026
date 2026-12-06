import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import EnrollmentStatus, enum_type
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.academic import AcademicSession, ClassArm
    from app.models.assessment import Result
    from app.models.attendance import AttendanceRecord
    from app.models.finance import StudentFee
    from app.models.people import Student


class Enrollment(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "enrollments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["student_id", "school_id"],
            ["students.id", "students.school_id"],
            name="fk_enrollments_student_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["session_id", "school_id"],
            ["academic_sessions.id", "academic_sessions.school_id"],
            name="fk_enrollments_session_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["class_arm_id", "school_id"],
            ["class_arms.id", "class_arms.school_id"],
            name="fk_enrollments_class_arm_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_enrollments_id_school_id"),
        UniqueConstraint(
            "school_id",
            "student_id",
            "session_id",
            name="uq_enrollments_school_student_session",
        ),
        CheckConstraint(
            "completed_on IS NULL OR completed_on >= enrolled_on",
            name="completion_not_before_enrollment",
        ),
        Index("ix_enrollments_school_session_class", "school_id", "session_id", "class_arm_id"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    session_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    class_arm_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    status: Mapped[EnrollmentStatus] = mapped_column(
        enum_type(EnrollmentStatus, "enrollment_status"),
        nullable=False,
        default=EnrollmentStatus.ACTIVE,
    )
    enrolled_on: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    completed_on: Mapped[date | None] = mapped_column(Date)
    remarks: Mapped[str | None] = mapped_column(String(500))

    student: Mapped["Student"] = relationship(
        back_populates="enrollments",
        foreign_keys=[student_id],
    )
    session: Mapped["AcademicSession"] = relationship(
        back_populates="enrollments",
        foreign_keys=[session_id],
    )
    class_arm: Mapped["ClassArm"] = relationship(
        back_populates="enrollments",
        foreign_keys=[class_arm_id],
    )
    results: Mapped[list["Result"]] = relationship(
        back_populates="enrollment",
        foreign_keys="Result.enrollment_id",
    )
    attendance_records: Mapped[list["AttendanceRecord"]] = relationship(
        back_populates="enrollment",
        foreign_keys="AttendanceRecord.enrollment_id",
    )
    student_fees: Mapped[list["StudentFee"]] = relationship(
        back_populates="enrollment",
        foreign_keys="StudentFee.enrollment_id",
    )
