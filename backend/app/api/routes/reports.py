from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.models.enums import ReportType, RoleCode
from app.models.identity import User
from app.models.reports import GeneratedReport
from app.schemas.reports import GeneratedReportProfile
from app.services import reports as service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_school_scope_context

READ_ROLES = (
    RoleCode.SCHOOL_ADMIN,
    RoleCode.PRINCIPAL,
    RoleCode.TEACHER,
    RoleCode.ACCOUNTANT,
)

router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
CurrentUserDependency = Annotated[User, Depends(get_current_user)]
ReportReaderDependency = Annotated[
    User,
    Depends(require_roles(*READ_ROLES)),
]


@router.get(
    "/student",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def student_report(
    enrollment_id: UUID,
    term_id: UUID,
    request: Request,
    context: SchoolContextDependency,
    reader: ReportReaderDependency,
    db: DbSession,
) -> Response:
    try:
        document = service.generate_student_report(
            db,
            context,
            enrollment_id=enrollment_id,
            term_id=term_id,
            actor=reader,
            metadata=_request_metadata(request),
        )
    except service.ReportError as exc:
        _raise_report_error(exc)
    return _pdf_response(document)


@router.get(
    "/class",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def class_report(
    term_id: UUID,
    class_arm_id: UUID,
    request: Request,
    context: SchoolContextDependency,
    reader: ReportReaderDependency,
    db: DbSession,
) -> Response:
    try:
        document = service.generate_class_report(
            db,
            context,
            term_id=term_id,
            class_arm_id=class_arm_id,
            actor=reader,
            metadata=_request_metadata(request),
        )
    except service.ReportError as exc:
        _raise_report_error(exc)
    return _pdf_response(document)


@router.get("/history", response_model=list[GeneratedReportProfile])
def report_history(
    context: SchoolContextDependency,
    reader: CurrentUserDependency,
    db: DbSession,
    report_type: Annotated[ReportType | None, Query()] = None,
    term_id: Annotated[UUID | None, Query()] = None,
    class_arm_id: Annotated[UUID | None, Query()] = None,
    enrollment_id: Annotated[UUID | None, Query()] = None,
) -> list[GeneratedReportProfile]:
    try:
        return service.list_generated_reports(
            db,
            context,
            actor=reader,
            report_type=report_type,
            term_id=term_id,
            class_arm_id=class_arm_id,
            enrollment_id=enrollment_id,
        )
    except service.ReportError as exc:
        _raise_report_error(exc)


@router.get(
    "/{report_id}/preview",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def preview_report(
    report_id: UUID,
    context: SchoolContextDependency,
    reader: CurrentUserDependency,
    db: DbSession,
) -> Response:
    try:
        report = service.get_generated_report(db, context, report_id, actor=reader)
    except service.ReportError as exc:
        _raise_report_error(exc)
    return _stored_pdf_response(report, "inline")


@router.get(
    "/{report_id}/download",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def download_report(
    report_id: UUID,
    context: SchoolContextDependency,
    reader: CurrentUserDependency,
    db: DbSession,
) -> Response:
    try:
        report = service.get_generated_report(db, context, report_id, actor=reader)
    except service.ReportError as exc:
        _raise_report_error(exc)
    return _stored_pdf_response(report, "attachment")


def _stored_pdf_response(report: GeneratedReport, disposition: str) -> Response:
    return Response(
        content=report.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'{disposition}; filename="{report.filename}"',
            "Cache-Control": "no-store, private",
            "Pragma": "no-cache",
            "X-Report-Id": str(report.id),
            "X-Report-Student-Count": str(report.student_count),
            "X-Report-Generated-At": report.created_at.isoformat(),
            "X-Report-Show-Class-Position": _bool_header(report.show_class_position),
            "X-Report-Show-Subject-Position": _bool_header(report.show_subject_position),
            "X-Report-Show-Attendance": _bool_header(report.show_attendance),
        },
    )


def _pdf_response(document: service.ReportDocument) -> Response:
    return Response(
        content=document.content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{document.filename}"',
            "Cache-Control": "no-store, private",
            "Pragma": "no-cache",
            "X-Report-Student-Count": str(document.student_count),
            "X-Report-Pass-Mark": str(document.metadata["pass_mark"]),
            "X-Report-Show-Class-Position": _bool_header(document.metadata["show_class_position"]),
            "X-Report-Show-Subject-Position": _bool_header(
                document.metadata["show_subject_position"]
            ),
            "X-Report-Show-Attendance": _bool_header(document.metadata["show_attendance"]),
        },
    )


def _bool_header(value: object) -> str:
    return "true" if value else "false"


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_report_error(exc: service.ReportError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
