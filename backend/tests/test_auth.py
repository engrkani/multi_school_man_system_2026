from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from app.auth.cookies import REFRESH_TOKEN_COOKIE_NAME
from app.auth.dependencies import require_roles
from app.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
)
from app.core.config import get_settings
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.enums import RoleCode, RoleScope, SchoolStatus, SchoolType
from app.models.identity import AuditLog, RefreshToken, Role, User
from app.models.school import School
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/auth/me"
PASSWORD_CHANGE_URL = "/api/v1/auth/password"
NEW_PASSWORD = "NewCorrectHorseBatteryStaple1!"


@dataclass(frozen=True)
class AuthContext:
    school: School
    admin: User
    teacher: User


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    enable_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)

    with Session(engine, expire_on_commit=False) as session:
        yield session

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def auth_context(db: Session) -> AuthContext:
    admin_role = Role(
        code=RoleCode.SCHOOL_ADMIN.value,
        name="School Administrator",
        scope=RoleScope.SCHOOL,
        is_system=True,
    )
    teacher_role = Role(
        code=RoleCode.TEACHER.value,
        name="Teacher",
        scope=RoleScope.SCHOOL,
        is_system=True,
    )
    school = School(
        name="Alpha Secondary School",
        code="ALPHA",
        school_type=SchoolType.COMBINED_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    db.add_all([admin_role, teacher_role, school])
    db.flush()

    password_hash = hash_password(PASSWORD)
    admin = User(
        school_id=school.id,
        role_id=admin_role.id,
        email="admin@alpha.example.com",
        password_hash=password_hash,
        first_name="Ada",
        last_name="Admin",
        is_active=True,
    )
    teacher = User(
        school_id=school.id,
        role_id=teacher_role.id,
        email="teacher@alpha.example.com",
        password_hash=password_hash,
        first_name="John",
        last_name="Teacher",
        is_active=True,
    )
    db.add_all([admin, teacher])
    db.commit()

    return AuthContext(school=school, admin=admin, teacher=teacher)


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_login_returns_tokens_profile_and_secure_cookie(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    response = client.post(
        LOGIN_URL,
        json={"email": "ADMIN@alpha.example.com", "password": PASSWORD},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert payload["expires_in"] > 0
    assert payload["access_token"]
    assert payload["refresh_token"]
    assert payload["user"]["email"] == "admin@alpha.example.com"
    assert payload["user"]["full_name"] == "Ada Admin"
    assert payload["user"]["role"]["code"] == RoleCode.SCHOOL_ADMIN.value
    assert payload["user"]["school"]["id"] == str(auth_context.school.id)
    assert payload["user"]["last_login_at"] is not None
    assert "password_hash" not in payload["user"]

    set_cookie = response.headers["set-cookie"].lower()
    assert REFRESH_TOKEN_COOKIE_NAME in set_cookie
    assert "httponly" in set_cookie
    assert "path=/api/v1/auth" in set_cookie
    assert "samesite=lax" in set_cookie
    assert client.cookies.get(REFRESH_TOKEN_COOKIE_NAME) == payload["refresh_token"]

    stored_token = db.scalar(select(RefreshToken))
    assert stored_token is not None
    assert stored_token.token_hash == hash_refresh_token(payload["refresh_token"])
    assert stored_token.token_hash != payload["refresh_token"]

    audit_log = db.scalar(select(AuditLog).where(AuditLog.action == "auth.login"))
    assert audit_log is not None
    assert audit_log.user_id == auth_context.admin.id
    assert auth_context.admin.last_login_at is not None


def test_login_rejects_invalid_credentials_without_account_disclosure(
    client: TestClient,
    auth_context: AuthContext,
) -> None:
    wrong_password = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": "wrong-password"},
    )
    unknown_email = client.post(
        LOGIN_URL,
        json={"email": "missing@alpha.example.com", "password": PASSWORD},
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json()["detail"] == unknown_email.json()["detail"]
    assert wrong_password.headers["www-authenticate"] == "Bearer"


def test_inactive_user_cannot_log_in(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    auth_context.admin.is_active = False
    db.commit()

    response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Account is inactive."


def test_suspended_school_blocks_login_existing_access_and_refresh(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    payload = login_response.json()

    auth_context.school.status = SchoolStatus.SUSPENDED
    db.commit()

    login_again = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    me_response = client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )
    refresh_response = client.post(
        REFRESH_URL,
        json={"refresh_token": payload["refresh_token"]},
    )

    assert login_again.status_code == 403
    assert me_response.status_code == 403
    assert refresh_response.status_code == 403

    stored_token = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(payload["refresh_token"])
        )
    )
    assert stored_token is not None
    assert stored_token.revoked_at is not None


def test_me_requires_a_valid_unexpired_access_token(
    client: TestClient,
    auth_context: AuthContext,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing = client.get(ME_URL)
    invalid = client.get(
        ME_URL,
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    settings = get_settings()
    monkeypatch.setattr(settings, "access_token_expire_minutes", -1)
    expired_token, _ = create_access_token(auth_context.admin)
    expired = client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {expired_token}"},
    )

    assert missing.status_code == 401
    assert invalid.status_code == 401
    assert expired.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"
    assert invalid.headers["www-authenticate"] == "Bearer"
    assert expired.headers["www-authenticate"] == "Bearer"


def test_me_returns_the_authenticated_user(
    client: TestClient,
    auth_context: AuthContext,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    access_token = login_response.json()["access_token"]

    response = client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(auth_context.admin.id)
    assert response.json()["role"]["code"] == RoleCode.SCHOOL_ADMIN.value
    assert response.json()["school"]["code"] == "ALPHA"


def test_access_token_contains_trusted_identity_claims(
    auth_context: AuthContext,
) -> None:
    token, expires_in = create_access_token(auth_context.admin)
    payload = decode_access_token(token)

    assert expires_in > 0
    assert payload.user_id == auth_context.admin.id
    assert payload.role_code == RoleCode.SCHOOL_ADMIN.value
    assert payload.role_scope == RoleScope.SCHOOL.value
    assert payload.school_id == auth_context.school.id
    assert payload.jti


def test_refresh_rotates_tokens_and_rejects_reuse(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    original_refresh_token = login_response.json()["refresh_token"]

    refresh_response = client.post(
        REFRESH_URL,
        json={"refresh_token": original_refresh_token},
    )
    rotated_refresh_token = refresh_response.json()["refresh_token"]

    assert refresh_response.status_code == 200
    assert rotated_refresh_token != original_refresh_token

    original_record = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(original_refresh_token)
        )
    )
    rotated_record = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(rotated_refresh_token)
        )
    )
    assert original_record is not None
    assert original_record.revoked_at is not None
    assert rotated_record is not None
    assert rotated_record.revoked_at is None

    reuse_response = client.post(
        REFRESH_URL,
        json={"refresh_token": original_refresh_token},
    )
    assert reuse_response.status_code == 401


def test_refresh_supports_cookie_only_requests_and_rotates_cookie(
    client: TestClient,
    auth_context: AuthContext,
) -> None:
    client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    first_cookie = client.cookies.get(REFRESH_TOKEN_COOKIE_NAME)

    response = client.post(REFRESH_URL)
    second_cookie = client.cookies.get(REFRESH_TOKEN_COOKIE_NAME)

    assert response.status_code == 200
    assert first_cookie
    assert second_cookie
    assert second_cookie != first_cookie
    assert response.json()["refresh_token"] == second_cookie


def test_refresh_rejects_unknown_and_expired_tokens(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    unknown = client.post(
        REFRESH_URL,
        json={"refresh_token": "unknown-refresh-token"},
    )

    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    raw_refresh_token = login_response.json()["refresh_token"]
    stored_token = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_refresh_token))
    )
    assert stored_token is not None

    stored_token.created_at = datetime(2020, 1, 1, tzinfo=UTC)
    stored_token.expires_at = datetime(2020, 1, 2, tzinfo=UTC)
    db.commit()

    expired = client.post(
        REFRESH_URL,
        json={"refresh_token": raw_refresh_token},
    )

    assert unknown.status_code == 401
    assert expired.status_code == 401


def test_logout_revokes_refresh_token_and_clears_cookie(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    raw_refresh_token = login_response.json()["refresh_token"]

    response = client.post(
        LOGOUT_URL,
        json={"refresh_token": raw_refresh_token},
    )

    assert response.status_code == 204
    assert client.cookies.get(REFRESH_TOKEN_COOKIE_NAME) is None
    assert "max-age=0" in response.headers["set-cookie"].lower()

    stored_token = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_refresh_token))
    )
    assert stored_token is not None
    assert stored_token.revoked_at is not None

    refresh_response = client.post(
        REFRESH_URL,
        json={"refresh_token": raw_refresh_token},
    )
    idempotent_logout = client.post(
        LOGOUT_URL,
        json={"refresh_token": raw_refresh_token},
    )

    assert refresh_response.status_code == 401
    assert idempotent_logout.status_code == 204


def test_deactivated_user_loses_access_and_cannot_refresh(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    payload = login_response.json()

    auth_context.admin.is_active = False
    db.commit()

    me_response = client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )
    refresh_response = client.post(
        REFRESH_URL,
        json={"refresh_token": payload["refresh_token"]},
    )

    assert me_response.status_code == 403
    assert refresh_response.status_code == 403

    stored_token = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(payload["refresh_token"])
        )
    )
    assert stored_token is not None
    assert stored_token.revoked_at is not None


def test_role_dependency_allows_and_denies_roles(auth_context: AuthContext) -> None:
    administrator_only = require_roles(RoleCode.SCHOOL_ADMIN)

    assert administrator_only(current_user=auth_context.admin) is auth_context.admin

    with pytest.raises(HTTPException) as exc_info:
        administrator_only(current_user=auth_context.teacher)

    assert exc_info.value.status_code == 403
    assert exc_info.value.detail == "You do not have permission to perform this action."


def test_deleting_user_cascades_refresh_tokens_and_invalidates_access(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    payload = login_response.json()

    db.delete(auth_context.admin)
    db.commit()

    stored_token = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(payload["refresh_token"])
        )
    )
    me_response = client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )

    assert stored_token is None
    assert me_response.status_code == 401


def test_change_password_rotates_sessions_revokes_refresh_tokens_and_audits(
    client: TestClient,
    auth_context: AuthContext,
    db: Session,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    payload = login_response.json()
    old_refresh = payload["refresh_token"]

    other_session = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    other_refresh = other_session.json()["refresh_token"]

    response = client.post(
        PASSWORD_CHANGE_URL,
        headers={"Authorization": f"Bearer {payload['access_token']}"},
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == auth_context.admin.email
    assert body["refresh_token"] != old_refresh
    assert client.cookies.get(REFRESH_TOKEN_COOKIE_NAME) == body["refresh_token"]

    db.expire_all()
    old_record = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(old_refresh)
        )
    )
    other_record = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(other_refresh)
        )
    )
    new_record = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_refresh_token(body["refresh_token"])
        )
    )
    assert old_record is not None and old_record.revoked_at is not None
    assert other_record is not None and other_record.revoked_at is not None
    assert new_record is not None and new_record.revoked_at is None

    me_response = client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert me_response.status_code == 200

    old_login = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    new_login = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": NEW_PASSWORD},
    )
    assert old_login.status_code == 401
    assert new_login.status_code == 200

    audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == "auth.password_changed",
            AuditLog.user_id == auth_context.admin.id,
        )
    )
    assert audit is not None
    assert audit.details == {"method": "password"}
    assert audit.entity_type == "user"
    assert audit.entity_id == str(auth_context.admin.id)


def test_change_password_rejects_incorrect_current_password(
    client: TestClient,
    auth_context: AuthContext,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    token = login_response.json()["access_token"]

    response = client.post(
        PASSWORD_CHANGE_URL,
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "WrongPassword123!", "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Current password is incorrect."

    old_login = client.post(
        LOGIN_URL,
        json={"email": auth_context.admin.email, "password": PASSWORD},
    )
    assert old_login.status_code == 200


def test_change_password_requires_authentication(client: TestClient) -> None:
    response = client.post(
        PASSWORD_CHANGE_URL,
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 401
