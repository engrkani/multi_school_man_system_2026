from base64 import b64decode
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from re import findall

import pytest
from app.auth.security import hash_password
from app.core.config import get_settings
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import (
    AcademicSession,
    AcademicTerm,
    ClassArm,
    ClassLevel,
    Subject,
)
from app.models.assessment import (
    AssessmentComponent,
    GradeBand,
    GradingScale,
    Result,
    ResultScore,
    ResultStatusHistory,
)
from app.models.assessment_config import StudentTermOutcome
from app.models.assignments import ClassTeacherAssignment, SubjectAssignment
from app.models.enrollment import Enrollment
from app.models.enums import (
    AssessmentType,
    ClassSection,
    EnrollmentStatus,
    Gender,
    ReportType,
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
from app.models.reports import GeneratedReport, ReportVerificationLink
from app.models.school import School, SchoolSetting
from app.models.student_portal import StudentPortalCredential
from app.services import reports as reports_service
from app.services import results as results_service
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
COMPONENTS_URL = "/api/v1/assessment-components"
SCALES_URL = "/api/v1/grading-scales"
ASSIGNMENTS_URL = "/api/v1/subject-assignments"
RESULTS_URL = "/api/v1/results"
CALCULATE_URL = f"{RESULTS_URL}/calculate"
REPORTS_URL = "/api/v1/reports"
STUDENT_REPORT_URL = f"{REPORTS_URL}/student"
CLASS_REPORT_URL = f"{REPORTS_URL}/class"
REPORT_HISTORY_URL = f"{REPORTS_URL}/history"
CONFIG_URL = "/api/v1/assessment-configs"
FORM_MASTER_REMARKS_URL = "/api/v1/remarks/form-master"
PRINCIPAL_REMARKS_URL = "/api/v1/remarks/principal"
PROMOTION_URL = "/api/v1/remarks/promotion"
PORTAL_LOGIN_URL = "/api/v1/student-portal/auth/login"
PNG_LOGO_A = b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAYCAIAAAAUMWhjAAAANElEQVR4nGPkUbJgoCVgoqnpDKMWEAFG44AgGA0igmA0iAiC0SAiCEaDiCAYDSKCgOZBBACCLACWQV8wSwAAAABJRU5ErkJggg=="
)
PNG_LOGO_B = b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAYCAIAAAAUMWhjAAAANElEQVR4nGM8IafBQEvARFPTGUYtIAKMxgFBMBpEBMFoEBEEo0FEEIwGEUEwGkQEAc2DCAB5wgE+eny+fQAAAABJRU5ErkJggg=="
)


def _transition_url(result_id: object, action: str) -> str:
    return f"{RESULTS_URL}/{result_id}/{action}"


@dataclass(frozen=True)
class ResultFixture:
    school_a: School
    school_b: School
    admin_a: User
    teacher_a: User
    teacher_other_a: User
    teacher_unlinked_a: User
    principal_a: User
    accountant_a: User
    parent_a: User
    admin_b: User
    platform_admin: User
    session_a: AcademicSession
    inactive_session_a: AcademicSession
    other_session_a: AcademicSession
    session_b: AcademicSession
    term_a1: AcademicTerm
    term_a2: AcademicTerm
    other_term_a: AcademicTerm
    term_b: AcademicTerm
    level_a: ClassLevel
    inactive_level_a: ClassLevel
    level_b: ClassLevel
    arm_a: ClassArm
    inactive_arm_a: ClassArm
    inactive_level_arm_a: ClassArm
    arm_b: ClassArm
    subject_math: Subject
    subject_english: Subject
    inactive_subject_a: Subject
    subject_b: Subject
    student_a1: Student
    student_a2: Student
    student_b: Student
    enrollment_a1: Enrollment
    enrollment_a2: Enrollment
    enrollment_b: Enrollment
    teacher_profile_a: Teacher
    teacher_profile_other: Teacher
    teacher_profile_inactive: Teacher
    component_ca: AssessmentComponent
    component_exam: AssessmentComponent
    component_inactive: AssessmentComponent
    component_b: AssessmentComponent
    scale_a: GradingScale
    scale_b: GradingScale
    band_a: GradeBand
    assignment_math: SubjectAssignment
    existing_result: Result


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
def result_data(db: Session) -> ResultFixture:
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
    teacher_other_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-other-a@alpha.example.com",
        first_name="Tola",
        last_name="Other",
    )
    teacher_unlinked_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.TEACHER],
        email="teacher-unlinked-a@alpha.example.com",
        first_name="Tayo",
        last_name="Unlinked",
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
            teacher_other_a,
            teacher_unlinked_a,
            principal_a,
            accountant_a,
            parent_a,
            admin_b,
            platform_admin,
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
    inactive_session_a = AcademicSession(
        school_id=school_a.id,
        name="2025/2026",
        start_date=date(2025, 9, 1),
        end_date=date(2026, 7, 31),
        is_active=False,
    )
    other_session_a = AcademicSession(
        school_id=school_a.id,
        name="2024/2025",
        start_date=date(2024, 9, 1),
        end_date=date(2025, 7, 31),
        is_active=False,
    )
    session_b = AcademicSession(
        school_id=school_b.id,
        name="2026/2027",
        start_date=date(2026, 9, 1),
        end_date=date(2027, 7, 31),
        is_active=True,
    )
    db.add_all([session_a, inactive_session_a, other_session_a, session_b])
    db.flush()

    term_a1 = AcademicTerm(
        school_id=school_a.id,
        session_id=session_a.id,
        name=TermName.FIRST,
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 15),
        is_active=True,
    )
    term_a2 = AcademicTerm(
        school_id=school_a.id,
        session_id=session_a.id,
        name=TermName.SECOND,
        start_date=date(2027, 1, 10),
        end_date=date(2027, 4, 5),
        is_active=False,
    )
    other_term_a = AcademicTerm(
        school_id=school_a.id,
        session_id=other_session_a.id,
        name=TermName.FIRST,
        start_date=date(2024, 9, 1),
        end_date=date(2024, 12, 15),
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
    db.add_all([term_a1, term_a2, other_term_a, term_b])
    db.flush()

    level_a = ClassLevel(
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
    db.add_all([level_a, inactive_level_a, level_b])
    db.flush()

    arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=level_a.id,
        name="A",
        capacity=40,
        is_active=True,
    )
    inactive_arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=level_a.id,
        name="B",
        capacity=40,
        is_active=False,
    )
    inactive_level_arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=inactive_level_a.id,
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
    db.add_all([arm_a, inactive_arm_a, inactive_level_arm_a, arm_b])
    db.flush()

    subject_math = Subject(
        school_id=school_a.id,
        name="Mathematics",
        code="MTH",
        description="Core mathematics",
        is_active=True,
    )
    subject_english = Subject(
        school_id=school_a.id,
        name="English Language",
        code="ENG",
        description=None,
        is_active=True,
    )
    inactive_subject_a = Subject(
        school_id=school_a.id,
        name="Archived Subject",
        code="ARC",
        description=None,
        is_active=False,
    )
    subject_b = Subject(
        school_id=school_b.id,
        name="Mathematics",
        code="MTH",
        description=None,
        is_active=True,
    )
    db.add_all([subject_math, subject_english, inactive_subject_a, subject_b])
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
    student_b = Student(
        school_id=school_b.id,
        admission_number="ADM-001",
        first_name="Zara",
        last_name="Bello",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    db.add_all([student_a1, student_a2, student_b])
    db.flush()

    enrollment_a1 = Enrollment(
        school_id=school_a.id,
        student_id=student_a1.id,
        session_id=session_a.id,
        class_arm_id=arm_a.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2026, 9, 1),
    )
    enrollment_a2 = Enrollment(
        school_id=school_a.id,
        student_id=student_a2.id,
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
    db.add_all([enrollment_a1, enrollment_a2, enrollment_b])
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
    teacher_profile_inactive = Teacher(
        school_id=school_a.id,
        staff_number="STF-003",
        first_name="Tayo",
        last_name="Inactive",
        gender=Gender.MALE,
        is_active=False,
    )
    db.add_all(
        [
            teacher_profile_a,
            teacher_profile_other,
            teacher_profile_inactive,
        ]
    )
    db.flush()

    component_ca = AssessmentComponent(
        school_id=school_a.id,
        name="Continuous Assessment",
        code="CA",
        component_type=AssessmentType.CONTINUOUS_ASSESSMENT,
        max_score=Decimal("20.00"),
        sort_order=1,
        is_active=True,
    )
    component_exam = AssessmentComponent(
        school_id=school_a.id,
        name="Examination",
        code="EXAM",
        component_type=AssessmentType.EXAMINATION,
        max_score=Decimal("80.00"),
        sort_order=2,
        is_active=True,
    )
    component_inactive = AssessmentComponent(
        school_id=school_a.id,
        name="Inactive Component",
        code="OLD",
        component_type=AssessmentType.CONTINUOUS_ASSESSMENT,
        max_score=Decimal("10.00"),
        sort_order=3,
        is_active=False,
    )
    component_b = AssessmentComponent(
        school_id=school_b.id,
        name="Beta Component",
        code="BETA",
        component_type=AssessmentType.CONTINUOUS_ASSESSMENT,
        max_score=Decimal("20.00"),
        sort_order=1,
        is_active=True,
    )
    db.add_all([component_ca, component_exam, component_inactive, component_b])
    db.flush()

    scale_a = GradingScale(
        school_id=school_a.id,
        name="Standard Scale",
        description="Default grading scale",
        is_default=True,
    )
    scale_b = GradingScale(
        school_id=school_b.id,
        name="Beta Scale",
        description=None,
        is_default=True,
    )
    db.add_all([scale_a, scale_b])
    db.flush()

    band_a = GradeBand(
        school_id=school_a.id,
        grading_scale_id=scale_a.id,
        grade="A",
        min_score=Decimal("70.00"),
        max_score=Decimal("100.00"),
        remark="Excellent",
        sort_order=1,
    )
    db.add(band_a)
    db.flush()

    assignment_math = SubjectAssignment(
        school_id=school_a.id,
        session_id=session_a.id,
        class_arm_id=arm_a.id,
        subject_id=subject_math.id,
        teacher_id=teacher_profile_a.id,
    )
    db.add(assignment_math)
    db.flush()

    existing_result = Result(
        school_id=school_a.id,
        enrollment_id=enrollment_a1.id,
        term_id=term_a1.id,
        subject_id=subject_math.id,
        status=ResultStatus.DRAFT,
        entered_by_id=admin_a.id,
    )
    db.add(existing_result)
    db.flush()
    db.add_all(
        [
            ResultScore(
                school_id=school_a.id,
                result_id=existing_result.id,
                component_id=component_ca.id,
                score=Decimal("10.00"),
            ),
            ResultScore(
                school_id=school_a.id,
                result_id=existing_result.id,
                component_id=component_exam.id,
                score=Decimal("40.00"),
            ),
            ResultStatusHistory(
                school_id=school_a.id,
                result_id=existing_result.id,
                from_status=None,
                to_status=ResultStatus.DRAFT,
                changed_by_id=admin_a.id,
                note="Initial result entry.",
            ),
        ]
    )
    db.commit()

    return ResultFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        teacher_a=teacher_a,
        teacher_other_a=teacher_other_a,
        teacher_unlinked_a=teacher_unlinked_a,
        principal_a=principal_a,
        accountant_a=accountant_a,
        parent_a=parent_a,
        admin_b=admin_b,
        platform_admin=platform_admin,
        session_a=session_a,
        inactive_session_a=inactive_session_a,
        other_session_a=other_session_a,
        session_b=session_b,
        term_a1=term_a1,
        term_a2=term_a2,
        other_term_a=other_term_a,
        term_b=term_b,
        level_a=level_a,
        inactive_level_a=inactive_level_a,
        level_b=level_b,
        arm_a=arm_a,
        inactive_arm_a=inactive_arm_a,
        inactive_level_arm_a=inactive_level_arm_a,
        arm_b=arm_b,
        subject_math=subject_math,
        subject_english=subject_english,
        inactive_subject_a=inactive_subject_a,
        subject_b=subject_b,
        student_a1=student_a1,
        student_a2=student_a2,
        student_b=student_b,
        enrollment_a1=enrollment_a1,
        enrollment_a2=enrollment_a2,
        enrollment_b=enrollment_b,
        teacher_profile_a=teacher_profile_a,
        teacher_profile_other=teacher_profile_other,
        teacher_profile_inactive=teacher_profile_inactive,
        component_ca=component_ca,
        component_exam=component_exam,
        component_inactive=component_inactive,
        component_b=component_b,
        scale_a=scale_a,
        scale_b=scale_b,
        band_a=band_a,
        assignment_math=assignment_math,
        existing_result=existing_result,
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


def _component_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "name": "Project",
        "code": "PRJ",
        "component_type": AssessmentType.CONTINUOUS_ASSESSMENT.value,
        "max_score": "15.00",
        "sort_order": 4,
    }
    payload.update(overrides)
    return payload


def _band_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "grade": "B",
        "min_score": "60.00",
        "max_score": "69.99",
        "remark": "Good",
        "sort_order": 2,
    }
    payload.update(overrides)
    return payload


def _result_payload(
    result_data: ResultFixture,
    *,
    enrollment_id: object | None = None,
    term_id: object | None = None,
    subject_id: object | None = None,
    scores: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "enrollment_id": str(enrollment_id or result_data.enrollment_a2.id),
        "term_id": str(term_id or result_data.term_a1.id),
        "subject_id": str(subject_id or result_data.subject_math.id),
    }
    if scores is not None:
        payload["scores"] = scores
    return payload


def _score_payload(
    result_data: ResultFixture,
    component_id: object,
    score: str,
) -> dict[str, object]:
    return {"component_id": str(component_id), "score": score}


def _calculation_payload(
    result_data: ResultFixture,
    *,
    term_id: object | None = None,
    class_arm_id: object | None = None,
    subject_id: object | None = None,
) -> dict[str, object]:
    return {
        "term_id": str(term_id or result_data.term_a1.id),
        "class_arm_id": str(class_arm_id or result_data.arm_a.id),
        "subject_id": str(subject_id or result_data.subject_math.id),
    }


def _add_grade_band(
    db: Session,
    result_data: ResultFixture,
    *,
    grade: str,
    min_score: str,
    max_score: str,
    remark: str,
    sort_order: int,
) -> GradeBand:
    band = GradeBand(
        school_id=result_data.school_a.id,
        grading_scale_id=result_data.scale_a.id,
        grade=grade,
        min_score=Decimal(min_score),
        max_score=Decimal(max_score),
        remark=remark,
        sort_order=sort_order,
    )
    db.add(band)
    db.commit()
    return band


def _audit_count(db: Session, action: str) -> int:
    return db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == action))


def _set_result_status(db: Session, result_data: ResultFixture, status: ResultStatus) -> None:
    result = db.get(Result, result_data.existing_result.id)
    assert result is not None
    result.status = status
    db.commit()


def _add_class_teacher_assignment(
    db: Session,
    result_data: ResultFixture,
    *,
    signature_path: str | None = None,
    class_arm: ClassArm | None = None,
    teacher: Teacher | None = None,
) -> ClassTeacherAssignment:
    arm = class_arm or result_data.arm_a
    form_master = teacher or result_data.teacher_profile_a
    existing = db.scalar(
        select(ClassTeacherAssignment).where(
            ClassTeacherAssignment.school_id == result_data.school_a.id,
            ClassTeacherAssignment.session_id == result_data.session_a.id,
            ClassTeacherAssignment.class_arm_id == arm.id,
        )
    )
    if existing is not None:
        existing.teacher_id = form_master.id
        existing.signature_path = signature_path
        db.commit()
        db.refresh(existing)
        return existing
    assignment = ClassTeacherAssignment(
        school_id=result_data.school_a.id,
        session_id=result_data.session_a.id,
        class_arm_id=arm.id,
        teacher_id=form_master.id,
        signature_path=signature_path,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


def _prepare_calculated_result(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _add_grade_band(
        db,
        result_data,
        grade="B",
        min_score="0.00",
        max_score="69.99",
        remark="Good",
        sort_order=2,
    )
    _add_class_teacher_assignment(db, result_data)
    _login(client, result_data.teacher_a.email)
    response = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert response.status_code == 200
    _login(client, result_data.admin_a.email)


def _configure_report_settings(
    db: Session,
    result_data: ResultFixture,
    *,
    show_class_position: bool = True,
    show_subject_position: bool = False,
    show_attendance: bool = False,
    footer_note: str | None = "Aim for excellence.",
) -> SchoolSetting:
    settings = db.scalar(
        select(SchoolSetting).where(SchoolSetting.school_id == result_data.school_a.id)
    )
    if settings is None:
        settings = SchoolSetting(school_id=result_data.school_a.id)
        db.add(settings)
    settings.result_pass_mark = Decimal("45.00")
    settings.show_class_position = show_class_position
    settings.show_subject_position = show_subject_position
    settings.show_attendance = show_attendance
    settings.report_card_footer_note = footer_note
    db.commit()
    return settings


def _add_published_result(
    db: Session,
    result_data: ResultFixture,
    *,
    enrollment: Enrollment,
    total_score: str,
    subject_position: int,
) -> Result:
    result = Result(
        school_id=result_data.school_a.id,
        enrollment_id=enrollment.id,
        term_id=result_data.term_a1.id,
        subject_id=result_data.subject_math.id,
        status=ResultStatus.PUBLISHED,
        total_score=Decimal(total_score),
        grade="A",
        grade_remark="Excellent",
        subject_position=subject_position,
        computed_at=datetime.now(UTC),
        entered_by_id=result_data.admin_a.id,
        submitted_by_id=result_data.admin_a.id,
        verified_by_id=result_data.admin_a.id,
        approved_by_id=result_data.principal_a.id,
        published_by_id=result_data.admin_a.id,
    )
    db.add(result)
    db.flush()
    db.add_all(
        [
            ResultScore(
                school_id=result_data.school_a.id,
                result_id=result.id,
                component_id=result_data.component_ca.id,
                score=Decimal("12.00"),
            ),
            ResultScore(
                school_id=result_data.school_a.id,
                result_id=result.id,
                component_id=result_data.component_exam.id,
                score=Decimal("45.00"),
            ),
            ResultStatusHistory(
                school_id=result_data.school_a.id,
                result_id=result.id,
                from_status=None,
                to_status=ResultStatus.DRAFT,
                changed_by_id=result_data.admin_a.id,
                note="Initial result entry.",
            ),
            ResultStatusHistory(
                school_id=result_data.school_a.id,
                result_id=result.id,
                from_status=ResultStatus.APPROVED,
                to_status=ResultStatus.PUBLISHED,
                changed_by_id=result_data.admin_a.id,
                note="Published by school administrator.",
            ),
        ]
    )
    db.commit()
    return result


def _prepare_published_result(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _prepare_calculated_result(client, db, result_data)
    result_id = str(result_data.existing_result.id)
    _login(client, result_data.teacher_a.email)
    assert client.post(_transition_url(result_id, "submit")).status_code == 200
    _login(client, result_data.admin_a.email)
    assert client.post(_transition_url(result_id, "verify")).status_code == 200
    _login(client, result_data.principal_a.email)
    assert client.post(_transition_url(result_id, "approve")).status_code == 200
    _login(client, result_data.admin_a.email)
    assert client.post(_transition_url(result_id, "publish")).status_code == 200


def test_assessment_endpoints_require_authentication_and_roles(
    client: TestClient,
    result_data: ResultFixture,
) -> None:
    assert client.get(COMPONENTS_URL).status_code == 401
    assert client.get(SCALES_URL).status_code == 401
    assert client.get(ASSIGNMENTS_URL).status_code == 401
    assert client.get(RESULTS_URL).status_code == 401
    assert client.post(COMPONENTS_URL, json=_component_payload()).status_code == 401

    _login(client, result_data.teacher_a.email)
    assert client.get(COMPONENTS_URL).status_code == 200
    assert client.get(SCALES_URL).status_code == 200
    assert client.get(ASSIGNMENTS_URL).status_code == 200
    assert client.get(RESULTS_URL).status_code == 200
    assert client.post(COMPONENTS_URL, json=_component_payload()).status_code == 403
    assert (
        client.post(
            ASSIGNMENTS_URL,
            json={
                "session_id": str(result_data.session_a.id),
                "class_arm_id": str(result_data.arm_a.id),
                "subject_id": str(result_data.subject_english.id),
                "teacher_id": str(result_data.teacher_profile_a.id),
            },
        ).status_code
        == 403
    )

    _login(client, result_data.parent_a.email)
    assert client.get(COMPONENTS_URL).status_code == 403
    assert client.get(SCALES_URL).status_code == 403
    assert client.get(ASSIGNMENTS_URL).status_code == 403
    assert client.get(RESULTS_URL).status_code == 403
    assert client.get(f"{RESULTS_URL}/{result_data.existing_result.id}").status_code == 403

    _login(client, result_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(result_data.school_a.id)}
    assert client.get(COMPONENTS_URL, headers=headers).status_code == 403
    assert client.get(SCALES_URL, headers=headers).status_code == 403
    assert client.get(ASSIGNMENTS_URL, headers=headers).status_code == 403
    assert client.get(RESULTS_URL, headers=headers).status_code == 403


def test_assessment_component_crud_normalization_and_isolation(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.admin_a.email)

    response = client.post(
        COMPONENTS_URL,
        json=_component_payload(
            name="  Project Work  ",
            code=" prj_1 ",
            max_score="15.5",
        ),
    )
    assert response.status_code == 201
    payload = response.json()
    component_id = payload["id"]
    assert payload["name"] == "Project Work"
    assert payload["code"] == "PRJ_1"
    assert Decimal(str(payload["max_score"])) == Decimal("15.50")
    assert payload["is_active"] is True
    assert _audit_count(db, "school.assessment_component_created") == 1

    duplicate = client.post(COMPONENTS_URL, json=_component_payload(code="prj_1"))
    assert duplicate.status_code == 409

    for invalid_payload in (
        _component_payload(code="bad code"),
        _component_payload(max_score="0"),
        _component_payload(max_score="101"),
        _component_payload(sort_order=0),
        {**_component_payload(), "school_id": str(result_data.school_a.id)},
    ):
        assert client.post(COMPONENTS_URL, json=invalid_payload).status_code == 422

    update = client.patch(
        f"{COMPONENTS_URL}/{component_id}",
        json={
            "name": "Final Project",
            "max_score": "25.00",
            "is_active": False,
        },
    )
    assert update.status_code == 200
    assert update.json()["name"] == "Final Project"
    assert Decimal(str(update.json()["max_score"])) == Decimal("25.00")
    assert update.json()["is_active"] is False
    assert _audit_count(db, "school.assessment_component_updated") == 1

    no_op = client.patch(
        f"{COMPONENTS_URL}/{component_id}",
        json={"name": "Final Project"},
    )
    assert no_op.status_code == 200
    assert _audit_count(db, "school.assessment_component_updated") == 1
    assert client.patch(f"{COMPONENTS_URL}/{component_id}", json={"code": None}).status_code == 422

    db.refresh(result_data.component_b)
    assert client.get(f"{COMPONENTS_URL}/{result_data.component_b.id}").status_code == 404
    assert (
        client.patch(
            f"{COMPONENTS_URL}/{result_data.component_b.id}",
            json={"name": "Hidden"},
        ).status_code
        == 404
    )
    cross_headers = {TENANT_HEADER_NAME: str(result_data.school_b.id)}
    assert client.get(COMPONENTS_URL, headers=cross_headers).status_code == 403

    listing = client.get(COMPONENTS_URL)
    assert listing.status_code == 200
    codes = [item["code"] for item in listing.json()]
    assert codes == ["CA", "EXAM", "OLD", "PRJ_1"]


def test_grading_scales_bands_validation_and_default_handling(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.admin_a.email)

    response = client.post(
        SCALES_URL,
        json={
            "name": "  Junior Scale  ",
            "description": "   ",
            "is_default": True,
        },
    )
    assert response.status_code == 201
    payload = response.json()
    scale_id = payload["id"]
    assert payload["name"] == "Junior Scale"
    assert payload["description"] is None
    assert payload["is_default"] is True

    db.refresh(result_data.scale_a)
    assert result_data.scale_a.is_default is False
    assert _audit_count(db, "school.grading_scale_created") == 1

    duplicate = client.post(SCALES_URL, json={"name": "junior scale"})
    assert duplicate.status_code == 409

    band_a = client.post(f"{SCALES_URL}/{scale_id}/bands", json=_band_payload())
    assert band_a.status_code == 201
    assert band_a.json()["grade"] == "B"
    band_b = client.post(
        f"{SCALES_URL}/{scale_id}/bands",
        json=_band_payload(grade="A", min_score="70", max_score="100", sort_order=1),
    )
    assert band_b.status_code == 201
    assert _audit_count(db, "school.grade_band_created") == 2

    assert client.post(f"{SCALES_URL}/{scale_id}/bands", json=_band_payload()).status_code == 409
    assert (
        client.post(
            f"{SCALES_URL}/{scale_id}/bands",
            json=_band_payload(grade="C", min_score="65", max_score="75", sort_order=3),
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"{SCALES_URL}/{scale_id}/bands",
            json=_band_payload(grade="D", min_score="80", max_score="70", sort_order=3),
        ).status_code
        == 422
    )

    scale_profile = client.get(f"{SCALES_URL}/{scale_id}")
    assert scale_profile.status_code == 200
    assert [band["grade"] for band in scale_profile.json()["bands"]] == ["A", "B"]

    band_id = band_a.json()["id"]
    update = client.patch(
        f"{SCALES_URL}/{scale_id}/bands/{band_id}",
        json={"grade": " b ", "max_score": "69", "remark": "  Very good  "},
    )
    assert update.status_code == 200
    assert update.json()["grade"] == "B"
    assert Decimal(str(update.json()["max_score"])) == Decimal("69.00")
    assert update.json()["remark"] == "Very good"
    assert _audit_count(db, "school.grade_band_updated") == 1

    no_op = client.patch(
        f"{SCALES_URL}/{scale_id}/bands/{band_id}",
        json={"grade": "B"},
    )
    assert no_op.status_code == 200
    assert _audit_count(db, "school.grade_band_updated") == 1
    assert (
        client.patch(
            f"{SCALES_URL}/{scale_id}/bands/{band_id}",
            json={"min_score": "70"},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"{SCALES_URL}/{scale_id}/bands/{band_id}",
            json={"grade": "A"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"{SCALES_URL}/{scale_id}/bands/{band_id}",
            json={"remark": None},
        ).status_code
        == 200
    )

    assert client.get(f"{SCALES_URL}/{scale_id}/bands/{result_data.band_a.id}").status_code == 404
    db.refresh(result_data.scale_b)
    assert client.get(f"{SCALES_URL}/{result_data.scale_b.id}").status_code == 404

    scale_update = client.patch(
        f"{SCALES_URL}/{scale_id}",
        json={"name": "Senior Scale", "is_default": False},
    )
    assert scale_update.status_code == 200
    assert scale_update.json()["name"] == "Senior Scale"
    assert scale_update.json()["is_default"] is False
    assert _audit_count(db, "school.grading_scale_updated") == 1


def test_subject_assignments_validation_updates_and_isolation(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.admin_a.email)

    duplicate = client.post(
        ASSIGNMENTS_URL,
        json={
            "session_id": str(result_data.session_a.id),
            "class_arm_id": str(result_data.arm_a.id),
            "subject_id": str(result_data.subject_math.id),
            "teacher_id": str(result_data.teacher_profile_a.id),
        },
    )
    assert duplicate.status_code == 409

    response = client.post(
        ASSIGNMENTS_URL,
        json={
            "session_id": str(result_data.session_a.id),
            "class_arm_id": str(result_data.arm_a.id),
            "subject_id": str(result_data.subject_english.id),
            "teacher_id": str(result_data.teacher_profile_other.id),
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assignment_id = payload["id"]
    assert payload["subject"]["name"] == "English Language"
    assert payload["class_arm"]["class_level"]["name"] == "JSS 1"
    assert payload["teacher"]["staff_number"] == "STF-002"
    assert _audit_count(db, "school.subject_assignment_created") == 1

    for invalid_payload in (
        {
            "session_id": str(result_data.inactive_session_a.id),
            "class_arm_id": str(result_data.arm_a.id),
            "subject_id": str(result_data.subject_english.id),
            "teacher_id": str(result_data.teacher_profile_a.id),
        },
        {
            "session_id": str(result_data.session_a.id),
            "class_arm_id": str(result_data.inactive_arm_a.id),
            "subject_id": str(result_data.subject_english.id),
            "teacher_id": str(result_data.teacher_profile_a.id),
        },
        {
            "session_id": str(result_data.session_a.id),
            "class_arm_id": str(result_data.inactive_level_arm_a.id),
            "subject_id": str(result_data.subject_english.id),
            "teacher_id": str(result_data.teacher_profile_a.id),
        },
        {
            "session_id": str(result_data.session_a.id),
            "class_arm_id": str(result_data.arm_a.id),
            "subject_id": str(result_data.inactive_subject_a.id),
            "teacher_id": str(result_data.teacher_profile_a.id),
        },
        {
            "session_id": str(result_data.session_a.id),
            "class_arm_id": str(result_data.arm_a.id),
            "subject_id": str(result_data.subject_english.id),
            "teacher_id": str(result_data.teacher_profile_inactive.id),
        },
    ):
        assert client.post(ASSIGNMENTS_URL, json=invalid_payload).status_code == 409

    db.refresh(result_data.subject_b)
    assert (
        client.post(
            ASSIGNMENTS_URL,
            json={
                "session_id": str(result_data.session_a.id),
                "class_arm_id": str(result_data.arm_a.id),
                "subject_id": str(result_data.subject_b.id),
                "teacher_id": str(result_data.teacher_profile_a.id),
            },
        ).status_code
        == 404
    )
    assert (
        client.post(
            ASSIGNMENTS_URL,
            json={
                "session_id": str(result_data.session_a.id),
                "class_arm_id": str(result_data.arm_a.id),
                "subject_id": str(result_data.subject_english.id),
                "teacher_id": "00000000-0000-0000-0000-000000000000",
            },
        ).status_code
        == 404
    )

    update = client.patch(
        f"{ASSIGNMENTS_URL}/{assignment_id}",
        json={"teacher_id": str(result_data.teacher_profile_a.id)},
    )
    assert update.status_code == 200
    assert update.json()["teacher_id"] == str(result_data.teacher_profile_a.id)
    assert _audit_count(db, "school.subject_assignment_updated") == 1
    no_op = client.patch(
        f"{ASSIGNMENTS_URL}/{assignment_id}",
        json={"teacher_id": str(result_data.teacher_profile_a.id)},
    )
    assert no_op.status_code == 200
    assert _audit_count(db, "school.subject_assignment_updated") == 1
    assert (
        client.patch(
            f"{ASSIGNMENTS_URL}/{assignment_id}",
            json={"teacher_id": str(result_data.teacher_profile_inactive.id)},
        ).status_code
        == 409
    )

    listing = client.get(ASSIGNMENTS_URL)
    assert listing.status_code == 200
    assert len(listing.json()) == 2
    db.refresh(result_data.enrollment_b)
    assert client.get(f"{ASSIGNMENTS_URL}/{result_data.assignment_math.id}").status_code == 200
    assert (
        client.get(
            f"{ASSIGNMENTS_URL}/{result_data.assignment_math.id}",
            headers={TENANT_HEADER_NAME: str(result_data.school_b.id)},
        ).status_code
        == 403
    )

    _login(client, result_data.parent_a.email)
    assert client.get(ASSIGNMENTS_URL).status_code == 403


def test_subject_assignment_removal_preserves_history_and_scope(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _add_class_teacher_assignment(db, result_data)
    english_assignment = SubjectAssignment(
        school_id=result_data.school_a.id,
        session_id=result_data.session_a.id,
        class_arm_id=result_data.arm_a.id,
        subject_id=result_data.subject_english.id,
        teacher_id=result_data.teacher_profile_a.id,
    )
    db.add(english_assignment)
    db.commit()
    db.refresh(english_assignment)
    math_id = result_data.assignment_math.id

    _login(client, result_data.admin_b.email)
    assert client.delete(f"{ASSIGNMENTS_URL}/{math_id}").status_code == 404
    assert db.get(SubjectAssignment, math_id) is not None

    _login(client, result_data.teacher_a.email)
    assert client.delete(f"{ASSIGNMENTS_URL}/{math_id}").status_code == 403

    _login(client, result_data.admin_a.email)
    reassign = client.patch(
        f"{ASSIGNMENTS_URL}/{english_assignment.id}",
        json={"teacher_id": str(result_data.teacher_profile_other.id)},
    )
    assert reassign.status_code == 200
    assert reassign.json()["teacher_id"] == str(result_data.teacher_profile_other.id)
    restore = client.patch(
        f"{ASSIGNMENTS_URL}/{english_assignment.id}",
        json={"teacher_id": str(result_data.teacher_profile_a.id)},
    )
    assert restore.status_code == 200

    deletion = client.delete(f"{ASSIGNMENTS_URL}/{math_id}")
    assert deletion.status_code == 204
    assert db.get(SubjectAssignment, math_id) is None
    listing = client.get(ASSIGNMENTS_URL)
    assert str(math_id) not in [item["id"] for item in listing.json()]

    audit = db.scalar(
        select(AuditLog).where(AuditLog.action == "school.subject_assignment_deleted")
    )
    assert audit is not None
    assert audit.details["subject_id"] == str(result_data.subject_math.id)
    assert audit.details["teacher_id"] == str(result_data.teacher_profile_a.id)

    assert db.get(Teacher, result_data.teacher_profile_a.id) is not None
    assert db.get(Subject, result_data.subject_math.id) is not None
    assert db.get(ClassArm, result_data.arm_a.id) is not None
    assert db.get(Enrollment, result_data.enrollment_a1.id) is not None
    result = db.get(Result, result_data.existing_result.id)
    assert result is not None
    assert (
        db.scalar(
            select(func.count()).select_from(ResultScore).where(ResultScore.result_id == result.id)
        )
        == 2
    )

    _login(client, result_data.teacher_a.email)
    assert client.post(RESULTS_URL, json=_result_payload(result_data)).status_code == 403
    other_subject = client.post(
        RESULTS_URL,
        json=_result_payload(result_data, subject_id=result_data.subject_english.id),
    )
    assert other_subject.status_code == 201
    class_marks = client.get(f"{RESULTS_URL}/{result_data.existing_result.id}")
    assert class_marks.status_code == 200
    assert len(class_marks.json()["scores"]) == 2


def test_create_result_as_admin_returns_nested_profile_and_audit(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.teacher_a.email)

    response = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            scores=[
                _score_payload(result_data, result_data.component_exam.id, "50.00"),
                _score_payload(result_data, result_data.component_ca.id, "12.50"),
            ],
        ),
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["status"] == "draft"
    assert payload["total_score"] is None
    assert payload["grade"] is None
    assert payload["entered_by_id"] == str(result_data.teacher_a.id)
    assert payload["enrollment"]["student"]["admission_number"] == "ADM-002"
    assert payload["enrollment"]["session"]["name"] == "2026/2027"
    assert payload["term"]["name"] == "first"
    assert payload["subject"]["code"] == "MTH"
    assert [score["component"]["code"] for score in payload["scores"]] == ["CA", "EXAM"]
    assert Decimal(str(payload["scores"][0]["score"])) == Decimal("12.50")
    assert len(payload["status_history"]) == 1
    assert payload["status_history"][0]["from_status"] is None
    assert payload["status_history"][0]["to_status"] == "draft"
    assert _audit_count(db, "school.result_created") == 1

    _login(client, result_data.teacher_a.email)
    db.add(
        SubjectAssignment(
            school_id=result_data.school_a.id,
            session_id=result_data.session_a.id,
            class_arm_id=result_data.arm_a.id,
            subject_id=result_data.subject_english.id,
            teacher_id=result_data.teacher_profile_a.id,
        )
    )
    db.commit()
    no_scores = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            subject_id=result_data.subject_english.id,
        ),
    )
    assert no_scores.status_code == 201
    assert no_scores.json()["scores"] == []
    assert no_scores.json()["status_history"][0]["to_status"] == "draft"
    assert _audit_count(db, "school.result_created") == 2


def test_create_result_rejects_duplicates_mismatched_targets_and_invalid_scores(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.teacher_a.email)

    duplicate = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            enrollment_id=result_data.enrollment_a1.id,
        ),
    )
    assert duplicate.status_code == 409

    mismatch = client.post(
        RESULTS_URL,
        json=_result_payload(result_data, term_id=result_data.other_term_a.id),
    )
    assert mismatch.status_code == 409

    inactive_subject = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            subject_id=result_data.inactive_subject_a.id,
        ),
    )
    assert inactive_subject.status_code == 409

    db.add(
        SubjectAssignment(
            school_id=result_data.school_a.id,
            session_id=result_data.session_a.id,
            class_arm_id=result_data.arm_a.id,
            subject_id=result_data.subject_english.id,
            teacher_id=result_data.teacher_profile_a.id,
        )
    )
    db.commit()
    inactive_component = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            subject_id=result_data.subject_english.id,
            scores=[
                _score_payload(
                    result_data,
                    result_data.component_inactive.id,
                    "5.00",
                )
            ],
        ),
    )
    assert inactive_component.status_code == 422

    over_max = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            scores=[_score_payload(result_data, result_data.component_ca.id, "25.00")],
        ),
    )
    assert over_max.status_code == 422

    duplicate_component = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            scores=[
                _score_payload(result_data, result_data.component_ca.id, "10.00"),
                _score_payload(result_data, result_data.component_ca.id, "11.00"),
            ],
        ),
    )
    assert duplicate_component.status_code == 422

    db.refresh(result_data.component_b)
    missing_component = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            scores=[_score_payload(result_data, result_data.component_b.id, "10.00")],
        ),
    )
    assert missing_component.status_code == 404

    cross_school_enrollment = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            enrollment_id=result_data.enrollment_b.id,
        ),
    )
    assert cross_school_enrollment.status_code == 404

    for invalid_payload in (
        {
            **_result_payload(result_data),
            "school_id": str(result_data.school_a.id),
        },
        {
            "enrollment_id": "not-a-uuid",
            "term_id": str(result_data.term_a1.id),
            "subject_id": str(result_data.subject_math.id),
        },
        {
            **_result_payload(result_data),
            "scores": None,
        },
    ):
        assert client.post(RESULTS_URL, json=invalid_payload).status_code == 422

    assert (
        client.get(
            RESULTS_URL,
            headers={TENANT_HEADER_NAME: str(result_data.school_b.id)},
        ).status_code
        == 403
    )


def test_school_admin_cannot_write_scores(
    client: TestClient,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.admin_a.email)
    response = client.post(RESULTS_URL, json=_result_payload(result_data))
    assert response.status_code == 403


def test_teacher_result_writes_require_linked_teacher_and_subject_assignment(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.teacher_a.email)
    allowed = client.post(RESULTS_URL, json=_result_payload(result_data))
    assert allowed.status_code == 201

    unassigned = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            subject_id=result_data.subject_english.id,
        ),
    )
    assert unassigned.status_code == 403

    _login(client, result_data.teacher_unlinked_a.email)
    assert client.post(RESULTS_URL, json=_result_payload(result_data)).status_code == 403

    _login(client, result_data.teacher_other_a.email)
    assert client.post(RESULTS_URL, json=_result_payload(result_data)).status_code == 403

    _login(client, result_data.teacher_a.email)
    update = client.patch(
        f"{RESULTS_URL}/{result_data.existing_result.id}",
        json={"scores": [_score_payload(result_data, result_data.component_ca.id, "15.00")]},
    )
    assert update.status_code == 200

    _login(client, result_data.teacher_a.email)
    english_assignment = SubjectAssignment(
        school_id=result_data.school_a.id,
        session_id=result_data.session_a.id,
        class_arm_id=result_data.arm_a.id,
        subject_id=result_data.subject_english.id,
        teacher_id=result_data.teacher_profile_a.id,
    )
    db.add(english_assignment)
    db.commit()
    english_result = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            subject_id=result_data.subject_english.id,
        ),
    )
    assert english_result.status_code == 201

    _login(client, result_data.teacher_other_a.email)
    denied_update = client.patch(
        f"{RESULTS_URL}/{english_result.json()['id']}",
        json={"scores": [_score_payload(result_data, result_data.component_ca.id, "15.00")]},
    )
    assert denied_update.status_code == 403


def test_update_result_replaces_scores_noop_and_rejects_non_draft(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.teacher_a.email)

    response = client.patch(
        f"{RESULTS_URL}/{result_data.existing_result.id}",
        json={"scores": [_score_payload(result_data, result_data.component_ca.id, "15.50")]},
    )
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["scores"]) == 1
    assert payload["scores"][0]["component"]["code"] == "CA"
    assert Decimal(str(payload["scores"][0]["score"])) == Decimal("15.50")
    assert _audit_count(db, "school.result_updated") == 1

    no_op = client.patch(
        f"{RESULTS_URL}/{result_data.existing_result.id}",
        json={"scores": [_score_payload(result_data, result_data.component_ca.id, "15.50")]},
    )
    assert no_op.status_code == 200
    assert _audit_count(db, "school.result_updated") == 1

    empty_no_op = client.patch(
        f"{RESULTS_URL}/{result_data.existing_result.id}",
        json={},
    )
    assert empty_no_op.status_code == 200
    assert _audit_count(db, "school.result_updated") == 1

    cleared = client.patch(
        f"{RESULTS_URL}/{result_data.existing_result.id}",
        json={"scores": []},
    )
    assert cleared.status_code == 200
    assert cleared.json()["scores"] == []
    assert _audit_count(db, "school.result_updated") == 2

    assert (
        client.patch(
            f"{RESULTS_URL}/{result_data.existing_result.id}",
            json={"scores": None},
        ).status_code
        == 422
    )

    db_result = db.get(Result, result_data.existing_result.id)
    assert db_result is not None
    db_result.status = ResultStatus.SUBMITTED
    db.commit()

    denied = client.patch(
        f"{RESULTS_URL}/{result_data.existing_result.id}",
        json={"scores": [_score_payload(result_data, result_data.component_ca.id, "10.00")]},
    )
    assert denied.status_code == 409


def test_result_lists_nested_data_and_is_tenant_scoped(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.teacher_a.email)
    english_assignment = SubjectAssignment(
        school_id=result_data.school_a.id,
        session_id=result_data.session_a.id,
        class_arm_id=result_data.arm_a.id,
        subject_id=result_data.subject_english.id,
        teacher_id=result_data.teacher_profile_a.id,
    )
    db.add(english_assignment)
    db.commit()

    create_english = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            enrollment_id=result_data.enrollment_a1.id,
            subject_id=result_data.subject_english.id,
        ),
    )
    assert create_english.status_code == 201

    listing = client.get(RESULTS_URL)
    assert listing.status_code == 200
    payload = listing.json()
    assert [item["subject"]["code"] for item in payload] == ["ENG", "MTH"]
    assert payload[0]["status_history"][0]["changed_by_id"] == str(result_data.teacher_a.id)

    db.refresh(result_data.enrollment_b)
    assert client.get(f"{RESULTS_URL}/{result_data.existing_result.id}").status_code == 200
    assert (
        client.get(
            f"{RESULTS_URL}/{result_data.existing_result.id}",
            headers={TENANT_HEADER_NAME: str(result_data.school_b.id)},
        ).status_code
        == 403
    )

    _login(client, result_data.principal_a.email)
    assert client.get(RESULTS_URL).status_code == 200
    assert client.get(f"{RESULTS_URL}/{result_data.existing_result.id}").status_code == 200

    _login(client, result_data.accountant_a.email)
    assert client.get(RESULTS_URL).status_code == 200


def test_result_calculation_requires_form_master_and_validates_scope(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    payload = _calculation_payload(result_data)

    assert client.post(CALCULATE_URL, json=payload).status_code == 401

    for email in (
        result_data.admin_a.email,
        result_data.principal_a.email,
        result_data.accountant_a.email,
        result_data.parent_a.email,
    ):
        _login(client, email)
        assert client.post(CALCULATE_URL, json=payload).status_code == 403

    _login(client, result_data.platform_admin.email)
    assert (
        client.post(
            CALCULATE_URL,
            json=payload,
            headers={TENANT_HEADER_NAME: str(result_data.school_a.id)},
        ).status_code
        == 403
    )

    _add_class_teacher_assignment(db, result_data)
    _login(client, result_data.teacher_a.email)
    assert (
        client.post(
            CALCULATE_URL,
            json={
                "term_id": str(result_data.term_a1.id),
                "subject_id": str(result_data.subject_math.id),
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            CALCULATE_URL,
            json={**payload, "school_id": str(result_data.school_a.id)},
        ).status_code
        == 422
    )
    assert (
        client.post(
            CALCULATE_URL,
            json=_calculation_payload(result_data, term_id=result_data.term_a2.id),
        ).status_code
        == 404
    )
    assert (
        client.post(
            CALCULATE_URL,
            json=_calculation_payload(result_data, term_id=result_data.term_b.id),
        ).status_code
        == 404
    )
    assert (
        client.post(
            CALCULATE_URL,
            json=_calculation_payload(result_data, class_arm_id=result_data.arm_b.id),
        ).status_code
        == 404
    )
    assert (
        client.post(
            CALCULATE_URL,
            json=_calculation_payload(result_data, subject_id=result_data.subject_b.id),
        ).status_code
        == 404
    )
    assert (
        client.post(
            CALCULATE_URL,
            json=payload,
            headers={TENANT_HEADER_NAME: str(result_data.school_b.id)},
        ).status_code
        == 403
    )

    _login(client, result_data.admin_b.email)
    assert client.post(CALCULATE_URL, json=payload).status_code == 403


def test_form_master_calculation_persists_totals_grades_positions_and_audit(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _add_grade_band(
        db,
        result_data,
        grade="B",
        min_score="0.00",
        max_score="69.99",
        remark="Good",
        sort_order=2,
    )
    _login(client, result_data.teacher_a.email)

    create_second = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            scores=[
                _score_payload(result_data, result_data.component_ca.id, "15.00"),
                _score_payload(result_data, result_data.component_exam.id, "70.00"),
            ],
        ),
    )
    assert create_second.status_code == 201

    _add_class_teacher_assignment(db, result_data)
    _login(client, result_data.teacher_a.email)
    response = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 2
    assert [item["enrollment"]["student"]["admission_number"] for item in payload] == [
        "ADM-002",
        "ADM-001",
    ]
    assert [item["subject_position"] for item in payload] == [1, 2]
    assert Decimal(str(payload[0]["total_score"])) == Decimal("85.00")
    assert payload[0]["grade"] == "A"
    assert payload[0]["grade_remark"] == "Excellent"
    assert payload[0]["computed_at"] is not None
    assert Decimal(str(payload[1]["total_score"])) == Decimal("50.00")
    assert payload[1]["grade"] == "B"
    assert payload[1]["grade_remark"] == "Good"
    assert payload[1]["computed_at"] is not None

    audit = db.scalar(select(AuditLog).where(AuditLog.action == "school.results_calculated"))
    assert audit is not None
    assert audit.entity_type == "result_group"
    assert audit.entity_id == str(result_data.subject_math.id)
    assert audit.details["calculated_count"] == 2
    assert len(audit.details["result_ids"]) == 2


def test_calculation_invalidates_on_score_and_setup_changes(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _add_grade_band(
        db,
        result_data,
        grade="B",
        min_score="0.00",
        max_score="69.99",
        remark="Good",
        sort_order=2,
    )
    _login(client, result_data.teacher_a.email)
    create_second = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            scores=[
                _score_payload(result_data, result_data.component_ca.id, "15.00"),
                _score_payload(result_data, result_data.component_exam.id, "70.00"),
            ],
        ),
    )
    assert create_second.status_code == 201
    second_id = create_second.json()["id"]
    _add_class_teacher_assignment(db, result_data)
    _login(client, result_data.teacher_a.email)
    assert client.post(CALCULATE_URL, json=_calculation_payload(result_data)).status_code == 200

    _login(client, result_data.teacher_a.email)
    update_scores = client.patch(
        f"{RESULTS_URL}/{result_data.existing_result.id}",
        json={
            "scores": [
                _score_payload(result_data, result_data.component_ca.id, "15.00"),
                _score_payload(result_data, result_data.component_exam.id, "70.00"),
            ]
        },
    )
    assert update_scores.status_code == 200
    _login(client, result_data.admin_a.email)
    assert update_scores.json()["total_score"] is None
    assert update_scores.json()["subject_position"] is None
    for result_id in (result_data.existing_result.id, second_id):
        cleared = client.get(f"{RESULTS_URL}/{result_id}").json()
        assert cleared["total_score"] is None
        assert cleared["grade"] is None
        assert cleared["grade_remark"] is None
        assert cleared["subject_position"] is None
        assert cleared["computed_at"] is None

    update_audit = db.scalar(select(AuditLog).where(AuditLog.action == "school.result_updated"))
    assert update_audit is not None
    assert update_audit.details["calculation_invalidated_count"] == 2

    _login(client, result_data.teacher_a.email)
    recalculated = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert recalculated.status_code == 200
    assert [item["subject_position"] for item in recalculated.json()] == [1, 1]
    assert {Decimal(str(item["total_score"])) for item in recalculated.json()} == {Decimal("85.00")}

    _login(client, result_data.admin_a.email)
    update_band = client.patch(
        f"{SCALES_URL}/{result_data.scale_a.id}/bands/{result_data.band_a.id}",
        json={"remark": "Distinction"},
    )
    assert update_band.status_code == 200
    for result_id in (result_data.existing_result.id, second_id):
        cleared = client.get(f"{RESULTS_URL}/{result_id}").json()
        assert cleared["total_score"] is None
        assert cleared["computed_at"] is None

    _login(client, result_data.teacher_a.email)
    recalculated = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert recalculated.status_code == 200
    assert recalculated.json()[0]["grade_remark"] == "Distinction"

    _login(client, result_data.admin_a.email)
    update_component = client.patch(
        f"{COMPONENTS_URL}/{result_data.component_exam.id}",
        json={"max_score": "90.00"},
    )
    assert update_component.status_code == 200
    for result_id in (result_data.existing_result.id, second_id):
        cleared = client.get(f"{RESULTS_URL}/{result_id}").json()
        assert cleared["total_score"] is None
        assert cleared["computed_at"] is None

    _login(client, result_data.teacher_a.email)
    normalized = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert normalized.status_code == 200
    assert {Decimal(str(item["total_score"])) for item in normalized.json()} == {Decimal("77.27")}
    assert {item["grade"] for item in normalized.json()} == {"A"}


def test_calculation_rejects_incomplete_non_draft_and_missing_setup(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _add_grade_band(
        db,
        result_data,
        grade="B",
        min_score="0.00",
        max_score="69.99",
        remark="Good",
        sort_order=2,
    )
    _login(client, result_data.teacher_a.email)
    create_partial = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            scores=[_score_payload(result_data, result_data.component_ca.id, "15.00")],
        ),
    )
    assert create_partial.status_code == 201
    partial_id = create_partial.json()["id"]

    _add_class_teacher_assignment(db, result_data)
    _login(client, result_data.teacher_a.email)
    incomplete = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert incomplete.status_code == 422
    assert "EXAM" in incomplete.json()["detail"]

    _login(client, result_data.teacher_a.email)
    complete = client.patch(
        f"{RESULTS_URL}/{partial_id}",
        json={
            "scores": [
                _score_payload(result_data, result_data.component_ca.id, "15.00"),
                _score_payload(result_data, result_data.component_exam.id, "70.00"),
            ]
        },
    )
    assert complete.status_code == 200

    db_result = db.get(Result, result_data.existing_result.id)
    assert db_result is not None
    db_result.status = ResultStatus.SUBMITTED
    db.commit()
    _login(client, result_data.teacher_a.email)
    non_draft = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert non_draft.status_code == 409

    db_result.status = ResultStatus.DRAFT
    db.commit()
    db.refresh(result_data.component_ca)
    db.refresh(result_data.component_exam)
    result_data.component_ca.is_active = False
    result_data.component_exam.is_active = False
    db.commit()
    no_components = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert no_components.status_code == 409
    assert "No active assessment components" in no_components.json()["detail"]

    result_data.component_ca.is_active = True
    result_data.component_exam.is_active = True
    db.refresh(result_data.scale_a)
    result_data.scale_a.is_default = False
    db.commit()
    no_scale = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert no_scale.status_code == 409
    assert "No default grading scale" in no_scale.json()["detail"]


def test_calculation_requires_grade_band_coverage(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.teacher_a.email)
    create_second = client.post(
        RESULTS_URL,
        json=_result_payload(
            result_data,
            scores=[
                _score_payload(result_data, result_data.component_ca.id, "10.00"),
                _score_payload(result_data, result_data.component_exam.id, "40.00"),
            ],
        ),
    )
    assert create_second.status_code == 201

    _add_class_teacher_assignment(db, result_data)
    _login(client, result_data.teacher_a.email)
    no_band = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert no_band.status_code == 409
    assert "No grade band" in no_band.json()["detail"]

    _login(client, result_data.admin_a.email)
    add_band = client.post(
        f"{SCALES_URL}/{result_data.scale_a.id}/bands",
        json=_band_payload(
            grade="B",
            min_score="0.00",
            max_score="69.99",
            remark="Good",
            sort_order=2,
        ),
    )
    assert add_band.status_code == 201
    _login(client, result_data.teacher_a.email)
    calculated = client.post(CALCULATE_URL, json=_calculation_payload(result_data))
    assert calculated.status_code == 200
    assert [item["subject_position"] for item in calculated.json()] == [1, 1]
    assert {item["grade"] for item in calculated.json()} == {"B"}


def test_result_transition_roles_and_tenant_guards(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    result_id = str(result_data.existing_result.id)
    actions = ("submit", "verify", "approve", "publish")

    for action in actions:
        assert client.post(_transition_url(result_id, action)).status_code == 401

    _prepare_calculated_result(client, db, result_data)

    cases = (
        ("submit", ResultStatus.DRAFT, result_data.admin_a.email, 403),
        ("submit", ResultStatus.DRAFT, result_data.teacher_a.email, 200),
        ("submit", ResultStatus.DRAFT, result_data.teacher_other_a.email, 403),
        ("submit", ResultStatus.DRAFT, result_data.principal_a.email, 403),
        ("verify", ResultStatus.SUBMITTED, result_data.admin_a.email, 200),
        ("verify", ResultStatus.SUBMITTED, result_data.principal_a.email, 403),
        ("verify", ResultStatus.SUBMITTED, result_data.teacher_a.email, 403),
        ("approve", ResultStatus.VERIFIED, result_data.principal_a.email, 200),
        ("approve", ResultStatus.VERIFIED, result_data.admin_a.email, 403),
        ("approve", ResultStatus.VERIFIED, result_data.teacher_a.email, 403),
        ("publish", ResultStatus.APPROVED, result_data.admin_a.email, 200),
        ("publish", ResultStatus.APPROVED, result_data.principal_a.email, 403),
        ("publish", ResultStatus.APPROVED, result_data.teacher_a.email, 403),
    )
    for action, previous_status, email, expected_status in cases:
        _set_result_status(db, result_data, previous_status)
        _login(client, email)
        assert client.post(_transition_url(result_id, action)).status_code == expected_status

    denied_prior_statuses = {
        "submit": ResultStatus.DRAFT,
        "verify": ResultStatus.SUBMITTED,
        "approve": ResultStatus.VERIFIED,
        "publish": ResultStatus.APPROVED,
    }
    for email in (result_data.accountant_a.email, result_data.parent_a.email):
        for action, previous_status in denied_prior_statuses.items():
            _set_result_status(db, result_data, previous_status)
            _login(client, email)
            assert client.post(_transition_url(result_id, action)).status_code == 403

    _set_result_status(db, result_data, ResultStatus.DRAFT)
    _login(client, result_data.platform_admin.email)
    assert (
        client.post(
            _transition_url(result_id, "submit"),
            headers={TENANT_HEADER_NAME: str(result_data.school_a.id)},
        ).status_code
        == 403
    )

    _login(client, result_data.admin_a.email)
    assert (
        client.post(
            _transition_url(result_id, "submit"),
            headers={TENANT_HEADER_NAME: str(result_data.school_b.id)},
        ).status_code
        == 403
    )

    _login(client, result_data.admin_b.email)
    assert client.post(_transition_url(result_id, "submit")).status_code == 403


def test_school_admin_can_approve_and_publish_when_school_has_no_active_principal(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _prepare_calculated_result(client, db, result_data)
    result_id = str(result_data.existing_result.id)
    result_data.principal_a.is_active = False
    db.commit()

    _login(client, result_data.teacher_a.email)
    assert client.post(_transition_url(result_id, "submit")).status_code == 200

    _login(client, result_data.admin_a.email)
    assert client.post(_transition_url(result_id, "verify")).status_code == 200

    approved = client.post(_transition_url(result_id, "approve"))
    assert approved.status_code == 200
    approved_body = approved.json()
    assert approved_body["status"] == "approved"
    assert approved_body["approved_by_id"] == str(result_data.admin_a.id)
    approve_entry = next(
        item for item in approved_body["status_history"] if item["to_status"] == "approved"
    )
    assert approve_entry["note"] == (
        "Approved by school administrator because no principal is configured."
    )

    approve_audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == "school.result_approved",
            AuditLog.entity_id == result_id,
        )
    )
    assert approve_audit is not None
    assert approve_audit.details["note"] == (
        "Approved by school administrator because no principal is configured."
    )

    published = client.post(_transition_url(result_id, "publish"))
    assert published.status_code == 200
    assert published.json()["status"] == "published"


def test_result_workflow_persists_actors_timestamps_history_and_audits(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _prepare_calculated_result(client, db, result_data)
    result_id = str(result_data.existing_result.id)
    submit_url = _transition_url(result_id, "submit")
    verify_url = _transition_url(result_id, "verify")
    approve_url = _transition_url(result_id, "approve")
    publish_url = _transition_url(result_id, "publish")

    _login(client, result_data.teacher_a.email)
    submitted = client.post(submit_url, json={"note": "  Please review.  "})
    assert submitted.status_code == 200
    submitted_body = submitted.json()
    assert submitted_body["status"] == "submitted"
    assert submitted_body["submitted_by_id"] == str(result_data.teacher_a.id)
    assert submitted_body["submitted_at"] is not None
    assert len(submitted_body["status_history"]) == 2
    submit_entry = next(
        item for item in submitted_body["status_history"] if item["to_status"] == "submitted"
    )
    assert submit_entry["from_status"] == "draft"
    assert submit_entry["note"] == "Please review."

    submit_audit = db.scalar(select(AuditLog).where(AuditLog.action == "school.result_submitted"))
    assert submit_audit is not None
    assert submit_audit.entity_type == "result"
    assert submit_audit.entity_id == result_id
    assert submit_audit.details["from_status"] == "draft"
    assert submit_audit.details["to_status"] == "submitted"
    assert submit_audit.details["note"] == "Please review."

    _login(client, result_data.admin_a.email)
    verified = client.post(verify_url)
    assert verified.status_code == 200
    verified_body = verified.json()
    assert verified_body["status"] == "verified"
    assert verified_body["verified_by_id"] == str(result_data.admin_a.id)
    assert verified_body["verified_at"] is not None
    verify_entry = next(
        item for item in verified_body["status_history"] if item["to_status"] == "verified"
    )
    assert verify_entry["note"] == "Verified by school administrator."

    _login(client, result_data.principal_a.email)
    approved = client.post(approve_url, json={"note": "Approved."})
    assert approved.status_code == 200
    approved_body = approved.json()
    assert approved_body["status"] == "approved"
    assert approved_body["approved_by_id"] == str(result_data.principal_a.id)
    assert approved_body["approved_at"] is not None
    approve_entry = next(
        item for item in approved_body["status_history"] if item["to_status"] == "approved"
    )
    assert approve_entry["note"] == "Approved."

    _login(client, result_data.admin_a.email)
    published = client.post(publish_url)
    assert published.status_code == 200
    final_body = published.json()
    assert final_body["status"] == "published"
    assert final_body["published_by_id"] == str(result_data.admin_a.id)
    assert final_body["published_at"] is not None
    assert len(final_body["status_history"]) == 5
    assert {(item["from_status"], item["to_status"]) for item in final_body["status_history"]} == {
        (None, "draft"),
        ("draft", "submitted"),
        ("submitted", "verified"),
        ("verified", "approved"),
        ("approved", "published"),
    }

    for action in (
        "school.result_submitted",
        "school.result_verified",
        "school.result_approved",
        "school.result_published",
    ):
        assert _audit_count(db, action) == 1


def test_result_workflow_rejects_invalid_transitions_and_post_submit_changes(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.teacher_a.email)
    result_id = str(result_data.existing_result.id)
    submit_url = _transition_url(result_id, "submit")
    verify_url = _transition_url(result_id, "verify")
    approve_url = _transition_url(result_id, "approve")
    publish_url = _transition_url(result_id, "publish")

    uncalculated = client.post(submit_url)
    assert uncalculated.status_code == 409
    assert "Only calculated results" in uncalculated.json()["detail"]
    assert client.post(submit_url, json={"note": "x" * 501}).status_code == 422
    assert client.post(submit_url, json={"note": "ok", "status": "published"}).status_code == 422

    _prepare_calculated_result(client, db, result_data)
    _login(client, result_data.teacher_a.email)
    assert client.post(submit_url).status_code == 200
    assert client.post(submit_url).status_code == 409
    _login(client, result_data.admin_a.email)
    assert client.post(publish_url).status_code == 409

    _login(client, result_data.principal_a.email)
    assert client.post(approve_url).status_code == 409

    _login(client, result_data.teacher_a.email)
    score_edit = client.patch(
        f"{RESULTS_URL}/{result_id}",
        json={
            "scores": [
                _score_payload(result_data, result_data.component_ca.id, "12.00"),
                _score_payload(result_data, result_data.component_exam.id, "40.00"),
            ]
        },
    )
    assert score_edit.status_code == 409
    _login(client, result_data.teacher_a.email)
    assert client.post(CALCULATE_URL, json=_calculation_payload(result_data)).status_code == 409

    _login(client, result_data.admin_a.email)
    assert client.post(verify_url).status_code == 200

    assert client.post(verify_url).status_code == 409
    assert client.post(publish_url).status_code == 409

    _login(client, result_data.principal_a.email)
    assert client.post(approve_url).status_code == 200

    _login(client, result_data.admin_a.email)
    assert client.post(publish_url).status_code == 200
    assert client.post(verify_url).status_code == 409

    _login(client, result_data.principal_a.email)
    assert client.post(approve_url).status_code == 409


def test_form_master_can_generate_reports_for_assigned_class_only(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _prepare_published_result(client, db, result_data)
    _configure_report_settings(db, result_data)
    _add_class_teacher_assignment(db, result_data)
    _add_published_result(
        db,
        result_data,
        enrollment=result_data.enrollment_a2,
        total_score="85.00",
        subject_position=1,
    )
    db.commit()
    _login(client, result_data.teacher_a.email)
    ok = client.get(
        STUDENT_REPORT_URL,
        params={
            "enrollment_id": str(result_data.enrollment_a1.id),
            "term_id": str(result_data.term_a1.id),
        },
    )
    assert ok.status_code == 200
    assert ok.headers["content-type"] == "application/pdf"
    assert ok.content.startswith(b"%PDF-")
    assert ok.headers["content-disposition"].startswith("attachment;")
    assert "no-store" in ok.headers["cache-control"]
    cls = client.get(
        CLASS_REPORT_URL,
        params={
            "term_id": str(result_data.term_a1.id),
            "class_arm_id": str(result_data.arm_a.id),
        },
    )
    assert cls.status_code == 200
    denied = client.get(
        CLASS_REPORT_URL,
        params={
            "term_id": str(result_data.term_a1.id),
            "class_arm_id": str(result_data.arm_b.id),
        },
    )
    assert denied.status_code in (403, 404)
    _login(client, result_data.teacher_other_a.email)
    unassigned = client.get(
        CLASS_REPORT_URL,
        params={
            "term_id": str(result_data.term_a1.id),
            "class_arm_id": str(result_data.arm_a.id),
        },
    )
    assert unassigned.status_code == 403


def test_teacher_form_master_combo_can_read_class_marks_but_write_only_assigned_subject(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _add_class_teacher_assignment(db, result_data)
    # English result is created by another assigned teacher; form master should read it.
    english_assignment = SubjectAssignment(
        school_id=result_data.school_a.id,
        session_id=result_data.session_a.id,
        class_arm_id=result_data.arm_a.id,
        subject_id=result_data.subject_english.id,
        teacher_id=result_data.teacher_profile_other.id,
    )
    db.add(english_assignment)
    db.commit()
    _login(client, result_data.teacher_other_a.email)
    english_result = client.post(
        RESULTS_URL,
        json=_result_payload(result_data, subject_id=result_data.subject_english.id),
    )
    assert english_result.status_code == 201

    _login(client, result_data.teacher_a.email)
    listed = client.get(RESULTS_URL, params={"enrollment_id": str(result_data.enrollment_a1.id)})
    assert listed.status_code == 200
    subject_ids = {item["subject"]["id"] for item in listed.json()}
    assert str(result_data.subject_english.id) in subject_ids

    unassigned_subject = Subject(
        school_id=result_data.school_a.id, name="Science", code="SCI", is_active=True
    )
    db.add(unassigned_subject)
    db.commit()
    db.refresh(unassigned_subject)
    denied = client.post(
        RESULTS_URL,
        json=_result_payload(result_data, subject_id=unassigned_subject.id),
    )
    assert denied.status_code == 403


def test_report_endpoints_require_authentication_roles_and_tenant_guards(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    student_params = {
        "enrollment_id": str(result_data.enrollment_a1.id),
        "term_id": str(result_data.term_a1.id),
    }
    class_params = {
        "term_id": str(result_data.term_a1.id),
        "class_arm_id": str(result_data.arm_a.id),
    }

    assert client.get(STUDENT_REPORT_URL, params=student_params).status_code == 401
    assert client.get(CLASS_REPORT_URL, params=class_params).status_code == 401

    _prepare_published_result(client, db, result_data)
    _configure_report_settings(db, result_data)

    for email in (result_data.parent_a.email, result_data.platform_admin.email):
        _login(client, email)
        headers = (
            {TENANT_HEADER_NAME: str(result_data.school_a.id)}
            if email == result_data.platform_admin.email
            else None
        )
        assert (
            client.get(STUDENT_REPORT_URL, params=student_params, headers=headers).status_code
            == 403
        )
        assert client.get(CLASS_REPORT_URL, params=class_params, headers=headers).status_code == 403

    _login(client, result_data.admin_a.email)
    assert (
        client.get(
            STUDENT_REPORT_URL,
            params=student_params,
            headers={TENANT_HEADER_NAME: str(result_data.school_b.id)},
        ).status_code
        == 403
    )
    assert (
        client.get(
            STUDENT_REPORT_URL,
            params={
                "enrollment_id": str(result_data.enrollment_b.id),
                "term_id": str(result_data.term_a1.id),
            },
        ).status_code
        == 404
    )
    assert (
        client.get(
            STUDENT_REPORT_URL,
            params={
                "enrollment_id": str(result_data.enrollment_a1.id),
                "term_id": str(result_data.term_b.id),
            },
        ).status_code
        == 404
    )
    assert (
        client.get(
            CLASS_REPORT_URL,
            params={
                "term_id": str(result_data.term_a1.id),
                "class_arm_id": str(result_data.arm_b.id),
            },
        ).status_code
        == 404
    )

    for email in (
        result_data.accountant_a.email,
        result_data.principal_a.email,
        result_data.admin_a.email,
    ):
        _login(client, email)
        assert client.get(STUDENT_REPORT_URL, params=student_params).status_code == 200

    _login(client, result_data.teacher_other_a.email)
    assert client.get(STUDENT_REPORT_URL, params=student_params).status_code == 403

    _add_class_teacher_assignment(db, result_data)
    _login(client, result_data.teacher_a.email)
    assert client.get(STUDENT_REPORT_URL, params=student_params).status_code == 200


def test_student_report_generates_pdf_with_settings_and_audit(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _prepare_published_result(client, db, result_data)
    _configure_report_settings(
        db,
        result_data,
        show_class_position=True,
        show_subject_position=False,
        show_attendance=True,
        footer_note="Aim for excellence.",
    )
    _login(client, result_data.admin_a.email)
    response = client.get(
        STUDENT_REPORT_URL,
        params={
            "enrollment_id": str(result_data.enrollment_a1.id),
            "term_id": str(result_data.term_a1.id),
        },
    )
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
    assert response.headers["content-type"].startswith("application/pdf")
    assert "attachment;" in response.headers["content-disposition"]
    assert response.headers["x-report-student-count"] == "1"
    assert response.headers["x-report-pass-mark"] == "45.00"
    assert response.headers["x-report-show-class-position"] == "true"
    assert response.headers["x-report-show-subject-position"] == "false"
    assert response.headers["x-report-show-attendance"] == "true"
    assert b"ADM-001" in response.content
    assert b"Pass mark" in response.content
    assert b"Aim for excellence." in response.content

    assert _audit_count(db, "school.report_generated") == 1
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "school.report_generated"))
    assert audit is not None
    assert audit.entity_type == "report"
    assert audit.details["student_count"] == 1
    assert audit.details["enrollment_ids"] == [str(result_data.enrollment_a1.id)]


def test_class_report_generates_pdf_for_all_published_students(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _prepare_published_result(client, db, result_data)
    _add_published_result(
        db,
        result_data,
        enrollment=result_data.enrollment_a2,
        total_score="85.00",
        subject_position=1,
    )
    _configure_report_settings(
        db,
        result_data,
        show_class_position=True,
        show_subject_position=True,
        show_attendance=True,
        footer_note="Class report footer.",
    )
    _login(client, result_data.principal_a.email)
    response = client.get(
        CLASS_REPORT_URL,
        params={
            "term_id": str(result_data.term_a1.id),
            "class_arm_id": str(result_data.arm_a.id),
        },
    )
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")
    assert response.headers["x-report-student-count"] == "2"
    assert response.headers["x-report-show-subject-position"] == "true"
    assert b"ADM-001" in response.content
    assert b"ADM-002" in response.content

    assert _audit_count(db, "school.reports_generated") == 1
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "school.reports_generated"))
    assert audit is not None
    assert audit.entity_type == "report_batch"
    assert audit.details["student_count"] == 2
    assert audit.details["class_arm_id"] == str(result_data.arm_a.id)


def _configure_report_assets(
    db: Session,
    result_data: ResultFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    form_master_signature_path: str = "form-master-signature.png",
    form_master_signature_content: bytes = b"form-master-signature",
) -> None:
    monkeypatch.setattr(get_settings(), "report_asset_root", str(tmp_path))
    settings_record = db.scalar(
        select(SchoolSetting).where(SchoolSetting.school_id == result_data.school_a.id)
    )
    if settings_record is None:
        settings_record = SchoolSetting(school_id=result_data.school_a.id)
        db.add(settings_record)
    settings_record.principal_signature_path = "principal-signature.png"
    settings_record.school_stamp_path = "school-stamp.png"
    _add_class_teacher_assignment(db, result_data, signature_path=form_master_signature_path)
    db.commit()
    (tmp_path / "principal-signature.png").write_bytes(b"principal-signature")
    (tmp_path / "school-stamp.png").write_bytes(b"school-stamp")
    asset_path = tmp_path / form_master_signature_path
    asset_path.parent.mkdir(parents=True, exist_ok=True)
    asset_path.write_bytes(form_master_signature_content)


def test_student_report_qr_verifies_signatures_and_school_stamp(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _prepare_published_result(client, db, result_data)
    _configure_report_assets(db, result_data, tmp_path, monkeypatch)
    references = ["student-verification-reference"]

    _login(client, result_data.admin_a.email)
    monkeypatch.setattr(
        "app.services.report_verification.secrets.token_urlsafe",
        lambda _length: references.pop(0),
    )
    response = client.get(
        STUDENT_REPORT_URL,
        params={
            "enrollment_id": str(result_data.enrollment_a1.id),
            "term_id": str(result_data.term_a1.id),
        },
    )
    assert response.status_code == 200
    assert b"Scan to verify signatures and school stamp." in response.content
    assert b"Form Master's signature" not in response.content
    assert b"Principal/Head Teacher signature" not in response.content
    assert b"Principal's Signature" not in response.content
    assert b"Head Teacher's Signature" not in response.content
    assert b"School stamp" not in response.content
    assert db.scalar(select(func.count()).select_from(ReportVerificationLink)) == 1

    reference = "student-verification-reference"
    client.headers.pop("Authorization", None)
    verification = client.get(
        f"/api/v1/report-verification/{reference}",
        headers={TENANT_HEADER_NAME: str(result_data.school_b.id)},
    )
    assert verification.status_code == 200
    body = verification.json()
    assert body["school_name"] == "Alpha Secondary School"
    assert body["report_type"] == "student"
    assert body["class_name"] == "JSS 1 A"
    assert b"Ada Lovelace" not in verification.content
    approvals = {item["label"]: item for item in body["approvals"]}
    assert approvals["Form Master's signature"]["status"] == "recorded"
    assert approvals["Form Master's signature"]["image_url"].endswith(
        "/assets/form_master_signature"
    )
    principal_items = [
        item for label, item in approvals.items() if "Principal" in label or "Head Teacher" in label
    ]
    assert len(principal_items) == 1
    assert principal_items[0]["status"] == "recorded"
    assert approvals["School stamp"]["status"] == "recorded"

    form_master_asset = client.get(approvals["Form Master's signature"]["image_url"])
    principal_asset = client.get(principal_items[0]["image_url"])
    stamp_asset = client.get(approvals["School stamp"]["image_url"])
    assert form_master_asset.status_code == 200
    assert form_master_asset.content == b"form-master-signature"
    assert principal_asset.status_code == 200
    assert principal_asset.content == b"principal-signature"
    assert stamp_asset.status_code == 200
    assert stamp_asset.content == b"school-stamp"

    assert client.get("/api/v1/report-verification/unknown-reference").status_code == 404
    _set_result_status(db, result_data, ResultStatus.DRAFT)
    assert client.get(f"/api/v1/report-verification/{reference}").status_code == 404


def test_class_report_adds_qr_to_every_student_sheet(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _prepare_published_result(client, db, result_data)
    _add_published_result(
        db,
        result_data,
        enrollment=result_data.enrollment_a2,
        total_score="85.00",
        subject_position=1,
    )
    _configure_report_assets(db, result_data, tmp_path, monkeypatch)
    references = ["class-verification-reference-1", "class-verification-reference-2"]

    _login(client, result_data.principal_a.email)
    monkeypatch.setattr(
        "app.services.report_verification.secrets.token_urlsafe",
        lambda _length: references.pop(0),
    )
    response = client.get(
        CLASS_REPORT_URL,
        params={
            "term_id": str(result_data.term_a1.id),
            "class_arm_id": str(result_data.arm_a.id),
        },
    )
    assert response.status_code == 200
    assert response.content.count(b"Scan to verify signatures and school stamp.") == 2
    assert b"Form Master's signature" not in response.content
    assert b"Principal/Head Teacher signature" not in response.content
    assert b"School stamp" not in response.content
    assert db.scalar(select(func.count()).select_from(ReportVerificationLink)) == 2

    client.headers.pop("Authorization", None)
    for reference in ("class-verification-reference-1", "class-verification-reference-2"):
        verification = client.get(f"/api/v1/report-verification/{reference}")
        assert verification.status_code == 200
        body = verification.json()
        assert body["school_name"] == "Alpha Secondary School"
        assert body["report_type"] == "class"
        assert body["class_name"] == "JSS 1 A"
        approvals = {item["label"]: item for item in body["approvals"]}
        assert approvals["Form Master's signature"]["status"] == "recorded"
        assert b"Ada Lovelace" not in verification.content
        assert b"Bola" not in verification.content


LONG_REPORT_SUBJECT = "Advanced Educational Research and Comparative Curriculum Studies"
LONG_REPORT_REMARK = (
    "The learner has produced an unusually detailed portfolio covering research "
    "methodology, comparative curriculum design, extended composition, number "
    "patterns, and applied problem solving. Evidence was gathered across class "
    "discussions, practical tasks, projects, and written assessments, and the "
    "standard of presentation remained consistently high throughout the term."
)


def _pdf_page_count(content: bytes) -> int:
    return len(findall(rb"/Type\s*/Page\b", content))


def _configure_long_report_content(
    db: Session,
    result_data: ResultFixture,
) -> None:
    result_data.subject_math.name = LONG_REPORT_SUBJECT
    result_data.subject_english.name = "English Language and Literature with Extended Composition"
    result_data.component_ca.code = "Continuous\nAssessment"
    result_data.component_exam.code = "Terminal\nExamination"
    result_data.existing_result.total_score = Decimal("99.99")
    result_data.existing_result.grade_remark = (
        "Exceptional analytical reasoning with sustained evidence across every topic."
    )
    outcomes = db.scalars(
        select(StudentTermOutcome).where(
            StudentTermOutcome.enrollment_id.in_(
                [result_data.enrollment_a1.id, result_data.enrollment_a2.id]
            )
        )
    ).all()
    for outcome in outcomes:
        outcome.automatic_remark = LONG_REPORT_REMARK
        outcome.form_master_remark = LONG_REPORT_REMARK
        outcome.principal_remark = LONG_REPORT_REMARK
    db.commit()


def _wrapped_row_text(row: list[list[Paragraph]]) -> list[str]:
    return [cell[0].text for cell in row]


def test_report_table_renderer_wraps_long_cells_and_repeats_headers() -> None:
    reports_service._ensure_fonts()
    styles = reports_service._styles()
    long_text = "ExtremelyLongUninterruptedSubjectNameSegment" * 12
    rows = [
        ["Subject", "Detailed\nremark heading"],
        [long_text, LONG_REPORT_REMARK],
    ]
    widths = [40 * mm, 120 * mm]
    table = reports_service._build_wrapped_table(
        rows,
        widths,
        column_styles=[styles["table_text"], styles["table_text"]],
        header_styles=[styles["table_header"], styles["table_header"]],
        header_rows=1,
        header_background=True,
    )

    assert sum(table._argW) <= reports_service._REPORT_CONTENT_WIDTH
    assert len(table._rowHeights) == len(rows)
    assert table.repeatRows == 1
    assert table.splitByRow == 1
    assert table.splitInRow == 1
    for row_index, prepared_row in enumerate(table._cellvalues):
        tallest_content = max(
            cell[0].wrap(
                max(width - 2 * reports_service._REPORT_TABLE_PADDING_X, 1.0),
                100000,
            )[1]
            for cell, width in zip(prepared_row, widths, strict=True)
        )
        assert (
            table._rowHeights[row_index]
            >= tallest_content + 2 * reports_service._REPORT_TABLE_PADDING_Y
        )
        assert all(isinstance(cell[0], Paragraph) for cell in prepared_row)
        assert all(cell[0].style.splitLongWords == 1 for cell in prepared_row)

    parts = table.split(reports_service._REPORT_CONTENT_WIDTH, 120)
    assert len(parts) > 1
    assert all(
        _wrapped_row_text(part._cellvalues[0]) == ["Subject", "Detailed<br/>remark heading"]
        for part in parts
    )


def test_reports_keep_long_content_readable_with_qr(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _prepare_published_result(client, db, result_data)
    _add_published_result(
        db,
        result_data,
        enrollment=result_data.enrollment_a2,
        total_score="88.25",
        subject_position=1,
    )
    _configure_long_report_content(db, result_data)
    _configure_report_settings(
        db,
        result_data,
        show_class_position=True,
        show_subject_position=True,
        show_attendance=True,
        footer_note=(
            "This footer note is deliberately long so it wraps across several lines "
            "at the foot of the report card without crossing the page margin."
        ),
    )
    _configure_report_assets(db, result_data, tmp_path, monkeypatch)
    references = iter(["long-layout-student", "long-layout-class-1", "long-layout-class-2"])
    _login(client, result_data.admin_a.email)
    monkeypatch.setattr(
        "app.services.report_verification.secrets.token_urlsafe",
        lambda _length: next(references),
    )

    student_response = client.get(
        STUDENT_REPORT_URL,
        params={
            "enrollment_id": str(result_data.enrollment_a1.id),
            "term_id": str(result_data.term_a1.id),
        },
    )
    class_response = client.get(
        CLASS_REPORT_URL,
        params={
            "term_id": str(result_data.term_a1.id),
            "class_arm_id": str(result_data.arm_a.id),
        },
    )
    assert student_response.status_code == 200
    assert class_response.status_code == 200
    assert _pdf_page_count(student_response.content) >= 2
    assert _pdf_page_count(class_response.content) >= 4
    assert b"Educational" in student_response.content
    assert b"99.99" in student_response.content
    assert b"Educational" in class_response.content
    assert b"88.25" in class_response.content
    assert student_response.content.count(b"Scan to verify signatures and school stamp.") == 1
    assert class_response.content.count(b"Scan to verify signatures and school stamp.") == 2

    client.headers.pop("Authorization", None)
    student_verification = client.get("/api/v1/report-verification/long-layout-student")
    assert student_verification.status_code == 200
    assert student_verification.json()["report_type"] == "student"
    assert student_verification.json()["class_name"] == "JSS 1 A"


def test_form_master_signature_is_class_specific(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _prepare_published_result(client, db, result_data)
    _configure_report_assets(
        db,
        result_data,
        tmp_path,
        monkeypatch,
        form_master_signature_path="form-masters/arm-a.png",
        form_master_signature_content=b"arm-a-signature",
    )
    arm_c = ClassArm(
        school_id=result_data.school_a.id,
        class_level_id=result_data.level_a.id,
        name="C",
        is_active=True,
    )
    db.add(arm_c)
    db.flush()
    student_c = Student(
        school_id=result_data.school_a.id,
        admission_number="ADM-003",
        first_name="Chidi",
        last_name="Okafor",
        gender=Gender.MALE,
        status=StudentStatus.ACTIVE,
    )
    db.add(student_c)
    db.flush()
    enrollment_c = Enrollment(
        school_id=result_data.school_a.id,
        student_id=student_c.id,
        session_id=result_data.session_a.id,
        class_arm_id=arm_c.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2026, 9, 1),
    )
    db.add(enrollment_c)
    db.flush()
    _add_published_result(
        db,
        result_data,
        enrollment=enrollment_c,
        total_score="78.00",
        subject_position=1,
    )
    _add_class_teacher_assignment(
        db,
        result_data,
        signature_path="form-masters/arm-c.png",
        class_arm=arm_c,
        teacher=result_data.teacher_profile_other,
    )
    (tmp_path / "form-masters" / "arm-c.png").write_bytes(b"arm-c-signature")

    references = iter(["arm-a-verification", "arm-c-verification"])
    _login(client, result_data.admin_a.email)
    monkeypatch.setattr(
        "app.services.report_verification.secrets.token_urlsafe",
        lambda _length: next(references),
    )
    for enrollment_id in (result_data.enrollment_a1.id, enrollment_c.id):
        response = client.get(
            STUDENT_REPORT_URL,
            params={"enrollment_id": str(enrollment_id), "term_id": str(result_data.term_a1.id)},
        )
        assert response.status_code == 200

    links = db.scalars(
        select(ReportVerificationLink).order_by(ReportVerificationLink.created_at)
    ).all()
    assert [link.form_master_teacher_id_snapshot for link in links] == [
        result_data.teacher_profile_a.id,
        result_data.teacher_profile_other.id,
    ]

    client.headers.pop("Authorization", None)
    arm_a_verification = client.get("/api/v1/report-verification/arm-a-verification").json()
    arm_c_verification = client.get("/api/v1/report-verification/arm-c-verification").json()
    arm_a_approval = next(
        item
        for item in arm_a_verification["approvals"]
        if item["label"] == "Form Master's signature"
    )
    arm_c_approval = next(
        item
        for item in arm_c_verification["approvals"]
        if item["label"] == "Form Master's signature"
    )
    assert arm_a_verification["class_name"] == "JSS 1 A"
    assert arm_c_verification["class_name"] == "JSS 1 C"
    assert arm_a_approval["status"] == "recorded"
    assert arm_c_approval["status"] == "recorded"
    assert client.get(arm_a_approval["image_url"]).content == b"arm-a-signature"
    assert client.get(arm_c_approval["image_url"]).content == b"arm-c-signature"


def test_report_rejects_unpublished_incomplete_and_mismatched_data(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _configure_report_settings(db, result_data, footer_note=None)
    _login(client, result_data.admin_a.email)
    student_params = {
        "enrollment_id": str(result_data.enrollment_a1.id),
        "term_id": str(result_data.term_a1.id),
    }
    class_params = {
        "term_id": str(result_data.term_a1.id),
        "class_arm_id": str(result_data.arm_a.id),
    }
    assert client.get(STUDENT_REPORT_URL, params=student_params).status_code == 409
    assert client.get(CLASS_REPORT_URL, params=class_params).status_code == 409

    _prepare_published_result(client, db, result_data)
    assert client.get(CLASS_REPORT_URL, params=class_params).status_code == 409
    assert (
        client.get(
            STUDENT_REPORT_URL,
            params={
                "enrollment_id": str(result_data.enrollment_a1.id),
                "term_id": str(result_data.other_term_a.id),
            },
        ).status_code
        == 409
    )
    assert (
        client.get(
            STUDENT_REPORT_URL,
            params={
                "enrollment_id": "not-a-uuid",
                "term_id": str(result_data.term_a1.id),
            },
        ).status_code
        == 422
    )


def test_report_centre_lists_filters_and_serves_stored_pdfs(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _prepare_published_result(client, db, result_data)
    _add_published_result(
        db,
        result_data,
        enrollment=result_data.enrollment_a2,
        total_score="85.00",
        subject_position=1,
    )
    _configure_report_settings(
        db,
        result_data,
        show_class_position=True,
        show_subject_position=False,
        show_attendance=True,
        footer_note="Report centre footer.",
    )
    _login(client, result_data.admin_a.email)

    student_response = client.get(
        STUDENT_REPORT_URL,
        params={
            "enrollment_id": str(result_data.enrollment_a1.id),
            "term_id": str(result_data.term_a1.id),
        },
    )
    class_response = client.get(
        CLASS_REPORT_URL,
        params={
            "term_id": str(result_data.term_a1.id),
            "class_arm_id": str(result_data.arm_a.id),
        },
    )
    assert student_response.status_code == 200
    assert class_response.status_code == 200

    records = list(db.scalars(select(GeneratedReport)).all())
    assert len(records) == 2
    student_record = next(record for record in records if record.report_type == ReportType.STUDENT)
    class_record = next(record for record in records if record.report_type == ReportType.CLASS)
    assert student_record.content == student_response.content
    assert class_record.content == class_response.content
    assert student_record.enrollment_id == result_data.enrollment_a1.id
    assert student_record.class_arm_id == result_data.arm_a.id
    assert class_record.enrollment_id is None
    assert class_record.class_arm_id == result_data.arm_a.id
    assert class_record.student_count == 2
    assert student_record.pass_mark == "45.00"
    assert student_record.show_class_position is True
    assert student_record.show_subject_position is False
    assert student_record.show_attendance is True
    assert student_record.footer_note == "Report centre footer."

    history = client.get(REPORT_HISTORY_URL)
    assert history.status_code == 200
    assert len(history.json()) == 2

    student_history = client.get(
        REPORT_HISTORY_URL,
        params={"report_type": ReportType.STUDENT.value},
    )
    assert student_history.status_code == 200
    assert [item["id"] for item in student_history.json()] == [str(student_record.id)]
    assert student_history.json()[0]["enrollment_id"] == str(result_data.enrollment_a1.id)

    class_history = client.get(
        REPORT_HISTORY_URL,
        params={"report_type": ReportType.CLASS.value},
    )
    assert class_history.status_code == 200
    assert [item["id"] for item in class_history.json()] == [str(class_record.id)]

    term_history = client.get(
        REPORT_HISTORY_URL,
        params={"term_id": str(result_data.term_a1.id)},
    )
    assert term_history.status_code == 200
    assert len(term_history.json()) == 2

    class_arm_history = client.get(
        REPORT_HISTORY_URL,
        params={"class_arm_id": str(result_data.arm_a.id)},
    )
    assert class_arm_history.status_code == 200
    assert len(class_arm_history.json()) == 2

    enrollment_history = client.get(
        REPORT_HISTORY_URL,
        params={"enrollment_id": str(result_data.enrollment_a2.id)},
    )
    assert enrollment_history.status_code == 200
    assert enrollment_history.json() == []

    assert client.get(REPORT_HISTORY_URL, params={"report_type": "unknown"}).status_code == 422
    assert (
        client.get(
            REPORT_HISTORY_URL,
            params={"term_id": "not-a-uuid"},
        ).status_code
        == 422
    )

    preview = client.get(f"{REPORTS_URL}/{student_record.id}/preview")
    assert preview.status_code == 200
    assert preview.content.startswith(b"%PDF")
    assert "inline;" in preview.headers["content-disposition"]
    assert preview.headers["x-report-id"] == str(student_record.id)
    assert preview.headers["x-report-student-count"] == "1"
    assert preview.headers["x-report-show-class-position"] == "true"
    assert preview.headers["x-report-show-subject-position"] == "false"
    assert preview.headers["x-report-show-attendance"] == "true"

    download = client.get(f"{REPORTS_URL}/{class_record.id}/download")
    assert download.status_code == 200
    assert download.content.startswith(b"%PDF")
    assert "attachment;" in download.headers["content-disposition"]
    assert download.headers["x-report-id"] == str(class_record.id)
    assert download.headers["x-report-student-count"] == "2"

    assert client.get(f"{REPORTS_URL}/{result_data.arm_b.id}/preview").status_code == 404
    assert client.get(f"{REPORTS_URL}/not-a-uuid/download").status_code == 422


def test_report_centre_enforces_auth_roles_and_cross_school_isolation(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    assert client.get(REPORT_HISTORY_URL).status_code == 401
    assert client.get(f"{REPORTS_URL}/{result_data.arm_a.id}/preview").status_code == 401
    assert client.get(f"{REPORTS_URL}/{result_data.arm_a.id}/download").status_code == 401

    _prepare_published_result(client, db, result_data)
    _configure_report_settings(db, result_data)
    _login(client, result_data.admin_a.email)
    assert (
        client.get(
            STUDENT_REPORT_URL,
            params={
                "enrollment_id": str(result_data.enrollment_a1.id),
                "term_id": str(result_data.term_a1.id),
            },
        ).status_code
        == 200
    )
    report_id = db.scalar(select(GeneratedReport.id))
    assert report_id is not None

    for email in (result_data.parent_a.email, result_data.platform_admin.email):
        _login(client, email)
        headers = (
            {TENANT_HEADER_NAME: str(result_data.school_a.id)}
            if email == result_data.platform_admin.email
            else None
        )
        assert client.get(REPORT_HISTORY_URL, headers=headers).status_code == 403
        assert (
            client.get(
                f"{REPORTS_URL}/{report_id}/preview",
                headers=headers,
            ).status_code
            == 403
        )
        assert (
            client.get(
                f"{REPORTS_URL}/{report_id}/download",
                headers=headers,
            ).status_code
            == 403
        )

    _login(client, result_data.admin_a.email)
    assert (
        client.get(
            REPORT_HISTORY_URL,
            headers={TENANT_HEADER_NAME: str(result_data.school_b.id)},
        ).status_code
        == 403
    )

    _login(client, result_data.admin_b.email)
    assert client.get(REPORT_HISTORY_URL).json() == []
    assert client.get(f"{REPORTS_URL}/{report_id}/preview").status_code == 404
    assert client.get(f"{REPORTS_URL}/{report_id}/download").status_code == 404


def test_score_entry_requires_active_academic_term(
    client: TestClient,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.teacher_a.email)

    response = client.post(
        RESULTS_URL,
        json=_result_payload(result_data, term_id=result_data.term_a2.id),
    )

    assert response.status_code == 409
    assert "active academic term" in response.json()["detail"]


def test_teacher_result_listing_excludes_results_from_unassigned_sessions(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    historical_enrollment = Enrollment(
        school_id=result_data.school_a.id,
        student_id=result_data.student_a1.id,
        session_id=result_data.inactive_session_a.id,
        class_arm_id=result_data.arm_a.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2025, 9, 1),
    )
    historical_term = AcademicTerm(
        school_id=result_data.school_a.id,
        session_id=result_data.inactive_session_a.id,
        name=TermName.FIRST,
        start_date=date(2025, 9, 1),
        end_date=date(2025, 12, 15),
        is_active=False,
    )
    db.add_all([historical_enrollment, historical_term])
    db.flush()
    historical_result = Result(
        school_id=result_data.school_a.id,
        enrollment_id=historical_enrollment.id,
        term_id=historical_term.id,
        subject_id=result_data.subject_math.id,
        status=ResultStatus.DRAFT,
        entered_by_id=result_data.admin_a.id,
    )
    db.add(historical_result)
    db.commit()

    _login(client, result_data.teacher_a.email)
    payload = client.get(RESULTS_URL).json()
    ids = {item["id"] for item in payload}

    assert str(result_data.existing_result.id) in ids
    assert str(historical_result.id) not in ids


def _assessment_config_payload(result_data: ResultFixture) -> dict[str, object]:
    return {
        "name": "Junior Secondary Grading",
        "class_section": ClassSection.JUNIOR_SECONDARY.value,
        "session_id": str(result_data.session_a.id),
        "term_id": str(result_data.term_a1.id),
        "class_level_id": str(result_data.level_a.id),
        "grading_mode": "numerical",
        "minimum_passing_score": "40.00",
        "show_class_position": True,
        "is_active": True,
        "principal_remark_title": "Head Teacher's Remark",
        "components": [
            {
                "name": "First Continuous Assessment",
                "code": "CA1",
                "component_type": "continuous_assessment",
                "max_score": "10.00",
                "sort_order": 1,
            },
            {
                "name": "Second Continuous Assessment",
                "code": "CA2",
                "component_type": "continuous_assessment",
                "max_score": "10.00",
                "sort_order": 2,
            },
            {
                "name": "Third Continuous Assessment",
                "code": "CA3",
                "component_type": "continuous_assessment",
                "max_score": "10.00",
                "sort_order": 3,
            },
            {
                "name": "Examination",
                "code": "EXAM",
                "component_type": "examination",
                "max_score": "70.00",
                "sort_order": 4,
            },
        ],
        "grade_bands": [
            {
                "min_score": "75.00",
                "max_score": "100.00",
                "grade": "A",
                "interpretation": "Excellent",
                "sort_order": 1,
            },
            {
                "min_score": "65.00",
                "max_score": "74.99",
                "grade": "B",
                "interpretation": "Very Good",
                "sort_order": 2,
            },
            {
                "min_score": "55.00",
                "max_score": "64.99",
                "grade": "C",
                "interpretation": "Good",
                "sort_order": 3,
            },
            {
                "min_score": "45.00",
                "max_score": "54.99",
                "grade": "D",
                "interpretation": "Fair",
                "sort_order": 4,
            },
            {
                "min_score": "40.00",
                "max_score": "44.99",
                "grade": "E",
                "interpretation": "Pass",
                "sort_order": 5,
            },
            {
                "min_score": "0.00",
                "max_score": "39.99",
                "grade": "F",
                "interpretation": "Fail",
                "sort_order": 6,
            },
        ],
        "performance_remarks": [
            {
                "min_score": "75.00",
                "max_score": "100.00",
                "remark": "Excellent work.",
                "sort_order": 1,
            },
            {
                "min_score": "0.00",
                "max_score": "74.99",
                "remark": "Keep working hard.",
                "sort_order": 2,
            },
        ],
    }


def test_assessment_config_crud_validation_and_tenant_isolation(
    client: TestClient,
    result_data: ResultFixture,
) -> None:
    _login(client, result_data.admin_a.email)
    payload = _assessment_config_payload(result_data)
    created = client.post(CONFIG_URL, json=payload)
    assert created.status_code == 201, created.text
    body = created.json()
    assert [item["code"] for item in body["components"]] == ["CA1", "CA2", "CA3", "EXAM"]
    assert [Decimal(str(item["max_score"])) for item in body["components"]] == [
        Decimal("10.00"),
        Decimal("10.00"),
        Decimal("10.00"),
        Decimal("70.00"),
    ]
    assert len(body["grade_bands"]) == 6
    assert body["principal_remark_title"] == "Head Teacher's Remark"

    listed = client.get(CONFIG_URL)
    assert listed.status_code == 200
    assert body["id"] in {item["id"] for item in listed.json()}

    read = client.get(f"{CONFIG_URL}/{body['id']}")
    assert read.status_code == 200
    assert read.json()["name"] == payload["name"]

    bad_total = _assessment_config_payload(result_data)
    bad_total["components"][0]["max_score"] = "20.00"
    invalid_total = client.post(CONFIG_URL, json=bad_total)
    assert invalid_total.status_code == 400
    assert "add up to 100" in invalid_total.json()["detail"]

    bad_bands = _assessment_config_payload(result_data)
    bad_bands["grade_bands"][1]["min_score"] = "65.01"
    invalid_bands = client.post(CONFIG_URL, json=bad_bands)
    assert invalid_bands.status_code == 400
    assert "gaps or overlaps" in invalid_bands.json()["detail"]

    _login(client, result_data.admin_b.email)
    other_school = client.get(CONFIG_URL)
    assert other_school.status_code == 200
    assert body["id"] not in {item["id"] for item in other_school.json()}


def test_remarks_and_published_results_are_historical(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
) -> None:
    _prepare_calculated_result(client, db, result_data)
    target = str(result_data.existing_result.enrollment_id)

    _login(client, result_data.teacher_a.email)
    form_master_remark = client.post(
        FORM_MASTER_REMARKS_URL,
        json={"remark": "A solid term.", "reviewed": True, "enrollment_ids": [target]},
    )
    assert form_master_remark.status_code == 200, form_master_remark.text
    assert form_master_remark.json()[0]["form_master_remark"] == "A solid term."

    _login(client, result_data.principal_a.email)
    principal_remark = client.post(
        PRINCIPAL_REMARKS_URL,
        json={"remark": "Keep progressing.", "enrollment_ids": [target]},
    )
    assert principal_remark.status_code == 200, principal_remark.text
    promotion = client.post(
        PROMOTION_URL,
        json={"promotion_status": "promoted", "enrollment_ids": [target]},
    )
    assert promotion.status_code == 200, promotion.text
    assert promotion.json()[0]["promotion_status"] == "promoted"

    outcome = db.scalar(
        select(StudentTermOutcome).where(
            StudentTermOutcome.school_id == result_data.school_a.id,
            StudentTermOutcome.enrollment_id == result_data.existing_result.enrollment_id,
            StudentTermOutcome.term_id == result_data.term_a1.id,
        )
    )
    assert outcome is not None
    assert outcome.form_master_remark == "A solid term."
    assert outcome.principal_remark == "Keep progressing."

    result_id = str(result_data.existing_result.id)
    _login(client, result_data.teacher_a.email)
    assert client.post(_transition_url(result_id, "submit")).status_code == 200
    _login(client, result_data.admin_a.email)
    assert client.post(_transition_url(result_id, "verify")).status_code == 200
    _login(client, result_data.principal_a.email)
    assert client.post(_transition_url(result_id, "approve")).status_code == 200
    _login(client, result_data.admin_a.email)
    assert client.post(_transition_url(result_id, "publish")).status_code == 200

    published = db.get(Result, result_data.existing_result.id)
    assert published is not None
    assert published.status is ResultStatus.PUBLISHED
    published_total = published.total_score
    db.refresh(outcome)
    assert outcome.is_published is True

    _login(client, result_data.teacher_a.email)
    locked = client.post(
        FORM_MASTER_REMARKS_URL,
        json={"remark": "Changed after publication.", "reviewed": True, "enrollment_ids": [target]},
    )
    assert locked.status_code == 400
    assert "historical" in locked.json()["detail"]

    invalidated = results_service.invalidate_result_calculations(
        db,
        school_id=result_data.school_a.id,
        term_id=result_data.term_a1.id,
        class_arm_id=result_data.arm_a.id,
        subject_id=result_data.subject_math.id,
    )
    assert invalidated == 0
    db.refresh(published)
    assert published.total_score == published_total


def _set_school_logo(
    db: Session,
    school: School,
    tmp_path: Path,
    content: bytes,
    filename: str,
) -> Path:
    relative_path = Path("logos") / f"{school.code.lower()}-{filename}"
    target = tmp_path / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    school.logo_path = relative_path.as_posix()
    db.commit()
    db.refresh(school)
    return target


def _watch_logo_rendering(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    original = reports_service._school_logo_image
    rendered_for: list[object] = []

    def tracked(school: School) -> object:
        rendered_for.append(school.id)
        return original(school)

    monkeypatch.setattr(reports_service, "_school_logo_image", tracked)
    return rendered_for


def _add_published_result_b(db: Session, result_data: ResultFixture) -> None:
    result = Result(
        school_id=result_data.school_b.id,
        enrollment_id=result_data.enrollment_b.id,
        term_id=result_data.term_b.id,
        subject_id=result_data.subject_b.id,
        status=ResultStatus.PUBLISHED,
        total_score=Decimal("88.00"),
        grade="A",
        grade_remark="Excellent",
        subject_position=1,
        computed_at=datetime.now(UTC),
        entered_by_id=result_data.admin_b.id,
        submitted_by_id=result_data.admin_b.id,
        verified_by_id=result_data.admin_b.id,
        approved_by_id=result_data.admin_b.id,
        published_by_id=result_data.admin_b.id,
    )
    db.add(result)
    db.flush()
    db.add(
        ResultScore(
            school_id=result_data.school_b.id,
            result_id=result.id,
            component_id=result_data.component_b.id,
            score=Decimal("18.00"),
        )
    )
    db.commit()


def test_report_pdfs_render_issuing_school_logo(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _prepare_published_result(client, db, result_data)
    _add_published_result(
        db,
        result_data,
        enrollment=result_data.enrollment_a2,
        total_score="85.00",
        subject_position=1,
    )
    monkeypatch.setattr(get_settings(), "report_asset_root", str(tmp_path))
    _set_school_logo(db, result_data.school_a, tmp_path, PNG_LOGO_A, "alpha.png")
    rendered_for = _watch_logo_rendering(monkeypatch)

    _login(client, result_data.admin_a.email)
    student_pdf = client.get(
        STUDENT_REPORT_URL,
        params={
            "enrollment_id": str(result_data.enrollment_a1.id),
            "term_id": str(result_data.term_a1.id),
        },
    )
    assert student_pdf.status_code == 200
    assert b"/Subtype /Image" in student_pdf.content
    assert b"ADM-001" in student_pdf.content
    assert b"Scan to verify signatures and school stamp." in student_pdf.content
    assert rendered_for == [result_data.school_a.id]

    rendered_for.clear()
    class_pdf = client.get(
        CLASS_REPORT_URL,
        params={
            "term_id": str(result_data.term_a1.id),
            "class_arm_id": str(result_data.arm_a.id),
        },
    )
    assert class_pdf.status_code == 200
    assert b"/Subtype /Image" in class_pdf.content
    assert b"ADM-001" in class_pdf.content
    assert b"ADM-002" in class_pdf.content
    assert b"Scan to verify signatures and school stamp." in class_pdf.content
    assert len(rendered_for) == 2
    assert all(school_id == result_data.school_a.id for school_id in rendered_for)

    rendered_for.clear()
    access_id = "ABCD23456789"
    db.add(
        StudentPortalCredential(
            school_id=result_data.school_a.id,
            student_id=result_data.student_a1.id,
            access_id_hash=hash_password(access_id),
            issued_by_id=result_data.admin_a.id,
            last_issued_at=datetime.now(UTC),
        )
    )
    db.commit()
    portal_login = client.post(
        PORTAL_LOGIN_URL,
        json={
            "school_code": result_data.school_a.code,
            "admission_number": result_data.student_a1.admission_number,
            "access_id": access_id,
        },
    )
    assert portal_login.status_code == 200, portal_login.text
    portal_pdf = client.get(
        f"/api/v1/student-portal/results/{result_data.enrollment_a1.id}/{result_data.term_a1.id}/download"
    )
    assert portal_pdf.status_code == 200
    assert portal_pdf.content.startswith(b"%PDF")
    assert b"/Subtype /Image" in portal_pdf.content
    assert b"Scan to verify signatures and school stamp." in portal_pdf.content
    assert rendered_for == [result_data.school_a.id]

    _set_school_logo(db, result_data.school_a, tmp_path, PNG_LOGO_B, "alpha-replaced.png")
    rendered_for.clear()
    replaced_pdf = client.get(
        STUDENT_REPORT_URL,
        params={
            "enrollment_id": str(result_data.enrollment_a1.id),
            "term_id": str(result_data.term_a1.id),
        },
    )
    assert replaced_pdf.status_code == 200
    assert replaced_pdf.content != student_pdf.content
    assert b"/Subtype /Image" in replaced_pdf.content
    assert rendered_for == [result_data.school_a.id]


def test_student_report_renders_issuing_school_logo_for_second_school(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _add_published_result_b(db, result_data)
    monkeypatch.setattr(get_settings(), "report_asset_root", str(tmp_path))
    _set_school_logo(db, result_data.school_a, tmp_path, PNG_LOGO_A, "alpha.png")
    _set_school_logo(db, result_data.school_b, tmp_path, PNG_LOGO_B, "beta.png")
    rendered_for = _watch_logo_rendering(monkeypatch)

    _login(client, result_data.admin_b.email)
    response = client.get(
        STUDENT_REPORT_URL,
        params={
            "enrollment_id": str(result_data.enrollment_b.id),
            "term_id": str(result_data.term_b.id),
        },
    )

    assert response.status_code == 200
    assert b"/Subtype /Image" in response.content
    assert b"Beta Secondary School" in response.content
    assert rendered_for == [result_data.school_b.id]


def test_student_report_falls_back_when_logo_is_unavailable(
    client: TestClient,
    db: Session,
    result_data: ResultFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _prepare_published_result(client, db, result_data)
    monkeypatch.setattr(get_settings(), "report_asset_root", str(tmp_path))
    rendered_for = _watch_logo_rendering(monkeypatch)
    params = {
        "enrollment_id": str(result_data.enrollment_a1.id),
        "term_id": str(result_data.term_a1.id),
    }
    _login(client, result_data.admin_a.email)

    without_logo = client.get(STUDENT_REPORT_URL, params=params)
    assert without_logo.status_code == 200
    assert b"/Subtype /Image" not in without_logo.content
    assert b"Alpha Secondary School" in without_logo.content
    assert b"Scan to verify signatures and school stamp." in without_logo.content

    school = db.get(School, result_data.school_a.id)
    assert school is not None
    school.logo_path = "logos/missing.png"
    db.commit()
    with_broken_logo = client.get(STUDENT_REPORT_URL, params=params)
    assert with_broken_logo.status_code == 200
    assert b"/Subtype /Image" not in with_broken_logo.content
    assert b"Alpha Secondary School" in with_broken_logo.content
    assert len(rendered_for) == 2
