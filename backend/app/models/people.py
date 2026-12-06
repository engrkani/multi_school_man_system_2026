import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import Gender, StudentStatus, enum_type
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.assignments import ClassTeacherAssignment, SubjectAssignment
    from app.models.enrollment import Enrollment
    from app.models.identity import User


class Teacher(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "teachers"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_teachers_id_school_id"),
        UniqueConstraint("school_id", "staff_number", name="uq_teachers_school_staff_number"),
        UniqueConstraint("user_id", name="uq_teachers_user_id"),
        CheckConstraint("length(trim(first_name)) >= 1", name="first_name_not_blank"),
        CheckConstraint("length(trim(last_name)) >= 1", name="last_name_not_blank"),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    staff_number: Mapped[str] = mapped_column(String(50), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30))
    gender: Mapped[Gender] = mapped_column(enum_type(Gender, "gender"), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    address: Mapped[str | None] = mapped_column(String(500))
    qualification: Mapped[str | None] = mapped_column(String(200))
    employment_date: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    user: Mapped["User | None"] = relationship()
    subject_assignments: Mapped[list["SubjectAssignment"]] = relationship(
        back_populates="teacher",
        foreign_keys="SubjectAssignment.teacher_id",
    )
    class_teacher_assignments: Mapped[list["ClassTeacherAssignment"]] = relationship(
        back_populates="teacher",
        foreign_keys="ClassTeacherAssignment.teacher_id",
    )


class Student(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "students"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_students_id_school_id"),
        UniqueConstraint(
            "school_id", "admission_number", name="uq_students_school_admission_number"
        ),
        CheckConstraint("length(trim(first_name)) >= 1", name="first_name_not_blank"),
        CheckConstraint("length(trim(last_name)) >= 1", name="last_name_not_blank"),
    )

    admission_number: Mapped[str] = mapped_column(String(50), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    middle_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    gender: Mapped[Gender] = mapped_column(enum_type(Gender, "gender"), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(String(500))
    photo_path: Mapped[str | None] = mapped_column(String(500))
    admission_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[StudentStatus] = mapped_column(
        enum_type(StudentStatus, "student_status"),
        nullable=False,
        default=StudentStatus.ACTIVE,
    )

    guardian_links: Mapped[list["StudentGuardian"]] = relationship(
        back_populates="student",
        foreign_keys="StudentGuardian.student_id",
    )
    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="student",
        foreign_keys="Enrollment.student_id",
    )


class Guardian(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "guardians"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_guardians_id_school_id"),
        CheckConstraint("length(trim(first_name)) >= 1", name="first_name_not_blank"),
        CheckConstraint("length(trim(last_name)) >= 1", name="last_name_not_blank"),
    )

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(50), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    email: Mapped[str | None] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(String(500))
    occupation: Mapped[str | None] = mapped_column(String(150))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    student_links: Mapped[list["StudentGuardian"]] = relationship(
        back_populates="guardian",
        foreign_keys="StudentGuardian.guardian_id",
    )


class StudentGuardian(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "student_guardians"
    __table_args__ = (
        ForeignKeyConstraint(
            ["student_id", "school_id"],
            ["students.id", "students.school_id"],
            name="fk_student_guardians_student_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["guardian_id", "school_id"],
            ["guardians.id", "guardians.school_id"],
            name="fk_student_guardians_guardian_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_student_guardians_id_school_id"),
        UniqueConstraint(
            "school_id",
            "student_id",
            "guardian_id",
            name="uq_student_guardians_school_student_guardian",
        ),
        Index(
            "uq_student_guardians_primary",
            "student_id",
            unique=True,
            sqlite_where=text("is_primary = 1"),
            postgresql_where=text("is_primary"),
        ),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    guardian_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    student: Mapped[Student] = relationship(
        back_populates="guardian_links",
        foreign_keys=[student_id],
    )
    guardian: Mapped[Guardian] = relationship(
        back_populates="student_links",
        foreign_keys=[guardian_id],
    )
