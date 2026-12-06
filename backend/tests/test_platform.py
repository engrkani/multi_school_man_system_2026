from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

import pytest
from app.auth import security
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.assessment import GradeBand, GradingScale
from app.models.enums import RoleCode, RoleScope, SchoolStatus, SchoolType
from app.models.identity import AuditLog, RefreshToken, Role, User
from app.models.school import School, SchoolSetting
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
NEW_ADMIN_PASSWORD = "InitialAdminPassword1!"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/auth/me"
REFRESH_URL = "/api/v1/auth/refresh"
SCHOOLS_URL = "/api/v1/platform/schools"
USERS_URL = "/api/v1/platform/users"
TENANT_CONTEXT_URL = "/api/v1/tenant/context"
PASSWORD_CHANGE_URL = "/api/v1/auth/password"
TEMP_PASSWORD = "TemporaryPassword123!"


@dataclass(frozen=True)
class PlatformFixture:
    school_a: School
    school_b: School
    school_c: School
    admin_a: User
    admin_c: User
    platform_admin: User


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
def platform_data(db: Session) -> PlatformFixture:
    school_admin_role = Role(
        code=RoleCode.SCHOOL_ADMIN.value,
        name="School Administrator",
        scope=RoleScope.SCHOOL,
        is_system=True,
    )
    platform_role = Role(
        code=RoleCode.PLATFORM_SUPER_ADMIN.value,
        name="Platform Super Administrator",
        scope=RoleScope.PLATFORM,
        is_system=True,
    )
    school_a = School(
        name="Alpha Secondary School",
        code="ALPHA",
        email="alpha@example.com",
        school_type=SchoolType.COMBINED_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    school_b = School(
        name="Beta Secondary School",
        code="BETA",
        phone="08000000000",
        school_type=SchoolType.SENIOR_SECONDARY,
        status=SchoolStatus.PENDING,
    )
    school_c = School(
        name="Gamma Secondary School",
        code="GAMMA",
        school_type=SchoolType.JUNIOR_SECONDARY,
        status=SchoolStatus.SUSPENDED,
    )
    db.add_all([school_admin_role, platform_role, school_a, school_b, school_c])
    db.flush()

    password_hash = hash_password(PASSWORD)
    admin_a = User(
        school_id=school_a.id,
        role_id=school_admin_role.id,
        email="admin-a@alpha.example.com",
        password_hash=password_hash,
        first_name="Ada",
        last_name="Alpha",
        is_active=True,
    )
    admin_c = User(
        school_id=school_c.id,
        role_id=school_admin_role.id,
        email="admin-c@gamma.example.com",
        password_hash=password_hash,
        first_name="Chidi",
        last_name="Gamma",
        is_active=True,
    )
    platform_admin = User(
        school_id=None,
        role_id=platform_role.id,
        email="platform@edusphere.example.com",
        password_hash=password_hash,
        first_name="Platform",
        last_name="Admin",
        is_active=True,
    )
    db.add_all([admin_a, admin_c, platform_admin])
    db.commit()

    return PlatformFixture(
        school_a=school_a,
        school_b=school_b,
        school_c=school_c,
        admin_a=admin_a,
        admin_c=admin_c,
        platform_admin=platform_admin,
    )


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> dict[str, object]:
    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    payload = response.json()
    client.headers["Authorization"] = f"Bearer {payload['access_token']}"
    return payload


def _audit(db: Session, action: str) -> AuditLog:
    db.expire_all()
    audit = db.scalar(
        select(AuditLog).where(AuditLog.action == action).order_by(AuditLog.created_at.desc())
    )
    assert audit is not None
    return audit


def test_platform_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get(SCHOOLS_URL).status_code == 401
    assert client.post(SCHOOLS_URL, json={"name": "New School", "code": "NEW"}).status_code == 401


def test_school_users_cannot_access_platform_administration(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.admin_a.email)

    list_response = client.get(SCHOOLS_URL)
    create_response = client.post(
        SCHOOLS_URL,
        json={"name": "New School", "code": "NEW"},
    )
    get_response = client.get(f"{SCHOOLS_URL}/{platform_data.school_a.id}")
    suspend_response = client.post(f"{SCHOOLS_URL}/{platform_data.school_b.id}/suspend")
    admin_response = client.post(
        f"{SCHOOLS_URL}/{platform_data.school_b.id}/initial-admin",
        json={
            "email": "new-admin@beta.example.com",
            "password": NEW_ADMIN_PASSWORD,
            "first_name": "New",
            "last_name": "Admin",
        },
    )

    for response in (
        list_response,
        create_response,
        get_response,
        suspend_response,
        admin_response,
    ):
        assert response.status_code == 403


def test_platform_user_can_list_filter_and_get_schools(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.platform_admin.email)

    all_response = client.get(SCHOOLS_URL)
    pending_response = client.get(SCHOOLS_URL, params={"status": SchoolStatus.PENDING.value})
    detail_response = client.get(f"{SCHOOLS_URL}/{platform_data.school_b.id}")
    invalid_response = client.get(f"{SCHOOLS_URL}/not-a-uuid")
    missing_response = client.get(f"{SCHOOLS_URL}/00000000-0000-0000-0000-000000000099")

    assert all_response.status_code == 200
    assert len(all_response.json()) == 3
    assert pending_response.status_code == 200
    assert [school["code"] for school in pending_response.json()] == ["BETA"]
    assert detail_response.status_code == 200
    assert detail_response.json()["name"] == "Beta Secondary School"
    assert detail_response.json()["status"] == SchoolStatus.PENDING.value
    assert invalid_response.status_code == 400
    assert missing_response.status_code == 404


def test_platform_school_creation_normalizes_and_audits(
    client: TestClient,
    platform_data: PlatformFixture,
    db: Session,
) -> None:
    _login(client, platform_data.platform_admin.email)

    response = client.post(
        SCHOOLS_URL,
        json={
            "name": "  Delta Secondary School  ",
            "code": " delta-1 ",
            "email": "  INFO@DELTA.EXAMPLE.COM ",
            "state": "  Lagos ",
            "school_type": SchoolType.COMBINED_SECONDARY.value,
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["name"] == "Delta Secondary School"
    assert payload["code"] == "DELTA-1"
    assert payload["email"] == "info@delta.example.com"
    assert payload["state"] == "Lagos"
    assert payload["status"] == SchoolStatus.PENDING.value

    audit = _audit(db, "platform.school_created")
    assert audit.user_id == platform_data.platform_admin.id
    assert audit.school_id is not None
    assert str(audit.school_id) == payload["id"]
    assert audit.entity_type == "school"
    assert audit.details["code"] == "DELTA-1"
    assert audit.details["status"] == SchoolStatus.PENDING.value

    db.expire_all()
    settings = db.scalar(
        select(SchoolSetting).where(SchoolSetting.school_id == UUID(payload["id"]))
    )
    assert settings is not None
    assert settings.result_pass_mark == Decimal("40.00")
    assert settings.show_class_position is True
    assert settings.show_subject_position is False
    assert settings.show_attendance is True

    grading_scale = db.scalar(
        select(GradingScale).where(
            GradingScale.school_id == UUID(payload["id"]),
            GradingScale.is_default.is_(True),
        )
    )
    assert grading_scale is not None
    bands = db.scalars(
        select(GradeBand).where(GradeBand.grading_scale_id == grading_scale.id)
    ).all()
    assert sorted(band.grade for band in bands) == ["A", "B", "C", "D", "F"]


def test_platform_school_creation_rejects_duplicates_and_invalid_payloads(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.platform_admin.email)

    duplicate_response = client.post(
        SCHOOLS_URL,
        json={"name": "Alpha Duplicate", "code": "alpha"},
    )
    invalid_code_response = client.post(
        SCHOOLS_URL,
        json={"name": "Invalid Code School", "code": "bad code!"},
    )
    extra_field_response = client.post(
        SCHOOLS_URL,
        json={"name": "Status School", "code": "STATUS", "status": "active"},
    )

    assert duplicate_response.status_code == 409
    assert invalid_code_response.status_code == 422
    assert extra_field_response.status_code == 422


def test_platform_school_update_records_changed_fields(
    client: TestClient,
    platform_data: PlatformFixture,
    db: Session,
) -> None:
    _login(client, platform_data.platform_admin.email)
    school_url = f"{SCHOOLS_URL}/{platform_data.school_b.id}"

    response = client.patch(
        school_url,
        json={
            "name": "Beta Academy",
            "motto": "  Knowledge and Service  ",
            "email": "  OFFICE@BETA.EXAMPLE.COM ",
            "phone": "   ",
            "school_type": SchoolType.COMBINED_SECONDARY.value,
        },
    )
    null_name_response = client.patch(school_url, json={"name": None})
    immutable_code_response = client.patch(school_url, json={"code": "BETA2"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "Beta Academy"
    assert payload["motto"] == "Knowledge and Service"
    assert payload["email"] == "office@beta.example.com"
    assert payload["phone"] is None
    assert payload["school_type"] == SchoolType.COMBINED_SECONDARY.value
    assert payload["code"] == "BETA"
    assert null_name_response.status_code == 422
    assert immutable_code_response.status_code == 422

    audit = _audit(db, "platform.school_updated")
    assert audit.school_id == platform_data.school_b.id
    assert audit.user_id == platform_data.platform_admin.id
    assert audit.details["changed_fields"] == [
        "email",
        "motto",
        "name",
        "phone",
        "school_type",
    ]


def test_platform_school_update_noop_does_not_write_audit(
    client: TestClient,
    platform_data: PlatformFixture,
    db: Session,
) -> None:
    _login(client, platform_data.platform_admin.email)

    response = client.patch(
        f"{SCHOOLS_URL}/{platform_data.school_b.id}",
        json={"name": platform_data.school_b.name},
    )

    assert response.status_code == 200
    db.expire_all()
    assert db.scalar(select(AuditLog).where(AuditLog.action == "platform.school_updated")) is None


def test_platform_school_activation_transitions_are_audited(
    client: TestClient,
    platform_data: PlatformFixture,
    db: Session,
) -> None:
    _login(client, platform_data.platform_admin.email)
    school_url = f"{SCHOOLS_URL}/{platform_data.school_b.id}"

    activate_response = client.post(f"{school_url}/activate")
    activate_again_response = client.post(f"{school_url}/activate")
    activate_active_response = client.post(f"{SCHOOLS_URL}/{platform_data.school_a.id}/activate")
    reactivate_active_response = client.post(f"{school_url}/reactivate")

    assert activate_response.status_code == 200
    assert activate_response.json()["status"] == SchoolStatus.ACTIVE.value
    assert activate_again_response.status_code == 409
    assert activate_active_response.status_code == 409
    assert reactivate_active_response.status_code == 409

    audit = _audit(db, "platform.school_activated")
    assert audit.school_id == platform_data.school_b.id
    assert audit.details == {
        "previous_status": SchoolStatus.PENDING.value,
        "status": SchoolStatus.ACTIVE.value,
    }


def test_school_suspension_revokes_tokens_blocks_access_and_can_reactivate(
    client: TestClient,
    platform_data: PlatformFixture,
    db: Session,
) -> None:
    admin_login = _login(client, platform_data.admin_a.email)
    admin_access_token = admin_login["access_token"]
    admin_refresh_token = admin_login["refresh_token"]

    db.expire_all()
    admin_token_row = db.scalar(
        select(RefreshToken).where(RefreshToken.user_id == platform_data.admin_a.id)
    )
    assert admin_token_row is not None
    assert admin_token_row.revoked_at is None

    _login(client, platform_data.platform_admin.email)
    school_url = f"{SCHOOLS_URL}/{platform_data.school_a.id}"

    suspend_response = client.post(f"{school_url}/suspend")
    suspend_again_response = client.post(f"{school_url}/suspend")
    blocked_me_response = client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {admin_access_token}"},
    )
    blocked_refresh_response = client.post(
        REFRESH_URL,
        json={"refresh_token": admin_refresh_token},
    )

    assert suspend_response.status_code == 200
    assert suspend_response.json()["status"] == SchoolStatus.SUSPENDED.value
    assert suspend_again_response.status_code == 409
    assert blocked_me_response.status_code == 403
    assert blocked_refresh_response.status_code == 401

    db.expire_all()
    refreshed_token_row = db.get(RefreshToken, admin_token_row.id)
    assert refreshed_token_row is not None
    assert refreshed_token_row.revoked_at is not None

    suspend_audit = _audit(db, "platform.school_suspended")
    assert suspend_audit.school_id == platform_data.school_a.id
    assert suspend_audit.details["revoked_refresh_tokens"] == 1

    reactivate_response = client.post(f"{school_url}/reactivate")
    reactivate_again_response = client.post(f"{school_url}/reactivate")

    assert reactivate_response.status_code == 200
    assert reactivate_response.json()["status"] == SchoolStatus.ACTIVE.value
    assert reactivate_again_response.status_code == 409

    reactivate_audit = _audit(db, "platform.school_reactivated")
    assert reactivate_audit.school_id == platform_data.school_a.id
    assert reactivate_audit.details["previous_status"] == SchoolStatus.SUSPENDED.value

    login_after_reactivation = client.post(
        LOGIN_URL,
        json={"email": platform_data.admin_a.email, "password": PASSWORD},
    )
    old_refresh_after_reactivation = client.post(
        REFRESH_URL,
        json={"refresh_token": admin_refresh_token},
    )
    assert login_after_reactivation.status_code == 200
    assert old_refresh_after_reactivation.status_code == 401


def test_platform_school_reactivation_rejects_pending_and_pending_cannot_suspend(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.platform_admin.email)
    pending_url = f"{SCHOOLS_URL}/{platform_data.school_b.id}"
    suspended_url = f"{SCHOOLS_URL}/{platform_data.school_c.id}"

    pending_reactivate = client.post(f"{pending_url}/reactivate")
    pending_suspend = client.post(f"{pending_url}/suspend")
    suspended_reactivate = client.post(f"{suspended_url}/reactivate")

    assert pending_reactivate.status_code == 409
    assert pending_suspend.status_code == 409
    assert suspended_reactivate.status_code == 200
    assert suspended_reactivate.json()["status"] == SchoolStatus.ACTIVE.value


def test_platform_initial_admin_is_hashed_audited_and_can_log_in(
    client: TestClient,
    platform_data: PlatformFixture,
    db: Session,
) -> None:
    _login(client, platform_data.platform_admin.email)

    response = client.post(
        f"{SCHOOLS_URL}/{platform_data.school_b.id}/initial-admin",
        json={
            "email": "  New.Admin@Beta.Example.com ",
            "password": NEW_ADMIN_PASSWORD,
            "first_name": "  Ngozi ",
            "last_name": "  Beta ",
            "phone": " 08012345678 ",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["email"] == "new.admin@beta.example.com"
    assert payload["full_name"] == "Ngozi Beta"
    assert payload["is_active"] is True
    assert payload["role"]["code"] == RoleCode.SCHOOL_ADMIN.value
    assert payload["role"]["scope"] == RoleScope.SCHOOL.value
    assert payload["school"]["id"] == str(platform_data.school_b.id)
    assert NEW_ADMIN_PASSWORD not in response.text

    db.expire_all()
    user = db.scalar(select(User).where(User.email == "new.admin@beta.example.com"))
    assert user is not None
    password_valid, _ = security.verify_password(NEW_ADMIN_PASSWORD, user.password_hash)
    assert password_valid is True
    assert user.password_hash != NEW_ADMIN_PASSWORD

    audit = _audit(db, "platform.school_admin_created")
    assert audit.user_id == platform_data.platform_admin.id
    assert audit.school_id == platform_data.school_b.id
    assert audit.entity_type == "user"
    assert audit.entity_id == str(user.id)
    assert audit.details["email"] == "new.admin@beta.example.com"
    assert NEW_ADMIN_PASSWORD not in str(audit.details)

    login_response = client.post(
        LOGIN_URL,
        json={"email": "new.admin@beta.example.com", "password": NEW_ADMIN_PASSWORD},
    )
    assert login_response.status_code == 200

    context_response = client.get(
        TENANT_CONTEXT_URL,
        headers={"Authorization": f"Bearer {login_response.json()['access_token']}"},
    )
    assert context_response.status_code == 200
    assert context_response.json()["school"]["id"] == str(platform_data.school_b.id)


def test_platform_initial_admin_rejects_conflicts_validation_and_missing_school(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.platform_admin.email)
    beta_admin_url = f"{SCHOOLS_URL}/{platform_data.school_b.id}/initial-admin"

    existing_admin_response = client.post(
        f"{SCHOOLS_URL}/{platform_data.school_a.id}/initial-admin",
        json={
            "email": "another-admin@alpha.example.com",
            "password": NEW_ADMIN_PASSWORD,
            "first_name": "Another",
            "last_name": "Admin",
        },
    )
    duplicate_email_response = client.post(
        beta_admin_url,
        json={
            "email": platform_data.admin_a.email,
            "password": NEW_ADMIN_PASSWORD,
            "first_name": "Duplicate",
            "last_name": "Email",
        },
    )
    weak_password_response = client.post(
        beta_admin_url,
        json={
            "email": "weak@beta.example.com",
            "password": "short",
            "first_name": "Weak",
            "last_name": "Password",
        },
    )
    missing_school_response = client.post(
        f"{SCHOOLS_URL}/00000000-0000-0000-0000-000000000099/initial-admin",
        json={
            "email": "missing@beta.example.com",
            "password": NEW_ADMIN_PASSWORD,
            "first_name": "Missing",
            "last_name": "School",
        },
    )

    assert existing_admin_response.status_code == 409
    assert duplicate_email_response.status_code == 409
    assert weak_password_response.status_code == 422
    assert missing_school_response.status_code == 404


def test_platform_initial_admin_requires_configured_school_admin_role(
    client: TestClient,
    db: Session,
) -> None:
    platform_role = Role(
        code=RoleCode.PLATFORM_SUPER_ADMIN.value,
        name="Platform Super Administrator",
        scope=RoleScope.PLATFORM,
        is_system=True,
    )
    school = School(
        name="Roleless School",
        code="ROLELESS",
        school_type=SchoolType.COMBINED_SECONDARY,
        status=SchoolStatus.PENDING,
    )
    db.add_all([platform_role, school])
    db.flush()
    platform_admin = User(
        school_id=None,
        role_id=platform_role.id,
        email="platform-role-test@edusphere.example.com",
        password_hash=hash_password(PASSWORD),
        first_name="Platform",
        last_name="Tester",
        is_active=True,
    )
    db.add(platform_admin)
    db.commit()

    _login(client, platform_admin.email)
    response = client.post(
        f"{SCHOOLS_URL}/{school.id}/initial-admin",
        json={
            "email": "admin@roleless.example.com",
            "password": NEW_ADMIN_PASSWORD,
            "first_name": "Role",
            "last_name": "Tester",
        },
    )

    assert response.status_code == 503
    assert "role is not configured" in response.json()["detail"]
    assert db.scalar(select(func.count()).select_from(User).where(User.school_id == school.id)) == 0


def test_platform_user_can_select_school_header_without_losing_platform_access(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.platform_admin.email)

    response = client.get(
        SCHOOLS_URL,
        headers={TENANT_HEADER_NAME: str(platform_data.school_b.id)},
    )

    assert response.status_code == 200
    assert len(response.json()) == 3


def test_platform_can_list_users_with_identity_and_school(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.platform_admin.email)

    response = client.get(USERS_URL)

    assert response.status_code == 200
    payload = response.json()
    emails = {item["email"] for item in payload}
    assert platform_data.platform_admin.email in emails
    assert platform_data.admin_a.email in emails
    target = next(item for item in payload if item["email"] == platform_data.admin_a.email)
    assert target["full_name"] == "Ada Alpha"
    assert target["school"]["name"] == "Alpha Secondary School"
    assert target["role"]["code"] == RoleCode.SCHOOL_ADMIN.value
    assert target["is_active"] is True
    assert target["must_change_password"] is False
    payload_text = str(payload).lower()
    assert "temporary_password" not in payload_text
    assert "password_hash" not in payload_text
    assert "confirm_temporary_password" not in payload_text


def test_school_user_cannot_list_or_reset_platform_users(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.admin_a.email)

    list_response = client.get(USERS_URL)
    reset_response = client.post(
        f"{USERS_URL}/{platform_data.admin_c.id}/reset-password",
        json={
            "temporary_password": TEMP_PASSWORD,
            "confirm_temporary_password": TEMP_PASSWORD,
        },
    )

    assert list_response.status_code == 403
    assert reset_response.status_code == 403


def test_platform_can_reset_user_password_and_force_change_on_next_sign_in(
    client: TestClient,
    platform_data: PlatformFixture,
    db: Session,
) -> None:
    target_login = client.post(
        LOGIN_URL,
        json={"email": platform_data.admin_a.email, "password": PASSWORD},
    )
    assert target_login.status_code == 200
    target_access = target_login.json()["access_token"]
    target_refresh = target_login.json()["refresh_token"]

    _login(client, platform_data.platform_admin.email)
    response = client.post(
        f"{USERS_URL}/{platform_data.admin_a.id}/reset-password",
        json={
            "temporary_password": TEMP_PASSWORD,
            "confirm_temporary_password": TEMP_PASSWORD,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == str(platform_data.admin_a.id)
    assert payload["email"] == platform_data.admin_a.email
    assert payload["full_name"] == "Ada Alpha"
    assert payload["is_active"] is True
    assert payload["must_change_password"] is True
    assert payload["role"]["code"] == RoleCode.SCHOOL_ADMIN.value
    assert payload["school"]["id"] == str(platform_data.school_a.id)
    assert TEMP_PASSWORD not in response.text

    db.expire_all()
    target_user = db.get(User, platform_data.admin_a.id)
    assert target_user is not None
    assert target_user.must_change_password is True
    assert target_user.is_active is True
    assert target_user.role_id == platform_data.admin_a.role_id
    assert target_user.school_id == platform_data.school_a.id
    assert target_user.email == platform_data.admin_a.email
    assert target_user.first_name == "Ada"
    assert target_user.last_name == "Alpha"
    password_valid, _ = security.verify_password(TEMP_PASSWORD, target_user.password_hash)
    assert password_valid is True

    revoked = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == security.hash_refresh_token(target_refresh)
        )
    )
    assert revoked is not None
    assert revoked.revoked_at is not None

    allowed_me = client.get(ME_URL, headers={"Authorization": f"Bearer {target_access}"})
    blocked_context = client.get(
        TENANT_CONTEXT_URL, headers={"Authorization": f"Bearer {target_access}"}
    )
    blocked_refresh = client.post(REFRESH_URL, json={"refresh_token": target_refresh})
    assert allowed_me.status_code == 200
    assert allowed_me.json()["must_change_password"] is True
    assert blocked_context.status_code == 403
    assert blocked_context.json()["detail"] == "Password change required."
    assert blocked_refresh.status_code == 401

    audit = _audit(db, "platform.user_password_reset")
    assert audit.user_id == platform_data.platform_admin.id
    assert audit.entity_type == "user"
    assert audit.entity_id == str(platform_data.admin_a.id)
    assert audit.school_id == platform_data.school_a.id
    assert audit.details["target_user_id"] == str(platform_data.admin_a.id)
    assert audit.details["target_role_code"] == RoleCode.SCHOOL_ADMIN.value
    assert audit.details["target_is_active"] is True
    assert audit.details["revoked_sessions"] >= 1
    assert TEMP_PASSWORD not in str(audit.details)

    login_with_temp = client.post(
        LOGIN_URL,
        json={"email": platform_data.admin_a.email, "password": TEMP_PASSWORD},
    )
    assert login_with_temp.status_code == 200
    temp_payload = login_with_temp.json()
    assert temp_payload["user"]["must_change_password"] is True
    temp_access = temp_payload["access_token"]

    forced_me = client.get(ME_URL, headers={"Authorization": f"Bearer {temp_access}"})
    assert forced_me.status_code == 200
    assert forced_me.json()["must_change_password"] is True

    same_password = client.post(
        PASSWORD_CHANGE_URL,
        headers={"Authorization": f"Bearer {temp_access}"},
        json={"current_password": TEMP_PASSWORD, "new_password": TEMP_PASSWORD},
    )
    assert same_password.status_code == 400
    assert (
        same_password.json()["detail"]
        == "New password must be different from the current password."
    )

    new_password = "BrandNewPassword123!"
    changed = client.post(
        PASSWORD_CHANGE_URL,
        headers={"Authorization": f"Bearer {temp_access}"},
        json={"current_password": TEMP_PASSWORD, "new_password": new_password},
    )
    assert changed.status_code == 200
    assert changed.json()["user"]["must_change_password"] is False
    new_access = changed.json()["access_token"]

    context_after = client.get(
        TENANT_CONTEXT_URL, headers={"Authorization": f"Bearer {new_access}"}
    )
    assert context_after.status_code == 200

    old_temp_login = client.post(
        LOGIN_URL,
        json={"email": platform_data.admin_a.email, "password": TEMP_PASSWORD},
    )
    new_login = client.post(
        LOGIN_URL,
        json={"email": platform_data.admin_a.email, "password": new_password},
    )
    assert old_temp_login.status_code == 401
    assert new_login.status_code == 200

    change_audit = _audit(db, "auth.password_changed")
    assert change_audit.user_id == platform_data.admin_a.id


def test_platform_cannot_reset_own_password(
    client: TestClient,
    platform_data: PlatformFixture,
) -> None:
    _login(client, platform_data.platform_admin.email)

    response = client.post(
        f"{USERS_URL}/{platform_data.platform_admin.id}/reset-password",
        json={
            "temporary_password": TEMP_PASSWORD,
            "confirm_temporary_password": TEMP_PASSWORD,
        },
    )

    assert response.status_code == 400
    assert "own account" in response.json()["detail"].lower()


def test_platform_reset_password_validates_input_and_keeps_disabled_user_disabled(
    client: TestClient,
    platform_data: PlatformFixture,
    db: Session,
) -> None:
    _login(client, platform_data.platform_admin.email)
    platform_data.admin_c.is_active = False
    db.commit()

    mismatch = client.post(
        f"{USERS_URL}/{platform_data.admin_a.id}/reset-password",
        json={
            "temporary_password": TEMP_PASSWORD,
            "confirm_temporary_password": "DifferentPassword123!",
        },
    )
    short = client.post(
        f"{USERS_URL}/{platform_data.admin_a.id}/reset-password",
        json={"temporary_password": "short", "confirm_temporary_password": "short"},
    )
    invalid_id = client.post(
        f"{USERS_URL}/not-a-uuid/reset-password",
        json={
            "temporary_password": TEMP_PASSWORD,
            "confirm_temporary_password": TEMP_PASSWORD,
        },
    )
    missing = client.post(
        f"{USERS_URL}/00000000-0000-0000-0000-000000000099/reset-password",
        json={
            "temporary_password": TEMP_PASSWORD,
            "confirm_temporary_password": TEMP_PASSWORD,
        },
    )
    disabled = client.post(
        f"{USERS_URL}/{platform_data.admin_c.id}/reset-password",
        json={
            "temporary_password": TEMP_PASSWORD,
            "confirm_temporary_password": TEMP_PASSWORD,
        },
    )

    assert mismatch.status_code == 422
    assert short.status_code == 422
    assert invalid_id.status_code == 400
    assert missing.status_code == 404
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False
    assert disabled.json()["must_change_password"] is True

    login_disabled = client.post(
        LOGIN_URL,
        json={"email": platform_data.admin_c.email, "password": TEMP_PASSWORD},
    )
    assert login_disabled.status_code == 403
    assert login_disabled.json()["detail"] == "Account is inactive."
