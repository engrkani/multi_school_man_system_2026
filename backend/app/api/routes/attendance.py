from datetime import date
from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.attendance import (
    AttendanceRecordCreateRequest,
    AttendanceRecordProfile,
    AttendanceRecordUpdateRequest,
    AttendanceSummaryProfile,
)
from app.services import attendance as service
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
    prefix="/attendance",
    tags=["Attendance"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
AttendanceWriterDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN, RoleCode.TEACHER)),
]


@router.get("", response_model=list[AttendanceRecordProfile])
def list_records(
    context: SchoolContextDependency,
    db: DbSession,
    class_arm_id: Annotated[UUID | None, Query()] = None,
    term_id: Annotated[UUID | None, Query()] = None,
    enrollment_id: Annotated[UUID | None, Query()] = None,
    attendance_date: Annotated[date | None, Query()] = None,
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
) -> list[AttendanceRecordProfile]:
    try:
        records = service.list_records(
            db,
            context,
            class_arm_id=class_arm_id,
            term_id=term_id,
            enrollment_id=enrollment_id,
            attendance_date=attendance_date,
            from_date=from_date,
            to_date=to_date,
        )
    except service.AttendanceError as exc:
        _raise_attendance_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return [AttendanceRecordProfile.model_validate(record) for record in records]


@router.get("/summary", response_model=AttendanceSummaryProfile)
def summarize_records(
    context: SchoolContextDependency,
    db: DbSession,
    class_arm_id: Annotated[UUID | None, Query()] = None,
    term_id: Annotated[UUID | None, Query()] = None,
    enrollment_id: Annotated[UUID | None, Query()] = None,
    attendance_date: Annotated[date | None, Query()] = None,
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
) -> AttendanceSummaryProfile:
    try:
        stats = service.summarize_attendance(
            db,
            context,
            class_arm_id=class_arm_id,
            term_id=term_id,
            enrollment_id=enrollment_id,
            attendance_date=attendance_date,
            from_date=from_date,
            to_date=to_date,
        )
    except service.AttendanceError as exc:
        _raise_attendance_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AttendanceSummaryProfile(
        total_records=stats.total_records,
        present=stats.present,
        absent=stats.absent,
        late=stats.late,
        excused=stats.excused,
        attendance_rate=stats.attendance_rate,
    )


@router.get("/{record_id}", response_model=AttendanceRecordProfile)
def read_record(
    record_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> AttendanceRecordProfile:
    try:
        record = service.get_record(db, context, record_id)
    except service.AttendanceError as exc:
        _raise_attendance_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AttendanceRecordProfile.model_validate(record)


@router.post(
    "",
    response_model=AttendanceRecordProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_record(
    payload: AttendanceRecordCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    writer: AttendanceWriterDependency,
    db: DbSession,
) -> AttendanceRecordProfile:
    try:
        record = service.create_record(
            db,
            payload,
            context=context,
            actor=writer,
            metadata=_request_metadata(request),
        )
    except service.AttendanceError as exc:
        _raise_attendance_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AttendanceRecordProfile.model_validate(record)


@router.patch("/{record_id}", response_model=AttendanceRecordProfile)
def update_record(
    record_id: UUID,
    payload: AttendanceRecordUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    writer: AttendanceWriterDependency,
    db: DbSession,
) -> AttendanceRecordProfile:
    try:
        record = service.update_record(
            db,
            record_id,
            payload,
            context=context,
            actor=writer,
            metadata=_request_metadata(request),
        )
    except service.AttendanceError as exc:
        _raise_attendance_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AttendanceRecordProfile.model_validate(record)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_attendance_error(exc: service.AttendanceError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
