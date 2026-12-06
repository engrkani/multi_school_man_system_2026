from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.academic_calendar import (
    AcademicSessionCreateRequest,
    AcademicSessionProfile,
    AcademicSessionUpdateRequest,
    AcademicTermCreateRequest,
    AcademicTermProfile,
    AcademicTermUpdateRequest,
)
from app.services import academic_calendar as service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_active_subscription_school_context, get_school_scope_context

router = APIRouter(prefix="/sessions", tags=["Academic calendar"])

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
SchoolAdminDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]


@router.get("", response_model=list[AcademicSessionProfile])
def list_sessions(
    context: SchoolContextDependency,
    db: DbSession,
) -> list[AcademicSessionProfile]:
    sessions = service.list_sessions(db, context)
    return [AcademicSessionProfile.model_validate(session) for session in sessions]


@router.post(
    "",
    response_model=AcademicSessionProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_session(
    payload: AcademicSessionCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> AcademicSessionProfile:
    try:
        session = service.create_session(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicError as exc:
        _raise_academic_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AcademicSessionProfile.model_validate(session)


@router.get("/{session_id}", response_model=AcademicSessionProfile)
def read_session(
    session_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> AcademicSessionProfile:
    session = service.get_session(db, session_id, context)
    return AcademicSessionProfile.model_validate(session)


@router.patch("/{session_id}", response_model=AcademicSessionProfile)
def update_session(
    session_id: UUID,
    payload: AcademicSessionUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> AcademicSessionProfile:
    try:
        session = service.update_session(
            db,
            session_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicError as exc:
        _raise_academic_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AcademicSessionProfile.model_validate(session)


@router.post("/{session_id}/activate", response_model=AcademicSessionProfile)
def activate_session(
    session_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> AcademicSessionProfile:
    try:
        session = service.activate_session(
            db,
            session_id,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicError as exc:
        _raise_academic_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AcademicSessionProfile.model_validate(session)


@router.get("/{session_id}/terms", response_model=list[AcademicTermProfile])
def list_terms(
    session_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> list[AcademicTermProfile]:
    terms = service.list_terms(db, session_id, context)
    return [AcademicTermProfile.model_validate(term) for term in terms]


@router.post(
    "/{session_id}/terms",
    response_model=AcademicTermProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_term(
    session_id: UUID,
    payload: AcademicTermCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> AcademicTermProfile:
    try:
        term = service.create_term(
            db,
            session_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicError as exc:
        _raise_academic_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AcademicTermProfile.model_validate(term)


@router.get("/{session_id}/terms/{term_id}", response_model=AcademicTermProfile)
def read_term(
    session_id: UUID,
    term_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> AcademicTermProfile:
    try:
        term = service.get_term(db, session_id, term_id, context)
    except service.AcademicError as exc:
        _raise_academic_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AcademicTermProfile.model_validate(term)


@router.patch("/{session_id}/terms/{term_id}", response_model=AcademicTermProfile)
def update_term(
    session_id: UUID,
    term_id: UUID,
    payload: AcademicTermUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> AcademicTermProfile:
    try:
        term = service.update_term(
            db,
            session_id,
            term_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicError as exc:
        _raise_academic_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AcademicTermProfile.model_validate(term)


@router.post("/{session_id}/terms/{term_id}/activate", response_model=AcademicTermProfile)
def activate_term(
    session_id: UUID,
    term_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> AcademicTermProfile:
    try:
        term = service.activate_term(
            db,
            session_id,
            term_id,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicError as exc:
        _raise_academic_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AcademicTermProfile.model_validate(term)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_academic_error(exc: service.AcademicError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
