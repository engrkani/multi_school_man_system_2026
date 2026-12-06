from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.student_portal import (
    StudentPortalAccessStatus,
    StudentPortalBulkIssueRequest,
    StudentPortalBulkIssueResponse,
    StudentPortalBulkReprintResponse,
    StudentPortalIssuedSlip,
    StudentPortalIssueResponse,
    StudentPortalReprintUnavailable,
)
from app.schemas.students import (
    GuardianCreateRequest,
    GuardianProfile,
    GuardianUpdateRequest,
    StudentCreateRequest,
    StudentGuardianCreateRequest,
    StudentGuardianProfile,
    StudentGuardianUpdateRequest,
    StudentProfile,
    StudentUpdateRequest,
)
from app.services import student_portal as portal_service
from app.services import students as service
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

student_router = APIRouter(
    prefix="/students",
    tags=["Students"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)
guardian_router = APIRouter(
    prefix="/guardians",
    tags=["Guardians"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)
router = APIRouter()
router.include_router(student_router)
router.include_router(guardian_router)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
SchoolAdminDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]


@student_router.get("", response_model=list[StudentProfile])
def list_students(
    context: SchoolContextDependency,
    db: DbSession,
    search: str | None = None,
    status: str | None = None,
    portal_access: str | None = None,
) -> list[StudentProfile]:
    students = service.list_students(db, context, search=search, status=status, portal_access=portal_access)
    return [StudentProfile.model_validate(student) for student in students]


@student_router.post(
    "",
    response_model=StudentProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_student(
    payload: StudentCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> StudentProfile:
    try:
        student = service.create_student(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.StudentError as exc:
        _raise_student_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return StudentProfile.model_validate(student)


@student_router.get("/{student_id}", response_model=StudentProfile)
def read_student(
    student_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> StudentProfile:
    student = service.get_student(db, student_id, context)
    return StudentProfile.model_validate(student)


@student_router.patch("/{student_id}", response_model=StudentProfile)
def update_student(
    student_id: UUID,
    payload: StudentUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> StudentProfile:
    try:
        student = service.update_student(
            db,
            student_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.StudentError as exc:
        _raise_student_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return StudentProfile.model_validate(student)


@student_router.get(
    "/{student_id}/guardians",
    response_model=list[StudentGuardianProfile],
)
def list_student_guardians(
    student_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> list[StudentGuardianProfile]:
    links = service.list_student_guardians(db, student_id, context)
    return [StudentGuardianProfile.model_validate(link) for link in links]


@student_router.post(
    "/{student_id}/guardians",
    response_model=StudentGuardianProfile,
    status_code=status.HTTP_201_CREATED,
)
def link_student_guardian(
    student_id: UUID,
    payload: StudentGuardianCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> StudentGuardianProfile:
    try:
        link = service.link_student_guardian(
            db,
            student_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.StudentError as exc:
        _raise_student_error(exc)
    return StudentGuardianProfile.model_validate(link)


@student_router.patch(
    "/{student_id}/guardians/{link_id}",
    response_model=StudentGuardianProfile,
)
def update_student_guardian(
    student_id: UUID,
    link_id: UUID,
    payload: StudentGuardianUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> StudentGuardianProfile:
    try:
        link = service.update_student_guardian(
            db,
            student_id,
            link_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.StudentError as exc:
        _raise_student_error(exc)
    return StudentGuardianProfile.model_validate(link)


@student_router.delete(
    "/{student_id}/guardians/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unlink_student_guardian(
    student_id: UUID,
    link_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> None:
    try:
        service.unlink_student_guardian(
            db,
            student_id,
            link_id,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.StudentError as exc:
        _raise_student_error(exc)


@student_router.get("/{student_id}/portal-access", response_model=StudentPortalAccessStatus)
def get_student_portal_access(
    student_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> StudentPortalAccessStatus:
    credential, can_reprint = portal_service.get_student_access_status(
        db, student_id=student_id, context=context
    )
    return StudentPortalAccessStatus(
        has_active_access=credential is not None,
        issued_at=credential.last_issued_at if credential else None,
        can_reprint=can_reprint,
    )


@student_router.post("/{student_id}/portal-access/issue", response_model=StudentPortalIssueResponse)
def issue_student_portal_access(
    student_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> StudentPortalIssueResponse:
    student, access_id, issued_at = portal_service.issue_student_access(
        db,
        student_id=student_id,
        context=context,
        actor=admin,
        metadata=_request_metadata(request),
    )
    return StudentPortalIssueResponse(
        student_id=student.id, access_id=access_id, issued_at=issued_at
    )


@student_router.post(
    "/portal-access/bulk-issue", response_model=StudentPortalBulkIssueResponse
)
def bulk_issue_student_portal_access(
    payload: StudentPortalBulkIssueRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> StudentPortalBulkIssueResponse:
    try:
        result = portal_service.bulk_issue_class_access(
            db,
            session_id=payload.session_id,
            class_arm_id=payload.class_arm_id,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except portal_service.StudentPortalError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return StudentPortalBulkIssueResponse(
        issued_count=result.issued_count,
        skipped_active_count=result.skipped_active_count,
        failed_count=result.failed_count,
        failures=result.failures,
        slips=[StudentPortalIssuedSlip.model_validate(s.__dict__) for s in result.slips],
    )


@student_router.post(
    "/portal-access/bulk-reprint", response_model=StudentPortalBulkReprintResponse
)
def bulk_reprint_student_portal_access(
    payload: StudentPortalBulkIssueRequest,
    request: Request,
    context: SchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> StudentPortalBulkReprintResponse:
    try:
        slips, unavailable = portal_service.bulk_reprint_class_access(
            db,
            session_id=payload.session_id,
            class_arm_id=payload.class_arm_id,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except portal_service.StudentPortalError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    request.state.no_store = True
    return StudentPortalBulkReprintResponse(
        slips=[StudentPortalIssuedSlip.model_validate(s.__dict__) for s in slips],
        unavailable=[StudentPortalReprintUnavailable.model_validate(u) for u in unavailable],
    )


@student_router.get(
    "/{student_id}/portal-access/reprint", response_model=StudentPortalIssuedSlip
)
def reprint_student_portal_access(
    student_id: UUID,
    request: Request,
    context: SchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> StudentPortalIssuedSlip:
    try:
        slip = portal_service.reprint_student_access(
            db,
            student_id=student_id,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except portal_service.StudentPortalError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    if slip is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Original code unavailable for reprint.",
        )
    request.state.no_store = True
    return StudentPortalIssuedSlip.model_validate(slip.__dict__)


@guardian_router.get("", response_model=list[GuardianProfile])
def list_guardians(
    context: SchoolContextDependency,
    db: DbSession,
) -> list[GuardianProfile]:
    guardians = service.list_guardians(db, context)
    return [GuardianProfile.model_validate(guardian) for guardian in guardians]


@guardian_router.post(
    "",
    response_model=GuardianProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_guardian(
    payload: GuardianCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> GuardianProfile:
    try:
        guardian = service.create_guardian(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.StudentError as exc:
        _raise_student_error(exc)
    return GuardianProfile.model_validate(guardian)


@guardian_router.get("/{guardian_id}", response_model=GuardianProfile)
def read_guardian(
    guardian_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> GuardianProfile:
    guardian = service.get_guardian(db, guardian_id, context)
    return GuardianProfile.model_validate(guardian)


@guardian_router.patch("/{guardian_id}", response_model=GuardianProfile)
def update_guardian(
    guardian_id: UUID,
    payload: GuardianUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> GuardianProfile:
    try:
        guardian = service.update_guardian(
            db,
            guardian_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.StudentError as exc:
        _raise_student_error(exc)
    return GuardianProfile.model_validate(guardian)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_student_error(exc: service.StudentError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
