import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings
from app.models.identity import User

password_hasher = PasswordHasher()
_DUMMY_PASSWORD_HASH = password_hasher.hash(secrets.token_urlsafe(32))


class TokenError(Exception):
    """Raised when an access token cannot be trusted."""


@dataclass(frozen=True)
class AccessTokenPayload:
    user_id: uuid.UUID
    role_code: str
    role_scope: str
    school_id: uuid.UUID | None
    jti: str
    expires_at: datetime


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> tuple[bool, bool]:
    """Return whether the password matches and whether the hash should be upgraded."""

    try:
        password_hasher.verify(password_hash, password)
    except (InvalidHashError, VerificationError, VerifyMismatchError):
        return False, False

    return True, password_hasher.check_needs_rehash(password_hash)


def verify_dummy_password(password: str) -> None:
    """Spend password-verification time when no matching account exists."""

    try:
        password_hasher.verify(_DUMMY_PASSWORD_HASH, password)
    except (InvalidHashError, VerificationError, VerifyMismatchError):
        return


def create_access_token(user: User, issued_at: datetime | None = None) -> tuple[str, int]:
    settings = get_settings()
    issued_at = issued_at or datetime.now(UTC)
    expires_at = issued_at + timedelta(minutes=settings.access_token_expire_minutes)
    expires_in = int((expires_at - issued_at).total_seconds())

    payload = {
        "sub": str(user.id),
        "role": user.role.code,
        "scope": user.role.scope.value,
        "school_id": str(user.school_id) if user.school_id else None,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iat": issued_at,
        "nbf": issued_at,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return token, expires_in


def decode_access_token(token: str) -> AccessTokenPayload:
    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={
                "require": [
                    "sub",
                    "role",
                    "scope",
                    "type",
                    "jti",
                    "iat",
                    "nbf",
                    "exp",
                    "iss",
                    "aud",
                ]
            },
        )
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid or expired access token.") from exc

    if payload.get("type") != "access":
        raise TokenError("Invalid access token type.")

    try:
        user_id = uuid.UUID(str(payload["sub"]))
        expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=UTC)
    except (KeyError, TypeError, ValueError) as exc:
        raise TokenError("Invalid access token claims.") from exc

    school_id_value = payload.get("school_id")
    try:
        school_id = uuid.UUID(str(school_id_value)) if school_id_value else None
    except ValueError as exc:
        raise TokenError("Invalid access token school claim.") from exc

    role_code = payload.get("role")
    role_scope = payload.get("scope")
    jti = payload.get("jti")
    if not all(isinstance(value, str) and value for value in (role_code, role_scope, jti)):
        raise TokenError("Invalid access token claims.")

    return AccessTokenPayload(
        user_id=user_id,
        role_code=role_code,
        role_scope=role_scope,
        school_id=school_id,
        jti=jti,
        expires_at=expires_at,
    )


def issue_refresh_token(issued_at: datetime | None = None) -> tuple[str, str, datetime]:
    settings = get_settings()
    issued_at = issued_at or datetime.now(UTC)
    raw_token = secrets.token_urlsafe(48)
    expires_at = issued_at + timedelta(days=settings.refresh_token_expire_days)
    return raw_token, hash_refresh_token(raw_token), expires_at


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
