from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.subject_assignments import (
    SubjectAssignmentCreateRequest,
    SubjectAssignmentProfile,
    SubjectAssignmentUpdateRequest,
)
from app.services import subject_assignments as service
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
    prefix="/subject-assignments",
    tags=["Subject assignments"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[
    TenantContext, Depends(get_active_subscription_school_context)
]
SchoolAdminDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]
ReaderDependency = Annotated[User, Depends(require_roles(*READ_ROLES))]


@router.get("", response_model=list[SubjectAssignmentProfile])
def list_subject_assignments(
    context: SchoolContextDependency,
    reader: ReaderDependency,
    db: DbSession,
) -> list[SubjectAssignmentProfile]:
    assignments = service.list_subject_assignments(db, context, actor=reader)
    return [SubjectAssignmentProfile.model_validate(item) for item in assignments]


@router.post(
    "",
    response_model=SubjectAssignmentProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_subject_assignment(
    payload: SubjectAssignmentCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> SubjectAssignmentProfile:
    try:
        assignment = service.create_subject_assignment(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.SubjectAssignmentError as exc:
        _raise_assignment_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return SubjectAssignmentProfile.model_validate(assignment)


@router.get("/{assignment_id}", response_model=SubjectAssignmentProfile)
def read_subject_assignment(
    assignment_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> SubjectAssignmentProfile:
    assignment = service.get_subject_assignment(db, assignment_id, context)
    return SubjectAssignmentProfile.model_validate(assignment)


@router.patch("/{assignment_id}", response_model=SubjectAssignmentProfile)
def update_subject_assignment(
    assignment_id: UUID,
    payload: SubjectAssignmentUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> SubjectAssignmentProfile:
    try:
        assignment = service.update_subject_assignment(
            db,
            assignment_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.SubjectAssignmentError as exc:
        _raise_assignment_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return SubjectAssignmentProfile.model_validate(assignment)


@router.delete("/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subject_assignment(
    assignment_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> None:
    try:
        service.delete_subject_assignment(
            db, assignment_id, context=context, actor=admin, metadata=_request_metadata(request)
        )
    except service.SubjectAssignmentError as exc:
        _raise_assignment_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_assignment_error(exc: service.SubjectAssignmentError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
