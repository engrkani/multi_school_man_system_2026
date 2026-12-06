from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.models.academic import AcademicSession, ClassArm, ClassLevel, Subject
from app.models.assignments import SubjectAssignment
from app.models.enums import RoleCode
from app.models.identity import User
from app.models.people import Teacher
from app.schemas.subject_assignments import (
    SubjectAssignmentCreateRequest,
    SubjectAssignmentUpdateRequest,
)
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select


class SubjectAssignmentError(Exception):
    status_code = 400
    default_detail = "Subject assignment operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateSubjectAssignmentError(SubjectAssignmentError):
    status_code = 409
    default_detail = "This subject is already assigned for the selected session and class arm."


class SubjectAssignmentNotAllowedError(SubjectAssignmentError):
    status_code = 409
    default_detail = "This subject assignment is not allowed."


class SubjectAssignmentConflictError(SubjectAssignmentError):
    status_code = 409
    default_detail = "The subject assignment conflicts with an existing record."


def list_subject_assignments(
    db: Session,
    context: TenantContext,
    *,
    actor: User | None = None,
) -> list[SubjectAssignment]:
    statement = (
        scoped_select(SubjectAssignment, context)
        .options(*_profile_options())
        .join(AcademicSession, SubjectAssignment.session_id == AcademicSession.id)
        .join(ClassArm, SubjectAssignment.class_arm_id == ClassArm.id)
        .join(ClassLevel, ClassArm.class_level_id == ClassLevel.id)
        .join(Subject, SubjectAssignment.subject_id == Subject.id)
        .order_by(
            AcademicSession.start_date.desc(),
            ClassLevel.level_order,
            ClassArm.name,
            Subject.name,
        )
    )
    if actor is not None and actor.role.code == RoleCode.TEACHER.value:
        teacher = db.scalar(
            select(Teacher).where(
                Teacher.school_id == context.school_id,
                Teacher.user_id == actor.id,
                Teacher.is_active.is_(True),
            )
        )
        if teacher is None:
            return []
        statement = statement.where(SubjectAssignment.teacher_id == teacher.id)
    return list(db.scalars(statement).all())


def get_subject_assignment(
    db: Session,
    assignment_id: UUID,
    context: TenantContext,
) -> SubjectAssignment:
    assignment = db.scalar(
        scoped_select(SubjectAssignment, context)
        .options(*_profile_options())
        .where(SubjectAssignment.id == assignment_id)
        .execution_options(populate_existing=True)
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return assignment


def create_subject_assignment(
    db: Session,
    payload: SubjectAssignmentCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> SubjectAssignment:
    school_id = _school_id(context)
    session = get_tenant_record(db, AcademicSession, payload.session_id, context)
    class_arm = _get_class_arm(db, payload.class_arm_id, context)
    subject = get_tenant_record(db, Subject, payload.subject_id, context)
    teacher = get_tenant_record(db, Teacher, payload.teacher_id, context)
    _validate_assignment(session, class_arm, subject, teacher)
    _ensure_unique_assignment(
        db,
        school_id,
        session.id,
        class_arm.id,
        subject.id,
    )

    assignment = SubjectAssignment(
        school_id=school_id,
        session_id=session.id,
        class_arm_id=class_arm.id,
        subject_id=subject.id,
        teacher_id=teacher.id,
    )
    db.add(assignment)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateSubjectAssignmentError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.subject_assignment_created",
        entity_type="subject_assignment",
        entity_id=str(assignment.id),
        details={
            "session_id": str(session.id),
            "class_arm_id": str(class_arm.id),
            "class_level_id": str(class_arm.class_level_id),
            "subject_id": str(subject.id),
            "teacher_id": str(teacher.id),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise SubjectAssignmentConflictError from None
    return get_subject_assignment(db, assignment.id, context)


def update_subject_assignment(
    db: Session,
    assignment_id: UUID,
    payload: SubjectAssignmentUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> SubjectAssignment:
    assignment = get_subject_assignment(db, assignment_id, context)
    if payload.teacher_id == assignment.teacher_id:
        return assignment

    teacher = get_tenant_record(db, Teacher, payload.teacher_id, context)
    if not teacher.is_active:
        raise SubjectAssignmentNotAllowedError("The selected teacher must be active.")
    assignment.teacher_id = teacher.id

    write_audit(
        db,
        actor=actor,
        school_id=assignment.school_id,
        action="school.subject_assignment_updated",
        entity_type="subject_assignment",
        entity_id=str(assignment.id),
        details={
            "changed_fields": ["teacher_id"],
            "teacher_id": str(teacher.id),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise SubjectAssignmentConflictError from None
    return get_subject_assignment(db, assignment.id, context)


def delete_subject_assignment(
    db: Session,
    assignment_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> None:
    assignment = get_subject_assignment(db, assignment_id, context)
    details = {
        "session_id": str(assignment.session_id),
        "class_arm_id": str(assignment.class_arm_id),
        "class_level_id": str(assignment.class_arm.class_level_id),
        "subject_id": str(assignment.subject_id),
        "teacher_id": str(assignment.teacher_id),
    }
    db.delete(assignment)
    write_audit(
        db,
        actor=actor,
        school_id=assignment.school_id,
        action="school.subject_assignment_deleted",
        entity_type="subject_assignment",
        entity_id=str(assignment_id),
        details=details,
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise SubjectAssignmentConflictError from None


def _get_class_arm(
    db: Session,
    class_arm_id: UUID,
    context: TenantContext,
) -> ClassArm:
    class_arm = db.scalar(
        scoped_select(ClassArm, context)
        .options(joinedload(ClassArm.class_level))
        .where(ClassArm.id == class_arm_id)
    )
    if class_arm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return class_arm


def _validate_assignment(
    session: AcademicSession,
    class_arm: ClassArm,
    subject: Subject,
    teacher: Teacher,
) -> None:
    if not session.is_active:
        raise SubjectAssignmentNotAllowedError("The academic session must be active.")
    if not class_arm.is_active:
        raise SubjectAssignmentNotAllowedError("The class arm must be active.")
    if not class_arm.class_level.is_active:
        raise SubjectAssignmentNotAllowedError("The class level must be active.")
    if not subject.is_active:
        raise SubjectAssignmentNotAllowedError("The subject must be active.")
    if not teacher.is_active:
        raise SubjectAssignmentNotAllowedError("The teacher must be active.")


def _ensure_unique_assignment(
    db: Session,
    school_id: UUID,
    session_id: UUID,
    class_arm_id: UUID,
    subject_id: UUID,
) -> None:
    statement = select(SubjectAssignment.id).where(
        SubjectAssignment.school_id == school_id,
        SubjectAssignment.session_id == session_id,
        SubjectAssignment.class_arm_id == class_arm_id,
        SubjectAssignment.subject_id == subject_id,
    )
    if db.scalar(statement) is not None:
        raise DuplicateSubjectAssignmentError


def _profile_options() -> tuple[object, ...]:
    return (
        joinedload(SubjectAssignment.session),
        joinedload(SubjectAssignment.class_arm).joinedload(ClassArm.class_level),
        joinedload(SubjectAssignment.subject),
        joinedload(SubjectAssignment.teacher),
    )


def _school_id(context: TenantContext) -> UUID:
    school_id = context.school_id
    if school_id is None:
        raise ValueError("A school context is required for subject assignment operations.")
    return school_id


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise
