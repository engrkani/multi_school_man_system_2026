from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.teachers import (
    TeacherAccountProvisionRequest,
    TeacherCreateRequest,
    TeacherProfile,
    TeacherUpdateRequest,
)
from app.services import teachers as service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_active_subscription_school_context, get_school_scope_context

router = APIRouter(
    prefix="/teachers",
    tags=["Teachers"],
    dependencies=[
        Depends(
            require_roles(
                RoleCode.SCHOOL_ADMIN,
                RoleCode.PRINCIPAL,
                RoleCode.TEACHER,
                RoleCode.ACCOUNTANT,
            )
        )
    ],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
SchoolAdminDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]


@router.get("", response_model=list[TeacherProfile])
def list_teachers(
    context: SchoolContextDependency,
    db: DbSession,
) -> list[TeacherProfile]:
    teachers = service.list_teachers(db, context)
    return [TeacherProfile.model_validate(teacher) for teacher in teachers]


@router.post(
    "",
    response_model=TeacherProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_teacher(
    payload: TeacherCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> TeacherProfile:
    try:
        teacher = service.create_teacher(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.TeacherError as exc:
        _raise_teacher_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return TeacherProfile.model_validate(teacher)


@router.get("/me/profile", response_model=TeacherProfile)
def read_my_teacher_profile(
    context: SchoolContextDependency,
    current_user: Annotated[User, Depends(require_roles(RoleCode.TEACHER))],
    db: DbSession,
) -> TeacherProfile:
    if context.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A school context is required.",
        )
    try:
        teacher = service.get_linked_teacher_for_user(
            db,
            school_id=context.school_id,
            user_id=current_user.id,
        )
    except service.TeacherError as exc:
        _raise_teacher_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return TeacherProfile.model_validate(teacher)


@router.get("/{teacher_id}", response_model=TeacherProfile)
def read_teacher(
    teacher_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> TeacherProfile:
    teacher = service.get_teacher(db, teacher_id, context)
    return TeacherProfile.model_validate(teacher)


@router.patch("/{teacher_id}", response_model=TeacherProfile)
def update_teacher(
    teacher_id: UUID,
    payload: TeacherUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> TeacherProfile:
    try:
        teacher = service.update_teacher(
            db,
            teacher_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.TeacherError as exc:
        _raise_teacher_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return TeacherProfile.model_validate(teacher)


@router.post(
    "/{teacher_id}/account",
    response_model=TeacherProfile,
)
def provision_teacher_account(
    teacher_id: UUID,
    payload: TeacherAccountProvisionRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> TeacherProfile:
    try:
        teacher = service.provision_teacher_account(
            db,
            teacher_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.TeacherError as exc:
        _raise_teacher_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return TeacherProfile.model_validate(teacher)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_teacher_error(exc: service.TeacherError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
