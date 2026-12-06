import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import ClassSection, TermName, enum_type
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.assessment import Result
    from app.models.assignments import ClassTeacherAssignment, SubjectAssignment
    from app.models.attendance import AttendanceRecord
    from app.models.enrollment import Enrollment
    from app.models.finance import FeeStructure


class AcademicSession(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "academic_sessions"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_academic_sessions_id_school_id"),
        UniqueConstraint("school_id", "name", name="uq_academic_sessions_school_name"),
        CheckConstraint("end_date > start_date", name="dates_valid"),
        Index(
            "uq_academic_sessions_school_active",
            "school_id",
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active"),
        ),
    )

    name: Mapped[str] = mapped_column(String(20), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    terms: Mapped[list["AcademicTerm"]] = relationship(
        back_populates="session",
        foreign_keys="AcademicTerm.session_id",
    )
    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="session",
        foreign_keys="Enrollment.session_id",
    )
    subject_assignments: Mapped[list["SubjectAssignment"]] = relationship(
        back_populates="session",
        foreign_keys="SubjectAssignment.session_id",
    )
    class_teacher_assignments: Mapped[list["ClassTeacherAssignment"]] = relationship(
        back_populates="session",
        foreign_keys="ClassTeacherAssignment.session_id",
    )
    fee_structures: Mapped[list["FeeStructure"]] = relationship(
        back_populates="session",
        foreign_keys="FeeStructure.session_id",
    )


class AcademicTerm(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "academic_terms"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "school_id"],
            ["academic_sessions.id", "academic_sessions.school_id"],
            name="fk_academic_terms_session_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_academic_terms_id_school_id"),
        UniqueConstraint(
            "school_id",
            "session_id",
            "name",
            name="uq_academic_terms_school_session_name",
        ),
        CheckConstraint("end_date > start_date", name="dates_valid"),
        Index(
            "uq_academic_terms_school_active",
            "school_id",
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active"),
        ),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    name: Mapped[TermName] = mapped_column(enum_type(TermName, "term_name"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    session: Mapped[AcademicSession] = relationship(
        back_populates="terms",
        foreign_keys=[session_id],
    )
    results: Mapped[list["Result"]] = relationship(
        back_populates="term",
        foreign_keys="Result.term_id",
    )
    attendance_records: Mapped[list["AttendanceRecord"]] = relationship(
        back_populates="term",
        foreign_keys="AttendanceRecord.term_id",
    )
    fee_structures: Mapped[list["FeeStructure"]] = relationship(
        back_populates="term",
        foreign_keys="FeeStructure.term_id",
    )


class ClassLevel(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "class_levels"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_class_levels_id_school_id"),
        UniqueConstraint("school_id", "name", name="uq_class_levels_school_name"),
        CheckConstraint("level_order >= 1", name="level_order_positive"),
    )

    name: Mapped[str] = mapped_column(String(50), nullable=False)
    code: Mapped[str | None] = mapped_column(String(20))
    section: Mapped[ClassSection] = mapped_column(
        enum_type(ClassSection, "class_section"),
        nullable=False,
    )
    level_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    arms: Mapped[list["ClassArm"]] = relationship(
        back_populates="class_level",
        foreign_keys="ClassArm.class_level_id",
    )
    fee_structures: Mapped[list["FeeStructure"]] = relationship(
        back_populates="class_level",
        foreign_keys="FeeStructure.class_level_id",
    )


class ClassArm(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "class_arms"
    __table_args__ = (
        ForeignKeyConstraint(
            ["class_level_id", "school_id"],
            ["class_levels.id", "class_levels.school_id"],
            name="fk_class_arms_class_level_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_class_arms_id_school_id"),
        UniqueConstraint(
            "school_id",
            "class_level_id",
            "name",
            name="uq_class_arms_school_level_name",
        ),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="capacity_positive"),
    )

    class_level_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    capacity: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    class_level: Mapped[ClassLevel] = relationship(
        back_populates="arms",
        foreign_keys=[class_level_id],
    )
    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="class_arm",
        foreign_keys="Enrollment.class_arm_id",
    )
    subject_assignments: Mapped[list["SubjectAssignment"]] = relationship(
        back_populates="class_arm",
        foreign_keys="SubjectAssignment.class_arm_id",
    )
    class_teacher_assignments: Mapped[list["ClassTeacherAssignment"]] = relationship(
        back_populates="class_arm",
        foreign_keys="ClassTeacherAssignment.class_arm_id",
    )


class Subject(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "subjects"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_subjects_id_school_id"),
        UniqueConstraint("school_id", "code", name="uq_subjects_school_code"),
        CheckConstraint("length(trim(name)) >= 1", name="name_not_blank"),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    results: Mapped[list["Result"]] = relationship(
        back_populates="subject",
        foreign_keys="Result.subject_id",
    )
    subject_assignments: Mapped[list["SubjectAssignment"]] = relationship(
        back_populates="subject",
        foreign_keys="SubjectAssignment.subject_id",
    )
