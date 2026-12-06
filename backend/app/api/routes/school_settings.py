import mimetypes
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.core.config import get_settings
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.models.school import School
from app.schemas.school_settings import SchoolSettingsProfile, SchoolSettingsUpdateRequest
from app.services import school_settings as service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_school_context

router = APIRouter(prefix="/school", tags=["School settings"])

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_context)]
SchoolAdminDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]


@router.get("/settings", response_model=SchoolSettingsProfile)
def read_school_settings(
    context: SchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> SchoolSettingsProfile:
    settings = service.get_school_settings(db, _school_id(context))
    return _profile(settings, _school(db, context))


@router.patch("/settings", response_model=SchoolSettingsProfile)
def update_school_settings(
    payload: SchoolSettingsUpdateRequest,
    request: Request,
    context: SchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> SchoolSettingsProfile:
    settings = service.update_school_settings(
        db,
        _school_id(context),
        payload,
        actor=admin,
        metadata=_request_metadata(request),
    )
    return _profile(settings, _school(db, context))


@router.get("/logo")
def read_school_logo(
    context: SchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> FileResponse:
    path = service.get_school_logo_path(db, _school_id(context))
    if path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No school logo found.")
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Cache-Control": "no-store, private"},
    )


@router.post("/logo", response_model=SchoolSettingsProfile)
async def update_school_logo(
    request: Request,
    context: SchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
    file: UploadFile = File(...),
) -> SchoolSettingsProfile:
    content = await file.read(service.MAX_SCHOOL_LOGO_BYTES + 1)
    try:
        school = service.update_school_logo(
            db,
            _school_id(context),
            filename=file.filename,
            content_type=file.content_type,
            content=content,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.SchoolLogoError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return _profile(service.get_school_settings(db, school.id), school)


def _profile(settings: object, school: School) -> SchoolSettingsProfile:
    data = {
        "result_pass_mark": settings.result_pass_mark,
        "show_class_position": settings.show_class_position,
        "show_subject_position": settings.show_subject_position,
        "show_attendance": settings.show_attendance,
        "principal_signature_path": settings.principal_signature_path,
        "school_stamp_path": settings.school_stamp_path,
        "logo_path": school.logo_path,
        "logo_url": f"{get_settings().api_v1_prefix}/school/logo" if school.logo_path else None,
        "report_card_footer_note": settings.report_card_footer_note,
    }
    return SchoolSettingsProfile.model_validate(data)


def _school(db: Session, context: TenantContext) -> School:
    school = db.get(School, _school_id(context))
    if school is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="School not found.")
    return school


def _school_id(context: TenantContext) -> UUID:
    if context.school is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A school context is required.",
        )
    return context.school.id


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
