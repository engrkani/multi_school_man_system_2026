from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.academic import AcademicSession, AcademicTerm
from app.models.identity import User
from app.schemas.academic_calendar import (
    AcademicSessionCreateRequest,
    AcademicSessionUpdateRequest,
    AcademicTermCreateRequest,
    AcademicTermUpdateRequest,
)
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select


class AcademicError(Exception):
    status_code = 400
    default_detail = "Academic calendar operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateSessionNameError(AcademicError):
    status_code = 409
    default_detail = "A session with this name already exists."


class DuplicateTermNameError(AcademicError):
    status_code = 409
    default_detail = "This term already exists in the session."


class AcademicRecordAlreadyActiveError(AcademicError):
    status_code = 409
    default_detail = "The record is already active."


class InvalidAcademicDatesError(AcademicError):
    status_code = 422
    default_detail = "The end date must be after the start date."


class TermOutsideSessionError(AcademicError):
    status_code = 422
    default_detail = "Term dates must fall within the session dates."


class SessionDatesConflictError(AcademicError):
    status_code = 409
    default_detail = "Session dates must contain all existing terms."


class AcademicTermNotFoundError(AcademicError):
    status_code = 404
    default_detail = "Term not found."


class AcademicConflictError(AcademicError):
    status_code = 409
    default_detail = "The academic calendar was updated concurrently. Please retry."


UPDATABLE_SESSION_FIELDS = ("name", "start_date", "end_date")
UPDATABLE_TERM_FIELDS = ("name", "start_date", "end_date")


def list_sessions(db: Session, context: TenantContext) -> list[AcademicSession]:
    statement = scoped_select(AcademicSession, context).order_by(
        AcademicSession.start_date.desc(),
        AcademicSession.name,
    )
    return list(db.scalars(statement).all())


def get_session(
    db: Session,
    session_id: UUID,
    context: TenantContext,
) -> AcademicSession:
    return get_tenant_record(db, AcademicSession, session_id, context)


def create_session(
    db: Session,
    payload: AcademicSessionCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AcademicSession:
    school_id = _school_id(context)
    existing = db.scalar(
        select(AcademicSession.id).where(
            AcademicSession.school_id == school_id,
            AcademicSession.name == payload.name,
        )
    )
    if existing is not None:
        raise DuplicateSessionNameError

    session = AcademicSession(
        school_id=school_id,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=False,
    )
    db.add(session)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateSessionNameError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.session_created",
        entity_type="academic_session",
        entity_id=str(session.id),
        details={
            "name": session.name,
            "start_date": session.start_date.isoformat(),
            "end_date": session.end_date.isoformat(),
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(session)
    return session


def update_session(
    db: Session,
    session_id: UUID,
    payload: AcademicSessionUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AcademicSession:
    session = get_session(db, session_id, context)
    changes = payload.model_dump(exclude_unset=True)
    start_date = changes.get("start_date", session.start_date)
    end_date = changes.get("end_date", session.end_date)
    _validate_date_range(start_date, end_date)

    date_changed = start_date != session.start_date or end_date != session.end_date
    if date_changed:
        _ensure_terms_fit(
            db,
            school_id=_school_id(context),
            session_id=session.id,
            start_date=start_date,
            end_date=end_date,
        )

    changed_fields: list[str] = []
    for field_name in UPDATABLE_SESSION_FIELDS:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(session, field_name) != value:
            setattr(session, field_name, value)
            changed_fields.append(field_name)

    if not changed_fields:
        return session

    write_audit(
        db,
        actor=actor,
        school_id=session.school_id,
        action="school.session_updated",
        entity_type="academic_session",
        entity_id=str(session.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateSessionNameError from None
    db.refresh(session)
    return session


def activate_session(
    db: Session,
    session_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AcademicSession:
    session = get_session(db, session_id, context)
    if session.is_active:
        raise AcademicRecordAlreadyActiveError("The session is already active.")

    others = list(
        db.scalars(
            scoped_select(AcademicSession, context).where(
                AcademicSession.is_active.is_(True),
                AcademicSession.id != session.id,
            )
        ).all()
    )
    for other in others:
        other.is_active = False
    if others:
        db.flush()

    session.is_active = True
    write_audit(
        db,
        actor=actor,
        school_id=session.school_id,
        action="school.session_activated",
        entity_type="academic_session",
        entity_id=str(session.id),
        details={
            "deactivated_session_ids": sorted(str(other.id) for other in others),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise AcademicConflictError from None
    db.refresh(session)
    return session


def list_terms(
    db: Session,
    session_id: UUID,
    context: TenantContext,
) -> list[AcademicTerm]:
    session = get_session(db, session_id, context)
    statement = (
        select(AcademicTerm)
        .where(
            AcademicTerm.school_id == session.school_id,
            AcademicTerm.session_id == session.id,
        )
        .order_by(AcademicTerm.start_date, AcademicTerm.name)
    )
    return list(db.scalars(statement).all())


def get_term(
    db: Session,
    session_id: UUID,
    term_id: UUID,
    context: TenantContext,
) -> AcademicTerm:
    term = get_tenant_record(db, AcademicTerm, term_id, context)
    if term.session_id != session_id:
        raise AcademicTermNotFoundError
    return term


def create_term(
    db: Session,
    session_id: UUID,
    payload: AcademicTermCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AcademicTerm:
    session = get_session(db, session_id, context)
    _validate_term_dates(session, payload.start_date, payload.end_date)

    existing = db.scalar(
        select(AcademicTerm.id).where(
            AcademicTerm.school_id == session.school_id,
            AcademicTerm.session_id == session.id,
            AcademicTerm.name == payload.name,
        )
    )
    if existing is not None:
        raise DuplicateTermNameError

    term = AcademicTerm(
        school_id=session.school_id,
        session_id=session.id,
        name=payload.name,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_active=False,
    )
    db.add(term)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateTermNameError from None

    write_audit(
        db,
        actor=actor,
        school_id=session.school_id,
        action="school.term_created",
        entity_type="academic_term",
        entity_id=str(term.id),
        details={
            "session_id": str(session.id),
            "name": term.name.value,
            "start_date": term.start_date.isoformat(),
            "end_date": term.end_date.isoformat(),
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(term)
    return term


def update_term(
    db: Session,
    session_id: UUID,
    term_id: UUID,
    payload: AcademicTermUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AcademicTerm:
    session = get_session(db, session_id, context)
    term = get_term(db, session_id, term_id, context)
    changes = payload.model_dump(exclude_unset=True)
    start_date = changes.get("start_date", term.start_date)
    end_date = changes.get("end_date", term.end_date)
    _validate_term_dates(session, start_date, end_date)

    changed_fields: list[str] = []
    for field_name in UPDATABLE_TERM_FIELDS:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(term, field_name) != value:
            setattr(term, field_name, value)
            changed_fields.append(field_name)

    if not changed_fields:
        return term

    write_audit(
        db,
        actor=actor,
        school_id=session.school_id,
        action="school.term_updated",
        entity_type="academic_term",
        entity_id=str(term.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateTermNameError from None
    db.refresh(term)
    return term


def activate_term(
    db: Session,
    session_id: UUID,
    term_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AcademicTerm:
    term = get_term(db, session_id, term_id, context)
    if term.is_active:
        raise AcademicRecordAlreadyActiveError("The term is already active.")

    others = list(
        db.scalars(
            scoped_select(AcademicTerm, context).where(
                AcademicTerm.is_active.is_(True),
                AcademicTerm.id != term.id,
            )
        ).all()
    )
    for other in others:
        other.is_active = False
    if others:
        db.flush()

    term.is_active = True
    write_audit(
        db,
        actor=actor,
        school_id=term.school_id,
        action="school.term_activated",
        entity_type="academic_term",
        entity_id=str(term.id),
        details={
            "session_id": str(term.session_id),
            "deactivated_term_ids": sorted(str(other.id) for other in others),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise AcademicConflictError from None
    db.refresh(term)
    return term


def _validate_date_range(start_date: date, end_date: date) -> None:
    if end_date <= start_date:
        raise InvalidAcademicDatesError


def _validate_term_dates(
    session: AcademicSession,
    start_date: date,
    end_date: date,
) -> None:
    _validate_date_range(start_date, end_date)
    if start_date < session.start_date or end_date > session.end_date:
        raise TermOutsideSessionError


def _ensure_terms_fit(
    db: Session,
    *,
    school_id: UUID,
    session_id: UUID,
    start_date: date,
    end_date: date,
) -> None:
    terms = db.scalars(
        select(AcademicTerm).where(
            AcademicTerm.school_id == school_id,
            AcademicTerm.session_id == session_id,
        )
    ).all()
    if any(term.start_date < start_date or term.end_date > end_date for term in terms):
        raise SessionDatesConflictError


def _school_id(context: TenantContext) -> UUID:
    school_id = context.school_id
    if school_id is None:
        raise ValueError("A school context is required for academic calendar operations.")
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
