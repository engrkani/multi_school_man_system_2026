from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.models.enums import StudentStatus
from app.models.identity import User
from app.models.people import Guardian, Student, StudentGuardian
from app.models.student_portal import StudentPortalCredential
from app.schemas.students import (
    GuardianCreateRequest,
    GuardianUpdateRequest,
    StudentCreateRequest,
    StudentGuardianCreateRequest,
    StudentGuardianUpdateRequest,
    StudentUpdateRequest,
)
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select


class StudentError(Exception):
    status_code = 400
    default_detail = "Student operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateAdmissionNumberError(StudentError):
    status_code = 409
    default_detail = "A student with this admission number already exists."


class StudentConflictError(StudentError):
    status_code = 409
    default_detail = "The student record conflicts with an existing record."


class GuardianError(StudentError):
    default_detail = "Guardian operation failed."


class GuardianConflictError(GuardianError):
    status_code = 409
    default_detail = "The guardian record conflicts with an existing record."


class GuardianNotFoundError(GuardianError):
    status_code = 404
    default_detail = "Guardian not found."


class GuardianLinkError(StudentError):
    default_detail = "Student-guardian link operation failed."


class DuplicateGuardianLinkError(GuardianLinkError):
    status_code = 409
    default_detail = "This guardian is already linked to the student."


class GuardianLinkNotFoundError(GuardianLinkError):
    status_code = 404
    default_detail = "Student-guardian link not found."


class GuardianLinkConflictError(GuardianLinkError):
    status_code = 409
    default_detail = "The student-guardian link conflicts with an existing link."


UPDATABLE_STUDENT_FIELDS = (
    "admission_number",
    "first_name",
    "middle_name",
    "last_name",
    "gender",
    "date_of_birth",
    "email",
    "phone",
    "address",
    "admission_date",
    "status",
)

UPDATABLE_GUARDIAN_FIELDS = (
    "first_name",
    "last_name",
    "relationship_type",
    "phone",
    "email",
    "address",
    "occupation",
    "is_active",
)


def list_students(db: Session, context: TenantContext, *, search: str | None = None, status: str | None = None, portal_access: str | None = None) -> list[Student]:
    statement = scoped_select(Student, context)
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(Student.first_name).like(q),
                func.lower(Student.last_name).like(q),
                func.lower(func.coalesce(Student.middle_name, "")).like(q),
                func.lower(Student.admission_number).like(q),
                func.lower(func.coalesce(Student.first_name, "") + " " + func.coalesce(Student.last_name, "")).like(q),
            )
        )
    if status:
        statement = statement.where(Student.status == status)
    if portal_access in {"active", "inactive"}:
        active_ids = scoped_select(StudentPortalCredential, context).with_only_columns(StudentPortalCredential.student_id).where(StudentPortalCredential.revoked_at.is_(None))
        if portal_access == "active":
            statement = statement.where(Student.id.in_(active_ids))
        else:
            statement = statement.where(Student.id.not_in(active_ids))
    statement = statement.order_by(Student.last_name, Student.first_name, Student.admission_number)
    students = list(db.scalars(statement).all())
    if not students:
        return students
    ids = [s.id for s in students]
    active_rows = db.scalars(scoped_select(StudentPortalCredential, context).where(StudentPortalCredential.student_id.in_(ids), StudentPortalCredential.revoked_at.is_(None))).all()
    active_set = {r.student_id for r in active_rows}
    for s in students:
        setattr(s, "has_active_portal_access", s.id in active_set)
    return students


def get_student(
    db: Session,
    student_id: UUID,
    context: TenantContext,
) -> Student:
    return get_tenant_record(db, Student, student_id, context)


def create_student(
    db: Session,
    payload: StudentCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Student:
    school_id = _school_id(context)
    _ensure_unique_admission_number(db, school_id, payload.admission_number)
    if payload.status == StudentStatus.ACTIVE:
        subscription_service.assert_can_add_students(db, school_id, 1)

    student = Student(
        school_id=school_id,
        admission_number=payload.admission_number,
        first_name=payload.first_name,
        middle_name=payload.middle_name,
        last_name=payload.last_name,
        gender=payload.gender,
        date_of_birth=payload.date_of_birth,
        email=payload.email,
        phone=payload.phone,
        address=payload.address,
        admission_date=payload.admission_date,
        status=payload.status,
    )
    db.add(student)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise StudentConflictError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.student_created",
        entity_type="student",
        entity_id=str(student.id),
        details={
            "admission_number": student.admission_number,
            "first_name": student.first_name,
            "last_name": student.last_name,
            "status": student.status.value,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(student)
    return student


def update_student(
    db: Session,
    student_id: UUID,
    payload: StudentUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Student:
    student = get_student(db, student_id, context)
    changes = payload.model_dump(exclude_unset=True)

    if "admission_number" in changes and changes["admission_number"] != student.admission_number:
        _ensure_unique_admission_number(
            db,
            student.school_id,
            changes["admission_number"],
            exclude_id=student.id,
        )

    activating = "status" in changes and student.status != StudentStatus.ACTIVE and changes["status"] == StudentStatus.ACTIVE
    if activating:
        subscription_service.assert_can_add_students(db, student.school_id, 1)

    changed_fields = _apply_changes(student, changes, UPDATABLE_STUDENT_FIELDS)
    if not changed_fields:
        return student

    write_audit(
        db,
        actor=actor,
        school_id=student.school_id,
        action="school.student_updated",
        entity_type="student",
        entity_id=str(student.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise StudentConflictError from None
    db.refresh(student)
    return student


def list_guardians(db: Session, context: TenantContext) -> list[Guardian]:
    statement = scoped_select(Guardian, context).order_by(
        Guardian.last_name,
        Guardian.first_name,
        Guardian.relationship_type,
    )
    return list(db.scalars(statement).all())


def get_guardian(
    db: Session,
    guardian_id: UUID,
    context: TenantContext,
) -> Guardian:
    return get_tenant_record(db, Guardian, guardian_id, context)


def create_guardian(
    db: Session,
    payload: GuardianCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Guardian:
    school_id = _school_id(context)
    guardian = Guardian(
        school_id=school_id,
        first_name=payload.first_name,
        last_name=payload.last_name,
        relationship_type=payload.relationship_type,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        occupation=payload.occupation,
        is_active=payload.is_active,
    )
    db.add(guardian)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise GuardianConflictError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.guardian_created",
        entity_type="guardian",
        entity_id=str(guardian.id),
        details={
            "first_name": guardian.first_name,
            "last_name": guardian.last_name,
            "relationship_type": guardian.relationship_type,
            "is_active": guardian.is_active,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(guardian)
    return guardian


def update_guardian(
    db: Session,
    guardian_id: UUID,
    payload: GuardianUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Guardian:
    guardian = get_guardian(db, guardian_id, context)
    changes = payload.model_dump(exclude_unset=True)
    changed_fields = _apply_changes(guardian, changes, UPDATABLE_GUARDIAN_FIELDS)
    if not changed_fields:
        return guardian

    write_audit(
        db,
        actor=actor,
        school_id=guardian.school_id,
        action="school.guardian_updated",
        entity_type="guardian",
        entity_id=str(guardian.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise GuardianConflictError from None
    db.refresh(guardian)
    return guardian


def list_student_guardians(
    db: Session,
    student_id: UUID,
    context: TenantContext,
) -> list[StudentGuardian]:
    student = get_student(db, student_id, context)
    statement = (
        scoped_select(StudentGuardian, context)
        .options(joinedload(StudentGuardian.guardian))
        .join(Guardian, StudentGuardian.guardian_id == Guardian.id)
        .where(StudentGuardian.student_id == student.id)
        .order_by(
            StudentGuardian.is_primary.desc(),
            Guardian.last_name,
            Guardian.first_name,
        )
    )
    return list(db.scalars(statement).all())


def link_student_guardian(
    db: Session,
    student_id: UUID,
    payload: StudentGuardianCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> StudentGuardian:
    student = get_student(db, student_id, context)
    guardian = get_guardian(db, payload.guardian_id, context)
    _ensure_link_absent(db, student.id, guardian.id, context)

    replaced_link_ids: list[str] = []
    if payload.is_primary:
        replaced_link_ids = _demote_primary_links(db, student.id, context)

    link = StudentGuardian(
        school_id=student.school_id,
        student_id=student.id,
        guardian_id=guardian.id,
        guardian=guardian,
        is_primary=payload.is_primary,
    )
    db.add(link)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateGuardianLinkError from None

    write_audit(
        db,
        actor=actor,
        school_id=student.school_id,
        action="school.student_guardian_linked",
        entity_type="student_guardian",
        entity_id=str(link.id),
        details={
            "student_id": str(student.id),
            "guardian_id": str(guardian.id),
            "is_primary": link.is_primary,
            "replaced_primary_link_ids": replaced_link_ids,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise GuardianLinkConflictError from None
    return _get_link(db, student.id, link.id, context)


def update_student_guardian(
    db: Session,
    student_id: UUID,
    link_id: UUID,
    payload: StudentGuardianUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> StudentGuardian:
    student = get_student(db, student_id, context)
    link = _get_link(db, student.id, link_id, context)
    changes = payload.model_dump(exclude_unset=True)

    if "is_primary" not in changes or changes["is_primary"] == link.is_primary:
        return link

    replaced_link_ids: list[str] = []
    if changes["is_primary"]:
        replaced_link_ids = _demote_primary_links(
            db,
            student.id,
            context,
            exclude_link_id=link.id,
        )
    link.is_primary = changes["is_primary"]

    write_audit(
        db,
        actor=actor,
        school_id=student.school_id,
        action="school.student_guardian_updated",
        entity_type="student_guardian",
        entity_id=str(link.id),
        details={
            "changed_fields": ["is_primary"],
            "student_id": str(student.id),
            "guardian_id": str(link.guardian_id),
            "replaced_primary_link_ids": replaced_link_ids,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise GuardianLinkConflictError from None
    return _get_link(db, student.id, link.id, context)


def unlink_student_guardian(
    db: Session,
    student_id: UUID,
    link_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> None:
    student = get_student(db, student_id, context)
    link = _get_link(db, student.id, link_id, context)

    write_audit(
        db,
        actor=actor,
        school_id=student.school_id,
        action="school.student_guardian_unlinked",
        entity_type="student_guardian",
        entity_id=str(link.id),
        details={
            "student_id": str(student.id),
            "guardian_id": str(link.guardian_id),
            "was_primary": link.is_primary,
        },
        metadata=metadata,
    )
    db.delete(link)
    _commit(db)


def _ensure_unique_admission_number(
    db: Session,
    school_id: UUID,
    admission_number: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(Student.id).where(
        Student.school_id == school_id,
        Student.admission_number == admission_number,
    )
    if exclude_id is not None:
        statement = statement.where(Student.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateAdmissionNumberError


def _ensure_link_absent(
    db: Session,
    student_id: UUID,
    guardian_id: UUID,
    context: TenantContext,
) -> None:
    statement = scoped_select(StudentGuardian, context).where(
        StudentGuardian.student_id == student_id,
        StudentGuardian.guardian_id == guardian_id,
    )
    if db.scalar(statement) is not None:
        raise DuplicateGuardianLinkError


def _get_link(
    db: Session,
    student_id: UUID,
    link_id: UUID,
    context: TenantContext,
) -> StudentGuardian:
    statement = (
        scoped_select(StudentGuardian, context)
        .options(joinedload(StudentGuardian.guardian))
        .where(
            StudentGuardian.id == link_id,
            StudentGuardian.student_id == student_id,
        )
    )
    link = db.scalar(statement)
    if link is None:
        raise GuardianLinkNotFoundError
    return link


def _demote_primary_links(
    db: Session,
    student_id: UUID,
    context: TenantContext,
    *,
    exclude_link_id: UUID | None = None,
) -> list[str]:
    statement = scoped_select(StudentGuardian, context).where(
        StudentGuardian.student_id == student_id,
        StudentGuardian.is_primary.is_(True),
    )
    if exclude_link_id is not None:
        statement = statement.where(StudentGuardian.id != exclude_link_id)

    demoted_link_ids: list[str] = []
    for link in db.scalars(statement).all():
        link.is_primary = False
        demoted_link_ids.append(str(link.id))
    if demoted_link_ids:
        db.flush()
    return demoted_link_ids


def _apply_changes(
    record: object,
    changes: dict[str, object],
    updatable_fields: tuple[str, ...],
) -> list[str]:
    changed_fields: list[str] = []
    for field_name in updatable_fields:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(record, field_name) != value:
            setattr(record, field_name, value)
            changed_fields.append(field_name)
    return changed_fields


def _school_id(context: TenantContext) -> UUID:
    school_id = context.school_id
    if school_id is None:
        raise ValueError("A school context is required for student operations.")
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
