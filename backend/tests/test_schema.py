from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys
from app.models import (
    AcademicSession,
    AcademicTerm,
    AssessmentComponent,
    AssessmentConfig,
    AssessmentConfigComponent,
    AssessmentType,
    AttendanceRecord,
    AttendanceStatus,
    AuditLog,
    ClassArm,
    ClassLevel,
    ClassSection,
    ClassTeacherAssignment,
    Enrollment,
    EnrollmentStatus,
    FeeCategory,
    FeeStatus,
    FeeStructure,
    Gender,
    GeneratedReport,
    GradeBand,
    GradingScale,
    Guardian,
    Payment,
    PaymentMethod,
    PerformanceRemarkTemplate,
    RefreshToken,
    ReportType,
    Result,
    ResultScore,
    ResultStatus,
    ResultStatusHistory,
    Role,
    RoleCode,
    RoleScope,
    School,
    SchoolSetting,
    SchoolStatus,
    SchoolType,
    Student,
    StudentFee,
    StudentGuardian,
    StudentStatus,
    StudentTermOutcome,
    Subject,
    SubjectAssignment,
    Teacher,
    TermName,
    User,
)
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

SESSION_START = date(2026, 9, 1)
SESSION_END = date(2027, 7, 31)
TERM_START = date(2026, 9, 1)
TERM_END = date(2026, 12, 15)


@dataclass(frozen=True)
class Tenant:
    school: School
    session: AcademicSession
    term: AcademicTerm
    level: ClassLevel
    arm: ClassArm
    student: Student
    subject: Subject
    teacher: Teacher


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


def create_school(db: Session, code: str) -> School:
    school = School(
        name=f"{code.title()} Secondary School",
        code=code,
        school_type=SchoolType.COMBINED_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    db.add(school)
    db.flush()
    return school


def create_tenant(db: Session, code: str, admission_number: str) -> Tenant:
    school = create_school(db, code)
    session = AcademicSession(
        school_id=school.id,
        name="2026/2027",
        start_date=SESSION_START,
        end_date=SESSION_END,
        is_active=True,
    )
    db.add(session)
    db.flush()

    term = AcademicTerm(
        school_id=school.id,
        session_id=session.id,
        name=TermName.FIRST,
        start_date=TERM_START,
        end_date=TERM_END,
        is_active=True,
    )
    db.add(term)
    db.flush()

    level = ClassLevel(
        school_id=school.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    db.add(level)
    db.flush()

    arm = ClassArm(
        school_id=school.id,
        class_level_id=level.id,
        name="A",
        capacity=40,
        is_active=True,
    )
    db.add(arm)
    db.flush()

    student = Student(
        school_id=school.id,
        admission_number=admission_number,
        first_name="Ada",
        last_name="Okafor",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    db.add(student)
    db.flush()

    subject = Subject(
        school_id=school.id,
        name="Mathematics",
        code="MTH",
        is_active=True,
    )
    db.add(subject)
    db.flush()

    teacher = Teacher(
        school_id=school.id,
        staff_number=f"T-{code}",
        first_name="John",
        last_name="Bello",
        gender=Gender.MALE,
        is_active=True,
    )
    db.add(teacher)
    db.flush()

    return Tenant(
        school=school,
        session=session,
        term=term,
        level=level,
        arm=arm,
        student=student,
        subject=subject,
        teacher=teacher,
    )


def create_enrollment(db: Session, tenant: Tenant) -> Enrollment:
    enrollment = Enrollment(
        school_id=tenant.school.id,
        student_id=tenant.student.id,
        session_id=tenant.session.id,
        class_arm_id=tenant.arm.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=SESSION_START,
    )
    db.add(enrollment)
    db.flush()
    return enrollment


def create_result_context(
    db: Session, tenant: Tenant
) -> tuple[Enrollment, AssessmentComponent, Result]:
    enrollment = create_enrollment(db, tenant)
    component = AssessmentComponent(
        school_id=tenant.school.id,
        name="Continuous Assessment 1",
        code="CA1",
        component_type=AssessmentType.CONTINUOUS_ASSESSMENT,
        max_score=Decimal("20.00"),
        sort_order=1,
        is_active=True,
    )
    db.add(component)
    db.flush()

    result = Result(
        school_id=tenant.school.id,
        enrollment_id=enrollment.id,
        term_id=tenant.term.id,
        subject_id=tenant.subject.id,
        status=ResultStatus.DRAFT,
        total_score=Decimal("15.00"),
    )
    db.add(result)
    db.flush()
    return enrollment, component, result


def create_fee_context(
    db: Session,
    tenant: Tenant,
    enrollment: Enrollment,
) -> tuple[FeeCategory, FeeStructure, StudentFee]:
    category = FeeCategory(
        school_id=tenant.school.id,
        name="Tuition",
        code="TUI",
        is_active=True,
    )
    db.add(category)
    db.flush()

    structure = FeeStructure(
        school_id=tenant.school.id,
        session_id=tenant.session.id,
        term_id=tenant.term.id,
        class_level_id=tenant.level.id,
        category_id=category.id,
        amount=Decimal("100.00"),
        is_mandatory=True,
    )
    db.add(structure)
    db.flush()

    student_fee = StudentFee(
        school_id=tenant.school.id,
        enrollment_id=enrollment.id,
        fee_structure_id=structure.id,
        amount_due=Decimal("100.00"),
        amount_paid=Decimal("40.00"),
        status=FeeStatus.PARTIAL,
    )
    db.add(student_fee)
    db.flush()
    return category, structure, student_fee


def test_valid_tenant_graph_persists_every_table(db: Session) -> None:
    tenant = create_tenant(db, "ALPHA", "ADM-001")
    enrollment, component, result = create_result_context(db, tenant)
    category, structure, student_fee = create_fee_context(db, tenant, enrollment)

    role = Role(
        code=RoleCode.SCHOOL_ADMIN.value,
        name="School Administrator",
        scope=RoleScope.SCHOOL,
        is_system=True,
    )
    db.add(role)
    db.flush()

    user = User(
        school_id=tenant.school.id,
        role_id=role.id,
        email="admin@alpha.example.com",
        password_hash="test-only-hash",
        first_name="Ada",
        last_name="Admin",
    )
    db.add(user)
    db.flush()

    guardian = Guardian(
        school_id=tenant.school.id,
        first_name="Ngozi",
        last_name="Okafor",
        relationship_type="Mother",
        is_active=True,
    )
    db.add(guardian)
    db.flush()

    db.add_all(
        [
            SchoolSetting(school_id=tenant.school.id),
            SubjectAssignment(
                school_id=tenant.school.id,
                session_id=tenant.session.id,
                class_arm_id=tenant.arm.id,
                subject_id=tenant.subject.id,
                teacher_id=tenant.teacher.id,
            ),
            ClassTeacherAssignment(
                school_id=tenant.school.id,
                session_id=tenant.session.id,
                class_arm_id=tenant.arm.id,
                teacher_id=tenant.teacher.id,
            ),
            ResultScore(
                school_id=tenant.school.id,
                result_id=result.id,
                component_id=component.id,
                score=Decimal("15.00"),
            ),
            ResultStatusHistory(
                school_id=tenant.school.id,
                result_id=result.id,
                from_status=ResultStatus.DRAFT,
                to_status=ResultStatus.SUBMITTED,
                changed_by_id=user.id,
            ),
            GeneratedReport(
                school_id=tenant.school.id,
                term_id=tenant.term.id,
                enrollment_id=enrollment.id,
                class_arm_id=tenant.arm.id,
                generated_by_id=user.id,
                report_type=ReportType.STUDENT,
                filename="report-ADM-001-first.pdf",
                content=b"%PDF-1.4\n",
                student_count=1,
                pass_mark="40.00",
                show_class_position=False,
                show_subject_position=False,
                show_attendance=False,
                footer_note=None,
            ),
            StudentGuardian(
                school_id=tenant.school.id,
                student_id=tenant.student.id,
                guardian_id=guardian.id,
                is_primary=True,
            ),
            AttendanceRecord(
                school_id=tenant.school.id,
                enrollment_id=enrollment.id,
                term_id=tenant.term.id,
                attendance_date=date(2026, 9, 2),
                status=AttendanceStatus.PRESENT,
                recorded_by_id=user.id,
            ),
            Payment(
                school_id=tenant.school.id,
                student_fee_id=student_fee.id,
                amount=Decimal("40.00"),
                method=PaymentMethod.CASH,
                reference="PAY-001",
                receipt_number="RCT-001",
                paid_on=date(2026, 9, 2),
                received_by_id=user.id,
            ),
            AuditLog(
                school_id=tenant.school.id,
                user_id=user.id,
                action="schema.test",
                entity_type="school",
                entity_id=str(tenant.school.id),
                details={"code": tenant.school.code},
            ),
            RefreshToken(
                user_id=user.id,
                token_hash="a" * 64,
                expires_at=datetime.now(UTC) + timedelta(days=7),
            ),
        ]
    )

    scale = GradingScale(
        school_id=tenant.school.id,
        name="Standard",
        is_default=True,
    )
    db.add(scale)
    db.flush()
    db.add(
        GradeBand(
            school_id=tenant.school.id,
            grading_scale_id=scale.id,
            grade="A",
            min_score=Decimal("70.00"),
            max_score=Decimal("100.00"),
            sort_order=1,
        )
    )
    config = AssessmentConfig(
        school_id=tenant.school.id,
        name="Default",
        class_section="junior_secondary",
        session_id=tenant.session.id,
        term_id=tenant.term.id,
        class_level_id=tenant.level.id,
        grading_scale_id=scale.id,
    )
    db.add(config)
    db.flush()
    db.add_all(
        [
            AssessmentConfigComponent(
                school_id=tenant.school.id,
                assessment_config_id=config.id,
                name="Examination",
                code="EXAM",
                component_type="examination",
                max_score=Decimal("100.00"),
            ),
            PerformanceRemarkTemplate(
                school_id=tenant.school.id,
                assessment_config_id=config.id,
                min_score=Decimal("0.00"),
                max_score=Decimal("100.00"),
                remark="Keep working hard.",
            ),
            StudentTermOutcome(
                school_id=tenant.school.id,
                enrollment_id=enrollment.id,
                term_id=tenant.term.id,
                class_arm_id=tenant.arm.id,
                session_id=tenant.session.id,
            ),
        ]
    )

    db.flush()

    assert len(Base.metadata.tables) == 38
    assert category.code == "TUI"
    assert structure.amount == Decimal("100.00")
    for table in Base.metadata.sorted_tables:
        count = db.scalar(select(func.count()).select_from(table))
        if table.name in {
            "student_portal_credentials",
            "student_portal_sessions",
            "school_subscriptions",
            "report_verification_links",
        }:
            continue
        assert count == 1, f"expected one row in {table.name}"


def test_cross_school_enrollment_is_rejected(db: Session) -> None:
    alpha = create_tenant(db, "ALPHA", "ADM-001")
    beta = create_tenant(db, "BETA", "ADM-002")

    enrollment = Enrollment(
        school_id=alpha.school.id,
        student_id=alpha.student.id,
        session_id=beta.session.id,
        class_arm_id=beta.arm.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=SESSION_START,
    )
    db.add(enrollment)

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_student_cannot_be_enrolled_twice_in_one_session(db: Session) -> None:
    tenant = create_tenant(db, "ALPHA", "ADM-001")
    create_enrollment(db, tenant)
    db.add(
        Enrollment(
            school_id=tenant.school.id,
            student_id=tenant.student.id,
            session_id=tenant.session.id,
            class_arm_id=tenant.arm.id,
            status=EnrollmentStatus.ACTIVE,
            enrolled_on=SESSION_START,
        )
    )

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_session_end_date_must_be_after_start_date(db: Session) -> None:
    school = create_school(db, "ALPHA")
    db.add(
        AcademicSession(
            school_id=school.id,
            name="2026/2027",
            start_date=SESSION_START,
            end_date=SESSION_START,
        )
    )

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_only_one_active_session_per_school(db: Session) -> None:
    tenant = create_tenant(db, "ALPHA", "ADM-001")
    db.add(
        AcademicSession(
            school_id=tenant.school.id,
            name="2027/2028",
            start_date=date(2027, 9, 1),
            end_date=date(2028, 7, 31),
            is_active=True,
        )
    )

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_only_one_primary_guardian_per_student(db: Session) -> None:
    tenant = create_tenant(db, "ALPHA", "ADM-001")
    first = Guardian(
        school_id=tenant.school.id,
        first_name="Ngozi",
        last_name="Okafor",
        relationship_type="Mother",
    )
    second = Guardian(
        school_id=tenant.school.id,
        first_name="Emeka",
        last_name="Okafor",
        relationship_type="Father",
    )
    db.add_all([first, second])
    db.flush()

    db.add(
        StudentGuardian(
            school_id=tenant.school.id,
            student_id=tenant.student.id,
            guardian_id=first.id,
            is_primary=True,
        )
    )
    db.flush()
    db.add(
        StudentGuardian(
            school_id=tenant.school.id,
            student_id=tenant.student.id,
            guardian_id=second.id,
            is_primary=True,
        )
    )

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_only_one_default_grading_scale_per_school(db: Session) -> None:
    school = create_school(db, "ALPHA")
    db.add_all(
        [
            GradingScale(school_id=school.id, name="Standard", is_default=True),
            GradingScale(school_id=school.id, name="Alternative", is_default=True),
        ]
    )

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_result_score_must_be_between_zero_and_hundred(db: Session) -> None:
    tenant = create_tenant(db, "ALPHA", "ADM-001")
    _, component, result = create_result_context(db, tenant)
    db.add(
        ResultScore(
            school_id=tenant.school.id,
            result_id=result.id,
            component_id=component.id,
            score=Decimal("101.00"),
        )
    )

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()


def test_student_fee_paid_amount_cannot_exceed_amount_due(db: Session) -> None:
    tenant = create_tenant(db, "ALPHA", "ADM-001")
    enrollment = create_enrollment(db, tenant)
    _, _, student_fee = create_fee_context(db, tenant, enrollment)
    student_fee.amount_paid = Decimal("100.01")

    with pytest.raises(IntegrityError):
        db.flush()

    db.rollback()
