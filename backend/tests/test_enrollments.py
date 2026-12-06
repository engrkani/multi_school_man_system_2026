from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import AcademicSession, ClassArm, ClassLevel
from app.models.enrollment import Enrollment
from app.models.enums import (
    ClassSection,
    EnrollmentStatus,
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
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
ENROLLMENTS_URL = "/api/v1/enrollments"


@dataclass(frozen=True)
class EnrollmentFixture:
    school_a: School
    school_b: School
    admin_a: User
    teacher_a: User
    principal_a: User
    accountant_a: User
    parent_a: User
    admin_b: User
    platform_admin: User
    active_session_a: AcademicSession
    inactive_session_a: AcademicSession
    session_b: AcademicSession
    active_level_a: ClassLevel
    inactive_level_a: ClassLevel
    level_b: ClassLevel
    active_arm_a: ClassArm
    alternate_arm_a: ClassArm
    inactive_arm_a: ClassArm
    inactive_level_arm_a: ClassArm
    arm_b: ClassArm
    student_a1: Student
    student_a2: Student
    inactive_student_a: Student
    student_b: Student
    current_enrollment_a: Enrollment
    old_enrollment_a: Enrollment
    enrollment_b: Enrollment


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
def enrollment_data(db: Session) -> EnrollmentFixture:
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

    active_session_a = AcademicSession(
        school_id=school_a.id,
        name="2026/2027",
        start_date=date(2026, 9, 1),
        end_date=date(2027, 7, 31),
        is_active=True,
    )
    inactive_session_a = AcademicSession(
        school_id=school_a.id,
        name="2025/2026",
        start_date=date(2025, 9, 1),
        end_date=date(2026, 7, 31),
        is_active=False,
    )
    session_b = AcademicSession(
        school_id=school_b.id,
        name="2026/2027",
        start_date=date(2026, 9, 1),
        end_date=date(2027, 7, 31),
        is_active=True,
    )
    db.add_all([active_session_a, inactive_session_a, session_b])
    db.flush()

    active_level_a = ClassLevel(
        school_id=school_a.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    inactive_level_a = ClassLevel(
        school_id=school_a.id,
        name="JSS 2",
        code="JSS2",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=2,
        is_active=False,
    )
    level_b = ClassLevel(
        school_id=school_b.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    db.add_all([active_level_a, inactive_level_a, level_b])
    db.flush()

    active_arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=active_level_a.id,
        name="A",
        capacity=30,
        is_active=True,
    )
    alternate_arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=active_level_a.id,
        name="Alpha",
        capacity=20,
        is_active=True,
    )
    inactive_arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=active_level_a.id,
        name="B",
        capacity=30,
        is_active=False,
    )
    inactive_level_arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=inactive_level_a.id,
        name="C",
        capacity=30,
        is_active=True,
    )
    arm_b = ClassArm(
        school_id=school_b.id,
        class_level_id=level_b.id,
        name="A",
        capacity=30,
        is_active=True,
    )
    db.add_all(
        [
            active_arm_a,
            alternate_arm_a,
            inactive_arm_a,
            inactive_level_arm_a,
            arm_b,
        ]
    )
    db.flush()

    student_a1 = Student(
        school_id=school_a.id,
        admission_number="ADM-001",
        first_name="Zara",
        last_name="Bello",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    student_a2 = Student(
        school_id=school_a.id,
        admission_number="ADM-002",
        first_name="Amara",
        last_name="Adams",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    inactive_student_a = Student(
        school_id=school_a.id,
        admission_number="ADM-003",
        first_name="Chidi",
        last_name="Withdrawn",
        gender=Gender.MALE,
        status=StudentStatus.WITHDRAWN,
    )
    student_b = Student(
        school_id=school_b.id,
        admission_number="ADM-001",
        first_name="Zara",
        last_name="Bello",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    db.add_all([student_a1, student_a2, inactive_student_a, student_b])
    db.flush()

    current_enrollment_a = Enrollment(
        school_id=school_a.id,
        student_id=student_a2.id,
        session_id=active_session_a.id,
        class_arm_id=active_arm_a.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2026, 9, 1),
        completed_on=None,
        remarks=None,
    )
    old_enrollment_a = Enrollment(
        school_id=school_a.id,
        student_id=student_a1.id,
        session_id=inactive_session_a.id,
        class_arm_id=active_arm_a.id,
        status=EnrollmentStatus.GRADUATED,
        enrolled_on=date(2025, 9, 1),
        completed_on=date(2026, 7, 1),
        remarks="Completed previous session",
    )
    enrollment_b = Enrollment(
        school_id=school_b.id,
        student_id=student_b.id,
        session_id=session_b.id,
        class_arm_id=arm_b.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2026, 9, 1),
        completed_on=None,
        remarks=None,
    )
    db.add_all([current_enrollment_a, old_enrollment_a, enrollment_b])
    db.commit()

    return EnrollmentFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        teacher_a=teacher_a,
        principal_a=principal_a,
        accountant_a=accountant_a,
        parent_a=parent_a,
        admin_b=admin_b,
        platform_admin=platform_admin,
        active_session_a=active_session_a,
        inactive_session_a=inactive_session_a,
        session_b=session_b,
        active_level_a=active_level_a,
        inactive_level_a=inactive_level_a,
        level_b=level_b,
        active_arm_a=active_arm_a,
        alternate_arm_a=alternate_arm_a,
        inactive_arm_a=inactive_arm_a,
        inactive_level_arm_a=inactive_level_arm_a,
        arm_b=arm_b,
        student_a1=student_a1,
        student_a2=student_a2,
        inactive_student_a=inactive_student_a,
        student_b=student_b,
        current_enrollment_a=current_enrollment_a,
        old_enrollment_a=old_enrollment_a,
        enrollment_b=enrollment_b,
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


def _enrollment_url(enrollment_id: object) -> str:
    return f"{ENROLLMENTS_URL}/{enrollment_id}"


def _create_payload(
    enrollment_data: EnrollmentFixture,
    *,
    student_id: object | None = None,
    session_id: object | None = None,
    class_arm_id: object | None = None,
    **overrides: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "student_id": str(student_id or enrollment_data.student_a1.id),
        "session_id": str(session_id or enrollment_data.active_session_a.id),
        "class_arm_id": str(class_arm_id or enrollment_data.active_arm_a.id),
    }
    payload.update(overrides)
    return payload


def _audit_count(db: Session, action: str) -> int:
    return int(
        db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == action)) or 0
    )


def _audit(db: Session, action: str) -> AuditLog | None:
    return db.scalar(select(AuditLog).where(AuditLog.action == action))


def test_enrollments_require_authentication(
    client: TestClient,
    enrollment_data: EnrollmentFixture,
) -> None:
    assert client.get(ENROLLMENTS_URL).status_code == 401
    assert client.get(_enrollment_url(enrollment_data.current_enrollment_a.id)).status_code == 401
    assert client.post(ENROLLMENTS_URL, json=_create_payload(enrollment_data)).status_code == 401
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"remarks": "Changed"},
        ).status_code
        == 401
    )


def test_enrollment_read_roles_and_write_role_separation(
    client: TestClient,
    enrollment_data: EnrollmentFixture,
) -> None:
    _login(client, enrollment_data.teacher_a.email)
    assert client.get(ENROLLMENTS_URL).status_code == 200
    assert client.get(_enrollment_url(enrollment_data.current_enrollment_a.id)).status_code == 200
    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(enrollment_data),
        ).status_code
        == 403
    )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"remarks": "Changed"},
        ).status_code
        == 403
    )

    _login(client, enrollment_data.principal_a.email)
    assert client.get(ENROLLMENTS_URL).status_code == 200

    _login(client, enrollment_data.accountant_a.email)
    assert client.get(ENROLLMENTS_URL).status_code == 200

    _login(client, enrollment_data.parent_a.email)
    assert client.get(ENROLLMENTS_URL).status_code == 403
    assert client.get(_enrollment_url(enrollment_data.current_enrollment_a.id)).status_code == 403

    _login(client, enrollment_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(enrollment_data.school_a.id)}
    assert client.get(ENROLLMENTS_URL, headers=headers).status_code == 403
    assert (
        client.post(
            ENROLLMENTS_URL,
            headers=headers,
            json=_create_payload(enrollment_data),
        ).status_code
        == 403
    )


def test_enrollments_are_tenant_scoped_and_ordered(
    client: TestClient,
    enrollment_data: EnrollmentFixture,
) -> None:
    _login(client, enrollment_data.admin_a.email)

    response = client.get(ENROLLMENTS_URL)
    assert response.status_code == 200
    payload = response.json()
    assert [item["id"] for item in payload] == [
        str(enrollment_data.current_enrollment_a.id),
        str(enrollment_data.old_enrollment_a.id),
    ]
    assert all("school_id" not in item for item in payload)
    assert payload[0]["student"]["last_name"] == "Adams"
    assert payload[0]["session"]["name"] == "2026/2027"
    assert payload[1]["student"]["last_name"] == "Bello"
    assert payload[1]["session"]["name"] == "2025/2026"

    assert (
        client.get(
            ENROLLMENTS_URL,
            headers={TENANT_HEADER_NAME: str(enrollment_data.school_b.id)},
        ).status_code
        == 403
    )
    assert client.get(_enrollment_url(enrollment_data.enrollment_b.id)).status_code == 404
    assert (
        client.patch(
            _enrollment_url(enrollment_data.enrollment_b.id),
            json={"remarks": "Hidden"},
        ).status_code
        == 404
    )

    _login(client, enrollment_data.admin_b.email)
    response = client.get(ENROLLMENTS_URL)
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [str(enrollment_data.enrollment_b.id)]


def test_create_enrollment_normalizes_and_writes_audit(
    client: TestClient,
    db: Session,
    enrollment_data: EnrollmentFixture,
) -> None:
    _login(client, enrollment_data.admin_a.email)

    response = client.post(
        ENROLLMENTS_URL,
        json=_create_payload(
            enrollment_data,
            enrolled_on="2026-09-05",
            completed_on="2026-12-15",
            remarks="   ",
        ),
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["student_id"] == str(enrollment_data.student_a1.id)
    assert payload["session_id"] == str(enrollment_data.active_session_a.id)
    assert payload["class_arm_id"] == str(enrollment_data.active_arm_a.id)
    assert payload["status"] == "active"
    assert payload["enrolled_on"] == "2026-09-05"
    assert payload["completed_on"] == "2026-12-15"
    assert payload["remarks"] is None
    assert payload["student"]["admission_number"] == "ADM-001"
    assert payload["student"]["first_name"] == "Zara"
    assert payload["session"]["name"] == "2026/2027"
    assert payload["class_arm"]["name"] == "A"
    assert payload["class_arm"]["class_level"]["name"] == "JSS 1"
    assert "school_id" not in payload

    audit = _audit(db, "school.enrollment_created")
    assert audit is not None
    assert audit.entity_type == "enrollment"
    assert audit.entity_id == payload["id"]
    assert audit.details["student_id"] == str(enrollment_data.student_a1.id)
    assert audit.details["session_id"] == str(enrollment_data.active_session_a.id)
    assert audit.details["class_arm_id"] == str(enrollment_data.active_arm_a.id)
    assert audit.details["class_level_id"] == str(enrollment_data.active_level_a.id)
    assert audit.details["status"] == "active"
    assert audit.details["enrolled_on"] == "2026-09-05"
    assert "remarks" not in audit.details


def test_create_enrollment_rejects_duplicates_inactive_targets_and_cross_school(
    client: TestClient,
    enrollment_data: EnrollmentFixture,
) -> None:
    _login(client, enrollment_data.admin_a.email)

    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                student_id=enrollment_data.student_a2.id,
            ),
        ).status_code
        == 409
    )
    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                student_id=enrollment_data.inactive_student_a.id,
            ),
        ).status_code
        == 409
    )
    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                session_id=enrollment_data.inactive_session_a.id,
            ),
        ).status_code
        == 409
    )
    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                class_arm_id=enrollment_data.inactive_arm_a.id,
            ),
        ).status_code
        == 409
    )
    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                class_arm_id=enrollment_data.inactive_level_arm_a.id,
            ),
        ).status_code
        == 409
    )

    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                student_id=enrollment_data.student_b.id,
            ),
        ).status_code
        == 404
    )
    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                session_id=enrollment_data.session_b.id,
            ),
        ).status_code
        == 404
    )
    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                class_arm_id=enrollment_data.arm_b.id,
            ),
        ).status_code
        == 404
    )
    assert (
        client.post(
            ENROLLMENTS_URL,
            json=_create_payload(
                enrollment_data,
                student_id="00000000-0000-0000-0000-000000000000",
            ),
        ).status_code
        == 404
    )

    invalid_payloads = [
        {},
        _create_payload(enrollment_data, enrolled_on="2026-09-10", completed_on="2026-09-01"),
        _create_payload(enrollment_data, status="unknown"),
        _create_payload(enrollment_data, student_id="not-a-uuid"),
        _create_payload(enrollment_data, school_id=str(enrollment_data.school_b.id)),
    ]
    for payload in invalid_payloads:
        assert client.post(ENROLLMENTS_URL, json=payload).status_code == 422


def test_update_enrollment_normalizes_noop_and_clears_optional_fields(
    client: TestClient,
    db: Session,
    enrollment_data: EnrollmentFixture,
) -> None:
    _login(client, enrollment_data.admin_a.email)

    response = client.patch(
        _enrollment_url(enrollment_data.current_enrollment_a.id),
        json={
            "status": "promoted",
            "enrolled_on": "2026-09-10",
            "completed_on": "2026-12-20",
            "remarks": "  Completed  ",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "promoted"
    assert payload["enrolled_on"] == "2026-09-10"
    assert payload["completed_on"] == "2026-12-20"
    assert payload["remarks"] == "Completed"

    audit = _audit(db, "school.enrollment_updated")
    assert audit is not None
    assert set(audit.details["changed_fields"]) == {
        "completed_on",
        "enrolled_on",
        "remarks",
        "status",
    }

    count = _audit_count(db, "school.enrollment_updated")
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={
                "status": "promoted",
                "enrolled_on": "2026-09-10",
                "completed_on": "2026-12-20",
                "remarks": "Completed",
            },
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.enrollment_updated") == count

    response = client.patch(
        _enrollment_url(enrollment_data.current_enrollment_a.id),
        json={"completed_on": None, "remarks": ""},
    )
    assert response.status_code == 200
    assert response.json()["completed_on"] is None
    assert response.json()["remarks"] is None

    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"completed_on": "2026-09-01"},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"enrolled_on": "2026-10-01", "completed_on": "2026-09-01"},
        ).status_code
        == 422
    )
    for field_name in ("session_id", "class_arm_id", "status", "enrolled_on"):
        assert (
            client.patch(
                _enrollment_url(enrollment_data.current_enrollment_a.id),
                json={field_name: None},
            ).status_code
            == 422
        )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"student_id": str(enrollment_data.student_a1.id)},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"unknown_field": "value"},
        ).status_code
        == 422
    )


def test_update_enrollment_assignment_rules(
    client: TestClient,
    enrollment_data: EnrollmentFixture,
) -> None:
    _login(client, enrollment_data.admin_a.email)

    response = client.post(ENROLLMENTS_URL, json=_create_payload(enrollment_data))
    assert response.status_code == 201
    assert response.json()["status"] == "active"
    assert response.json()["enrolled_on"] == date.today().isoformat()

    assert (
        client.patch(
            _enrollment_url(enrollment_data.old_enrollment_a.id),
            json={
                "session_id": str(enrollment_data.active_session_a.id),
                "class_arm_id": str(enrollment_data.active_arm_a.id),
            },
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"session_id": str(enrollment_data.inactive_session_a.id)},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"class_arm_id": str(enrollment_data.inactive_arm_a.id)},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"class_arm_id": str(enrollment_data.inactive_level_arm_a.id)},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"session_id": str(enrollment_data.session_b.id)},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            _enrollment_url(enrollment_data.current_enrollment_a.id),
            json={"class_arm_id": str(enrollment_data.arm_b.id)},
        ).status_code
        == 404
    )

    response = client.patch(
        _enrollment_url(enrollment_data.current_enrollment_a.id),
        json={"class_arm_id": str(enrollment_data.alternate_arm_a.id)},
    )
    assert response.status_code == 200
    assert response.json()["class_arm"]["name"] == "Alpha"

    response = client.patch(
        _enrollment_url(enrollment_data.old_enrollment_a.id),
        json={
            "status": "transferred",
            "completed_on": "2026-07-15",
            "remarks": " Corrected ",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "transferred"
    assert payload["completed_on"] == "2026-07-15"
    assert payload["remarks"] == "Corrected"
    assert payload["session"]["is_active"] is False

    assert (
        client.patch(
            _enrollment_url(enrollment_data.old_enrollment_a.id),
            json={"enrolled_on": "2026-07-20"},
        ).status_code
        == 422
    )
