from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.enrollments import (
    EnrollmentCreateRequest,
    EnrollmentProfile,
    EnrollmentUpdateRequest,
)
from app.services import enrollments as service
from app.services import student_portal as portal_service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import (
    get_active_subscription_school_context,
    get_school_scope_context,
)

router = APIRouter(
    prefix="/enrollments",
    tags=["Enrollments"],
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
ActiveSchoolContextDependency = Annotated[
    TenantContext, Depends(get_active_subscription_school_context)
]
ReaderDependency = Annotated[
    User,
    Depends(
        require_roles(
            RoleCode.SCHOOL_ADMIN,
            RoleCode.PRINCIPAL,
            RoleCode.TEACHER,
            RoleCode.ACCOUNTANT,
        )
    ),
]
SchoolAdminDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]


@router.get("", response_model=list[EnrollmentProfile])
def list_enrollments(
    context: SchoolContextDependency,
    reader: ReaderDependency,
    db: DbSession,
) -> list[EnrollmentProfile]:
    enrollments = service.list_enrollments(db, context, actor=reader)
    return [EnrollmentProfile.model_validate(enrollment) for enrollment in enrollments]


@router.post(
    "",
    response_model=EnrollmentProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_enrollment(
    payload: EnrollmentCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> EnrollmentProfile:
    try:
        enrollment = service.create_enrollment(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.EnrollmentError as exc:
        _raise_enrollment_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    profile = EnrollmentProfile.model_validate(enrollment)
    try:
        issued = portal_service.issue_student_access_after_enrollment(
            db,
            student=enrollment.student,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except Exception:
        issued = None
    profile.issued_portal_access_id = issued
    return profile


@router.get("/{enrollment_id}", response_model=EnrollmentProfile)
def read_enrollment(
    enrollment_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> EnrollmentProfile:
    enrollment = service.get_enrollment(db, enrollment_id, context)
    return EnrollmentProfile.model_validate(enrollment)


@router.patch("/{enrollment_id}", response_model=EnrollmentProfile)
def update_enrollment(
    enrollment_id: UUID,
    payload: EnrollmentUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> EnrollmentProfile:
    try:
        enrollment = service.update_enrollment(
            db,
            enrollment_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.EnrollmentError as exc:
        _raise_enrollment_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return EnrollmentProfile.model_validate(enrollment)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_enrollment_error(exc: service.EnrollmentError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
