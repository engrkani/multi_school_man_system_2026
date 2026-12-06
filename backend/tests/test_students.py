from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.enums import Gender, RoleCode, RoleScope, SchoolStatus, SchoolType, StudentStatus
from app.models.identity import AuditLog, Role, User
from app.models.people import Guardian, Student, StudentGuardian
from app.models.school import School
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
STUDENTS_URL = "/api/v1/students"
GUARDIANS_URL = "/api/v1/guardians"


@dataclass(frozen=True)
class StudentFixture:
    school_a: School
    school_b: School
    admin_a: User
    teacher_a: User
    principal_a: User
    accountant_a: User
    parent_a: User
    admin_b: User
    platform_admin: User
    student_a1: Student
    student_a2: Student
    student_b: Student
    guardian_a1: Guardian
    guardian_a2: Guardian
    guardian_a3: Guardian
    guardian_b: Guardian
    link_a1_primary: StudentGuardian
    link_a1_secondary: StudentGuardian
    link_a2_primary: StudentGuardian
    link_b: StudentGuardian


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
def student_data(db: Session) -> StudentFixture:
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
        first_name="Tunde",
        last_name="Teacher",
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
    admin_b = make_user(
        school_id=school_b.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-b@beta.example.com",
        first_name="Bola",
        last_name="Admin",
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
            admin_b,
            platform_admin,
        ]
    )
    db.flush()

    student_a1 = Student(
        school_id=school_a.id,
        admission_number="ADM-001",
        first_name="Zara",
        middle_name="Nneka",
        last_name="Bello",
        gender=Gender.FEMALE,
        date_of_birth=date(2010, 4, 12),
        email="zara.bello@alpha.example.com",
        phone="08020000001",
        address="10 Alpha Avenue",
        admission_date=date(2024, 9, 1),
        status=StudentStatus.ACTIVE,
    )
    student_a2 = Student(
        school_id=school_a.id,
        admission_number="ADM-002",
        first_name="Ifeoma",
        middle_name=None,
        last_name="Adams",
        gender=Gender.MALE,
        date_of_birth=None,
        email=None,
        phone=None,
        address=None,
        admission_date=None,
        status=StudentStatus.ACTIVE,
    )
    student_b = Student(
        school_id=school_b.id,
        admission_number="ADM-001",
        first_name="Zara",
        middle_name=None,
        last_name="Bello",
        gender=Gender.FEMALE,
        date_of_birth=None,
        email=None,
        phone=None,
        address=None,
        admission_date=None,
        status=StudentStatus.ACTIVE,
    )
    guardian_a1 = Guardian(
        school_id=school_a.id,
        first_name="Grace",
        last_name="Okafor",
        relationship_type="mother",
        phone="08030000001",
        email="grace.okafor@alpha.example.com",
        address="10 Alpha Avenue",
        occupation="Trader",
        is_active=True,
    )
    guardian_a2 = Guardian(
        school_id=school_a.id,
        first_name="Musa",
        last_name="Bello",
        relationship_type="father",
        phone="08030000002",
        email="musa.bello@alpha.example.com",
        address=None,
        occupation=None,
        is_active=True,
    )
    guardian_a3 = Guardian(
        school_id=school_a.id,
        first_name="Ngozi",
        last_name="Eze",
        relationship_type="aunt",
        phone=None,
        email=None,
        address=None,
        occupation=None,
        is_active=True,
    )
    guardian_b = Guardian(
        school_id=school_b.id,
        first_name="Grace",
        last_name="Okafor",
        relationship_type="mother",
        phone=None,
        email=None,
        address=None,
        occupation=None,
        is_active=True,
    )
    db.add_all(
        [
            student_a1,
            student_a2,
            student_b,
            guardian_a1,
            guardian_a2,
            guardian_a3,
            guardian_b,
        ]
    )
    db.flush()

    link_a1_primary = StudentGuardian(
        school_id=school_a.id,
        student_id=student_a1.id,
        guardian_id=guardian_a1.id,
        is_primary=True,
    )
    link_a1_secondary = StudentGuardian(
        school_id=school_a.id,
        student_id=student_a1.id,
        guardian_id=guardian_a2.id,
        is_primary=False,
    )
    link_a2_primary = StudentGuardian(
        school_id=school_a.id,
        student_id=student_a2.id,
        guardian_id=guardian_a3.id,
        is_primary=True,
    )
    link_b = StudentGuardian(
        school_id=school_b.id,
        student_id=student_b.id,
        guardian_id=guardian_b.id,
        is_primary=True,
    )
    db.add_all([link_a1_primary, link_a1_secondary, link_a2_primary, link_b])
    db.commit()

    return StudentFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        teacher_a=teacher_a,
        principal_a=principal_a,
        accountant_a=accountant_a,
        parent_a=parent_a,
        admin_b=admin_b,
        platform_admin=platform_admin,
        student_a1=student_a1,
        student_a2=student_a2,
        student_b=student_b,
        guardian_a1=guardian_a1,
        guardian_a2=guardian_a2,
        guardian_a3=guardian_a3,
        guardian_b=guardian_b,
        link_a1_primary=link_a1_primary,
        link_a1_secondary=link_a1_secondary,
        link_a2_primary=link_a2_primary,
        link_b=link_b,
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


def _student_url(student_id: object) -> str:
    return f"{STUDENTS_URL}/{student_id}"


def _guardian_url(guardian_id: object) -> str:
    return f"{GUARDIANS_URL}/{guardian_id}"


def _links_url(student_id: object) -> str:
    return f"{_student_url(student_id)}/guardians"


def _link_url(student_id: object, link_id: object) -> str:
    return f"{_links_url(student_id)}/{link_id}"


def _audit_count(db: Session, action: str) -> int:
    return int(
        db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == action)) or 0
    )


def _audit(db: Session, action: str) -> AuditLog | None:
    return db.scalar(select(AuditLog).where(AuditLog.action == action))


def test_students_require_authentication(
    client: TestClient,
    student_data: StudentFixture,
) -> None:
    assert client.get(STUDENTS_URL).status_code == 401
    assert client.get(GUARDIANS_URL).status_code == 401
    assert client.get(_student_url(student_data.student_a1.id)).status_code == 401
    assert client.get(_guardian_url(student_data.guardian_a1.id)).status_code == 401
    assert client.get(_links_url(student_data.student_a1.id)).status_code == 401
    assert (
        client.post(
            STUDENTS_URL,
            json={
                "admission_number": "ADM-003",
                "first_name": "New",
                "last_name": "Student",
                "gender": "male",
            },
        ).status_code
        == 401
    )
    assert (
        client.post(
            GUARDIANS_URL,
            json={
                "first_name": "New",
                "last_name": "Guardian",
                "relationship_type": "guardian",
            },
        ).status_code
        == 401
    )


def test_student_read_roles_and_write_role_separation(
    client: TestClient,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.teacher_a.email)
    assert client.get(STUDENTS_URL).status_code == 200
    assert client.get(GUARDIANS_URL).status_code == 200
    assert client.get(_links_url(student_data.student_a1.id)).status_code == 200
    assert (
        client.post(
            STUDENTS_URL,
            json={
                "admission_number": "ADM-003",
                "first_name": "New",
                "last_name": "Student",
                "gender": "male",
            },
        ).status_code
        == 403
    )
    assert (
        client.patch(
            _student_url(student_data.student_a2.id),
            json={"first_name": "Changed"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            _links_url(student_data.student_a1.id),
            json={"guardian_id": str(student_data.guardian_a3.id)},
        ).status_code
        == 403
    )
    assert (
        client.delete(_link_url(student_data.student_a1.id, student_data.link_a1_secondary.id))
    ).status_code == 403

    _login(client, student_data.principal_a.email)
    assert client.get(STUDENTS_URL).status_code == 200

    _login(client, student_data.accountant_a.email)
    assert client.get(GUARDIANS_URL).status_code == 200

    _login(client, student_data.parent_a.email)
    assert client.get(STUDENTS_URL).status_code == 403
    assert client.get(_student_url(student_data.student_a1.id)).status_code == 403
    assert client.get(GUARDIANS_URL).status_code == 403
    assert client.get(_links_url(student_data.student_a1.id)).status_code == 403

    _login(client, student_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(student_data.school_a.id)}
    assert client.get(STUDENTS_URL, headers=headers).status_code == 403
    assert (
        client.post(
            GUARDIANS_URL,
            headers=headers,
            json={
                "first_name": "Platform",
                "last_name": "Guardian",
                "relationship_type": "guardian",
            },
        ).status_code
        == 403
    )


def test_students_and_guardians_are_tenant_scoped_and_ordered(
    client: TestClient,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.admin_a.email)

    response = client.get(STUDENTS_URL)
    assert response.status_code == 200
    payload = response.json()
    assert [item["admission_number"] for item in payload] == ["ADM-002", "ADM-001"]
    assert all("school_id" not in item for item in payload)

    response = client.get(GUARDIANS_URL)
    assert response.status_code == 200
    assert [item["last_name"] for item in response.json()] == ["Bello", "Eze", "Okafor"]

    assert (
        client.get(
            STUDENTS_URL,
            headers={TENANT_HEADER_NAME: str(student_data.school_b.id)},
        ).status_code
        == 403
    )
    assert client.get(_student_url(student_data.student_b.id)).status_code == 404
    assert client.get(_guardian_url(student_data.guardian_b.id)).status_code == 404
    assert client.get(_links_url(student_data.student_b.id)).status_code == 404
    assert (
        client.patch(
            _student_url(student_data.student_b.id),
            json={"first_name": "Hidden"},
        ).status_code
        == 404
    )

    _login(client, student_data.admin_b.email)
    response = client.get(STUDENTS_URL)
    assert response.status_code == 200
    assert [item["admission_number"] for item in response.json()] == ["ADM-001"]

    response = client.post(
        STUDENTS_URL,
        json={
            "admission_number": "ADM-002",
            "first_name": "Cross",
            "last_name": "School",
            "gender": "other",
        },
    )
    assert response.status_code == 201


def test_create_student_normalizes_fields_and_writes_audit(
    client: TestClient,
    db: Session,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.admin_a.email)

    response = client.post(
        STUDENTS_URL,
        json={
            "admission_number": "  ADM-003  ",
            "first_name": "  Chidi  ",
            "middle_name": "   ",
            "last_name": "  Nwosu  ",
            "gender": "male",
            "date_of_birth": "2011-03-10",
            "email": "  Chidi.Nwosu@Alpha.Example.com  ",
            "phone": "   ",
            "address": "11 Alpha Avenue",
            "admission_date": "2025-09-01",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["admission_number"] == "ADM-003"
    assert payload["first_name"] == "Chidi"
    assert payload["middle_name"] is None
    assert payload["last_name"] == "Nwosu"
    assert payload["email"] == "chidi.nwosu@alpha.example.com"
    assert payload["phone"] is None
    assert payload["address"] == "11 Alpha Avenue"
    assert payload["photo_path"] is None
    assert payload["status"] == "active"
    assert "school_id" not in payload

    audit = _audit(db, "school.student_created")
    assert audit is not None
    assert audit.entity_type == "student"
    assert audit.entity_id == payload["id"]
    assert audit.details["admission_number"] == "ADM-003"
    assert "email" not in audit.details
    assert "date_of_birth" not in audit.details
    assert "address" not in audit.details


def test_create_student_rejects_duplicates_and_invalid_payloads(
    client: TestClient,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.admin_a.email)

    assert (
        client.post(
            STUDENTS_URL,
            json={
                "admission_number": "ADM-001",
                "first_name": "Duplicate",
                "last_name": "Admission",
                "gender": "female",
            },
        ).status_code
        == 409
    )

    response = client.post(
        STUDENTS_URL,
        json={
            "admission_number": "ADM-010",
            "first_name": "Shared",
            "last_name": "Email",
            "email": "ZARA.BELLO@ALPHA.EXAMPLE.COM",
            "gender": "female",
        },
    )
    assert response.status_code == 201
    assert response.json()["email"] == "zara.bello@alpha.example.com"

    invalid_payloads = [
        {
            "admission_number": "",
            "first_name": "Blank",
            "last_name": "Admission",
            "gender": "male",
        },
        {
            "admission_number": "ADM-004",
            "first_name": "   ",
            "last_name": "Student",
            "gender": "male",
        },
        {
            "admission_number": "ADM-004",
            "first_name": "Invalid",
            "last_name": "Gender",
            "gender": "unknown",
        },
        {
            "admission_number": "ADM-004",
            "first_name": "Invalid",
            "last_name": "Email",
            "email": "not-an-email",
            "gender": "male",
        },
        {
            "admission_number": "ADM-004",
            "first_name": "Invalid",
            "last_name": "Date",
            "gender": "male",
            "date_of_birth": "not-a-date",
        },
        {
            "admission_number": "ADM-004",
            "first_name": "Unknown",
            "last_name": "Field",
            "gender": "male",
            "school_id": str(student_data.school_b.id),
        },
        {
            "admission_number": "ADM-004",
            "first_name": "Photo",
            "last_name": "Path",
            "gender": "male",
            "photo_path": "uploads/student.png",
        },
    ]
    for payload in invalid_payloads:
        assert client.post(STUDENTS_URL, json=payload).status_code == 422


def test_update_student_normalizes_noop_and_clears_optional_fields(
    client: TestClient,
    db: Session,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.admin_a.email)

    response = client.patch(
        _student_url(student_data.student_a2.id),
        json={
            "admission_number": " ADM-020 ",
            "first_name": " Amara ",
            "middle_name": " Ifeoma ",
            "email": "",
            "phone": "",
            "address": "",
            "date_of_birth": "2011-02-03",
            "admission_date": "2025-09-01",
            "status": "graduated",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["admission_number"] == "ADM-020"
    assert payload["first_name"] == "Amara"
    assert payload["middle_name"] == "Ifeoma"
    assert payload["email"] is None
    assert payload["phone"] is None
    assert payload["address"] is None
    assert payload["date_of_birth"] == "2011-02-03"
    assert payload["admission_date"] == "2025-09-01"
    assert payload["status"] == "graduated"

    audit = _audit(db, "school.student_updated")
    assert audit is not None
    assert set(audit.details["changed_fields"]) == {
        "admission_date",
        "admission_number",
        "date_of_birth",
        "first_name",
        "middle_name",
        "status",
    }

    count = _audit_count(db, "school.student_updated")
    assert (
        client.patch(
            _student_url(student_data.student_a2.id),
            json={"first_name": "Amara", "admission_number": "ADM-020"},
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.student_updated") == count

    assert (
        client.patch(
            _student_url(student_data.student_a2.id),
            json={"admission_number": "ADM-001"},
        ).status_code
        == 409
    )
    for field_name in ("admission_number", "first_name", "last_name", "gender", "status"):
        assert (
            client.patch(
                _student_url(student_data.student_a2.id),
                json={field_name: None},
            ).status_code
            == 422
        )
    assert (
        client.patch(
            _student_url(student_data.student_a2.id),
            json={"photo_path": "uploads/student.png"},
        ).status_code
        == 422
    )


def test_guardian_create_update_audit_and_validation(
    client: TestClient,
    db: Session,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.admin_a.email)

    response = client.post(
        GUARDIANS_URL,
        json={
            "first_name": "  Halima  ",
            "last_name": "  Yusuf  ",
            "relationship_type": "  mother  ",
            "email": "  Halima.Yusuf@Alpha.Example.com  ",
            "phone": "   ",
            "address": "   ",
            "occupation": "   ",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["first_name"] == "Halima"
    assert payload["last_name"] == "Yusuf"
    assert payload["relationship_type"] == "mother"
    assert payload["email"] == "halima.yusuf@alpha.example.com"
    assert payload["phone"] is None
    assert payload["address"] is None
    assert payload["occupation"] is None
    assert payload["is_active"] is True
    assert "school_id" not in payload

    audit = _audit(db, "school.guardian_created")
    assert audit is not None
    assert audit.entity_type == "guardian"
    assert audit.entity_id == payload["id"]
    assert audit.details["relationship_type"] == "mother"
    assert "email" not in audit.details
    assert "phone" not in audit.details
    assert "address" not in audit.details

    response = client.patch(
        _guardian_url(student_data.guardian_a2.id),
        json={
            "first_name": " Musa ",
            "last_name": " Bello ",
            "relationship_type": " guardian ",
            "phone": " 08030000009 ",
            "email": "",
            "address": "",
            "occupation": " Engineer ",
            "is_active": False,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["first_name"] == "Musa"
    assert payload["last_name"] == "Bello"
    assert payload["relationship_type"] == "guardian"
    assert payload["phone"] == "08030000009"
    assert payload["email"] is None
    assert payload["occupation"] == "Engineer"
    assert payload["is_active"] is False

    audit = _audit(db, "school.guardian_updated")
    assert audit is not None
    assert set(audit.details["changed_fields"]) == {
        "email",
        "is_active",
        "occupation",
        "phone",
        "relationship_type",
    }

    count = _audit_count(db, "school.guardian_updated")
    assert (
        client.patch(
            _guardian_url(student_data.guardian_a2.id),
            json={"first_name": "Musa"},
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.guardian_updated") == count

    invalid_create_payloads = [
        {
            "first_name": "",
            "last_name": "Guardian",
            "relationship_type": "guardian",
        },
        {
            "first_name": "Blank",
            "last_name": "Guardian",
            "relationship_type": "   ",
        },
        {
            "first_name": "Invalid",
            "last_name": "Email",
            "relationship_type": "guardian",
            "email": "not-an-email",
        },
        {
            "first_name": "Unknown",
            "last_name": "Field",
            "relationship_type": "guardian",
            "school_id": str(student_data.school_b.id),
        },
    ]
    for invalid_payload in invalid_create_payloads:
        assert client.post(GUARDIANS_URL, json=invalid_payload).status_code == 422

    for field_name in ("first_name", "last_name", "relationship_type", "is_active"):
        assert (
            client.patch(
                _guardian_url(student_data.guardian_a2.id),
                json={field_name: None},
            ).status_code
            == 422
        )
    assert (
        client.patch(
            _guardian_url(student_data.guardian_a2.id),
            json={"unknown_field": "value"},
        ).status_code
        == 422
    )


def test_student_guardian_links_and_primary_management(
    client: TestClient,
    db: Session,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.admin_a.email)

    response = client.get(_links_url(student_data.student_a1.id))
    assert response.status_code == 200
    payload = response.json()
    assert [item["guardian_id"] for item in payload] == [
        str(student_data.guardian_a1.id),
        str(student_data.guardian_a2.id),
    ]
    assert payload[0]["is_primary"] is True
    assert payload[0]["guardian"]["first_name"] == "Grace"
    assert "school_id" not in payload[0]

    response = client.post(
        _links_url(student_data.student_a1.id),
        json={"guardian_id": str(student_data.guardian_a3.id), "is_primary": True},
    )
    assert response.status_code == 201
    link3 = response.json()
    assert link3["is_primary"] is True
    assert link3["guardian"]["last_name"] == "Eze"

    audit = _audit(db, "school.student_guardian_linked")
    assert audit is not None
    assert audit.details["replaced_primary_link_ids"] == [str(student_data.link_a1_primary.id)]
    assert audit.details["student_id"] == str(student_data.student_a1.id)
    assert audit.details["guardian_id"] == str(student_data.guardian_a3.id)

    response = client.get(_links_url(student_data.student_a1.id))
    assert response.status_code == 200
    payload = response.json()
    assert payload[0]["guardian_id"] == str(student_data.guardian_a3.id)
    primary_links = [item for item in payload if item["is_primary"]]
    assert len(primary_links) == 1

    response = client.patch(
        _link_url(student_data.student_a1.id, student_data.link_a1_secondary.id),
        json={"is_primary": True},
    )
    assert response.status_code == 200
    assert response.json()["is_primary"] is True

    audit = db.scalar(select(AuditLog).where(AuditLog.action == "school.student_guardian_updated"))
    assert audit is not None
    assert audit.details["replaced_primary_link_ids"] == [link3["id"]]

    count = _audit_count(db, "school.student_guardian_updated")
    assert (
        client.patch(
            _link_url(student_data.student_a1.id, student_data.link_a1_secondary.id),
            json={"is_primary": True},
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.student_guardian_updated") == count

    response = client.patch(
        _link_url(student_data.student_a1.id, student_data.link_a1_secondary.id),
        json={"is_primary": False},
    )
    assert response.status_code == 200
    assert response.json()["is_primary"] is False

    response = client.get(_links_url(student_data.student_a1.id))
    assert all(item["is_primary"] is False for item in response.json())

    assert (
        client.patch(
            _link_url(student_data.student_a1.id, student_data.link_a1_secondary.id),
            json={"is_primary": None},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _link_url(student_data.student_a1.id, student_data.link_a1_secondary.id),
            json={"guardian_id": str(student_data.guardian_a1.id)},
        ).status_code
        == 422
    )


def test_student_guardian_link_validation(
    client: TestClient,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.admin_a.email)

    assert (
        client.post(
            _links_url(student_data.student_a1.id),
            json={"guardian_id": str(student_data.guardian_a1.id)},
        ).status_code
        == 409
    )
    assert (
        client.post(
            _links_url(student_data.student_a1.id),
            json={"guardian_id": str(student_data.guardian_b.id)},
        ).status_code
        == 404
    )
    assert (
        client.post(
            _links_url(student_data.student_a1.id),
            json={"guardian_id": "00000000-0000-0000-0000-000000000000"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            _links_url(student_data.student_b.id),
            json={"guardian_id": str(student_data.guardian_a1.id)},
        ).status_code
        == 404
    )

    invalid_payloads = [
        {},
        {"guardian_id": "not-a-uuid"},
        {
            "guardian_id": str(student_data.guardian_a3.id),
            "student_id": str(student_data.student_a1.id),
        },
    ]
    for payload in invalid_payloads:
        assert (
            client.post(
                _links_url(student_data.student_a1.id),
                json=payload,
            ).status_code
            == 422
        )


def test_unlink_student_guardian(
    client: TestClient,
    db: Session,
    student_data: StudentFixture,
) -> None:
    _login(client, student_data.admin_a.email)

    response = client.delete(
        _link_url(student_data.student_a1.id, student_data.link_a1_secondary.id)
    )
    assert response.status_code == 204
    assert response.content == b""

    audit = _audit(db, "school.student_guardian_unlinked")
    assert audit is not None
    assert audit.details["was_primary"] is False
    assert audit.details["guardian_id"] == str(student_data.guardian_a2.id)

    response = client.get(_links_url(student_data.student_a1.id))
    assert [item["guardian_id"] for item in response.json()] == [str(student_data.guardian_a1.id)]

    assert (
        client.delete(
            _link_url(student_data.student_a1.id, student_data.link_a1_secondary.id)
        ).status_code
        == 404
    )
    assert (
        client.delete(_link_url(student_data.student_a1.id, student_data.link_b.id)).status_code
        == 404
    )
    assert client.delete(_link_url(student_data.student_a1.id, "not-a-uuid")).status_code == 422

    response = client.delete(_link_url(student_data.student_a1.id, student_data.link_a1_primary.id))
    assert response.status_code == 204

    audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == "school.student_guardian_unlinked",
            AuditLog.entity_id == str(student_data.link_a1_primary.id),
        )
    )
    assert audit is not None
    assert audit.details["was_primary"] is True
