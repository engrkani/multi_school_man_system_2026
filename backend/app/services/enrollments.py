from datetime import date
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, tuple_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.models.academic import AcademicSession, ClassArm
from app.models.assignments import ClassTeacherAssignment, SubjectAssignment
from app.models.enrollment import Enrollment
from app.models.enums import EnrollmentStatus, RoleCode, StudentStatus
from app.models.identity import User
from app.models.people import Student, Teacher
from app.schemas.enrollments import EnrollmentCreateRequest, EnrollmentUpdateRequest
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select


class EnrollmentError(Exception):
    status_code = 400
    default_detail = "Enrollment operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateEnrollmentError(EnrollmentError):
    status_code = 409
    default_detail = "The student is already enrolled for this academic session."


class EnrollmentNotAllowedError(EnrollmentError):
    status_code = 409
    default_detail = "This enrollment assignment is not allowed."


class EnrollmentDateError(EnrollmentError):
    status_code = 422
    default_detail = "completed_on cannot be before enrolled_on."


class EnrollmentConflictError(EnrollmentError):
    status_code = 409
    default_detail = "The enrollment conflicts with an existing record."


UPDATABLE_ENROLLMENT_FIELDS = (
    "session_id",
    "class_arm_id",
    "status",
    "enrolled_on",
    "completed_on",
    "remarks",
)


def list_enrollments(
    db: Session, context: TenantContext, *, actor: User | None = None
) -> list[Enrollment]:
    statement = (
        scoped_select(Enrollment, context)
        .options(
            joinedload(Enrollment.student),
            joinedload(Enrollment.session),
            joinedload(Enrollment.class_arm).joinedload(ClassArm.class_level),
        )
        .join(Student, Enrollment.student_id == Student.id)
        .join(AcademicSession, Enrollment.session_id == AcademicSession.id)
        .order_by(
            AcademicSession.start_date.desc(),
            Student.last_name,
            Student.first_name,
            Enrollment.enrolled_on,
        )
    )
    scope = _teacher_enrollment_scope(db, context, actor)
    if scope is not None:
        if not scope:
            return []
        statement = statement.where(
            Enrollment.status == EnrollmentStatus.ACTIVE,
            AcademicSession.is_active.is_(True),
            tuple_(Enrollment.session_id, Enrollment.class_arm_id).in_(scope),
        )
    return list(db.scalars(statement).all())


def _teacher_enrollment_scope(
    db: Session, context: TenantContext, actor: User | None
) -> set[tuple[UUID, UUID]] | None:
    if actor is None or actor.role.code != RoleCode.TEACHER.value:
        return None
    teacher = db.scalar(
        select(Teacher).where(
            Teacher.school_id == context.school_id,
            Teacher.user_id == actor.id,
            Teacher.is_active.is_(True),
        )
    )
    if teacher is None:
        return set()
    form_pairs = {
        (row.session_id, row.class_arm_id)
        for row in db.scalars(
            select(ClassTeacherAssignment).where(
                ClassTeacherAssignment.school_id == context.school_id,
                ClassTeacherAssignment.teacher_id == teacher.id,
            )
        ).all()
    }
    subject_pairs = {
        (row.session_id, row.class_arm_id)
        for row in db.scalars(
            select(SubjectAssignment).where(
                SubjectAssignment.school_id == context.school_id,
                SubjectAssignment.teacher_id == teacher.id,
            )
        ).all()
    }
    return form_pairs | subject_pairs


def get_enrollment(
    db: Session,
    enrollment_id: UUID,
    context: TenantContext,
) -> Enrollment:
    enrollment = db.scalar(
        scoped_select(Enrollment, context)
        .options(
            joinedload(Enrollment.student),
            joinedload(Enrollment.session),
            joinedload(Enrollment.class_arm).joinedload(ClassArm.class_level),
        )
        .where(Enrollment.id == enrollment_id)
        .execution_options(populate_existing=True)
    )
    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return enrollment


def create_enrollment(
    db: Session,
    payload: EnrollmentCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Enrollment:
    school_id = _school_id(context)
    student = get_tenant_record(db, Student, payload.student_id, context)
    session = get_tenant_record(db, AcademicSession, payload.session_id, context)
    class_arm = _get_class_arm(db, payload.class_arm_id, context)

    from app.services import subscriptions as subscription_service

    subscription_service.check_write_access(db, context.school)

    _validate_assignment(student, session, class_arm)

    enrolled_on = payload.enrolled_on or date.today()
    if payload.completed_on is not None and payload.completed_on < enrolled_on:
        raise EnrollmentDateError
    _ensure_unique_enrollment(
        db,
        school_id,
        student.id,
        session.id,
    )

    enrollment = Enrollment(
        school_id=school_id,
        student_id=student.id,
        session_id=session.id,
        class_arm_id=class_arm.id,
        status=payload.status,
        enrolled_on=enrolled_on,
        completed_on=payload.completed_on,
        remarks=payload.remarks,
    )
    db.add(enrollment)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateEnrollmentError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.enrollment_created",
        entity_type="enrollment",
        entity_id=str(enrollment.id),
        details={
            "student_id": str(student.id),
            "session_id": str(session.id),
            "class_arm_id": str(class_arm.id),
            "class_level_id": str(class_arm.class_level_id),
            "status": enrollment.status.value,
            "enrolled_on": enrollment.enrolled_on.isoformat(),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise EnrollmentConflictError from None
    return get_enrollment(db, enrollment.id, context)


def update_enrollment(
    db: Session,
    enrollment_id: UUID,
    payload: EnrollmentUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Enrollment:
    enrollment = get_enrollment(db, enrollment_id, context)
    changes = payload.model_dump(exclude_unset=True)

    session_changed = "session_id" in changes and changes["session_id"] != enrollment.session_id
    class_arm_changed = (
        "class_arm_id" in changes and changes["class_arm_id"] != enrollment.class_arm_id
    )
    if session_changed or class_arm_changed:
        target_session = (
            get_tenant_record(db, AcademicSession, changes["session_id"], context)
            if session_changed
            else enrollment.session
        )
        target_class_arm = (
            _get_class_arm(db, changes["class_arm_id"], context)
            if class_arm_changed
            else enrollment.class_arm
        )
        _validate_assignment(enrollment.student, target_session, target_class_arm)

    if session_changed:
        _ensure_unique_enrollment(
            db,
            enrollment.school_id,
            enrollment.student_id,
            changes["session_id"],
            exclude_id=enrollment.id,
        )

    effective_enrolled_on = changes.get("enrolled_on", enrollment.enrolled_on)
    effective_completed_on = changes.get("completed_on", enrollment.completed_on)
    if effective_completed_on is not None and effective_completed_on < effective_enrolled_on:
        raise EnrollmentDateError

    changed_fields = _apply_changes(enrollment, changes)
    if not changed_fields:
        return enrollment

    write_audit(
        db,
        actor=actor,
        school_id=enrollment.school_id,
        action="school.enrollment_updated",
        entity_type="enrollment",
        entity_id=str(enrollment.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise EnrollmentConflictError from None
    return get_enrollment(db, enrollment.id, context)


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
    student: Student,
    session: AcademicSession,
    class_arm: ClassArm,
) -> None:
    if student.status != StudentStatus.ACTIVE:
        raise EnrollmentNotAllowedError("Only active students can be enrolled.")
    if not session.is_active:
        raise EnrollmentNotAllowedError("Enrollments require an active academic session.")
    if not class_arm.is_active:
        raise EnrollmentNotAllowedError("The class arm must be active.")
    if not class_arm.class_level.is_active:
        raise EnrollmentNotAllowedError("The class level must be active.")


def _ensure_unique_enrollment(
    db: Session,
    school_id: UUID,
    student_id: UUID,
    session_id: UUID,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(Enrollment.id).where(
        Enrollment.school_id == school_id,
        Enrollment.student_id == student_id,
        Enrollment.session_id == session_id,
    )
    if exclude_id is not None:
        statement = statement.where(Enrollment.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateEnrollmentError


def _apply_changes(enrollment: Enrollment, changes: dict[str, object]) -> list[str]:
    changed_fields: list[str] = []
    for field_name in UPDATABLE_ENROLLMENT_FIELDS:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(enrollment, field_name) != value:
            setattr(enrollment, field_name, value)
            changed_fields.append(field_name)
    return changed_fields


def _school_id(context: TenantContext) -> UUID:
    school_id = context.school_id
    if school_id is None:
        raise ValueError("A school context is required for enrollment operations.")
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
