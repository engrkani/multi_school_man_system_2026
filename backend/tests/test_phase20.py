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
from app.models.assessment import AssessmentComponent, GradeBand, GradingScale
from app.models.assignments import ClassTeacherAssignment, SubjectAssignment
from app.models.enrollment import Enrollment
from app.models.enums import (
    AssessmentType,
    ClassSection,
    EnrollmentStatus,
    Gender,
    RoleCode,
    RoleScope,
    SchoolStatus,
    SchoolType,
    StudentStatus,
    TermName,
)
from app.models.identity import AuditLog, Role, User
from app.models.people import Student, Teacher
from app.models.school import School, SchoolSetting
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
CONTEXT_URL = "/api/v1/tenant/context"
STUDENTS_URL = "/api/v1/students"
CLASS_LEVELS_URL = "/api/v1/class-levels"
SESSIONS_URL = "/api/v1/sessions"
RESULTS_URL = "/api/v1/results"
REPORTS_URL = "/api/v1/reports"
ATTENDANCE_URL = "/api/v1/attendance"
FEES_URL = "/api/v1/fees"
PAYMENTS_URL = "/api/v1/payments"
DASHBOARD_URL = "/api/v1/dashboard"


@dataclass(frozen=True)
class Phase20Fixture:
    school_a: School
    school_b: School
    admin_a: User
    principal_a: User
    teacher_a: User
    accountant_a: User
    parent_a: User
    admin_b: User
    platform_admin: User
    term_a: AcademicTerm
    level_a: ClassLevel
    arm_a: ClassArm
    subject_a: Subject
    student_a: Student
    enrollment_a: Enrollment
    student_b: Student
    level_b: ClassLevel
    component_ca: AssessmentComponent
    component_exam: AssessmentComponent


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
def phase20_data(db: Session) -> Phase20Fixture:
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
            RoleCode.TEACHER,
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

    def make_user(*, school_id: object | None, role: Role, email: str, first_name: str) -> User:
        return User(
            school_id=school_id,
            role_id=role.id,
            email=email,
            password_hash=password_hash,
            first_name=first_name,
            last_name="User",
            is_active=True,
        )

    admin_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-a@alpha.example.com",
        first_name="Ada",
    )
    principal_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.PRINCIPAL],
        email="principal-a@alpha.example.com",
        first_name="Pat",
    )
    teacher_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-a@alpha.example.com",
        first_name="Tina",
    )
    accountant_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.ACCOUNTANT],
        email="accountant-a@alpha.example.com",
        first_name="Amy",
    )
    parent_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.PARENT],
        email="parent-a@alpha.example.com",
        first_name="Paul",
    )
    admin_b = make_user(
        school_id=school_b.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-b@beta.example.com",
        first_name="Bola",
    )
    platform_admin = make_user(
        school_id=None,
        role=roles[RoleCode.PLATFORM_SUPER_ADMIN],
        email="platform@edusphere.example.com",
        first_name="Platform",
    )
    db.add_all([admin_a, principal_a, teacher_a, accountant_a, parent_a, admin_b, platform_admin])
    db.flush()

    session_a = AcademicSession(
        school_id=school_a.id,
        name="2026/2027",
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 31),
        is_active=True,
    )
    session_b = AcademicSession(
        school_id=school_b.id,
        name="2026/2027",
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 31),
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
    level_b = ClassLevel(
        school_id=school_b.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    db.add_all([session_a, session_b, level_a, level_b])
    db.flush()

    term_a = AcademicTerm(
        school_id=school_a.id,
        session_id=session_a.id,
        name=TermName.FIRST,
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 31),
        is_active=True,
    )
    term_b = AcademicTerm(
        school_id=school_b.id,
        session_id=session_b.id,
        name=TermName.FIRST,
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 31),
        is_active=True,
    )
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
    subject_a = Subject(
        school_id=school_a.id,
        name="Mathematics",
        code="MTH",
        is_active=True,
    )
    subject_b = Subject(
        school_id=school_b.id,
        name="Mathematics",
        code="MTH",
        is_active=True,
    )
    db.add_all([term_a, term_b, arm_a, arm_b, subject_a, subject_b])
    db.flush()

    student_a = Student(
        school_id=school_a.id,
        admission_number="ADM-001",
        first_name="Zara",
        last_name="Alpha",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    student_b = Student(
        school_id=school_b.id,
        admission_number="BETA-001",
        first_name="Nia",
        last_name="Beta",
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

    teacher_profile_a = Teacher(
        school_id=school_a.id,
        user_id=teacher_a.id,
        staff_number="TCH-001",
        first_name="Tina",
        last_name="Teacher",
        gender=Gender.FEMALE,
        is_active=True,
    )
    db.add(teacher_profile_a)
    db.flush()
    db.add(
        SubjectAssignment(
            school_id=school_a.id,
            session_id=session_a.id,
            class_arm_id=arm_a.id,
            subject_id=subject_a.id,
            teacher_id=teacher_profile_a.id,
        )
    )
    component_ca = AssessmentComponent(
        school_id=school_a.id,
        name="Continuous Assessment",
        code="CA",
        component_type=AssessmentType.CONTINUOUS_ASSESSMENT,
        max_score=Decimal("15.00"),
        sort_order=1,
        is_active=True,
    )
    component_exam = AssessmentComponent(
        school_id=school_a.id,
        name="Examination",
        code="EXM",
        component_type=AssessmentType.EXAMINATION,
        max_score=Decimal("25.00"),
        sort_order=2,
        is_active=True,
    )
    db.add_all([component_ca, component_exam])

    scale = GradingScale(
        school_id=school_a.id,
        name="Default Scale",
        is_default=True,
    )
    db.add(scale)
    db.flush()
    db.add_all(
        [
            GradeBand(
                school_id=school_a.id,
                grading_scale_id=scale.id,
                grade="A",
                min_score=Decimal("25.00"),
                max_score=Decimal("100.00"),
                remark="Excellent",
                sort_order=1,
            ),
            GradeBand(
                school_id=school_a.id,
                grading_scale_id=scale.id,
                grade="B",
                min_score=Decimal("0.00"),
                max_score=Decimal("24.99"),
                remark="Good",
                sort_order=2,
            ),
            SchoolSetting(
                school_id=school_a.id,
                result_pass_mark=Decimal("20.00"),
                show_class_position=True,
                show_subject_position=True,
                show_attendance=True,
                report_card_footer_note="Phase 20 verification.",
            ),
        ]
    )
    db.commit()

    return Phase20Fixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        principal_a=principal_a,
        teacher_a=teacher_a,
        accountant_a=accountant_a,
        parent_a=parent_a,
        admin_b=admin_b,
        platform_admin=platform_admin,
        term_a=term_a,
        level_a=level_a,
        arm_a=arm_a,
        subject_a=subject_a,
        student_a=student_a,
        enrollment_a=enrollment_a,
        student_b=student_b,
        level_b=level_b,
        component_ca=component_ca,
        component_exam=component_exam,
    )


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_phase20_protected_reads_enforce_authentication_and_roles(
    client: TestClient, phase20_data: Phase20Fixture
) -> None:
    staff_reads = [
        (STUDENTS_URL, {}),
        (RESULTS_URL, {}),
        (f"{ATTENDANCE_URL}/summary", {}),
        (f"{FEES_URL}/summary", {}),
        (f"{REPORTS_URL}/history", {}),
        (DASHBOARD_URL, {}),
        (
            f"{REPORTS_URL}/student",
            {
                "enrollment_id": str(phase20_data.enrollment_a.id),
                "term_id": str(phase20_data.term_a.id),
            },
        ),
        (
            f"{REPORTS_URL}/class",
            {"term_id": str(phase20_data.term_a.id), "class_arm_id": str(phase20_data.arm_a.id)},
        ),
    ]
    all_reads = [(CLASS_LEVELS_URL, {}), *staff_reads]
    for url, params in all_reads:
        assert client.get(url, params=params).status_code == 401

    _login(client, phase20_data.parent_a.email)
    assert client.get(CLASS_LEVELS_URL).status_code == 200
    for url, params in staff_reads:
        assert client.get(url, params=params).status_code == 403

    _login(client, phase20_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(phase20_data.school_a.id)}
    for url, params in all_reads:
        response = client.get(url, params=params, headers=headers)
        assert response.status_code == 403

    for email in (
        phase20_data.admin_a.email,
        phase20_data.principal_a.email,
        phase20_data.teacher_a.email,
        phase20_data.accountant_a.email,
    ):
        _login(client, email)
        for url, params in all_reads:
            response = client.get(url, params=params)
            is_report = url in {f"{REPORTS_URL}/student", f"{REPORTS_URL}/class"}
            if is_report and email == phase20_data.teacher_a.email:
                allowed_statuses = (403,)
            elif is_report:
                allowed_statuses = (200, 409)
            else:
                allowed_statuses = (200,)
            assert response.status_code in allowed_statuses, (email, url, response.text)


def test_phase20_tenant_isolation_matrix_and_audit(
    client: TestClient, phase20_data: Phase20Fixture, db: Session
) -> None:
    _login(client, phase20_data.admin_a.email)
    denied = client.get(
        STUDENTS_URL,
        headers={TENANT_HEADER_NAME: str(phase20_data.school_b.id)},
    )
    assert denied.status_code == 403
    assert str(phase20_data.school_b.id) not in denied.text

    assert client.get(f"{STUDENTS_URL}/{phase20_data.student_b.id}").status_code == 404
    assert client.get(f"{CLASS_LEVELS_URL}/{phase20_data.level_b.id}").status_code == 404

    _login(client, phase20_data.platform_admin.email)
    assert client.get(CONTEXT_URL).status_code == 200
    assert client.get(CONTEXT_URL, headers={TENANT_HEADER_NAME: "not-a-uuid"}).status_code == 400
    selected = client.get(
        CONTEXT_URL,
        headers={TENANT_HEADER_NAME: str(phase20_data.school_b.id)},
    )
    assert selected.status_code == 200
    assert selected.json()["school"]["id"] == str(phase20_data.school_b.id)
    assert selected.json()["selected_by_platform"] is True

    db.expire_all()
    audit_rows = db.scalars(select(AuditLog).where(AuditLog.action == "tenant.access_denied")).all()
    assert len(audit_rows) == 1
    assert audit_rows[0].user_id == phase20_data.admin_a.id
    assert audit_rows[0].school_id == phase20_data.school_a.id
    assert audit_rows[0].details["reason"] == "school_scope_mismatch"
    assert audit_rows[0].details["requested_school_id"] == str(phase20_data.school_b.id)


def test_phase20_end_to_end_workflow_and_redaction(
    client: TestClient, phase20_data: Phase20Fixture, db: Session
) -> None:
    _login(client, phase20_data.admin_a.email)

    attendance = client.post(
        ATTENDANCE_URL,
        json={
            "enrollment_id": str(phase20_data.enrollment_a.id),
            "term_id": str(phase20_data.term_a.id),
            "attendance_date": date.today().isoformat(),
            "status": "present",
            "notes": "  phase 20 attendance  ",
        },
    )
    assert attendance.status_code == 201, attendance.text
    attendance_summary = client.get(f"{ATTENDANCE_URL}/summary")
    assert attendance_summary.status_code == 200
    assert attendance_summary.json()["total_records"] == 1
    assert attendance_summary.json()["present"] == 1

    _login(client, phase20_data.teacher_a.email)
    result = client.post(
        RESULTS_URL,
        json={
            "enrollment_id": str(phase20_data.enrollment_a.id),
            "term_id": str(phase20_data.term_a.id),
            "subject_id": str(phase20_data.subject_a.id),
            "scores": [
                {"component_id": str(phase20_data.component_ca.id), "score": "15.00"},
                {"component_id": str(phase20_data.component_exam.id), "score": "25.00"},
            ],
        },
    )
    assert result.status_code == 201, result.text
    result_id = result.json()["id"]

    teacher_profile = db.scalar(
        select(Teacher).where(
            Teacher.school_id == phase20_data.school_a.id,
            Teacher.user_id == phase20_data.teacher_a.id,
        )
    )
    assert teacher_profile is not None
    db.add(
        ClassTeacherAssignment(
            school_id=phase20_data.school_a.id,
            session_id=phase20_data.term_a.session_id,
            class_arm_id=phase20_data.arm_a.id,
            teacher_id=teacher_profile.id,
        )
    )
    db.commit()
    _login(client, phase20_data.teacher_a.email)
    calculation = client.post(
        f"{RESULTS_URL}/calculate",
        json={
            "term_id": str(phase20_data.term_a.id),
            "class_arm_id": str(phase20_data.arm_a.id),
            "subject_id": str(phase20_data.subject_a.id),
        },
    )
    assert calculation.status_code == 200, calculation.text
    calculated = next(item for item in calculation.json() if item["id"] == result_id)
    assert calculated["status"] == "draft"
    assert calculated["total_score"] == "100.00"
    assert calculated["grade"] == "A"

    for action, email in (
        ("submit", phase20_data.teacher_a.email),
        ("verify", phase20_data.admin_a.email),
        ("approve", phase20_data.principal_a.email),
        ("publish", phase20_data.admin_a.email),
    ):
        _login(client, email)
        transition = client.post(f"{RESULTS_URL}/{result_id}/{action}")
        assert transition.status_code == 200, (action, transition.text)

    _login(client, phase20_data.admin_a.email)
    published = client.get(f"{RESULTS_URL}/{result_id}")
    assert published.json()["status"] == "published"
    assert len(published.json()["status_history"]) == 5

    student_report = client.get(
        f"{REPORTS_URL}/student",
        params={
            "enrollment_id": str(phase20_data.enrollment_a.id),
            "term_id": str(phase20_data.term_a.id),
        },
    )
    assert student_report.status_code == 200, student_report.text
    assert student_report.content.startswith(b"%PDF")
    assert student_report.headers["x-report-student-count"] == "1"

    class_report = client.get(
        f"{REPORTS_URL}/class",
        params={
            "term_id": str(phase20_data.term_a.id),
            "class_arm_id": str(phase20_data.arm_a.id),
        },
    )
    assert class_report.status_code == 200, class_report.text
    assert class_report.content.startswith(b"%PDF")

    history = client.get(f"{REPORTS_URL}/history")
    assert history.status_code == 200
    assert len(history.json()) == 2
    report_id = history.json()[0]["id"]
    preview = client.get(f"{REPORTS_URL}/{report_id}/preview")
    download = client.get(f"{REPORTS_URL}/{report_id}/download")
    assert preview.status_code == 200
    assert download.status_code == 200
    assert "inline" in preview.headers["content-disposition"]
    assert "attachment" in download.headers["content-disposition"]

    category = client.post(
        f"{FEES_URL}/categories",
        json={"name": "Tuition", "code": "TUITION"},
    )
    assert category.status_code == 201, category.text
    structure = client.post(
        f"{FEES_URL}/structures",
        json={
            "session_id": str(phase20_data.term_a.session_id),
            "term_id": str(phase20_data.term_a.id),
            "class_level_id": str(phase20_data.level_a.id),
            "category_id": category.json()["id"],
            "amount": "100.00",
            "due_date": date.today().isoformat(),
        },
    )
    assert structure.status_code == 201, structure.text
    student_fee = client.post(
        f"{FEES_URL}/student",
        json={
            "enrollment_id": str(phase20_data.enrollment_a.id),
            "fee_structure_id": structure.json()["id"],
        },
    )
    assert student_fee.status_code == 201, student_fee.text
    payment = client.post(
        PAYMENTS_URL,
        json={
            "student_fee_id": student_fee.json()["id"],
            "amount": "40.00",
            "method": "bank_transfer",
            "reference": "PHASE20-REF-001",
            "receipt_number": "PHASE20-RCP-001",
            "paid_on": date.today().isoformat(),
            "notes": "sensitive-payment-note",
        },
    )
    assert payment.status_code == 201, payment.text

    rejected_extra_field = client.post(
        SESSIONS_URL,
        json={
            "name": "2027/2028",
            "start_date": "2027-09-01",
            "end_date": "2028-07-31",
            "school_id": str(phase20_data.school_b.id),
        },
    )
    assert rejected_extra_field.status_code == 422

    dashboard = client.get(DASHBOARD_URL, params={"months": 2})
    assert dashboard.status_code == 200, dashboard.text
    payload = dashboard.json()
    assert payload["overview"]["students"] == 1
    assert payload["overview"]["published_results"] == 1
    assert payload["overview"]["generated_reports"] == 2
    assert payload["attendance"]["total_records"] == 1
    assert payload["attendance"]["present"] == 1
    assert _decimal(payload["finance"]["total_due"]) == Decimal("100.00")
    assert _decimal(payload["finance"]["total_paid"]) == Decimal("40.00")
    assert payload["finance"]["partial"] == 1
    assert _decimal(payload["results"]["pass_mark"]) == Decimal("20.00")
    assert payload["results"]["published_results"] == 1
    assert payload["results"]["passed_results"] == 1
    assert "Zara" not in dashboard.text
    assert "ADM-001" not in dashboard.text

    db.expire_all()
    payment_audit = db.scalar(
        select(AuditLog)
        .where(AuditLog.action == "school.payment_recorded")
        .order_by(AuditLog.created_at.desc())
    )
    assert payment_audit is not None
    assert "sensitive-payment-note" not in str(payment_audit.details)
    assert "password" not in str(payment_audit.details).lower()
    assert (
        db.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.action == "school.result_published")
        )
        == 1
    )


def _login(client: TestClient, email: str) -> dict[str, object]:
    client.headers.pop(TENANT_HEADER_NAME, None)
    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    payload = response.json()
    client.headers["Authorization"] = f"Bearer {payload['access_token']}"
    return payload


def _decimal(value: object) -> Decimal:
    return Decimal(str(value))
