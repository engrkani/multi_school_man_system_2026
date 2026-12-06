from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.database.session import get_db
from app.models.enums import RoleScope
from app.models.identity import AuditLog, User
from app.models.school import School
from app.tenancy.context import TenantAccessScope, TenantContext
from app.services import subscriptions as subscription_service

TENANT_HEADER_NAME = "X-School-Id"


def get_tenant_context(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: CurrentUser,
    school_header: Annotated[str | None, Header(alias=TENANT_HEADER_NAME)] = None,
) -> TenantContext:
    requested_school_id = _parse_school_header(school_header)

    if current_user.role.scope == RoleScope.PLATFORM:
        if requested_school_id is None:
            return TenantContext(
                user=current_user,
                access_scope=TenantAccessScope.PLATFORM,
                school=None,
            )

        school = db.get(School, requested_school_id)
        if school is None:
            _audit_denial(
                db,
                request,
                user=current_user,
                reason="school_not_found",
                requested_school_id=requested_school_id,
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="School not found.",
            )

        return TenantContext(
            user=current_user,
            access_scope=TenantAccessScope.PLATFORM,
            school=school,
            selected_by_platform=True,
        )

    if current_user.school is None:
        _audit_denial(
            db,
            request,
            user=current_user,
            reason="missing_school_assignment",
            requested_school_id=requested_school_id,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No school is assigned to this account.",
        )

    if requested_school_id is not None and requested_school_id != current_user.school_id:
        _audit_denial(
            db,
            request,
            user=current_user,
            reason="school_scope_mismatch",
            requested_school_id=requested_school_id,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-school access is not allowed.",
        )

    return TenantContext(
        user=current_user,
        access_scope=TenantAccessScope.SCHOOL,
        school=current_user.school,
    )


def get_school_context(
    context: Annotated[TenantContext, Depends(get_tenant_context)],
) -> TenantContext:
    if context.school is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A school context is required. Provide X-School-Id for platform accounts.",
        )
    return context


def get_school_scope_context(
    context: Annotated[TenantContext, Depends(get_school_context)],
) -> TenantContext:
    if context.is_platform:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="School-scoped access is required.",
        )
    return context


def get_active_subscription_school_context(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    context: Annotated[TenantContext, Depends(get_school_scope_context)],
) -> TenantContext:
    if context.school is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A school context is required.")
    try:
        subscription_service.check_write_access(db, context.school)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return context


def get_platform_context(
    context: Annotated[TenantContext, Depends(get_tenant_context)],
) -> TenantContext:
    if not context.is_platform:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform access is required.",
        )
    return context


def _parse_school_header(raw_value: str | None) -> UUID | None:
    if raw_value is None:
        return None

    value = raw_value.strip()
    if not value:
        raise _invalid_school_header()

    try:
        return UUID(value)
    except ValueError:
        raise _invalid_school_header() from None


def _invalid_school_header() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"{TENANT_HEADER_NAME} must be a valid school UUID.",
    )


def _audit_denial(
    db: Session,
    request: Request,
    *,
    user: User,
    reason: str,
    requested_school_id: UUID | None,
) -> None:
    client = request.client
    ip_address = client.host if client is not None else None
    user_agent = request.headers.get("user-agent")

    db.add(
        AuditLog(
            school_id=user.school_id,
            user_id=user.id,
            action="tenant.access_denied",
            entity_type="school",
            entity_id=str(requested_school_id) if requested_school_id else None,
            details={
                "reason": reason,
                "requested_school_id": (str(requested_school_id) if requested_school_id else None),
                "active_school_id": str(user.school_id) if user.school_id else None,
            },
            ip_address=_truncate(ip_address, 45),
            user_agent=_truncate(user_agent, 500),
        )
    )

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()


def _truncate(value: str | None, length: int) -> str | None:
    return value[:length] if value else None
