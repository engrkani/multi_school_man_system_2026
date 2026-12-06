from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import AcademicSession, AcademicTerm, ClassArm, ClassLevel, Subject
from app.models.assessment import Result
from app.models.assignments import ClassTeacherAssignment
from app.models.enrollment import Enrollment
from app.models.enums import (
    AttendanceStatus,
    ClassSection,
    EnrollmentStatus,
    Gender,
    ResultStatus,
    RoleCode,
    RoleScope,
    SchoolStatus,
    SchoolType,
    StudentStatus,
    TermName,
)
from app.models.identity import AuditLog, Role, User
from app.models.people import Student, Teacher
from app.models.school import School
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
ATTENDANCE_URL = "/api/v1/attendance"
REPORTS_URL = "/api/v1/reports"


@dataclass(frozen=True)
class AttendanceFixture:
    school_a: School
    school_b: School
    admin_a: User
    teacher_a: User
    teacher_other_a: User
    teacher_unlinked_a: User
    principal_a: User
    accountant_a: User
    admin_b: User
    session_a: AcademicSession
    other_session_a: AcademicSession
    term_a: AcademicTerm
    other_term_a: AcademicTerm
    term_b: AcademicTerm
    arm_a: ClassArm
    arm_b: ClassArm
    student_a: Student
    student_b: Student
    enrollment_a: Enrollment
    enrollment_b: Enrollment
    teacher_profile_a: Teacher
    teacher_profile_other: Teacher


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
def attendance_data(db: Session) -> AttendanceFixture:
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

    def make_user(*, school_id: object | None, role: Role, email: str) -> User:
        return User(
            school_id=school_id,
            role_id=role.id,
            email=email,
            password_hash=password_hash,
            first_name=email.split("@")[0].title(),
            last_name="User",
            is_active=True,
        )

    admin_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-a@alpha.example.com",
    )
    teacher_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-a@alpha.example.com",
    )
    teacher_other_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-other-a@alpha.example.com",
    )
    teacher_unlinked_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-unlinked-a@alpha.example.com",
    )
    principal_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.PRINCIPAL],
        email="principal-a@alpha.example.com",
    )
    accountant_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.ACCOUNTANT],
        email="accountant-a@alpha.example.com",
    )
    admin_b = make_user(
        school_id=school_b.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-b@beta.example.com",
    )
    db.add_all(
        [
            admin_a,
            teacher_a,
            teacher_other_a,
            teacher_unlinked_a,
            principal_a,
            accountant_a,
            admin_b,
        ]
    )
    db.flush()

    session_a = AcademicSession(
        school_id=school_a.id,
        name="2026/2027",
        start_date=date(2026, 9, 1),
        end_date=date(2027, 7, 31),
        is_active=True,
    )
    other_session_a = AcademicSession(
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
    db.add_all([session_a, other_session_a, session_b])
    db.flush()

    term_a = AcademicTerm(
        school_id=school_a.id,
        session_id=session_a.id,
        name=TermName.FIRST,
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 15),
        is_active=True,
    )
    other_term_a = AcademicTerm(
        school_id=school_a.id,
        session_id=other_session_a.id,
        name=TermName.FIRST,
        start_date=date(2025, 9, 1),
        end_date=date(2025, 12, 15),
        is_active=False,
    )
    term_b = AcademicTerm(
        school_id=school_b.id,
        session_id=session_b.id,
        name=TermName.FIRST,
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 15),
        is_active=True,
    )
    db.add_all([term_a, other_term_a, term_b])
    db.flush()

    level_a = ClassLevel(
        school_id=school_a.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    level_b = ClassLevel(
        school_id=school_b.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    db.add_all([level_a, level_b])
    db.flush()

    arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=level_a.id,
        name="A",
        capacity=40,
        is_active=True,
    )
    arm_b = ClassArm(
        school_id=school_b.id,
        class_level_id=level_b.id,
        name="A",
        capacity=40,
        is_active=True,
    )
    db.add_all([arm_a, arm_b])
    db.flush()

    student_a = Student(
        school_id=school_a.id,
        admission_number="ADM-001",
        first_name="Zara",
        last_name="Bello",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    student_b = Student(
        school_id=school_b.id,
        admission_number="ADM-001",
        first_name="Zara",
        last_name="Bello",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    db.add_all([student_a, student_b])
    db.flush()

    enrollment_a = Enrollment(
        school_id=school_a.id,
        student_id=student_a.id,
        session_id=session_a.id,
        class_arm_id=arm_a.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2026, 9, 1),
    )
    enrollment_b = Enrollment(
        school_id=school_b.id,
        student_id=student_b.id,
        session_id=session_b.id,
        class_arm_id=arm_b.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2026, 9, 1),
    )
    db.add_all([enrollment_a, enrollment_b])
    db.flush()

    teacher_profile_a = Teacher(
        school_id=school_a.id,
        user_id=teacher_a.id,
        staff_number="STF-001",
        first_name="Tunde",
        last_name="Teacher",
        gender=Gender.MALE,
        is_active=True,
    )
    teacher_profile_other = Teacher(
        school_id=school_a.id,
        user_id=teacher_other_a.id,
        staff_number="STF-002",
        first_name="Tola",
        last_name="Other",
        gender=Gender.FEMALE,
        is_active=True,
    )
    db.add_all([teacher_profile_a, teacher_profile_other])
    db.flush()

    db.add(
        ClassTeacherAssignment(
            school_id=school_a.id,
            session_id=session_a.id,
            class_arm_id=arm_a.id,
            teacher_id=teacher_profile_a.id,
        )
    )
    db.commit()

    return AttendanceFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        teacher_a=teacher_a,
        teacher_other_a=teacher_other_a,
        teacher_unlinked_a=teacher_unlinked_a,
        principal_a=principal_a,
        accountant_a=accountant_a,
        admin_b=admin_b,
        session_a=session_a,
        other_session_a=other_session_a,
        term_a=term_a,
        other_term_a=other_term_a,
        term_b=term_b,
        arm_a=arm_a,
        arm_b=arm_b,
        student_a=student_a,
        student_b=student_b,
        enrollment_a=enrollment_a,
        enrollment_b=enrollment_b,
        teacher_profile_a=teacher_profile_a,
        teacher_profile_other=teacher_profile_other,
    )


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> None:
    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"


def _school_headers(school_id: object) -> dict[str, str]:
    return {TENANT_HEADER_NAME: str(school_id)}


def _payload(
    attendance_data: AttendanceFixture,
    *,
    attendance_date: object = "2026-09-02",
    status: str = AttendanceStatus.PRESENT.value,
    term_id: object | None = None,
    **overrides: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "enrollment_id": str(attendance_data.enrollment_a.id),
        "term_id": str(term_id or attendance_data.term_a.id),
        "attendance_date": attendance_date,
        "status": status,
    }
    payload.update(overrides)
    return payload


def _create(
    client: TestClient,
    attendance_data: AttendanceFixture,
    **overrides: object,
) -> object:
    response = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data, **overrides),
        headers=_school_headers(attendance_data.school_a.id),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_admin_can_create_read_and_audit_attendance(
    client: TestClient,
    attendance_data: AttendanceFixture,
    db: Session,
) -> None:
    _login(client, attendance_data.admin_a.email)
    record = _create(client, attendance_data, notes="  On time  ")

    assert record["status"] == "present"
    assert record["notes"] == "On time"
    assert record["recorded_by"]["first_name"] == "Admin-A"
    assert record["enrollment"]["student"]["admission_number"] == "ADM-001"

    response = client.get(
        f"{ATTENDANCE_URL}/{record['id']}",
        headers=_school_headers(attendance_data.school_a.id),
    )
    assert response.status_code == 200
    assert response.json() == record

    audit_count = db.scalar(
        select(func.count(AuditLog.id)).where(AuditLog.action == "school.attendance_record_created")
    )
    assert audit_count == 1


def test_duplicate_attendance_is_rejected(
    client: TestClient,
    attendance_data: AttendanceFixture,
) -> None:
    _login(client, attendance_data.admin_a.email)
    _create(client, attendance_data)

    response = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data),
        headers=_school_headers(attendance_data.school_a.id),
    )
    assert response.status_code == 409


def test_attendance_date_and_term_validation(
    client: TestClient,
    attendance_data: AttendanceFixture,
) -> None:
    _login(client, attendance_data.admin_a.email)
    headers = _school_headers(attendance_data.school_a.id)

    outside_term = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data, attendance_date="2026-08-20"),
        headers=headers,
    )
    assert outside_term.status_code == 422

    wrong_session = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data, term_id=str(attendance_data.other_term_a.id)),
        headers=headers,
    )
    assert wrong_session.status_code == 422

    future = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data, attendance_date="2027-02-01"),
        headers=headers,
    )
    assert future.status_code == 422


def test_assigned_teacher_can_write_but_other_teachers_cannot(
    client: TestClient,
    attendance_data: AttendanceFixture,
) -> None:
    headers = _school_headers(attendance_data.school_a.id)

    _login(client, attendance_data.teacher_a.email)
    assert (
        client.post(
            ATTENDANCE_URL,
            json=_payload(attendance_data, attendance_date="2026-09-03"),
            headers=headers,
        ).status_code
        == 201
    )

    _login(client, attendance_data.teacher_other_a.email)
    unassigned = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data, attendance_date="2026-09-04"),
        headers=headers,
    )
    assert unassigned.status_code == 403

    _login(client, attendance_data.teacher_unlinked_a.email)
    unlinked = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data, attendance_date="2026-09-04"),
        headers=headers,
    )
    assert unlinked.status_code == 403


def test_read_roles_can_read_but_accountant_cannot_write(
    client: TestClient,
    attendance_data: AttendanceFixture,
) -> None:
    _login(client, attendance_data.admin_a.email)
    _create(client, attendance_data)
    client.headers.pop("Authorization")

    for email in (
        attendance_data.principal_a.email,
        attendance_data.teacher_a.email,
        attendance_data.accountant_a.email,
    ):
        _login(client, email)
        response = client.get(
            ATTENDANCE_URL,
            headers=_school_headers(attendance_data.school_a.id),
        )
        assert response.status_code == 200
        assert len(response.json()) == 1
        client.headers.pop("Authorization")

    _login(client, attendance_data.accountant_a.email)
    response = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data, attendance_date="2026-09-05"),
        headers=_school_headers(attendance_data.school_a.id),
    )
    assert response.status_code == 403


def test_list_filters_and_summary(
    client: TestClient,
    attendance_data: AttendanceFixture,
) -> None:
    _login(client, attendance_data.admin_a.email)
    headers = _school_headers(attendance_data.school_a.id)
    for attendance_date, status in (
        ("2026-09-02", AttendanceStatus.PRESENT.value),
        ("2026-09-03", AttendanceStatus.LATE.value),
        ("2026-09-04", AttendanceStatus.ABSENT.value),
        ("2026-09-05", AttendanceStatus.EXCUSED.value),
    ):
        assert (
            client.post(
                ATTENDANCE_URL,
                json=_payload(attendance_data, attendance_date=attendance_date, status=status),
                headers=headers,
            ).status_code
            == 201
        )

    response = client.get(
        ATTENDANCE_URL,
        params={
            "class_arm_id": str(attendance_data.arm_a.id),
            "term_id": str(attendance_data.term_a.id),
            "from_date": "2026-09-03",
            "to_date": "2026-09-04",
        },
        headers=headers,
    )
    assert response.status_code == 200
    assert [record["attendance_date"] for record in response.json()] == [
        "2026-09-04",
        "2026-09-03",
    ]

    response = client.get(
        f"{ATTENDANCE_URL}/summary",
        params={"enrollment_id": str(attendance_data.enrollment_a.id)},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json() == {
        "total_records": 4,
        "present": 1,
        "absent": 1,
        "late": 1,
        "excused": 1,
        "attendance_rate": "50.00",
    }

    response = client.get(
        f"{ATTENDANCE_URL}/summary",
        params={"from_date": "2026-09-05", "to_date": "2026-09-02"},
        headers=headers,
    )
    assert response.status_code == 422


def test_patch_updates_status_and_clears_notes(
    client: TestClient,
    attendance_data: AttendanceFixture,
) -> None:
    _login(client, attendance_data.admin_a.email)
    record = _create(client, attendance_data, notes="Needs follow-up")
    headers = _school_headers(attendance_data.school_a.id)

    response = client.patch(
        f"{ATTENDANCE_URL}/{record['id']}",
        json={"status": AttendanceStatus.ABSENT.value, "notes": "  "},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "absent"
    assert response.json()["notes"] is None

    response = client.patch(
        f"{ATTENDANCE_URL}/{record['id']}",
        json={},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "absent"


def test_school_isolation(client: TestClient, attendance_data: AttendanceFixture) -> None:
    _login(client, attendance_data.admin_a.email)
    record = _create(client, attendance_data)

    _login(client, attendance_data.admin_b.email)
    response = client.get(
        f"{ATTENDANCE_URL}/{record['id']}",
        headers=_school_headers(attendance_data.school_b.id),
    )
    assert response.status_code == 404

    response = client.post(
        ATTENDANCE_URL,
        json=_payload(attendance_data),
        headers=_school_headers(attendance_data.school_a.id),
    )
    assert response.status_code == 403


def test_report_card_uses_attendance_statistics(
    client: TestClient,
    attendance_data: AttendanceFixture,
    db: Session,
) -> None:
    subject = Subject(
        school_id=attendance_data.school_a.id,
        name="Mathematics",
        code="MTH",
        is_active=True,
    )
    db.add(subject)
    db.flush()
    db.add(
        Result(
            school_id=attendance_data.school_a.id,
            enrollment_id=attendance_data.enrollment_a.id,
            term_id=attendance_data.term_a.id,
            subject_id=subject.id,
            status=ResultStatus.PUBLISHED,
            total_score=Decimal("78.00"),
            grade="A",
            grade_remark="Excellent",
        )
    )
    db.commit()

    _login(client, attendance_data.admin_a.email)
    _create(client, attendance_data)

    response = client.get(
        f"{REPORTS_URL}/student",
        params={
            "enrollment_id": str(attendance_data.enrollment_a.id),
            "term_id": str(attendance_data.term_a.id),
        },
        headers=_school_headers(attendance_data.school_a.id),
    )
    assert response.status_code == 200
    assert b"Present: 1" in response.content
    assert b"Absent: 0" in response.content
    assert b"Rate: 100.00%" in response.content
    assert b"Attendance data is not available yet." not in response.content
