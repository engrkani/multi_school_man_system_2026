from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.subscription import (
    SchoolSubscriptionManageRequest,
    SchoolSubscriptionProfile,
    SubscriptionUsageProfile,
)
from app.services import subscriptions as service
from app.services.audit import RequestMetadata
from app.services.platform import get_school
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_platform_context, get_school_scope_context

router = APIRouter(tags=["Subscriptions"])

DbSession = Annotated[Session, Depends(get_db)]
PlatformContextDependency = Annotated[TenantContext, Depends(get_platform_context)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(ip_address=request.client.host if request.client else None, user_agent=request.headers.get("user-agent"))


def _to_profile(snapshot: service.SubscriptionSnapshot) -> SchoolSubscriptionProfile:
    return SchoolSubscriptionProfile(
        school_id=snapshot.school_id,
        plan_name=snapshot.plan_name,
        duration_days=snapshot.duration_days,
        max_active_students=snapshot.max_active_students,
        max_active_teachers=snapshot.max_active_teachers,
        max_active_form_master_assignments=snapshot.max_active_form_master_assignments,
        starts_at=snapshot.starts_at,
        expires_at=snapshot.expires_at,
        provisioning_state=snapshot.provisioning_state,
        status=snapshot.status,
        days_remaining=snapshot.days_remaining,
        timezone=snapshot.timezone,
        starts_at_local=snapshot.starts_at_local,
        expires_at_local=snapshot.expires_at_local,
        usage=SubscriptionUsageProfile(**snapshot.usage.__dict__),
        renewal_notice=snapshot.renewal_notice,
    )


@router.get("/platform/schools/{school_id}/subscription", response_model=SchoolSubscriptionProfile)
def get_school_subscription(
    school_id: UUID,
    context: PlatformContextDependency,
    db: DbSession,
) -> SchoolSubscriptionProfile:
    school = get_school(db, school_id)
    snap = service.build_snapshot(db, school)
    return _to_profile(snap)


def _manage_subscription(
    db: Session,
    *,
    context: TenantContext,
    school_id: UUID,
    payload: SchoolSubscriptionManageRequest,
    request: Request,
    action: str,
    idempotency_key: str | None,
) -> SchoolSubscriptionProfile:
    school = get_school(db, school_id)
    try:
        sub = service.activate_or_renew(
            db,
            school=school,
            actor=context.user,
            plan_name=payload.plan_name.strip(),
            duration_days=payload.duration_days,
            max_active_students=payload.max_active_students,
            max_active_teachers=payload.max_active_teachers,
            max_active_form_master_assignments=payload.max_active_form_master_assignments,
            metadata=_request_metadata(request),
            action=action,
            idempotency_key=idempotency_key,
        )
        db.commit()
        db.refresh(sub)
    except service.SubscriptionError as exc:
        db.rollback()
        _raise(exc)
    except Exception:
        db.rollback()
        raise
    return _to_profile(service.build_snapshot(db, school))


@router.post("/platform/schools/{school_id}/subscription/activate", response_model=SchoolSubscriptionProfile)
def activate_school_subscription(
    school_id: UUID,
    payload: SchoolSubscriptionManageRequest,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> SchoolSubscriptionProfile:
    return _manage_subscription(
        db,
        context=context,
        school_id=school_id,
        payload=payload,
        request=request,
        action="activate",
        idempotency_key=idempotency_key,
    )


@router.post(
    "/platform/schools/{school_id}/subscription/update",
    response_model=SchoolSubscriptionProfile,
)
def update_school_subscription(
    school_id: UUID,
    payload: SchoolSubscriptionManageRequest,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> SchoolSubscriptionProfile:
    return _manage_subscription(
        db,
        context=context,
        school_id=school_id,
        payload=payload,
        request=request,
        action="update",
        idempotency_key=idempotency_key,
    )


@router.post("/platform/schools/{school_id}/subscription/renew", response_model=SchoolSubscriptionProfile)
def renew_school_subscription(
    school_id: UUID,
    payload: SchoolSubscriptionManageRequest,
    request: Request,
    context: PlatformContextDependency,
    db: DbSession,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> SchoolSubscriptionProfile:
    return _manage_subscription(
        db,
        context=context,
        school_id=school_id,
        payload=payload,
        request=request,
        action="renew",
        idempotency_key=idempotency_key,
    )



@router.get("/school/subscription", response_model=SchoolSubscriptionProfile)
def get_my_school_subscription(
    context: SchoolContextDependency,
    db: DbSession,
) -> SchoolSubscriptionProfile:
    if context.school is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="School context required.")
    return _to_profile(service.build_snapshot(db, context.school))


def _raise(exc: service.SubscriptionError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
