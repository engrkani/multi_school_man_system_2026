from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import ceil
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.assignments import ClassTeacherAssignment
from app.models.enums import StudentStatus, SubscriptionProvisioningState
from app.models.identity import AuditLog, User
from app.models.people import Student, Teacher
from app.models.school import School
from app.models.subscription import SchoolSubscription
from app.services.audit import RequestMetadata, write_audit

DEFAULT_TIMEZONE = "Africa/Lagos"
RENEWAL_NOTICE_DAYS = 7


class SubscriptionError(Exception):
    status_code = 400
    default_detail = "Subscription operation failed."

    def __init__(self, detail: str | None = None, status_code: int | None = None):
        self.detail = detail or self.default_detail
        self.status_code = status_code or self.status_code
        super().__init__(self.detail)


class SubscriptionNotConfiguredError(SubscriptionError):
    status_code = 409
    default_detail = "School subscription is not configured."


class SubscriptionPendingActivationError(SubscriptionError):
    status_code = 409
    default_detail = "School subscription is pending activation."


class SubscriptionExpiredError(SubscriptionError):
    status_code = 403
    default_detail = "School subscription has expired. Contact the Super Admin to renew."


class SubscriptionLimitExceededError(SubscriptionError):
    status_code = 409


@dataclass(frozen=True)
class SubscriptionUsage:
    active_students: int
    active_teachers: int
    active_form_master_assignments: int


@dataclass(frozen=True)
class SubscriptionSnapshot:
    school_id: UUID
    plan_name: str | None
    duration_days: int | None
    max_active_students: int | None
    max_active_teachers: int | None
    max_active_form_master_assignments: int | None
    starts_at: datetime | None
    expires_at: datetime | None
    provisioning_state: SubscriptionProvisioningState
    status: str
    days_remaining: int | None
    timezone: str
    starts_at_local: datetime | None
    expires_at_local: datetime | None
    usage: SubscriptionUsage
    renewal_notice: bool


def _school_timezone(_school: School | None) -> str:
    # School-level timezone field is not yet modeled; use configured fallback.
    return DEFAULT_TIMEZONE


def _safe_zone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def to_local(dt: datetime | None, tz_name: str) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(_safe_zone(tz_name))


def get_or_create_subscription(db: Session, school_id: UUID, *, for_update: bool = False) -> SchoolSubscription:
    stmt = select(SchoolSubscription).where(SchoolSubscription.school_id == school_id)
    if for_update:
        stmt = stmt.with_for_update()
    sub = db.scalar(stmt)
    if sub is not None:
        return sub
    sub = SchoolSubscription(
        school_id=school_id,
        provisioning_state=SubscriptionProvisioningState.NOT_CONFIGURED,
    )
    db.add(sub)
    db.flush()
    if for_update:
        db.refresh(sub)
    return sub


def _as_aware_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def compute_status(sub: SchoolSubscription, now: datetime) -> str:
    now = _as_aware_utc(now) or datetime.now(UTC)
    if sub.provisioning_state == SubscriptionProvisioningState.NOT_CONFIGURED:
        return "not_configured"
    if sub.provisioning_state == SubscriptionProvisioningState.PENDING_ACTIVATION:
        return "pending_activation"
    expires_at = _as_aware_utc(sub.expires_at)
    if expires_at is None:
        return "not_configured"
    if now < expires_at:
        return "active"
    return "expired"


def days_remaining(expires_at: datetime | None, now: datetime) -> int | None:
    expires_at = _as_aware_utc(expires_at)
    now = _as_aware_utc(now)
    if expires_at is None or now is None:
        return None
    delta = expires_at - now
    seconds = delta.total_seconds()
    if seconds <= 0:
        return 0
    return int(ceil(seconds / 86400))


def usage_for_school(db: Session, school_id: UUID) -> SubscriptionUsage:
    active_students = db.scalar(
        select(func.count(Student.id)).where(
            Student.school_id == school_id,
            Student.status == StudentStatus.ACTIVE,
        )
    ) or 0
    active_teachers = db.scalar(
        select(func.count(Teacher.id)).where(
            Teacher.school_id == school_id,
            Teacher.is_active.is_(True),
        )
    ) or 0
    active_form_masters = db.scalar(
        select(func.count(ClassTeacherAssignment.id)).where(
            ClassTeacherAssignment.school_id == school_id,
        )
    ) or 0
    return SubscriptionUsage(
        active_students=int(active_students),
        active_teachers=int(active_teachers),
        active_form_master_assignments=int(active_form_masters),
    )


def build_snapshot(db: Session, school: School, *, now: datetime | None = None) -> SubscriptionSnapshot:
    now = now or datetime.now(UTC)
    sub = get_or_create_subscription(db, school.id)
    tz = _school_timezone(school)
    status = compute_status(sub, now)
    remaining = days_remaining(sub.expires_at, now) if status == "active" else (0 if status == "expired" else None)
    usage = usage_for_school(db, school.id)
    return SubscriptionSnapshot(
        school_id=school.id,
        plan_name=sub.plan_name,
        duration_days=sub.duration_days,
        max_active_students=sub.max_active_students,
        max_active_teachers=sub.max_active_teachers,
        max_active_form_master_assignments=sub.max_active_form_master_assignments,
        starts_at=sub.starts_at,
        expires_at=sub.expires_at,
        provisioning_state=sub.provisioning_state,
        status=status,
        days_remaining=remaining,
        timezone=tz,
        starts_at_local=to_local(sub.starts_at, tz),
        expires_at_local=to_local(sub.expires_at, tz),
        usage=usage,
        renewal_notice=status == "active" and remaining is not None and remaining <= RENEWAL_NOTICE_DAYS,
    )


def _ensure_configured(sub: SchoolSubscription) -> None:
    if sub.provisioning_state == SubscriptionProvisioningState.NOT_CONFIGURED:
        return
    if sub.provisioning_state == SubscriptionProvisioningState.PENDING_ACTIVATION:
        return


def _subscription_fingerprint(
    plan_name: str,
    duration_days: int,
    max_active_students: int,
    max_active_teachers: int,
    max_active_form_master_assignments: int,
) -> dict[str, object]:
    return {
        "plan_name": plan_name,
        "duration_days": duration_days,
        "max_active_students": max_active_students,
        "max_active_teachers": max_active_teachers,
        "max_active_form_master_assignments": max_active_form_master_assignments,
    }


def _find_idempotent_subscription(
    db: Session,
    *,
    school_id: UUID,
    audit_action: str,
    idempotency_key: str,
    fingerprint: dict[str, object],
) -> SchoolSubscription | None:
    stmt = (
        select(AuditLog)
        .where(
            AuditLog.school_id == school_id,
            AuditLog.entity_type == "school_subscription",
            AuditLog.action == audit_action,
        )
        .order_by(AuditLog.created_at.desc())
        .limit(50)
    )
    for entry in db.scalars(stmt):
        details = entry.details or {}
        if details.get("idempotency_key") != idempotency_key:
            continue
        if details.get("request_fingerprint") != fingerprint:
            raise SubscriptionError(
                "Idempotency key was already used with different subscription details.",
                status_code=409,
            )
        return get_or_create_subscription(db, school_id)
    return None


def check_write_access(db: Session, school: School, *, now: datetime | None = None) -> None:
    now = now or datetime.now(UTC)
    sub = get_or_create_subscription(db, school.id)
    status = compute_status(sub, now)
    if status == "not_configured":
        # Existing schools retain access before explicit plan configuration.
        return
    if status == "pending_activation":
        raise SubscriptionPendingActivationError()
    if status == "expired":
        raise SubscriptionExpiredError()


def assert_can_add_students(db: Session, school_id: UUID, count: int) -> None:
    if count <= 0:
        return
    sub = get_or_create_subscription(db, school_id, for_update=True)
    status = compute_status(sub, datetime.now(UTC))
    if status in {"not_configured"}:
        return
    if status == "pending_activation":
        raise SubscriptionPendingActivationError()
    if status == "expired":
        raise SubscriptionExpiredError()
    limit = sub.max_active_students
    if limit is None:
        return
    used = usage_for_school(db, school_id).active_students
    if used + count > limit:
        remaining = max(limit - used, 0)
        raise SubscriptionLimitExceededError(
            f"Student limit reached. {remaining} place(s) remaining for this school.", status_code=409
        )


def assert_can_add_teachers(db: Session, school_id: UUID, count: int = 1) -> None:
    if count <= 0:
        return
    sub = get_or_create_subscription(db, school_id, for_update=True)
    status = compute_status(sub, datetime.now(UTC))
    if status in {"not_configured"}:
        return
    if status == "pending_activation":
        raise SubscriptionPendingActivationError()
    if status == "expired":
        raise SubscriptionExpiredError()
    limit = sub.max_active_teachers
    if limit is None:
        return
    used = usage_for_school(db, school_id).active_teachers
    if used + count > limit:
        remaining = max(limit - used, 0)
        raise SubscriptionLimitExceededError(
            f"Teacher limit reached. {remaining} place(s) remaining for this school.", status_code=409
        )


def assert_can_add_form_master_assignments(db: Session, school_id: UUID, count: int = 1) -> None:
    if count <= 0:
        return
    sub = get_or_create_subscription(db, school_id, for_update=True)
    status = compute_status(sub, datetime.now(UTC))
    if status in {"not_configured"}:
        return
    if status == "pending_activation":
        raise SubscriptionPendingActivationError()
    if status == "expired":
        raise SubscriptionExpiredError()
    limit = sub.max_active_form_master_assignments
    if limit is None:
        return
    used = usage_for_school(db, school_id).active_form_master_assignments
    if used + count > limit:
        remaining = max(limit - used, 0)
        raise SubscriptionLimitExceededError(
            f"Form master assignment limit reached. {remaining} place(s) remaining for this school.",
            status_code=409,
        )


def activate_or_renew(
    db: Session,
    *,
    school: School,
    actor: User,
    plan_name: str,
    duration_days: int,
    max_active_students: int,
    max_active_teachers: int,
    max_active_form_master_assignments: int,
    metadata: RequestMetadata,
    action: str,
    idempotency_key: str | None = None,
) -> SchoolSubscription:
    audit_actions = {
        "activate": "platform.school_subscription_activated",
        "renew": "platform.school_subscription_renewed",
        "update": "platform.school_subscription_updated",
    }
    audit_action = audit_actions.get(action)
    if audit_action is None:
        raise SubscriptionError("Invalid subscription action.", status_code=400)

    now = datetime.now(UTC)
    sub = get_or_create_subscription(db, school.id, for_update=True)
    fingerprint = _subscription_fingerprint(
        plan_name,
        duration_days,
        max_active_students,
        max_active_teachers,
        max_active_form_master_assignments,
    )
    if idempotency_key:
        if len(idempotency_key) > 128:
            raise SubscriptionError("Idempotency key is too long.", status_code=400)
        existing = _find_idempotent_subscription(
            db,
            school_id=school.id,
            audit_action=audit_action,
            idempotency_key=idempotency_key,
            fingerprint=fingerprint,
        )
        if existing is not None:
            return existing

    status = compute_status(sub, now)
    current_expires_at = _as_aware_utc(sub.expires_at)

    if action == "activate":
        if status not in {"not_configured", "pending_activation"}:
            raise SubscriptionError(
                "Subscription is already activated. Use renew.", status_code=409
            )
        starts_at = now
        expires_at = now + timedelta(days=duration_days)
    elif action == "renew":
        if status in {"not_configured", "pending_activation"}:
            raise SubscriptionError(
                "Subscription must be activated before renewal.", status_code=409
            )
        if status == "expired" or current_expires_at is None or current_expires_at <= now:
            starts_at = now
            expires_at = now + timedelta(days=duration_days)
        else:
            starts_at = sub.starts_at or now
            expires_at = current_expires_at + timedelta(days=duration_days)
    else:
        if status not in {"active", "expired"}:
            raise SubscriptionError(
                "Subscription must be activated before it can be updated.", status_code=409
            )
        starts_at = sub.starts_at or now
        if duration_days == sub.duration_days:
            expires_at = current_expires_at
        elif status == "expired" or current_expires_at is None or current_expires_at <= now:
            expires_at = now + timedelta(days=duration_days)
        else:
            expires_at = current_expires_at + timedelta(days=duration_days)
        if expires_at is None:
            expires_at = now + timedelta(days=duration_days)

    previous_duration_days = sub.duration_days
    sub.plan_name = plan_name
    sub.duration_days = duration_days
    sub.max_active_students = max_active_students
    sub.max_active_teachers = max_active_teachers
    sub.max_active_form_master_assignments = max_active_form_master_assignments
    sub.starts_at = starts_at
    sub.expires_at = expires_at
    sub.provisioning_state = SubscriptionProvisioningState.CONFIGURED
    sub.last_action = action
    sub.last_action_by_user_id = actor.id
    sub.last_action_at = now

    write_audit(
        db,
        actor=actor,
        school_id=school.id,
        action=audit_action,
        entity_type="school_subscription",
        entity_id=str(sub.id),
        details={
            **fingerprint,
            "idempotency_key": idempotency_key,
            "request_fingerprint": fingerprint,
            "starts_at": starts_at.isoformat(),
            "expires_at": expires_at.isoformat(),
            "previous_status": status,
            "previous_duration_days": previous_duration_days,
        },
        metadata=metadata,
    )
    return sub



def mark_pending_for_new_school(db: Session, school_id: UUID) -> SchoolSubscription:
    sub = get_or_create_subscription(db, school_id, for_update=True)
    sub.provisioning_state = SubscriptionProvisioningState.PENDING_ACTIVATION
    sub.plan_name = None
    sub.duration_days = None
    sub.max_active_students = None
    sub.max_active_teachers = None
    sub.max_active_form_master_assignments = None
    sub.starts_at = None
    sub.expires_at = None
    return sub
