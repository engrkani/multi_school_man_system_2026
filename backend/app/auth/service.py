import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.auth import security
from app.auth.exceptions import (
    AccountUnavailableError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
)
from app.models.enums import RoleScope, SchoolStatus
from app.models.identity import AuditLog, RefreshToken, User


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int
    refresh_expires_at: datetime
    user: User


def login(
    db: Session,
    email: str,
    password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> IssuedTokens:
    normalized_email = email.strip().lower()
    user = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.school))
        .where(func.lower(User.email) == normalized_email)
    )

    if user is None:
        security.verify_dummy_password(password)
        raise InvalidCredentialsError

    password_valid, needs_rehash = security.verify_password(password, user.password_hash)
    if not password_valid:
        raise InvalidCredentialsError

    ensure_user_can_authenticate(user)

    now = datetime.now(UTC)
    if needs_rehash:
        user.password_hash = security.hash_password(password)
    user.last_login_at = now

    tokens = _build_tokens(db, user, ip_address, user_agent, now)
    db.add(
        AuditLog(
            school_id=user.school_id,
            user_id=user.id,
            action="auth.login",
            entity_type="user",
            entity_id=str(user.id),
            details={"method": "password"},
            ip_address=_truncate(ip_address, 45),
            user_agent=_truncate(user_agent, 500),
        )
    )

    _commit(db)
    return tokens


def refresh(
    db: Session,
    raw_token: str,
    ip_address: str | None,
    user_agent: str | None,
) -> IssuedTokens:
    raw_token = raw_token.strip()
    if not raw_token:
        raise InvalidRefreshTokenError

    now = datetime.now(UTC)
    token_hash = security.hash_refresh_token(raw_token)
    token = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    )

    if token is None or token.revoked_at is not None or _as_utc(token.expires_at) <= now:
        raise InvalidRefreshTokenError

    user = _load_user(db, token.user_id)
    if user is None:
        token.revoked_at = now
        _commit(db)
        raise InvalidRefreshTokenError

    try:
        ensure_user_can_authenticate(user)
    except AccountUnavailableError:
        token.revoked_at = now
        _commit(db)
        raise

    token.revoked_at = now
    tokens = _build_tokens(db, user, ip_address, user_agent, now)
    _commit(db)
    return tokens


def logout(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return

    raw_token = raw_token.strip()
    if not raw_token:
        return

    token = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == security.hash_refresh_token(raw_token))
        .with_for_update()
    )
    if token is None or token.revoked_at is not None:
        return

    token.revoked_at = datetime.now(UTC)
    _commit(db)


def change_password(
    db: Session,
    *,
    user: User,
    current_password: str,
    new_password: str,
    ip_address: str | None,
    user_agent: str | None,
) -> IssuedTokens:
    password_valid, _ = security.verify_password(current_password, user.password_hash)
    if not password_valid:
        raise InvalidCredentialsError("Current password is incorrect.")

    same_password, _ = security.verify_password(new_password, user.password_hash)
    if same_password:
        raise InvalidCredentialsError(
            "New password must be different from the current password."
        )

    now = datetime.now(UTC)
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    user.password_hash = security.hash_password(new_password)
    user.must_change_password = False
    tokens = _build_tokens(db, user, ip_address, user_agent, now)
    db.add(
        AuditLog(
            school_id=user.school_id,
            user_id=user.id,
            action="auth.password_changed",
            entity_type="user",
            entity_id=str(user.id),
            details={"method": "password"},
            ip_address=_truncate(ip_address, 45),
            user_agent=_truncate(user_agent, 500),
        )
    )
    _commit(db)
    return tokens


def ensure_user_can_authenticate(user: User) -> None:
    if not user.is_active:
        raise AccountUnavailableError("Account is inactive.")
    if user.role.scope == RoleScope.SCHOOL and user.school_id is None:
        raise AccountUnavailableError("No school is assigned to this account.")
    if user.school is not None and user.school.status == SchoolStatus.SUSPENDED:
        raise AccountUnavailableError("Account is unavailable.")


def _load_user(db: Session, user_id: uuid.UUID) -> User | None:
    return db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.school))
        .where(User.id == user_id)
    )


def _build_tokens(
    db: Session,
    user: User,
    ip_address: str | None,
    user_agent: str | None,
    issued_at: datetime,
) -> IssuedTokens:
    access_token, expires_in = security.create_access_token(user, issued_at)
    raw_refresh_token, refresh_hash, refresh_expires_at = security.issue_refresh_token(issued_at)

    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=refresh_expires_at,
            ip_address=_truncate(ip_address, 45),
            user_agent=_truncate(user_agent, 500),
        )
    )

    return IssuedTokens(
        access_token=access_token,
        refresh_token=raw_refresh_token,
        expires_in=expires_in,
        refresh_expires_at=refresh_expires_at,
        user=user,
    )


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _truncate(value: str | None, length: int) -> str | None:
    return value[:length] if value else None


def _commit(db: Session) -> None:
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
