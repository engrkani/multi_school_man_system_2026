import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKeyConstraint, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.academic import AcademicSession, ClassArm, Subject
    from app.models.people import Teacher


class SubjectAssignment(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "subject_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "school_id"],
            ["academic_sessions.id", "academic_sessions.school_id"],
            name="fk_subject_assignments_session_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["class_arm_id", "school_id"],
            ["class_arms.id", "class_arms.school_id"],
            name="fk_subject_assignments_class_arm_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["subject_id", "school_id"],
            ["subjects.id", "subjects.school_id"],
            name="fk_subject_assignments_subject_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["teacher_id", "school_id"],
            ["teachers.id", "teachers.school_id"],
            name="fk_subject_assignments_teacher_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_subject_assignments_id_school_id"),
        UniqueConstraint(
            "school_id",
            "session_id",
            "class_arm_id",
            "subject_id",
            name="uq_subject_assignments_school_session_class_subject",
        ),
        Index("ix_subject_assignments_school_teacher", "school_id", "teacher_id"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    class_arm_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    subject_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    teacher_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)

    session: Mapped["AcademicSession"] = relationship(
        back_populates="subject_assignments",
        foreign_keys=[session_id],
    )
    class_arm: Mapped["ClassArm"] = relationship(
        back_populates="subject_assignments",
        foreign_keys=[class_arm_id],
    )
    subject: Mapped["Subject"] = relationship(
        back_populates="subject_assignments",
        foreign_keys=[subject_id],
    )
    teacher: Mapped["Teacher"] = relationship(
        back_populates="subject_assignments",
        foreign_keys=[teacher_id],
    )


class ClassTeacherAssignment(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "class_teacher_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "school_id"],
            ["academic_sessions.id", "academic_sessions.school_id"],
            name="fk_class_teacher_assignments_session_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["class_arm_id", "school_id"],
            ["class_arms.id", "class_arms.school_id"],
            name="fk_class_teacher_assignments_class_arm_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["teacher_id", "school_id"],
            ["teachers.id", "teachers.school_id"],
            name="fk_class_teacher_assignments_teacher_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_class_teacher_assignments_id_school_id"),
        UniqueConstraint(
            "school_id",
            "session_id",
            "class_arm_id",
            name="uq_class_teacher_assignments_school_session_class",
        ),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    class_arm_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    teacher_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    signature_path: Mapped[str | None] = mapped_column(String(500))

    session: Mapped["AcademicSession"] = relationship(
        back_populates="class_teacher_assignments",
        foreign_keys=[session_id],
    )
    class_arm: Mapped["ClassArm"] = relationship(
        back_populates="class_teacher_assignments",
        foreign_keys=[class_arm_id],
    )
    teacher: Mapped["Teacher"] = relationship(
        back_populates="class_teacher_assignments",
        foreign_keys=[teacher_id],
    )
