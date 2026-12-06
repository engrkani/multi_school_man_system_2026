import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import AttendanceStatus, enum_type
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.academic import AcademicTerm
    from app.models.enrollment import Enrollment
    from app.models.identity import User


class AttendanceRecord(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_attendance_records_enrollment_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_attendance_records_term_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_attendance_records_id_school_id"),
        UniqueConstraint(
            "school_id",
            "enrollment_id",
            "attendance_date",
            name="uq_attendance_records_school_enrollment_date",
        ),
        Index(
            "ix_attendance_records_school_term_date",
            "school_id",
            "term_id",
            "attendance_date",
        ),
    )

    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    term_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[AttendanceStatus] = mapped_column(
        enum_type(AttendanceStatus, "attendance_status"),
        nullable=False,
    )
    recorded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(String(500))

    enrollment: Mapped["Enrollment"] = relationship(
        back_populates="attendance_records",
        foreign_keys=[enrollment_id],
    )
    term: Mapped["AcademicTerm"] = relationship(
        back_populates="attendance_records",
        foreign_keys=[term_id],
    )
    recorded_by: Mapped["User | None"] = relationship(foreign_keys=[recorded_by_id])
