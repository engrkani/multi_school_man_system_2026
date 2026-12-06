from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.student_bulk_import import (
    StudentBulkImportPreviewResponse,
    StudentBulkImportResponse,
    StudentBulkImportRow,
    StudentBulkImportRowError,
)
from app.services import student_bulk_import as service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_active_subscription_school_context, get_school_scope_context

router = APIRouter(
    prefix="/students",
    tags=["Students"],
    dependencies=[Depends(require_roles(RoleCode.SCHOOL_ADMIN))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
SchoolAdminDependency = Annotated[User, Depends(require_roles(RoleCode.SCHOOL_ADMIN))]


@router.get("/bulk-import/template", response_class=PlainTextResponse)
def download_student_bulk_import_template() -> PlainTextResponse:
    return PlainTextResponse(
        service.template_csv(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=student_bulk_import_template.csv"},
    )


@router.post("/bulk-import/preview", response_model=StudentBulkImportPreviewResponse)
async def preview_student_bulk_import(
    request: Request,
    context: ActiveSchoolContextDependency,
    db: DbSession,
    _admin: SchoolAdminDependency,
    session_id: UUID = Form(...),
    class_arm_id: UUID = Form(...),
    file: UploadFile = File(...),
) -> StudentBulkImportPreviewResponse:
    content = await _read_csv(file)
    try:
        result = service.preview_bulk_students(
            db,
            content=content,
            session_id=session_id,
            class_arm_id=class_arm_id,
            context=context,
        )
    except service.StudentBulkImportError as exc:
        _raise_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return StudentBulkImportPreviewResponse(
        destination_class=result.destination_class,
        destination_session=result.destination_session,
        total_rows=result.total_rows,
        valid_rows=result.valid_rows,
        invalid_rows=result.invalid_rows,
        errors=[
            StudentBulkImportRowError(row_number=e.row_number, admission_number=e.admission_number, errors=e.errors)
            for e in result.errors
        ],
        rows=[StudentBulkImportRow.model_validate(r.__dict__) for r in result.rows],
    )


@router.post("/bulk-import", response_model=StudentBulkImportResponse)
async def import_student_bulk_import(
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
    session_id: UUID = Form(...),
    class_arm_id: UUID = Form(...),
    file: UploadFile = File(...),
) -> StudentBulkImportResponse:
    content = await _read_csv(file)
    try:
        result = service.import_bulk_students(
            db,
            content=content,
            session_id=session_id,
            class_arm_id=class_arm_id,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.StudentBulkImportError as exc:
        _raise_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return StudentBulkImportResponse.model_validate(result)


async def _read_csv(file: UploadFile) -> bytes:
    if not file.filename:
        raise HTTPException(status_code=422, detail="CSV file is required.")
    name = file.filename.lower()
    if not name.endswith(".csv"):
        raise HTTPException(status_code=422, detail="Please upload a CSV file.")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=422, detail="CSV file is empty.")
    return content


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_error(exc: service.StudentBulkImportError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
