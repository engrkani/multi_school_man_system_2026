from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.enums import SchoolStatus
from app.schemas.auth import UserProfile
from app.schemas.platform import (
    InitialSchoolAdminCreate,
    PlatformSchoolProfile,
    PlatformUserProfile,
    SchoolCreateRequest,
    SchoolUpdateRequest,
    UserPasswordResetRequest,
)
from app.services import platform as service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_platform_context

router = APIRouter(prefix="/platform", tags=["Platform administration"])

DbSession = Annotated[Session, Depends(get_db)]
PlatformContextDependency = Annotated[TenantContext, Depends(get_platform_context)]


@router.get("/schools", response_model=list[PlatformSchoolProfile])
def list_schools(
    context: PlatformContextDependency,
    db: DbSession,
    school_status: Annotated[SchoolStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[PlatformSchoolProfile]:
    schools = service.list_schools(db, school_status, search=search)
    return [PlatformSchoolProfile.model_validate(school) for school in schools]


@router.post(
    "/schools",
    response_model=PlatformSchoolProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_school(
    payload: SchoolCreateRequest,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
) -> PlatformSchoolProfile:
    try:
        school = service.create_school(
            db,
            payload,
            actor=context.user,
            metadata=_request_metadata(request),
        )
    except service.PlatformError as exc:
        _raise_platform_error(exc)

    return PlatformSchoolProfile.model_validate(school)


@router.get("/schools/{school_id}", response_model=PlatformSchoolProfile)
def get_school(
    school_id: str,
    context: PlatformContextDependency,
    db: DbSession,
) -> PlatformSchoolProfile:
    try:
        school = service.get_school(db, _parse_school_id(school_id))
    except service.PlatformError as exc:
        _raise_platform_error(exc)

    return PlatformSchoolProfile.model_validate(school)


@router.patch("/schools/{school_id}", response_model=PlatformSchoolProfile)
def update_school(
    school_id: str,
    payload: SchoolUpdateRequest,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
) -> PlatformSchoolProfile:
    try:
        school = service.update_school(
            db,
            _parse_school_id(school_id),
            payload,
            actor=context.user,
            metadata=_request_metadata(request),
        )
    except service.PlatformError as exc:
        _raise_platform_error(exc)

    return PlatformSchoolProfile.model_validate(school)


@router.post("/schools/{school_id}/activate", response_model=PlatformSchoolProfile)
def activate_school(
    school_id: str,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
) -> PlatformSchoolProfile:
    try:
        school = service.activate_school(
            db,
            _parse_school_id(school_id),
            actor=context.user,
            metadata=_request_metadata(request),
        )
    except service.PlatformError as exc:
        _raise_platform_error(exc)

    return PlatformSchoolProfile.model_validate(school)


@router.post("/schools/{school_id}/suspend", response_model=PlatformSchoolProfile)
def suspend_school(
    school_id: str,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
) -> PlatformSchoolProfile:
    try:
        school = service.suspend_school(
            db,
            _parse_school_id(school_id),
            actor=context.user,
            metadata=_request_metadata(request),
        )
    except service.PlatformError as exc:
        _raise_platform_error(exc)

    return PlatformSchoolProfile.model_validate(school)


@router.post("/schools/{school_id}/reactivate", response_model=PlatformSchoolProfile)
def reactivate_school(
    school_id: str,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
) -> PlatformSchoolProfile:
    try:
        school = service.reactivate_school(
            db,
            _parse_school_id(school_id),
            actor=context.user,
            metadata=_request_metadata(request),
        )
    except service.PlatformError as exc:
        _raise_platform_error(exc)

    return PlatformSchoolProfile.model_validate(school)


@router.post(
    "/schools/{school_id}/initial-admin",
    response_model=UserProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_initial_school_admin(
    school_id: str,
    payload: InitialSchoolAdminCreate,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
) -> UserProfile:
    try:
        user = service.create_initial_school_admin(
            db,
            _parse_school_id(school_id),
            payload,
            actor=context.user,
            metadata=_request_metadata(request),
        )
    except service.PlatformError as exc:
        _raise_platform_error(exc)

    return UserProfile.model_validate(user)


@router.get("/users", response_model=list[PlatformUserProfile])
def list_users(
    context: PlatformContextDependency,
    db: DbSession,
    search: Annotated[str | None, Query()] = None,
    role: Annotated[str | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
    school_id: Annotated[UUID | None, Query()] = None,
) -> list[PlatformUserProfile]:
    users = service.list_users(db, search=search, role=role, is_active=is_active, school_id=school_id)
    return [PlatformUserProfile.model_validate(user) for user in users]


@router.post("/users/{user_id}/reset-password", response_model=PlatformUserProfile)
def reset_user_password(
    user_id: str,
    payload: UserPasswordResetRequest,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
) -> PlatformUserProfile:
    try:
        user = service.reset_user_password(
            db,
            _parse_user_id(user_id),
            payload.temporary_password.get_secret_value(),
            actor=context.user,
            metadata=_request_metadata(request),
        )
    except service.PlatformError as exc:
        _raise_platform_error(exc)

    return PlatformUserProfile.model_validate(user)


def _parse_school_id(raw_school_id: str) -> UUID:
    try:
        return UUID(raw_school_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="school_id must be a valid UUID.",
        ) from None


def _parse_user_id(raw_user_id: str) -> UUID:
    try:
        return UUID(raw_user_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="user_id must be a valid UUID.",
        ) from None


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_platform_error(exc: service.PlatformError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
