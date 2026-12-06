from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.auth import security
from app.models.enums import RoleCode, RoleScope
from app.models.identity import Role, User
from app.models.people import Teacher
from app.schemas.teachers import (
    TeacherAccountProvisionRequest,
    TeacherCreateRequest,
    TeacherUpdateRequest,
)
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import scoped_select


class TeacherError(Exception):
    status_code = 400
    default_detail = "Teacher operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateStaffNumberError(TeacherError):
    status_code = 409
    default_detail = "A teacher with this staff number already exists."


class DuplicateTeacherEmailError(TeacherError):
    status_code = 409
    default_detail = "A teacher with this email already exists in the school."


class TeacherUserNotFoundError(TeacherError):
    status_code = 404
    default_detail = "Teacher user account not found."


class TeacherUserRoleError(TeacherError):
    status_code = 409
    default_detail = "The linked user must have the teacher role."


class TeacherUserAlreadyLinkedError(TeacherError):
    status_code = 409
    default_detail = "The user account is already linked to a teacher profile."


class TeacherAccountAlreadyLinkedError(TeacherError):
    status_code = 409
    default_detail = "This teacher already has a linked login account."


class TeacherAccountEmailConflictError(TeacherError):
    status_code = 409
    default_detail = "A user with this email already exists."


class TeacherRoleUnavailableError(TeacherError):
    status_code = 503
    default_detail = "The teacher role is not configured."


class TeacherConflictError(TeacherError):
    status_code = 409
    default_detail = "The teacher record conflicts with an existing record."


UPDATABLE_TEACHER_FIELDS = (
    "user_id",
    "staff_number",
    "first_name",
    "last_name",
    "email",
    "phone",
    "gender",
    "date_of_birth",
    "address",
    "qualification",
    "employment_date",
    "is_active",
)


def list_teachers(db: Session, context: TenantContext) -> list[Teacher]:
    statement = (
        scoped_select(Teacher, context)
        .options(joinedload(Teacher.user))
        .order_by(
            Teacher.last_name,
            Teacher.first_name,
            Teacher.staff_number,
        )
    )
    return list(db.scalars(statement).unique().all())


def get_teacher(
    db: Session,
    teacher_id: UUID,
    context: TenantContext,
) -> Teacher:
    teacher = db.scalar(
        scoped_select(Teacher, context)
        .options(joinedload(Teacher.user))
        .where(Teacher.id == teacher_id)
    )
    if teacher is None:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return teacher


def create_teacher(
    db: Session,
    payload: TeacherCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Teacher:
    school_id = _school_id(context)
    _ensure_unique_staff_number(db, school_id, payload.staff_number)
    _ensure_unique_email(db, school_id, payload.email)

    if payload.user_id is not None:
        _resolve_teacher_user(db, school_id, payload.user_id)
        _ensure_user_not_linked(db, payload.user_id)

    if payload.is_active:
        subscription_service.assert_can_add_teachers(db, school_id, 1)

    teacher = Teacher(
        school_id=school_id,
        user_id=payload.user_id,
        staff_number=payload.staff_number,
        first_name=payload.first_name,
        last_name=payload.last_name,
        email=payload.email,
        phone=payload.phone,
        gender=payload.gender,
        date_of_birth=payload.date_of_birth,
        address=payload.address,
        qualification=payload.qualification,
        employment_date=payload.employment_date,
        is_active=payload.is_active,
    )
    db.add(teacher)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise TeacherConflictError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.teacher_created",
        entity_type="teacher",
        entity_id=str(teacher.id),
        details={
            "staff_number": teacher.staff_number,
            "first_name": teacher.first_name,
            "last_name": teacher.last_name,
            "user_id": str(teacher.user_id) if teacher.user_id else None,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(teacher)
    teacher = get_teacher(db, teacher.id, context)
    return teacher


def update_teacher(
    db: Session,
    teacher_id: UUID,
    payload: TeacherUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Teacher:
    teacher = get_teacher(db, teacher_id, context)
    changes = payload.model_dump(exclude_unset=True)

    if "staff_number" in changes and changes["staff_number"] != teacher.staff_number:
        _ensure_unique_staff_number(
            db,
            teacher.school_id,
            changes["staff_number"],
            exclude_id=teacher.id,
        )
    if "email" in changes and changes["email"] != teacher.email:
        _ensure_unique_email(
            db,
            teacher.school_id,
            changes["email"],
            exclude_id=teacher.id,
        )
    if (
        "user_id" in changes
        and changes["user_id"] != teacher.user_id
        and changes["user_id"] is not None
    ):
        _resolve_teacher_user(db, teacher.school_id, changes["user_id"])
        _ensure_user_not_linked(
            db,
            changes["user_id"],
            exclude_teacher_id=teacher.id,
        )

    activating = "is_active" in changes and not teacher.is_active and bool(changes["is_active"])
    if activating:
        subscription_service.assert_can_add_teachers(db, teacher.school_id, 1)

    changed_fields = _apply_changes(teacher, changes, UPDATABLE_TEACHER_FIELDS)
    if not changed_fields:
        return teacher

    write_audit(
        db,
        actor=actor,
        school_id=teacher.school_id,
        action="school.teacher_updated",
        entity_type="teacher",
        entity_id=str(teacher.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise TeacherConflictError from None
    db.refresh(teacher)
    teacher = get_teacher(db, teacher.id, context)
    return teacher


def provision_teacher_account(
    db: Session,
    teacher_id: UUID,
    payload: TeacherAccountProvisionRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Teacher:
    school_id = _school_id(context)
    teacher = db.scalar(
        scoped_select(Teacher, context)
        .options(joinedload(Teacher.user))
        .where(Teacher.id == teacher_id)
        .with_for_update()
    )
    if teacher is None:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )

    if teacher.user_id is not None and teacher.user is not None:
        raise TeacherAccountAlreadyLinkedError

    email = str(payload.email).strip().lower()
    role = db.scalar(
        select(Role).where(
            Role.code == RoleCode.TEACHER.value,
            Role.scope == RoleScope.SCHOOL,
        )
    )
    if role is None:
        raise TeacherRoleUnavailableError

    existing_user = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(func.lower(User.email) == email)
        .with_for_update()
    )

    linked_existing_user = False
    if existing_user is not None:
        if (
            existing_user.school_id != school_id
            or existing_user.role.code != RoleCode.TEACHER.value
        ):
            raise TeacherAccountEmailConflictError
        _ensure_user_not_linked(db, existing_user.id, exclude_teacher_id=teacher.id)
        teacher.user_id = existing_user.id
        linked_existing_user = True
        action = "school.teacher_account_linked"
        account_user_id = existing_user.id
    else:
        user = User(
            school_id=school_id,
            role_id=role.id,
            email=email,
            password_hash=security.hash_password(payload.password.get_secret_value()),
            first_name=teacher.first_name,
            last_name=teacher.last_name,
            is_active=True,
        )
        db.add(user)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            raise TeacherAccountEmailConflictError from None
        teacher.user_id = user.id
        action = "school.teacher_account_created"
        account_user_id = user.id

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action=action,
        entity_type="user",
        entity_id=str(account_user_id),
        details={
            "teacher_id": str(teacher.id),
            "email": email,
            "linked_existing_user": linked_existing_user,
            "role_code": RoleCode.TEACHER.value,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise TeacherConflictError from None

    db.refresh(teacher)
    teacher = get_teacher(db, teacher.id, context)
    return teacher


def get_linked_teacher_for_user(
    db: Session,
    *,
    school_id: UUID,
    user_id: UUID,
) -> Teacher:
    teacher = db.scalar(
        select(Teacher)
        .options(joinedload(Teacher.user))
        .where(
            Teacher.school_id == school_id,
            Teacher.user_id == user_id,
        )
    )
    if teacher is None:
        raise TeacherUserNotFoundError("No linked teacher profile was found for this account.")
    if not teacher.is_active:
        raise TeacherError("The linked teacher profile is inactive.")
    return teacher


def _resolve_teacher_user(
    db: Session,
    school_id: UUID,
    user_id: UUID,
) -> User:
    user = db.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(
            User.id == user_id,
            User.school_id == school_id,
        )
    )
    if user is None:
        raise TeacherUserNotFoundError
    if user.role.code != RoleCode.TEACHER.value:
        raise TeacherUserRoleError
    return user


def _ensure_user_not_linked(
    db: Session,
    user_id: UUID,
    *,
    exclude_teacher_id: UUID | None = None,
) -> None:
    statement = select(Teacher.id).where(Teacher.user_id == user_id)
    if exclude_teacher_id is not None:
        statement = statement.where(Teacher.id != exclude_teacher_id)
    if db.scalar(statement) is not None:
        raise TeacherUserAlreadyLinkedError


def _ensure_unique_staff_number(
    db: Session,
    school_id: UUID,
    staff_number: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(Teacher.id).where(
        Teacher.school_id == school_id,
        Teacher.staff_number == staff_number,
    )
    if exclude_id is not None:
        statement = statement.where(Teacher.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateStaffNumberError


def _ensure_unique_email(
    db: Session,
    school_id: UUID,
    email: str | None,
    *,
    exclude_id: UUID | None = None,
) -> None:
    if email is None:
        return
    statement = select(Teacher.id).where(
        Teacher.school_id == school_id,
        func.lower(Teacher.email) == email.lower(),
    )
    if exclude_id is not None:
        statement = statement.where(Teacher.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateTeacherEmailError


def _apply_changes(
    teacher: Teacher,
    changes: dict[str, object],
    updatable_fields: tuple[str, ...],
) -> list[str]:
    changed_fields: list[str] = []
    for field_name in updatable_fields:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(teacher, field_name) != value:
            setattr(teacher, field_name, value)
            changed_fields.append(field_name)
    return changed_fields


def _school_id(context: TenantContext) -> UUID:
    school_id = context.school_id
    if school_id is None:
        raise ValueError("A school context is required for teacher operations.")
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
