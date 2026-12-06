from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import AcademicSession, AcademicTerm, ClassArm, ClassLevel, Subject
from app.models.assessment import Result
from app.models.attendance import AttendanceRecord
from app.models.enrollment import Enrollment
from app.models.enums import (
    AttendanceStatus,
    ClassSection,
    EnrollmentStatus,
    FeeStatus,
    Gender,
    PaymentMethod,
    ReportType,
    ResultStatus,
    RoleCode,
    RoleScope,
    SchoolStatus,
    SchoolType,
    StudentStatus,
    TermName,
)
from app.models.finance import FeeCategory, FeeStructure, Payment, StudentFee
from app.models.identity import Role, User
from app.models.people import Student, Teacher
from app.models.reports import GeneratedReport
from app.models.school import School, SchoolSetting
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
DASHBOARD_URL = "/api/v1/dashboard"


@dataclass(frozen=True)
class DashboardFixture:
    today: date
    school_a: School
    school_b: School
    admin_a: User
    admin_b: User
    principal_a: User
    accountant_a: User
    teacher_a: User
    platform_admin: User
    session_a: AcademicSession
    term_a: AcademicTerm
    level_a: ClassLevel
    arm_a: ClassArm
    subject_a: Subject
    student_a: Student
    enrollment_a: Enrollment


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
def dashboard_data(db: Session) -> DashboardFixture:
    today = date.today()
    term_start = _add_months(today, -2)
    term_end = _add_months(today, 3)
    current_month = date(today.year, today.month, 1)
    previous_month = _add_months(current_month, -1)
    roles = {
        code: Role(
            code=code.value,
            name=code.value.replace("_", " ").title(),
            scope=RoleScope.PLATFORM if code is RoleCode.PLATFORM_SUPER_ADMIN else RoleScope.SCHOOL,
            is_system=True,
        )
        for code in (
            RoleCode.SCHOOL_ADMIN,
            RoleCode.PRINCIPAL,
            RoleCode.ACCOUNTANT,
            RoleCode.TEACHER,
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
    admin_b = make_user(
        school_id=school_b.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-b@beta.example.com",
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
    teacher_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-a@alpha.example.com",
    )
    platform_admin = make_user(
        school_id=None,
        role=roles[RoleCode.PLATFORM_SUPER_ADMIN],
        email="platform@example.com",
    )
    db.add_all([admin_a, admin_b, principal_a, accountant_a, teacher_a, platform_admin])
    db.flush()

    session_a = AcademicSession(
        school_id=school_a.id,
        name="2026/2027",
        start_date=term_start,
        end_date=term_end,
        is_active=True,
    )
    session_b = AcademicSession(
        school_id=school_b.id,
        name="2026/2027",
        start_date=term_start,
        end_date=term_end,
        is_active=True,
    )
    level_a = ClassLevel(
        school_id=school_a.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    db.add_all([session_a, session_b, level_a])
    db.flush()

    term_a = AcademicTerm(
        school_id=school_a.id,
        session_id=session_a.id,
        name=TermName.FIRST,
        start_date=term_start,
        end_date=term_end,
        is_active=True,
    )
    term_b = AcademicTerm(
        school_id=school_b.id,
        session_id=session_b.id,
        name=TermName.FIRST,
        start_date=term_start,
        end_date=term_end,
        is_active=True,
    )
    arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=level_a.id,
        name="A",
        capacity=40,
        is_active=True,
    )
    arm_inactive = ClassArm(
        school_id=school_a.id,
        class_level_id=level_a.id,
        name="B",
        capacity=40,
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
    db.add_all([term_a, term_b, arm_a, arm_inactive, level_b])
    db.flush()

    arm_b = ClassArm(
        school_id=school_b.id,
        class_level_id=level_b.id,
        name="A",
        capacity=40,
        is_active=True,
    )
    subject_a = Subject(
        school_id=school_a.id,
        name="Mathematics",
        code="MTH",
        is_active=True,
    )
    subject_inactive = Subject(
        school_id=school_a.id,
        name="English",
        code="ENG",
        is_active=False,
    )
    db.add_all([arm_b, subject_a, subject_inactive])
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
        school_id=school_a.id,
        admission_number="ADM-002",
        first_name="Tobi",
        last_name="Ade",
        gender=Gender.MALE,
        status=StudentStatus.ACTIVE,
    )
    student_inactive = Student(
        school_id=school_a.id,
        admission_number="ADM-003",
        first_name="Ada",
        last_name="Obi",
        gender=Gender.FEMALE,
        status=StudentStatus.WITHDRAWN,
    )
    student_b_school = Student(
        school_id=school_b.id,
        admission_number="BETA-001",
        first_name="Nia",
        last_name="Cole",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    db.add_all([student_a, student_b, student_inactive, student_b_school])
    db.flush()

    enrollment_a = Enrollment(
        school_id=school_a.id,
        student_id=student_a.id,
        session_id=session_a.id,
        class_arm_id=arm_a.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=term_start,
    )
    enrollment_b = Enrollment(
        school_id=school_a.id,
        student_id=student_b.id,
        session_id=session_a.id,
        class_arm_id=arm_a.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=term_start,
    )
    enrollment_b_school = Enrollment(
        school_id=school_b.id,
        student_id=student_b_school.id,
        session_id=session_b.id,
        class_arm_id=arm_b.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=term_start,
    )
    db.add_all([enrollment_a, enrollment_b, enrollment_b_school])
    db.flush()

    teacher_active = Teacher(
        school_id=school_a.id,
        user_id=teacher_a.id,
        staff_number="TCH-001",
        first_name="Tina",
        last_name="Teacher",
        gender=Gender.FEMALE,
        is_active=True,
    )
    teacher_inactive = Teacher(
        school_id=school_a.id,
        staff_number="TCH-002",
        first_name="Tom",
        last_name="Teacher",
        gender=Gender.MALE,
        is_active=False,
    )
    db.add_all([teacher_active, teacher_inactive])

    db.add(
        SchoolSetting(
            school_id=school_a.id,
            result_pass_mark=Decimal("50.00"),
            show_class_position=True,
            show_subject_position=False,
            show_attendance=True,
        )
    )
    db.add_all(
        [
            AttendanceRecord(
                school_id=school_a.id,
                enrollment_id=enrollment_a.id,
                term_id=term_a.id,
                attendance_date=current_month,
                status=AttendanceStatus.PRESENT,
                recorded_by_id=admin_a.id,
            ),
            AttendanceRecord(
                school_id=school_a.id,
                enrollment_id=enrollment_b.id,
                term_id=term_a.id,
                attendance_date=current_month,
                status=AttendanceStatus.ABSENT,
                recorded_by_id=admin_a.id,
            ),
            AttendanceRecord(
                school_id=school_a.id,
                enrollment_id=enrollment_a.id,
                term_id=term_a.id,
                attendance_date=previous_month,
                status=AttendanceStatus.LATE,
                recorded_by_id=admin_a.id,
            ),
            AttendanceRecord(
                school_id=school_a.id,
                enrollment_id=enrollment_b.id,
                term_id=term_a.id,
                attendance_date=previous_month,
                status=AttendanceStatus.EXCUSED,
                recorded_by_id=admin_a.id,
            ),
            AttendanceRecord(
                school_id=school_b.id,
                enrollment_id=enrollment_b_school.id,
                term_id=term_b.id,
                attendance_date=current_month,
                status=AttendanceStatus.PRESENT,
                recorded_by_id=admin_b.id,
            ),
        ]
    )

    fee_category = FeeCategory(
        school_id=school_a.id,
        name="Tuition",
        code="TUITION",
        is_active=True,
    )
    db.add(fee_category)
    db.flush()

    fee_structure = FeeStructure(
        school_id=school_a.id,
        session_id=session_a.id,
        term_id=term_a.id,
        class_level_id=level_a.id,
        category_id=fee_category.id,
        amount=Decimal("100.00"),
        is_mandatory=True,
        due_date=term_end,
    )
    db.add(fee_structure)
    db.flush()

    student_fee = StudentFee(
        school_id=school_a.id,
        enrollment_id=enrollment_a.id,
        fee_structure_id=fee_structure.id,
        amount_due=Decimal("100.00"),
        amount_paid=Decimal("40.00"),
        status=FeeStatus.PARTIAL,
    )
    db.add(student_fee)
    db.flush()

    db.add(
        Payment(
            school_id=school_a.id,
            student_fee_id=student_fee.id,
            amount=Decimal("40.00"),
            method=PaymentMethod.BANK_TRANSFER,
            reference="PAY-001",
            receipt_number="REC-001",
            paid_on=today,
            received_by_id=admin_a.id,
        )
    )

    db.add_all(
        [
            Result(
                school_id=school_a.id,
                enrollment_id=enrollment_a.id,
                term_id=term_a.id,
                subject_id=subject_a.id,
                status=ResultStatus.PUBLISHED,
                total_score=Decimal("85.00"),
                grade="A",
                published_by_id=admin_a.id,
                published_at=datetime.now(UTC),
            ),
            Result(
                school_id=school_a.id,
                enrollment_id=enrollment_b.id,
                term_id=term_a.id,
                subject_id=subject_a.id,
                status=ResultStatus.DRAFT,
                total_score=Decimal("30.00"),
                grade="F",
                entered_by_id=admin_a.id,
            ),
        ]
    )

    db.add_all(
        [
            GeneratedReport(
                school_id=school_a.id,
                term_id=term_a.id,
                enrollment_id=enrollment_a.id,
                generated_by_id=admin_a.id,
                report_type=ReportType.STUDENT,
                filename="student.pdf",
                content=b"%PDF-1.4",
                student_count=1,
                pass_mark="50.00",
            ),
            GeneratedReport(
                school_id=school_a.id,
                term_id=term_a.id,
                class_arm_id=arm_a.id,
                generated_by_id=admin_a.id,
                report_type=ReportType.CLASS,
                filename="class.pdf",
                content=b"%PDF-1.4",
                student_count=2,
                pass_mark="50.00",
            ),
        ]
    )
    db.commit()

    return DashboardFixture(
        today=today,
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        admin_b=admin_b,
        principal_a=principal_a,
        accountant_a=accountant_a,
        teacher_a=teacher_a,
        platform_admin=platform_admin,
        session_a=session_a,
        term_a=term_a,
        level_a=level_a,
        arm_a=arm_a,
        subject_a=subject_a,
        student_a=student_a,
        enrollment_a=enrollment_a,
    )


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_dashboard_returns_real_school_aggregates(
    client: TestClient, dashboard_data: DashboardFixture
) -> None:
    _login(client, dashboard_data.admin_a.email)
    response = client.get(
        DASHBOARD_URL,
        headers=_school_headers(dashboard_data.school_a.id),
        params={"months": 3},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["trend_months"] == 3
    assert payload["generated_at"]

    overview = payload["overview"]
    assert overview["students"] == 3
    assert overview["active_students"] == 2
    assert overview["enrollments"] == 2
    assert overview["active_enrollments"] == 2
    assert overview["teachers"] == 2
    assert overview["active_teachers"] == 1
    assert overview["subjects"] == 2
    assert overview["active_subjects"] == 1
    assert overview["class_arms"] == 2
    assert overview["active_class_arms"] == 1
    assert overview["fee_structures"] == 1
    assert overview["student_fees"] == 1
    assert overview["payments"] == 1
    assert overview["published_results"] == 1
    assert overview["generated_reports"] == 2

    attendance = payload["attendance"]
    assert attendance["total_records"] == 4
    assert attendance["present"] == 1
    assert attendance["absent"] == 1
    assert attendance["late"] == 1
    assert attendance["excused"] == 1
    assert _decimal(attendance["attendance_rate"]) == Decimal("50.00")
    assert len(attendance["trend"]) == 3
    assert attendance["trend"][0]["total"] == 0
    assert attendance["trend"][1]["period"] == _period(dashboard_data.today, -1)
    assert attendance["trend"][1]["total"] == 2
    assert attendance["trend"][2]["period"] == _period(dashboard_data.today, 0)
    assert attendance["trend"][2]["present"] == 1
    assert attendance["trend"][2]["absent"] == 1
    assert _decimal(attendance["trend"][2]["attendance_rate"]) == Decimal("50.00")

    finance = payload["finance"]
    assert finance["student_fee_count"] == 1
    assert _decimal(finance["total_due"]) == Decimal("100.00")
    assert _decimal(finance["total_paid"]) == Decimal("40.00")
    assert _decimal(finance["total_balance"]) == Decimal("60.00")
    assert _decimal(finance["collection_rate"]) == Decimal("40.00")
    assert finance["partial"] == 1
    assert finance["payment_trend"][-1]["payment_count"] == 1
    assert _decimal(finance["payment_trend"][-1]["total_amount"]) == Decimal("40.00")
    bank_transfer = next(
        item for item in finance["payments_by_method"] if item["method"] == "bank_transfer"
    )
    assert bank_transfer["payment_count"] == 1
    assert _decimal(bank_transfer["total_amount"]) == Decimal("40.00")

    results = payload["results"]
    assert _decimal(results["pass_mark"]) == Decimal("50.00")
    assert results["published_results"] == 1
    assert results["passed_results"] == 1
    assert _decimal(results["pass_rate"]) == Decimal("100.00")
    status_counts = {item["status"]: item["count"] for item in results["results_by_status"]}
    assert status_counts["draft"] == 1
    assert status_counts["published"] == 1
    assert status_counts["approved"] == 0
    assert results["grade_distribution"] == [{"grade": "A", "count": 1}]
    assert results["subject_performance"] == [
        {
            "id": str(dashboard_data.subject_a.id),
            "label": "Mathematics",
            "result_count": 1,
            "average_score": "85.00",
        }
    ]
    assert results["class_performance"][0]["label"] == "JSS 1"
    assert _decimal(results["class_performance"][0]["average_score"]) == Decimal("85.00")

    reports = payload["reports"]
    assert reports["total_reports"] == 2
    assert reports["student_reports"] == 1
    assert reports["class_reports"] == 1
    assert reports["total_students_printed"] == 3
    report_counts = {item["report_type"]: item["count"] for item in reports["reports_by_type"]}
    assert report_counts == {"student": 1, "class": 1}

    assert "Zara" not in response.text
    assert "ADM-001" not in response.text


def test_dashboard_is_school_scoped(client: TestClient, dashboard_data: DashboardFixture) -> None:
    _login(client, dashboard_data.admin_b.email)
    response = client.get(
        DASHBOARD_URL,
        headers=_school_headers(dashboard_data.school_b.id),
        params={"months": 1},
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["overview"]["students"] == 1
    assert payload["overview"]["published_results"] == 0
    assert payload["attendance"]["total_records"] == 1
    assert _decimal(payload["attendance"]["attendance_rate"]) == Decimal("100.00")
    assert _decimal(payload["finance"]["total_due"]) == Decimal("0.00")

    cross_school = client.get(
        DASHBOARD_URL,
        headers=_school_headers(dashboard_data.school_a.id),
        params={"months": 1},
    )
    assert cross_school.status_code == 403


def test_dashboard_requires_school_read_role(
    client: TestClient, dashboard_data: DashboardFixture
) -> None:
    response = client.get(DASHBOARD_URL)
    assert response.status_code == 401

    for email in (
        dashboard_data.principal_a.email,
        dashboard_data.accountant_a.email,
        dashboard_data.teacher_a.email,
    ):
        _login(client, email)
        allowed = client.get(
            DASHBOARD_URL,
            headers=_school_headers(dashboard_data.school_a.id),
        )
        assert allowed.status_code == 200, allowed.text

    _login(client, dashboard_data.platform_admin.email)
    forbidden = client.get(
        DASHBOARD_URL,
        headers=_school_headers(dashboard_data.school_a.id),
    )
    assert forbidden.status_code == 403


def test_dashboard_validates_trend_months(
    client: TestClient, dashboard_data: DashboardFixture
) -> None:
    _login(client, dashboard_data.admin_a.email)
    assert client.get(DASHBOARD_URL, params={"months": 0}).status_code == 422
    assert client.get(DASHBOARD_URL, params={"months": 13}).status_code == 422


def _login(client: TestClient, email: str) -> None:
    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"


def _school_headers(school_id: object) -> dict[str, str]:
    return {TENANT_HEADER_NAME: str(school_id)}


def _add_months(source: date, months: int) -> date:
    month_index = source.month - 1 + months
    year = source.year + month_index // 12
    month = month_index % 12 + 1
    return date(year, month, 1)


def _period(source: date, offset: int) -> str:
    shifted = _add_months(source, offset)
    return f"{shifted.year:04d}-{shifted.month:02d}"


def _decimal(value: object) -> Decimal:
    return Decimal(str(value))
