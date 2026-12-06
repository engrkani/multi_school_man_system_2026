from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.models.academic import AcademicSession, ClassArm, ClassLevel
from app.models.assignments import ClassTeacherAssignment
from app.models.identity import User
from app.models.people import Teacher
from app.schemas.class_teacher_assignments import (
    ClassTeacherAssignmentCreateRequest,
    ClassTeacherAssignmentUpdateRequest,
)
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata, write_audit
from app.services.report_verification import normalize_report_asset_path
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select


class ClassTeacherAssignmentError(Exception):
    status_code = 400
    default_detail = "Class teacher assignment operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateClassTeacherAssignmentError(ClassTeacherAssignmentError):
    status_code = 409
    default_detail = "This class already has a form master for the selected session."


class ClassTeacherAssignmentNotAllowedError(ClassTeacherAssignmentError):
    status_code = 409
    default_detail = "This class teacher assignment is not allowed."


class ClassTeacherAssignmentConflictError(ClassTeacherAssignmentError):
    status_code = 409
    default_detail = "The class teacher assignment conflicts with an existing record."


def _normalize_signature_path(value: str | None, field_name: str) -> str | None:
    if value is None or not value.strip():
        return None
    normalized = normalize_report_asset_path(value)
    if normalized is None:
        raise ClassTeacherAssignmentNotAllowedError(
            f"{field_name} must point to a valid report asset path."
        )
    return normalized


def list_class_teacher_assignments(
    db: Session,
    context: TenantContext,
    *,
    actor: User | None = None,
) -> list[ClassTeacherAssignment]:
    statement = (
        scoped_select(ClassTeacherAssignment, context)
        .options(
            joinedload(ClassTeacherAssignment.session),
            joinedload(ClassTeacherAssignment.class_arm).joinedload(ClassArm.class_level),
            joinedload(ClassTeacherAssignment.teacher),
        )
        .join(AcademicSession, ClassTeacherAssignment.session_id == AcademicSession.id)
        .join(ClassArm, ClassTeacherAssignment.class_arm_id == ClassArm.id)
        .join(ClassLevel, ClassArm.class_level_id == ClassLevel.id)
        .order_by(AcademicSession.start_date.desc(), ClassLevel.level_order, ClassArm.name)
    )
    if actor is not None and actor.role.code == "teacher":
        teacher = db.scalar(
            select(Teacher).where(
                Teacher.school_id == context.school_id,
                Teacher.user_id == actor.id,
                Teacher.is_active.is_(True),
            )
        )
        if teacher is None:
            return []
        statement = statement.where(ClassTeacherAssignment.teacher_id == teacher.id)
    return list(db.scalars(statement).all())


def get_class_teacher_assignment(
    db: Session,
    assignment_id: UUID,
    context: TenantContext,
) -> ClassTeacherAssignment:
    assignment = db.scalar(
        scoped_select(ClassTeacherAssignment, context)
        .options(
            joinedload(ClassTeacherAssignment.session),
            joinedload(ClassTeacherAssignment.class_arm).joinedload(ClassArm.class_level),
            joinedload(ClassTeacherAssignment.teacher),
        )
        .where(ClassTeacherAssignment.id == assignment_id)
        .execution_options(populate_existing=True)
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return assignment


def create_class_teacher_assignment(
    db: Session,
    payload: ClassTeacherAssignmentCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> ClassTeacherAssignment:
    school_id = _school_id(context)
    session = get_tenant_record(db, AcademicSession, payload.session_id, context)
    class_arm = _get_class_arm(db, payload.class_arm_id, context)
    teacher = get_tenant_record(db, Teacher, payload.teacher_id, context)
    _validate_assignment(session, class_arm, teacher)
    existing = db.scalar(
        select(ClassTeacherAssignment.id).where(
            ClassTeacherAssignment.school_id == school_id,
            ClassTeacherAssignment.session_id == session.id,
            ClassTeacherAssignment.class_arm_id == class_arm.id,
        )
    )
    if existing is not None:
        raise DuplicateClassTeacherAssignmentError
    subscription_service.assert_can_add_form_master_assignments(db, school_id, 1)

    assignment = ClassTeacherAssignment(
        school_id=school_id,
        session_id=session.id,
        class_arm_id=class_arm.id,
        teacher_id=teacher.id,
        signature_path=_normalize_signature_path(payload.signature_path, "signature_path"),
    )
    db.add(assignment)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateClassTeacherAssignmentError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.class_teacher_assignment_created",
        entity_type="class_teacher_assignment",
        entity_id=str(assignment.id),
        details={
            "session_id": str(session.id),
            "class_arm_id": str(class_arm.id),
            "class_level_id": str(class_arm.class_level_id),
            "teacher_id": str(teacher.id),
            "signature_path": assignment.signature_path,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise ClassTeacherAssignmentConflictError from None
    return get_class_teacher_assignment(db, assignment.id, context)


def update_class_teacher_assignment(
    db: Session,
    assignment_id: UUID,
    payload: ClassTeacherAssignmentUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> ClassTeacherAssignment:
    assignment = get_class_teacher_assignment(db, assignment_id, context)
    changes: dict[str, object] = {}
    if payload.teacher_id != assignment.teacher_id:
        teacher = get_tenant_record(db, Teacher, payload.teacher_id, context)
        if not teacher.is_active:
            raise ClassTeacherAssignmentNotAllowedError("The selected teacher must be active.")
        changes["teacher_id"] = teacher.id
    if "signature_path" in payload.model_fields_set:
        signature_path = _normalize_signature_path(payload.signature_path, "signature_path")
        if signature_path != assignment.signature_path:
            changes["signature_path"] = signature_path
    if not changes:
        return assignment
    for field, value in changes.items():
        setattr(assignment, field, value)
    details: dict[str, object] = {"changed_fields": sorted(changes)}
    if "teacher_id" in changes:
        details["teacher_id"] = str(changes["teacher_id"])
    if "signature_path" in changes:
        details["signature_path"] = changes["signature_path"]
    write_audit(
        db,
        actor=actor,
        school_id=assignment.school_id,
        action="school.class_teacher_assignment_updated",
        entity_type="class_teacher_assignment",
        entity_id=str(assignment.id),
        details=details,
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise ClassTeacherAssignmentConflictError from None
    return get_class_teacher_assignment(db, assignment.id, context)


def delete_class_teacher_assignment(
    db: Session,
    assignment_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> None:
    assignment = get_class_teacher_assignment(db, assignment_id, context)
    details = {
        "session_id": str(assignment.session_id),
        "class_arm_id": str(assignment.class_arm_id),
        "teacher_id": str(assignment.teacher_id),
        "signature_path": assignment.signature_path,
    }
    db.delete(assignment)
    write_audit(
        db,
        actor=actor,
        school_id=assignment.school_id,
        action="school.class_teacher_assignment_deleted",
        entity_type="class_teacher_assignment",
        entity_id=str(assignment_id),
        details=details,
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise ClassTeacherAssignmentConflictError from None


def _get_class_arm(db: Session, class_arm_id: UUID, context: TenantContext) -> ClassArm:
    class_arm = db.scalar(
        scoped_select(ClassArm, context)
        .options(joinedload(ClassArm.class_level))
        .where(ClassArm.id == class_arm_id)
    )
    if class_arm is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    return class_arm


def _validate_assignment(session: AcademicSession, class_arm: ClassArm, teacher: Teacher) -> None:
    if not session.is_active:
        raise ClassTeacherAssignmentNotAllowedError("The academic session must be active.")
    if not class_arm.is_active:
        raise ClassTeacherAssignmentNotAllowedError("The class arm must be active.")
    if not class_arm.class_level.is_active:
        raise ClassTeacherAssignmentNotAllowedError("The class level must be active.")
    if not teacher.is_active:
        raise ClassTeacherAssignmentNotAllowedError("The teacher must be active.")


def _school_id(context: TenantContext) -> UUID:
    school_id = context.school_id
    if school_id is None:
        raise ValueError("A school context is required for class teacher assignment operations.")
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
