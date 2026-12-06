from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.enums import Gender, RoleCode, RoleScope, SchoolStatus, SchoolType
from app.models.identity import AuditLog, Role, User
from app.models.people import Teacher
from app.models.school import School
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
TEACHERS_URL = "/api/v1/teachers"


@dataclass(frozen=True)
class TeacherFixture:
    school_a: School
    school_b: School
    admin_a: User
    teacher_a: User
    principal_a: User
    accountant_a: User
    parent_a: User
    candidate_a: User
    admin_b: User
    teacher_b: User
    platform_admin: User
    teacher_profile_a: Teacher
    teacher_profile_unlinked: Teacher
    teacher_profile_b: Teacher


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
def teacher_data(db: Session) -> TeacherFixture:
    roles = {
        code: Role(
            code=code.value,
            name=code.value.replace("_", " ").title(),
            scope=RoleScope.PLATFORM if code is RoleCode.PLATFORM_SUPER_ADMIN else RoleScope.SCHOOL,
            is_system=True,
        )
        for code in (
            RoleCode.SCHOOL_ADMIN,
            RoleCode.TEACHER,
            RoleCode.PRINCIPAL,
            RoleCode.ACCOUNTANT,
            RoleCode.PARENT,
            RoleCode.PLATFORM_SUPER_ADMIN,
        )
    }
    school_a = School(
        name="Alpha Secondary School",
        code="ALPHA",
        school_type=SchoolType.COMBINED_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    school_b = School(
        name="Beta Secondary School",
        code="BETA",
        school_type=SchoolType.SENIOR_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    db.add_all([*roles.values(), school_a, school_b])
    db.flush()

    password_hash = hash_password(PASSWORD)

    def make_user(
        *,
        school_id: object,
        role: Role,
        email: str,
        first_name: str,
        last_name: str,
    ) -> User:
        return User(
            school_id=school_id,
            role_id=role.id,
            email=email,
            password_hash=password_hash,
            first_name=first_name,
            last_name=last_name,
            is_active=True,
        )

    admin_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-a@alpha.example.com",
        first_name="Ada",
        last_name="Admin",
    )
    teacher_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-a@alpha.example.com",
        first_name="Ada",
        last_name="Okafor",
    )
    principal_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.PRINCIPAL],
        email="principal-a@alpha.example.com",
        first_name="Precious",
        last_name="Principal",
    )
    accountant_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.ACCOUNTANT],
        email="accountant-a@alpha.example.com",
        first_name="Amina",
        last_name="Accountant",
    )
    parent_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.PARENT],
        email="parent-a@alpha.example.com",
        first_name="Paul",
        last_name="Parent",
    )
    candidate_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="candidate-a@alpha.example.com",
        first_name="Cynthia",
        last_name="Candidate",
    )
    admin_b = make_user(
        school_id=school_b.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-b@beta.example.com",
        first_name="Bola",
        last_name="Admin",
    )
    teacher_b = make_user(
        school_id=school_b.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-b@beta.example.com",
        first_name="Grace",
        last_name="Beta",
    )
    platform_admin = make_user(
        school_id=None,
        role=roles[RoleCode.PLATFORM_SUPER_ADMIN],
        email="platform@edusphere.example.com",
        first_name="Platform",
        last_name="Admin",
    )
    db.add_all(
        [
            admin_a,
            teacher_a,
            principal_a,
            accountant_a,
            parent_a,
            candidate_a,
            admin_b,
            teacher_b,
            platform_admin,
        ]
    )
    db.flush()

    teacher_profile_a = Teacher(
        school_id=school_a.id,
        user_id=teacher_a.id,
        staff_number="TCH-001",
        first_name="Ada",
        last_name="Okafor",
        email="ada.okafor@alpha.example.com",
        phone="08010000001",
        gender=Gender.FEMALE,
        date_of_birth=date(1990, 1, 15),
        address="1 Alpha Road",
        qualification="B.Sc Education",
        employment_date=date(2020, 9, 1),
        is_active=True,
    )
    teacher_profile_unlinked = Teacher(
        school_id=school_a.id,
        user_id=None,
        staff_number="TCH-002",
        first_name="Bola",
        last_name="Adeyemi",
        email="bola.adeyemi@alpha.example.com",
        phone="08010000002",
        gender=Gender.MALE,
        date_of_birth=date(1988, 6, 20),
        address="2 Alpha Road",
        qualification="M.Ed",
        employment_date=date(2019, 9, 1),
        is_active=True,
    )
    teacher_profile_b = Teacher(
        school_id=school_b.id,
        user_id=teacher_b.id,
        staff_number="TCH-001",
        first_name="Grace",
        last_name="Beta",
        email="grace.beta@beta.example.com",
        phone=None,
        gender=Gender.FEMALE,
        date_of_birth=None,
        address=None,
        qualification=None,
        employment_date=None,
        is_active=True,
    )
    db.add_all([teacher_profile_a, teacher_profile_unlinked, teacher_profile_b])
    db.commit()

    return TeacherFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        teacher_a=teacher_a,
        principal_a=principal_a,
        accountant_a=accountant_a,
        parent_a=parent_a,
        candidate_a=candidate_a,
        admin_b=admin_b,
        teacher_b=teacher_b,
        platform_admin=platform_admin,
        teacher_profile_a=teacher_profile_a,
        teacher_profile_unlinked=teacher_profile_unlinked,
        teacher_profile_b=teacher_profile_b,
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


def _teacher_url(teacher_id: object) -> str:
    return f"{TEACHERS_URL}/{teacher_id}"


def _audit_count(db: Session, action: str) -> int:
    return int(
        db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == action)) or 0
    )


def _audit(db: Session, action: str) -> AuditLog | None:
    return db.scalar(select(AuditLog).where(AuditLog.action == action))


def test_teachers_require_authentication(
    client: TestClient,
    teacher_data: TeacherFixture,
) -> None:
    assert client.get(TEACHERS_URL).status_code == 401
    assert client.get(_teacher_url(teacher_data.teacher_profile_a.id)).status_code == 401
    assert (
        client.post(
            TEACHERS_URL,
            json={
                "staff_number": "TCH-003",
                "first_name": "New",
                "last_name": "Teacher",
                "gender": "male",
            },
        ).status_code
        == 401
    )


def test_teacher_read_roles_and_write_role_separation(
    client: TestClient,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.teacher_a.email)
    assert client.get(TEACHERS_URL).status_code == 200
    assert client.get(_teacher_url(teacher_data.teacher_profile_a.id)).status_code == 200
    assert (
        client.post(
            TEACHERS_URL,
            json={
                "staff_number": "TCH-003",
                "first_name": "New",
                "last_name": "Teacher",
                "gender": "male",
            },
        ).status_code
        == 403
    )
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"first_name": "Changed"},
        ).status_code
        == 403
    )

    _login(client, teacher_data.principal_a.email)
    assert client.get(TEACHERS_URL).status_code == 200

    _login(client, teacher_data.accountant_a.email)
    assert client.get(TEACHERS_URL).status_code == 200

    _login(client, teacher_data.parent_a.email)
    assert client.get(TEACHERS_URL).status_code == 403
    assert client.get(_teacher_url(teacher_data.teacher_profile_a.id)).status_code == 403

    _login(client, teacher_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(teacher_data.school_a.id)}
    assert client.get(TEACHERS_URL, headers=headers).status_code == 403
    assert (
        client.post(
            TEACHERS_URL,
            headers=headers,
            json={
                "staff_number": "TCH-003",
                "first_name": "New",
                "last_name": "Teacher",
                "gender": "male",
            },
        ).status_code
        == 403
    )


def test_teachers_are_tenant_scoped_and_ordered(
    client: TestClient,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)

    response = client.get(TEACHERS_URL)
    assert response.status_code == 200
    payload = response.json()
    assert [item["staff_number"] for item in payload] == ["TCH-002", "TCH-001"]
    assert {item["school_id"] for item in payload if "school_id" in item} == set()

    assert (
        client.get(
            TEACHERS_URL,
            headers={TENANT_HEADER_NAME: str(teacher_data.school_b.id)},
        ).status_code
        == 403
    )
    assert client.get(_teacher_url(teacher_data.teacher_profile_b.id)).status_code == 404
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_b.id),
            json={"first_name": "Hidden"},
        ).status_code
        == 404
    )

    _login(client, teacher_data.admin_b.email)
    response = client.get(TEACHERS_URL)
    assert response.status_code == 200
    assert [item["staff_number"] for item in response.json()] == ["TCH-001"]

    response = client.post(
        TEACHERS_URL,
        json={
            "staff_number": "TCH-010",
            "first_name": "Cross",
            "last_name": "School Email",
            "email": "ada.okafor@alpha.example.com",
            "gender": "other",
        },
    )
    assert response.status_code == 201
    assert response.json()["email"] == "ada.okafor@alpha.example.com"


def test_create_teacher_normalizes_fields_and_writes_audit(
    client: TestClient,
    db: Session,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)

    response = client.post(
        TEACHERS_URL,
        json={
            "staff_number": "  TCH-003  ",
            "first_name": "  Chidi  ",
            "last_name": "  Nwosu  ",
            "email": "  Chidi.Nwosu@Alpha.Example.com  ",
            "phone": "   ",
            "gender": "male",
            "date_of_birth": "1992-03-10",
            "address": "3 Alpha Road",
            "qualification": "B.A. English",
            "employment_date": "2022-01-10",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["user_id"] is None
    assert payload["staff_number"] == "TCH-003"
    assert payload["first_name"] == "Chidi"
    assert payload["last_name"] == "Nwosu"
    assert payload["email"] == "chidi.nwosu@alpha.example.com"
    assert payload["phone"] is None
    assert payload["gender"] == "male"
    assert payload["date_of_birth"] == "1992-03-10"
    assert payload["employment_date"] == "2022-01-10"
    assert payload["is_active"] is True
    assert "school_id" not in payload

    audit = _audit(db, "school.teacher_created")
    assert audit is not None
    assert audit.entity_type == "teacher"
    assert audit.entity_id == payload["id"]
    assert audit.details["staff_number"] == "TCH-003"
    assert "email" not in audit.details


def test_create_teacher_rejects_duplicates_and_invalid_payloads(
    client: TestClient,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)

    assert (
        client.post(
            TEACHERS_URL,
            json={
                "staff_number": "TCH-001",
                "first_name": "Duplicate",
                "last_name": "Staff",
                "gender": "female",
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            TEACHERS_URL,
            json={
                "staff_number": "TCH-004",
                "first_name": "Duplicate",
                "last_name": "Email",
                "email": " ADA.OKAFOR@ALPHA.EXAMPLE.COM ",
                "gender": "female",
            },
        ).status_code
        == 409
    )

    invalid_payloads = [
        {
            "staff_number": "",
            "first_name": "Blank",
            "last_name": "Staff",
            "gender": "male",
        },
        {
            "staff_number": "TCH-004",
            "first_name": "   ",
            "last_name": "Teacher",
            "gender": "male",
        },
        {
            "staff_number": "TCH-004",
            "first_name": "Invalid",
            "last_name": "Gender",
            "gender": "unknown",
        },
        {
            "staff_number": "TCH-004",
            "first_name": "Invalid",
            "last_name": "Email",
            "email": "not-an-email",
            "gender": "male",
        },
        {
            "staff_number": "TCH-004",
            "first_name": "Invalid",
            "last_name": "Date",
            "gender": "male",
            "date_of_birth": "not-a-date",
        },
        {
            "staff_number": "TCH-004",
            "first_name": "Unknown",
            "last_name": "Field",
            "gender": "male",
            "school_id": str(teacher_data.school_b.id),
        },
    ]
    for payload in invalid_payloads:
        assert client.post(TEACHERS_URL, json=payload).status_code == 422


def test_create_teacher_validates_linked_user_account(
    client: TestClient,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)
    payload = {
        "user_id": str(teacher_data.candidate_a.id),
        "staff_number": "TCH-005",
        "first_name": "Linked",
        "last_name": "Teacher",
        "gender": "female",
    }

    response = client.post(TEACHERS_URL, json=payload)
    assert response.status_code == 201
    assert response.json()["user_id"] == str(teacher_data.candidate_a.id)

    duplicate_link = {
        **payload,
        "staff_number": "TCH-006",
        "user_id": str(teacher_data.candidate_a.id),
    }
    assert client.post(TEACHERS_URL, json=duplicate_link).status_code == 409

    non_teacher = {
        **payload,
        "staff_number": "TCH-007",
        "user_id": str(teacher_data.admin_a.id),
    }
    assert client.post(TEACHERS_URL, json=non_teacher).status_code == 409

    cross_school = {
        **payload,
        "staff_number": "TCH-008",
        "user_id": str(teacher_data.teacher_b.id),
    }
    assert client.post(TEACHERS_URL, json=cross_school).status_code == 404

    missing_user = {
        **payload,
        "staff_number": "TCH-009",
        "user_id": "00000000-0000-0000-0000-000000000000",
    }
    assert client.post(TEACHERS_URL, json=missing_user).status_code == 404


def test_update_teacher_normalizes_noop_and_clears_optional_fields(
    client: TestClient,
    db: Session,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)

    response = client.patch(
        _teacher_url(teacher_data.teacher_profile_unlinked.id),
        json={
            "staff_number": " TCH-020 ",
            "first_name": " Bolaji ",
            "email": "",
            "phone": "",
            "gender": "female",
            "address": "",
            "qualification": "",
            "employment_date": "2021-01-10",
            "is_active": False,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["staff_number"] == "TCH-020"
    assert payload["first_name"] == "Bolaji"
    assert payload["email"] is None
    assert payload["phone"] is None
    assert payload["address"] is None
    assert payload["qualification"] is None
    assert payload["employment_date"] == "2021-01-10"
    assert payload["gender"] == "female"
    assert payload["is_active"] is False

    audit = _audit(db, "school.teacher_updated")
    assert audit is not None
    assert set(audit.details["changed_fields"]) == {
        "address",
        "email",
        "employment_date",
        "first_name",
        "gender",
        "is_active",
        "phone",
        "qualification",
        "staff_number",
    }

    count = _audit_count(db, "school.teacher_updated")
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"first_name": "Bolaji", "staff_number": "TCH-020"},
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.teacher_updated") == count

    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"staff_number": "TCH-001"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"email": "ada.okafor@alpha.example.com"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"first_name": None},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"gender": None},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"unknown_field": "value"},
        ).status_code
        == 422
    )


def test_update_teacher_manages_user_link(
    client: TestClient,
    db: Session,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)

    response = client.patch(
        _teacher_url(teacher_data.teacher_profile_unlinked.id),
        json={"user_id": str(teacher_data.candidate_a.id)},
    )
    assert response.status_code == 200
    assert response.json()["user_id"] == str(teacher_data.candidate_a.id)

    count = _audit_count(db, "school.teacher_updated")
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"user_id": str(teacher_data.candidate_a.id)},
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.teacher_updated") == count

    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"user_id": str(teacher_data.admin_a.id)},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"user_id": str(teacher_data.teacher_b.id)},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            _teacher_url(teacher_data.teacher_profile_unlinked.id),
            json={"user_id": str(teacher_data.teacher_a.id)},
        ).status_code
        == 409
    )

    response = client.patch(
        _teacher_url(teacher_data.teacher_profile_unlinked.id),
        json={"user_id": None},
    )
    assert response.status_code == 200
    assert response.json()["user_id"] is None

    response = client.patch(
        _teacher_url(teacher_data.teacher_profile_a.id),
        json={"user_id": None},
    )
    assert response.status_code == 200
    assert response.json()["user_id"] is None

    response = client.patch(
        _teacher_url(teacher_data.teacher_profile_unlinked.id),
        json={"user_id": str(teacher_data.teacher_a.id)},
    )
    assert response.status_code == 200
    assert response.json()["user_id"] == str(teacher_data.teacher_a.id)


def _teacher_account_url(teacher_id: object) -> str:
    return f"{TEACHERS_URL}/{teacher_id}/account"


def test_provision_teacher_account_creates_login_and_enables_teacher_access(
    client: TestClient,
    db: Session,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)
    response = client.post(
        _teacher_account_url(teacher_data.teacher_profile_unlinked.id),
        json={"email": "new.teacher.login@alpha.example.com", "password": PASSWORD},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["user_id"] is not None
    assert payload["linked_account"]["email"] == "new.teacher.login@alpha.example.com"
    assert payload["linked_account"]["is_active"] is True

    user = db.scalar(
        select(User).options().where(User.email == "new.teacher.login@alpha.example.com")
    )
    assert user is not None
    assert user.school_id == teacher_data.school_a.id
    role = db.get(Role, user.role_id)
    assert role is not None and role.code == RoleCode.TEACHER.value

    audit = _audit(db, "school.teacher_account_created")
    assert audit is not None
    assert audit.details["teacher_id"] == str(teacher_data.teacher_profile_unlinked.id)
    assert audit.details["linked_existing_user"] is False

    login = client.post(
        LOGIN_URL,
        json={"email": "new.teacher.login@alpha.example.com", "password": PASSWORD},
    )
    assert login.status_code == 200
    assert login.json()["user"]["role"]["code"] == RoleCode.TEACHER.value
    client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
    me = client.get(f"{TEACHERS_URL}/me/profile")
    assert me.status_code == 200
    assert me.json()["id"] == str(teacher_data.teacher_profile_unlinked.id)
    assert me.json()["linked_account"]["email"] == "new.teacher.login@alpha.example.com"


def test_provision_teacher_account_links_existing_unlinked_teacher_user(
    client: TestClient,
    db: Session,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)
    response = client.post(
        _teacher_account_url(teacher_data.teacher_profile_unlinked.id),
        json={"email": teacher_data.candidate_a.email, "password": PASSWORD},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["user_id"] == str(teacher_data.candidate_a.id)
    assert payload["linked_account"]["email"] == teacher_data.candidate_a.email
    audit = _audit(db, "school.teacher_account_linked")
    assert audit is not None
    assert audit.details["linked_existing_user"] is True


def test_provision_teacher_account_rejects_conflicts_and_preserves_accounts(
    client: TestClient,
    db: Session,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.admin_a.email)

    already_linked = client.post(
        _teacher_account_url(teacher_data.teacher_profile_a.id),
        json={"email": "another@alpha.example.com", "password": PASSWORD},
    )
    assert already_linked.status_code == 409

    non_teacher_email = client.post(
        _teacher_account_url(teacher_data.teacher_profile_unlinked.id),
        json={"email": teacher_data.admin_a.email, "password": PASSWORD},
    )
    assert non_teacher_email.status_code == 409
    db.refresh(teacher_data.admin_a)
    assert teacher_data.admin_a.role.code == RoleCode.SCHOOL_ADMIN.value

    cross_school_teacher = client.post(
        _teacher_account_url(teacher_data.teacher_profile_unlinked.id),
        json={"email": teacher_data.teacher_b.email, "password": PASSWORD},
    )
    assert cross_school_teacher.status_code == 409

    linked_elsewhere = client.post(
        _teacher_account_url(teacher_data.teacher_profile_unlinked.id),
        json={"email": teacher_data.teacher_a.email, "password": PASSWORD},
    )
    assert linked_elsewhere.status_code == 409

    db.refresh(teacher_data.teacher_profile_unlinked)
    assert teacher_data.teacher_profile_unlinked.user_id is None


def test_provision_teacher_account_requires_school_admin_and_auth(
    client: TestClient,
    teacher_data: TeacherFixture,
) -> None:
    payload = {"email": "x@alpha.example.com", "password": PASSWORD}
    url = _teacher_account_url(teacher_data.teacher_profile_unlinked.id)
    assert client.post(url, json=payload).status_code == 401

    _login(client, teacher_data.teacher_a.email)
    assert client.post(url, json=payload).status_code == 403

    _login(client, teacher_data.principal_a.email)
    assert client.post(url, json=payload).status_code == 403

    _login(client, teacher_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(teacher_data.school_a.id)}
    assert client.post(url, json=payload, headers=headers).status_code == 403


def test_teacher_me_profile_requires_linked_active_profile(
    client: TestClient,
    db: Session,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.teacher_a.email)
    ok = client.get(f"{TEACHERS_URL}/me/profile")
    assert ok.status_code == 200
    assert ok.json()["id"] == str(teacher_data.teacher_profile_a.id)

    _login(client, teacher_data.candidate_a.email)
    missing = client.get(f"{TEACHERS_URL}/me/profile")
    assert missing.status_code == 404

    teacher_data.teacher_profile_a.is_active = False
    db.add(teacher_data.teacher_profile_a)
    db.commit()
    _login(client, teacher_data.teacher_a.email)
    inactive = client.get(f"{TEACHERS_URL}/me/profile")
    assert inactive.status_code == 400


def test_teacher_me_profile_is_tenant_scoped_for_platform_header(
    client: TestClient,
    teacher_data: TeacherFixture,
) -> None:
    _login(client, teacher_data.teacher_a.email)
    response = client.get(
        f"{TEACHERS_URL}/me/profile",
        headers={TENANT_HEADER_NAME: str(teacher_data.school_b.id)},
    )
    assert response.status_code == 403
