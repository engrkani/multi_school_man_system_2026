from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.results import (
    ResultCalculationRequest,
    ResultCreateRequest,
    ResultProfile,
    ResultTransitionRequest,
    ResultUpdateRequest,
)
from app.services import results as service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import (
    get_active_subscription_school_context,
    get_school_scope_context,
)

READ_ROLES = (
    RoleCode.SCHOOL_ADMIN,
    RoleCode.PRINCIPAL,
    RoleCode.TEACHER,
    RoleCode.ACCOUNTANT,
)

router = APIRouter(
    prefix="/results",
    tags=["Results"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[
    TenantContext, Depends(get_active_subscription_school_context)
]
ResultWriterDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.TEACHER)),
]
ResultCalculatorDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.TEACHER)),
]
ResultVerifierDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]
ResultPublisherDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]
ResultSubmitterDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.TEACHER)),
]
ResultApproverDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.PRINCIPAL, RoleCode.SCHOOL_ADMIN)),
]


@router.get("", response_model=list[ResultProfile])
def list_results(
    context: SchoolContextDependency,
    reader: Annotated[User, Depends(require_roles(*READ_ROLES))],
    db: DbSession,
) -> list[ResultProfile]:
    results = service.list_results(db, context, actor=reader)
    return [ResultProfile.model_validate(result) for result in results]


@router.post(
    "",
    response_model=ResultProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_result(
    payload: ResultCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    writer: ResultWriterDependency,
    db: DbSession,
) -> ResultProfile:
    try:
        result = service.create_result(
            db,
            payload,
            context=context,
            actor=writer,
            metadata=_request_metadata(request),
        )
    except service.ResultError as exc:
        _raise_result_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ResultProfile.model_validate(result)


@router.post("/calculate", response_model=list[ResultProfile])
def calculate_results(
    payload: ResultCalculationRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    calculator: ResultCalculatorDependency,
    db: DbSession,
) -> list[ResultProfile]:
    try:
        results = service.calculate_results(
            db,
            payload,
            context=context,
            actor=calculator,
            metadata=_request_metadata(request),
        )
    except service.ResultError as exc:
        _raise_result_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return [ResultProfile.model_validate(result) for result in results]


@router.get("/{result_id}", response_model=ResultProfile)
def read_result(
    result_id: UUID,
    context: SchoolContextDependency,
    reader: Annotated[User, Depends(require_roles(*READ_ROLES))],
    db: DbSession,
) -> ResultProfile:
    result = service.get_result(db, result_id, context, actor=reader)
    return ResultProfile.model_validate(result)


@router.patch("/{result_id}", response_model=ResultProfile)
def update_result(
    result_id: UUID,
    payload: ResultUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    writer: ResultWriterDependency,
    db: DbSession,
) -> ResultProfile:
    try:
        result = service.update_result(
            db,
            result_id,
            payload,
            context=context,
            actor=writer,
            metadata=_request_metadata(request),
        )
    except service.ResultError as exc:
        _raise_result_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ResultProfile.model_validate(result)


@router.post("/{result_id}/submit", response_model=ResultProfile)
def submit_result(
    result_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    submitter: ResultSubmitterDependency,
    db: DbSession,
    payload: ResultTransitionRequest | None = None,
) -> ResultProfile:
    try:
        result = service.submit_result(
            db,
            result_id,
            context=context,
            actor=submitter,
            metadata=_request_metadata(request),
            note=_transition_note(payload),
        )
    except service.ResultError as exc:
        _raise_result_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ResultProfile.model_validate(result)


@router.post("/{result_id}/verify", response_model=ResultProfile)
def verify_result(
    result_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    verifier: ResultVerifierDependency,
    db: DbSession,
    payload: ResultTransitionRequest | None = None,
) -> ResultProfile:
    try:
        result = service.verify_result(
            db,
            result_id,
            context=context,
            actor=verifier,
            metadata=_request_metadata(request),
            note=_transition_note(payload),
        )
    except service.ResultError as exc:
        _raise_result_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ResultProfile.model_validate(result)


@router.post("/{result_id}/approve", response_model=ResultProfile)
def approve_result(
    result_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    approver: ResultApproverDependency,
    db: DbSession,
    payload: ResultTransitionRequest | None = None,
) -> ResultProfile:
    try:
        result = service.approve_result(
            db,
            result_id,
            context=context,
            actor=approver,
            metadata=_request_metadata(request),
            note=_transition_note(payload),
        )
    except service.ResultError as exc:
        _raise_result_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ResultProfile.model_validate(result)


@router.post("/{result_id}/publish", response_model=ResultProfile)
def publish_result(
    result_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    publisher: ResultPublisherDependency,
    db: DbSession,
    payload: ResultTransitionRequest | None = None,
) -> ResultProfile:
    try:
        result = service.publish_result(
            db,
            result_id,
            context=context,
            actor=publisher,
            metadata=_request_metadata(request),
            note=_transition_note(payload),
        )
    except service.ResultError as exc:
        _raise_result_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ResultProfile.model_validate(result)


def _transition_note(payload: ResultTransitionRequest | None) -> str | None:
    return payload.note if payload is not None else None


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_result_error(exc: service.ResultError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
