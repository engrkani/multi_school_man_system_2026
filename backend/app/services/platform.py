from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.auth import security
from app.models.enums import RoleCode, RoleScope, SchoolStatus
from app.models.identity import RefreshToken, Role, User
from app.models.school import School
from app.schemas.platform import InitialSchoolAdminCreate, SchoolCreateRequest, SchoolUpdateRequest
from app.services.assessment_setup import create_default_grading_scale
from app.services.audit import RequestMetadata, write_audit
from app.services.school_settings import create_default_school_settings
from app.services.subscriptions import mark_pending_for_new_school

UPDATABLE_SCHOOL_FIELDS = (
    "name",
    "motto",
    "address",
    "state",
    "lga",
    "email",
    "phone",
    "principal_name",
    "school_type",
)


class PlatformError(Exception):
    status_code = 400
    default_detail = "Platform operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class SchoolNotFoundError(PlatformError):
    status_code = 404
    default_detail = "School not found."


class DuplicateSchoolCodeError(PlatformError):
    status_code = 409
    default_detail = "A school with this code already exists."


class InvalidSchoolTransitionError(PlatformError):
    status_code = 409
    default_detail = "The requested school status transition is not allowed."


class SchoolAdminAlreadyExistsError(PlatformError):
    status_code = 409
    default_detail = "This school already has a school administrator."


class DuplicateUserEmailError(PlatformError):
    status_code = 409
    default_detail = "A user with this email already exists."


class SchoolAdminRoleUnavailableError(PlatformError):
    status_code = 503
    default_detail = "The school administrator role is not configured."


class UserNotFoundError(PlatformError):
    status_code = 404
    default_detail = "User not found."


class CannotResetOwnPasswordError(PlatformError):
    status_code = 400
    default_detail = "Use the account password change flow for your own account."


def list_schools(
    db: Session,
    status: SchoolStatus | None = None,
    *,
    search: str | None = None,
) -> list[School]:
    statement = select(School).order_by(School.name, School.code)
    if status is not None:
        statement = statement.where(School.status == status)
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(func.lower(School.name).like(q), func.lower(School.code).like(q))
        )
    return list(db.scalars(statement).all())


def list_users(
    db: Session,
    *,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    school_id: UUID | None = None,
) -> list[User]:
    statement = (
        select(User)
        .join(Role, User.role_id == Role.id)
        .outerjoin(School, User.school_id == School.id)
        .options(joinedload(User.role), joinedload(User.school))
    )
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        full_name = func.coalesce(User.first_name, "") + " " + func.coalesce(User.last_name, "")
        statement = statement.where(
            or_(
                func.lower(User.email).like(q),
                func.lower(User.first_name).like(q),
                func.lower(User.last_name).like(q),
                func.lower(full_name).like(q),
            )
        )
    if role:
        statement = statement.where(Role.code == role)
    if is_active is not None:
        statement = statement.where(User.is_active == is_active)
    if school_id is not None:
        statement = statement.where(User.school_id == school_id)
    statement = statement.order_by(func.lower(User.email))
    return list(db.scalars(statement).unique().all())


def get_user(db: Session, user_id: UUID) -> User:
    user = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.school))
        .where(User.id == user_id)
    )
    if user is None:
        raise UserNotFoundError
    return user


def get_school(db: Session, school_id: UUID) -> School:
    school = db.get(School, school_id)
    if school is None:
        raise SchoolNotFoundError
    return school


def create_school(
    db: Session,
    payload: SchoolCreateRequest,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> School:
    existing = db.scalar(select(School.id).where(School.code == payload.code))
    if existing is not None:
        raise DuplicateSchoolCodeError

    school = School(
        name=payload.name,
        code=payload.code,
        motto=payload.motto,
        address=payload.address,
        state=payload.state,
        lga=payload.lga,
        email=_optional_email(payload.email),
        phone=payload.phone,
        principal_name=payload.principal_name,
        school_type=payload.school_type,
        status=SchoolStatus.PENDING,
    )
    db.add(school)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateSchoolCodeError from None

    create_default_school_settings(db, school.id)
    create_default_grading_scale(db, school.id)
    mark_pending_for_new_school(db, school.id)
    write_audit(
        db,
        actor=actor,
        school_id=school.id,
        action="platform.school_created",
        entity_type="school",
        entity_id=str(school.id),
        details={
            "code": school.code,
            "name": school.name,
            "status": school.status.value,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(school)
    return school


def update_school(
    db: Session,
    school_id: UUID,
    payload: SchoolUpdateRequest,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> School:
    school = get_school(db, school_id)
    changes = payload.model_dump(exclude_unset=True)
    changed_fields: list[str] = []

    for field_name in UPDATABLE_SCHOOL_FIELDS:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if field_name == "email":
            value = _optional_email(value)
        if getattr(school, field_name) != value:
            setattr(school, field_name, value)
            changed_fields.append(field_name)

    if not changed_fields:
        return school

    write_audit(
        db,
        actor=actor,
        school_id=school.id,
        action="platform.school_updated",
        entity_type="school",
        entity_id=str(school.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    _commit(db)
    db.refresh(school)
    return school


def activate_school(
    db: Session,
    school_id: UUID,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> School:
    school = get_school(db, school_id)
    if school.status == SchoolStatus.ACTIVE:
        raise InvalidSchoolTransitionError("The school is already active.")
    if school.status == SchoolStatus.SUSPENDED:
        raise InvalidSchoolTransitionError("A suspended school must be reactivated.")

    return _transition_school(
        db,
        school,
        actor=actor,
        metadata=metadata,
        target_status=SchoolStatus.ACTIVE,
        action="platform.school_activated",
    )


def suspend_school(
    db: Session,
    school_id: UUID,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> School:
    school = get_school(db, school_id)
    if school.status == SchoolStatus.SUSPENDED:
        raise InvalidSchoolTransitionError("The school is already suspended.")
    if school.status != SchoolStatus.ACTIVE:
        raise InvalidSchoolTransitionError("Only an active school can be suspended.")

    revoked_tokens = _revoke_school_refresh_tokens(db, school.id)
    return _transition_school(
        db,
        school,
        actor=actor,
        metadata=metadata,
        target_status=SchoolStatus.SUSPENDED,
        action="platform.school_suspended",
        extra_details={"revoked_refresh_tokens": revoked_tokens},
    )


def reactivate_school(
    db: Session,
    school_id: UUID,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> School:
    school = get_school(db, school_id)
    if school.status == SchoolStatus.ACTIVE:
        raise InvalidSchoolTransitionError("The school is already active.")
    if school.status == SchoolStatus.PENDING:
        raise InvalidSchoolTransitionError("A pending school must be activated.")

    return _transition_school(
        db,
        school,
        actor=actor,
        metadata=metadata,
        target_status=SchoolStatus.ACTIVE,
        action="platform.school_reactivated",
    )


def create_initial_school_admin(
    db: Session,
    school_id: UUID,
    payload: InitialSchoolAdminCreate,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> User:
    school = get_school(db, school_id)
    role = db.scalar(
        select(Role).where(
            Role.code == RoleCode.SCHOOL_ADMIN.value,
            Role.scope == RoleScope.SCHOOL,
        )
    )
    if role is None:
        raise SchoolAdminRoleUnavailableError

    existing_admin = db.scalar(
        select(User.id)
        .where(
            User.school_id == school.id,
            User.role_id == role.id,
        )
        .limit(1)
    )
    if existing_admin is not None:
        raise SchoolAdminAlreadyExistsError

    email = str(payload.email).strip().lower()
    existing_email = db.scalar(select(User.id).where(func.lower(User.email) == email))
    if existing_email is not None:
        raise DuplicateUserEmailError

    user = User(
        school_id=school.id,
        role_id=role.id,
        email=email,
        password_hash=security.hash_password(payload.password.get_secret_value()),
        first_name=payload.first_name,
        last_name=payload.last_name,
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateUserEmailError from None

    write_audit(
        db,
        actor=actor,
        school_id=school.id,
        action="platform.school_admin_created",
        entity_type="user",
        entity_id=str(user.id),
        details={
            "email": user.email,
            "role_code": role.code,
            "school_code": school.code,
        },
        metadata=metadata,
    )
    _commit(db)
    return user


def reset_user_password(
    db: Session,
    user_id: UUID,
    temporary_password: str,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> User:
    user = get_user(db, user_id)
    if user.id == actor.id:
        raise CannotResetOwnPasswordError

    revoked_sessions = _revoke_user_refresh_tokens(db, user.id)
    user.password_hash = security.hash_password(temporary_password)
    user.must_change_password = True

    write_audit(
        db,
        actor=actor,
        school_id=user.school_id,
        action="platform.user_password_reset",
        entity_type="user",
        entity_id=str(user.id),
        details={
            "target_user_id": str(user.id),
            "target_school_id": str(user.school_id) if user.school_id else None,
            "target_role_code": user.role.code,
            "target_is_active": user.is_active,
            "revoked_sessions": revoked_sessions,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(user)
    return get_user(db, user.id)


def _transition_school(
    db: Session,
    school: School,
    *,
    actor: User,
    metadata: RequestMetadata,
    target_status: SchoolStatus,
    action: str,
    extra_details: dict[str, object] | None = None,
) -> School:
    previous_status = school.status
    school.status = target_status
    details: dict[str, object] = {
        "previous_status": previous_status.value,
        "status": target_status.value,
    }
    if extra_details:
        details.update(extra_details)

    write_audit(
        db,
        actor=actor,
        school_id=school.id,
        action=action,
        entity_type="school",
        entity_id=str(school.id),
        details=details,
        metadata=metadata,
    )
    _commit(db)
    db.refresh(school)
    return school


def _revoke_school_refresh_tokens(db: Session, school_id: UUID) -> int:
    result = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id.in_(select(User.id).where(User.school_id == school_id)),
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )
    return max(int(result.rowcount or 0), 0)


def _revoke_user_refresh_tokens(db: Session, user_id: UUID) -> int:
    result = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )
    return max(int(result.rowcount or 0), 0)


def _optional_email(value: object) -> str | None:
    if value is None:
        return None
    return str(value).strip().lower() or None


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
