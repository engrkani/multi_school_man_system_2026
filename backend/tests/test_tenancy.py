from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from app.auth.security import create_access_token, hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.enums import (
    Gender,
    RoleCode,
    RoleScope,
    SchoolStatus,
    SchoolType,
    StudentStatus,
)
from app.models.identity import AuditLog, Role, User
from app.models.people import Student
from app.models.school import School
from app.tenancy.context import TenantAccessScope, TenantContext
from app.tenancy.dependencies import TENANT_HEADER_NAME
from app.tenancy.queries import get_tenant_record, require_tenant_assignment, scoped_select
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
CONTEXT_URL = "/api/v1/tenant/context"
SCHOOL_URL = "/api/v1/tenant/school"


@dataclass(frozen=True)
class TenancyFixture:
    school_a: School
    school_b: School
    admin_a: User
    admin_b: User
    platform_admin: User
    no_school_admin: User
    student_a: Student
    student_b: Student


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
def tenancy(db: Session) -> TenancyFixture:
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
        school_type=SchoolType.COMBINED_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    school_b = School(
        name="Beta Secondary School",
        code="BETA",
        school_type=SchoolType.COMBINED_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    db.add_all([school_admin_role, platform_role, school_a, school_b])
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
    admin_b = User(
        school_id=school_b.id,
        role_id=school_admin_role.id,
        email="admin-b@beta.example.com",
        password_hash=password_hash,
        first_name="Bola",
        last_name="Beta",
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
    no_school_admin = User(
        school_id=None,
        role_id=school_admin_role.id,
        email="unassigned@edusphere.example.com",
        password_hash=password_hash,
        first_name="Unassigned",
        last_name="Admin",
        is_active=True,
    )
    db.add_all([admin_a, admin_b, platform_admin, no_school_admin])
    db.flush()

    student_a = Student(
        school_id=school_a.id,
        admission_number="ALPHA-001",
        first_name="Amina",
        last_name="Alpha",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    student_b = Student(
        school_id=school_b.id,
        admission_number="BETA-001",
        first_name="Binta",
        last_name="Beta",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    db.add_all([student_a, student_b])
    db.commit()

    return TenancyFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        admin_b=admin_b,
        platform_admin=platform_admin,
        no_school_admin=no_school_admin,
        student_a=student_a,
        student_b=student_b,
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


def _school_context(fixture: TenancyFixture) -> TenantContext:
    return TenantContext(
        user=fixture.admin_a,
        access_scope=TenantAccessScope.SCHOOL,
        school=fixture.school_a,
    )


def _platform_context(fixture: TenancyFixture) -> TenantContext:
    return TenantContext(
        user=fixture.platform_admin,
        access_scope=TenantAccessScope.PLATFORM,
        school=None,
    )


def test_school_user_context_is_locked_to_own_school(
    client: TestClient,
    tenancy: TenancyFixture,
) -> None:
    _login(client, tenancy.admin_a.email)

    implicit = client.get(CONTEXT_URL)
    explicit_same_school = client.get(
        CONTEXT_URL,
        headers={TENANT_HEADER_NAME: str(tenancy.school_a.id)},
    )

    assert implicit.status_code == 200
    assert implicit.json()["scope"] == TenantAccessScope.SCHOOL.value
    assert implicit.json()["school"]["id"] == str(tenancy.school_a.id)
    assert implicit.json()["selected_by_platform"] is False
    assert implicit.json()["has_principal"] is False
    assert explicit_same_school.status_code == 200
    assert explicit_same_school.json()["school"]["id"] == str(tenancy.school_a.id)


def test_school_user_cannot_select_another_school_and_attempt_is_audited(
    client: TestClient,
    tenancy: TenancyFixture,
    db: Session,
) -> None:
    _login(client, tenancy.admin_a.email)
    headers = {TENANT_HEADER_NAME: str(tenancy.school_b.id)}

    context_response = client.get(CONTEXT_URL, headers=headers)
    school_response = client.get(SCHOOL_URL, headers=headers)

    assert context_response.status_code == 403
    assert school_response.status_code == 403
    assert context_response.json()["detail"] == "Cross-school access is not allowed."
    assert str(tenancy.school_b.id) not in school_response.text

    audit_rows = db.scalars(select(AuditLog).where(AuditLog.action == "tenant.access_denied")).all()
    assert len(audit_rows) == 2
    for audit_row in audit_rows:
        assert audit_row.user_id == tenancy.admin_a.id
        assert audit_row.school_id == tenancy.school_a.id
        assert audit_row.details["reason"] == "school_scope_mismatch"
        assert audit_row.details["requested_school_id"] == str(tenancy.school_b.id)
        assert audit_row.details["active_school_id"] == str(tenancy.school_a.id)


def test_platform_user_without_selection_gets_platform_context(
    client: TestClient,
    tenancy: TenancyFixture,
) -> None:
    _login(client, tenancy.platform_admin.email)

    context_response = client.get(CONTEXT_URL)
    school_response = client.get(SCHOOL_URL)

    assert context_response.status_code == 200
    assert context_response.json()["scope"] == TenantAccessScope.PLATFORM.value
    assert context_response.json()["school"] is None
    assert context_response.json()["selected_by_platform"] is False
    assert school_response.status_code == 400
    assert "X-School-Id" in school_response.json()["detail"]


def test_platform_user_can_explicitly_select_a_school(
    client: TestClient,
    tenancy: TenancyFixture,
) -> None:
    _login(client, tenancy.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(tenancy.school_b.id)}

    context_response = client.get(CONTEXT_URL, headers=headers)
    school_response = client.get(SCHOOL_URL, headers=headers)

    assert context_response.status_code == 200
    assert context_response.json()["scope"] == TenantAccessScope.PLATFORM.value
    assert context_response.json()["school"]["id"] == str(tenancy.school_b.id)
    assert context_response.json()["school"]["code"] == "BETA"
    assert context_response.json()["selected_by_platform"] is True
    assert school_response.status_code == 200
    assert school_response.json()["id"] == str(tenancy.school_b.id)


def test_platform_user_school_not_found_is_rejected_and_audited(
    client: TestClient,
    tenancy: TenancyFixture,
    db: Session,
) -> None:
    _login(client, tenancy.platform_admin.email)
    missing_school_id = "00000000-0000-0000-0000-000000000099"

    response = client.get(
        CONTEXT_URL,
        headers={TENANT_HEADER_NAME: missing_school_id},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "School not found."

    audit_row = db.scalar(select(AuditLog).where(AuditLog.action == "tenant.access_denied"))
    assert audit_row is not None
    assert audit_row.user_id == tenancy.platform_admin.id
    assert audit_row.details["reason"] == "school_not_found"
    assert audit_row.details["requested_school_id"] == missing_school_id


def test_invalid_school_header_is_rejected(
    client: TestClient,
    tenancy: TenancyFixture,
) -> None:
    _login(client, tenancy.platform_admin.email)

    response = client.get(
        CONTEXT_URL,
        headers={TENANT_HEADER_NAME: "not-a-uuid"},
    )

    assert response.status_code == 400
    assert TENANT_HEADER_NAME in response.json()["detail"]


def test_school_role_without_school_is_rejected_for_login_and_access(
    client: TestClient,
    tenancy: TenancyFixture,
) -> None:
    login_response = client.post(
        LOGIN_URL,
        json={"email": tenancy.no_school_admin.email, "password": PASSWORD},
    )

    token, _ = create_access_token(tenancy.no_school_admin)
    token_response = client.get(
        CONTEXT_URL,
        headers={"Authorization": f"Bearer {token}"},
    )

    assert login_response.status_code == 403
    assert login_response.json()["detail"] == "No school is assigned to this account."
    assert token_response.status_code == 403
    assert token_response.json()["detail"] == "No school is assigned to this account."


def test_tenant_scoped_select_returns_only_current_school_records(
    tenancy: TenancyFixture,
    db: Session,
) -> None:
    context = _school_context(tenancy)

    students = db.scalars(scoped_select(Student, context)).all()

    assert [student.id for student in students] == [tenancy.student_a.id]
    assert tenancy.student_b.id not in {student.id for student in students}


def test_tenant_record_lookup_hides_other_school_records(
    tenancy: TenancyFixture,
    db: Session,
) -> None:
    context = _school_context(tenancy)

    own_record = get_tenant_record(db, Student, tenancy.student_a.id, context)

    assert own_record.id == tenancy.student_a.id

    with pytest.raises(HTTPException) as exc_info:
        get_tenant_record(db, Student, tenancy.student_b.id, context)

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Resource not found."


def test_tenant_assignment_guard_rejects_cross_school_and_missing_context(
    tenancy: TenancyFixture,
) -> None:
    context = _school_context(tenancy)
    platform_context = _platform_context(tenancy)

    require_tenant_assignment(context, tenancy.school_a.id)

    with pytest.raises(HTTPException) as cross_school:
        require_tenant_assignment(context, tenancy.school_b.id)
    with pytest.raises(HTTPException) as missing_school:
        require_tenant_assignment(platform_context, tenancy.school_b.id)

    assert cross_school.value.status_code == 403
    assert missing_school.value.status_code == 400


def test_tenant_query_helpers_reject_unscoped_models_and_contexts(
    tenancy: TenancyFixture,
) -> None:
    with pytest.raises(TypeError, match="school_id"):
        scoped_select(School, _school_context(tenancy))

    with pytest.raises(ValueError, match="school context"):
        scoped_select(Student, _platform_context(tenancy))


def test_tenant_endpoints_require_authentication(client: TestClient) -> None:
    context_response = client.get(CONTEXT_URL)
    school_response = client.get(SCHOOL_URL)

    assert context_response.status_code == 401
    assert school_response.status_code == 401


def test_cors_allows_tenant_selection_header(client: TestClient) -> None:
    response = client.options(
        CONTEXT_URL,
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,x-school-id",
        },
    )

    assert response.status_code == 200
    assert "x-school-id" in response.headers["access-control-allow-headers"].lower()
