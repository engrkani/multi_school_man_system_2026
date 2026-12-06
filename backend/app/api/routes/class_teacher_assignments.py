from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.class_teacher_assignments import (
    ClassTeacherAssignmentCreateRequest,
    ClassTeacherAssignmentProfile,
    ClassTeacherAssignmentUpdateRequest,
)
from app.services import class_teacher_assignments as service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_active_subscription_school_context, get_school_scope_context

READ_ROLES = (
    RoleCode.SCHOOL_ADMIN,
    RoleCode.PRINCIPAL,
    RoleCode.TEACHER,
    RoleCode.ACCOUNTANT,
)

router = APIRouter(
    prefix="/class-teacher-assignments",
    tags=["Class teacher assignments"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
ReaderDependency = Annotated[User, Depends(require_roles(*READ_ROLES))]
SchoolAdminDependency = Annotated[User, Depends(require_roles(RoleCode.SCHOOL_ADMIN))]


@router.get("", response_model=list[ClassTeacherAssignmentProfile])
def list_class_teacher_assignments(
    context: SchoolContextDependency,
    reader: ReaderDependency,
    db: DbSession,
) -> list[ClassTeacherAssignmentProfile]:
    assignments = service.list_class_teacher_assignments(db, context, actor=reader)
    return [ClassTeacherAssignmentProfile.model_validate(item) for item in assignments]


@router.post("", response_model=ClassTeacherAssignmentProfile, status_code=status.HTTP_201_CREATED)
def create_class_teacher_assignment(
    payload: ClassTeacherAssignmentCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> ClassTeacherAssignmentProfile:
    try:
        assignment = service.create_class_teacher_assignment(
            db, payload, context=context, actor=admin, metadata=_request_metadata(request)
        )
    except service.ClassTeacherAssignmentError as exc:
        _raise_assignment_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ClassTeacherAssignmentProfile.model_validate(assignment)


@router.get("/{assignment_id}", response_model=ClassTeacherAssignmentProfile)
def read_class_teacher_assignment(
    assignment_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> ClassTeacherAssignmentProfile:
    assignment = service.get_class_teacher_assignment(db, assignment_id, context)
    return ClassTeacherAssignmentProfile.model_validate(assignment)


@router.patch("/{assignment_id}", response_model=ClassTeacherAssignmentProfile)
def update_class_teacher_assignment(
    assignment_id: UUID,
    payload: ClassTeacherAssignmentUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> ClassTeacherAssignmentProfile:
    try:
        assignment = service.update_class_teacher_assignment(
            db,
            assignment_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.ClassTeacherAssignmentError as exc:
        _raise_assignment_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ClassTeacherAssignmentProfile.model_validate(assignment)


@router.delete("/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_class_teacher_assignment(
    assignment_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> None:
    try:
        service.delete_class_teacher_assignment(
            db, assignment_id, context=context, actor=admin, metadata=_request_metadata(request)
        )
    except service.ClassTeacherAssignmentError as exc:
        _raise_assignment_error(exc)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_assignment_error(exc: service.ClassTeacherAssignmentError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
