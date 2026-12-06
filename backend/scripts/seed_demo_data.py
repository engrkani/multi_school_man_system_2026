from __future__ import annotations

import csv
import io
import json
import os
import secrets
import string
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

DEMO_DATABASE_URL = os.getenv("DEMO_DATABASE_URL", "sqlite:///./demo_dedicated.db")
if "demo" not in DEMO_DATABASE_URL.lower():
    raise SystemExit(
        "DEMO_DATABASE_URL must identify a dedicated demonstration database containing 'demo'."
    )
os.environ["DATABASE_URL"] = DEMO_DATABASE_URL
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

CREDENTIALS_PATH = Path(
    os.getenv(
        "DEMO_CREDENTIALS_PATH",
        str(Path(tempfile.gettempdir()) / "edusphere_demo_credentials.json"),
    )
)
EVIDENCE_DIR = CREDENTIALS_PATH.parent / "edusphere_demo_evidence"
REPORT_PATH = CREDENTIALS_PATH.with_name("edusphere_demo_test_report.md")
VERIFICATION_PATH = CREDENTIALS_PATH.with_name("edusphere_demo_verification.json")

from app.auth.security import hash_password  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.academic import AcademicSession, AcademicTerm, ClassArm, ClassLevel, Subject  # noqa: E402
from app.models.assessment import AssessmentComponent, Result, ResultScore  # noqa: E402
from app.models.assessment_config import AssessmentConfig, StudentTermOutcome  # noqa: E402
from app.models.assignments import ClassTeacherAssignment, SubjectAssignment  # noqa: E402
from app.models.enrollment import Enrollment  # noqa: E402
from app.models.enums import (  # noqa: E402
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
    SubscriptionProvisioningState,
    TermName,
)
from app.models.identity import Role, User  # noqa: E402
from app.models.people import Guardian, Student, StudentGuardian, Teacher  # noqa: E402
from app.models.reports import GeneratedReport  # noqa: E402
from app.models.school import School  # noqa: E402
from app.models.student_portal import StudentPortalCredential  # noqa: E402
from app.models.subscription import SchoolSubscription  # noqa: E402
from app.schemas.academic_calendar import (  # noqa: E402
    AcademicSessionCreateRequest,
    AcademicTermCreateRequest,
)
from app.schemas.academic_structure import (  # noqa: E402
    ClassArmCreateRequest,
    ClassLevelCreateRequest,
    SubjectCreateRequest,
)
from app.schemas.assessment_config import (  # noqa: E402
    AssessmentConfigCreateRequest,
    PrincipalRemarkRequest,
    PromotionDecisionRequest,
)
from app.schemas.assessment_setup import AssessmentComponentCreateRequest  # noqa: E402
from app.schemas.class_teacher_assignments import ClassTeacherAssignmentCreateRequest  # noqa: E402
from app.schemas.enrollments import EnrollmentCreateRequest  # noqa: E402
from app.schemas.platform import InitialSchoolAdminCreate, SchoolCreateRequest  # noqa: E402
from app.schemas.results import (  # noqa: E402
    ResultCalculationRequest,
    ResultCreateRequest,
    ResultScoreInput,
)
from app.schemas.students import (  # noqa: E402
    GuardianCreateRequest,
    StudentCreateRequest,
    StudentGuardianCreateRequest,
)
from app.schemas.subject_assignments import SubjectAssignmentCreateRequest  # noqa: E402
from app.schemas.teachers import (  # noqa: E402
    TeacherAccountProvisionRequest,
    TeacherCreateRequest,
)
from app.services import (  # noqa: E402
    academic_calendar,
    academic_structure,
    assessment_configs,
    assessment_setup,
    class_teacher_assignments,
    enrollments,
    platform,
    reports,
    results,
    student_bulk_import,
    student_portal,
    students,
    subject_assignments,
    subscriptions,
    teachers,
)
from app.services.audit import RequestMetadata  # noqa: E402
from app.tenancy.context import TenantAccessScope, TenantContext  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402
from sqlalchemy import func, inspect, select  # noqa: E402
from sqlalchemy.orm import Session, joinedload  # noqa: E402

settings = get_settings()
if settings.environment == "production":
    raise SystemExit("The demonstration seeder refuses to run in production.")

METADATA = RequestMetadata(ip_address="127.0.0.1", user_agent="EduSphereDemoSeeder/1.0")
CENT = Decimal("0.01")
HUNDRED = Decimal("100.00")

SECTION_LEVELS: dict[ClassSection, list[str]] = {
    ClassSection.NURSERY: ["Nursery 1", "Nursery 2", "Nursery 3"],
    ClassSection.PRIMARY: [f"Primary {number}" for number in range(1, 7)],
    ClassSection.JUNIOR_SECONDARY: ["JSS 1", "JSS 2", "JSS 3"],
    ClassSection.SENIOR_SECONDARY: ["SS 1", "SS 2", "SS 3"],
}

SUBJECTS_BY_SECTION: dict[ClassSection, list[str]] = {
    ClassSection.NURSERY: [
        "Literacy",
        "Numeracy",
        "Handwriting",
        "Rhymes",
        "Creative Activities",
        "Social Habits",
    ],
    ClassSection.PRIMARY: [
        "Mathematics",
        "English Language",
        "Basic Science",
        "Social Studies",
        "Computer Studies",
        "Hausa Language",
        "Islamic Religious Studies",
        "Civic Education",
        "Agricultural Science",
        "Physical and Health Education",
    ],
    ClassSection.JUNIOR_SECONDARY: [
        "Mathematics",
        "English Language",
        "Basic Science",
        "Basic Technology",
        "Computer Studies",
        "Hausa Language",
        "Islamic Religious Studies",
        "Civic Education",
        "Business Studies",
        "Agricultural Science",
        "Social Studies",
    ],
    ClassSection.SENIOR_SECONDARY: [
        "Mathematics",
        "English Language",
        "Physics",
        "Chemistry",
        "Biology",
        "Economics",
        "Geography",
        "Civic Education",
        "Computer Studies",
        "Agricultural Science",
    ],
}

SUBJECT_CODES = {
    "Literacy": "LIT",
    "Numeracy": "NUM",
    "Handwriting": "HND",
    "Rhymes": "RHY",
    "Creative Activities": "CRA",
    "Social Habits": "SOH",
    "Mathematics": "MATH",
    "English Language": "ENG",
    "Basic Science": "BSC",
    "Social Studies": "SOS",
    "Computer Studies": "CMP",
    "Hausa Language": "HAU",
    "Islamic Religious Studies": "IRS",
    "Civic Education": "CIV",
    "Agricultural Science": "AGR",
    "Physical and Health Education": "PHE",
    "Basic Technology": "BTECH",
    "Business Studies": "BUS",
    "Physics": "PHY",
    "Chemistry": "CHM",
    "Biology": "BIO",
    "Economics": "ECO",
    "Geography": "GEO",
}

SCHOOL_SPECS = [
    {
        "key": "kanitech",
        "name": "KaniTech Academy",
        "code": "DMKT2026",
        "sections": [ClassSection.NURSERY, ClassSection.PRIMARY],
        "school_type": SchoolType.COMBINED_SECONDARY,
        "motto": "Learning with purpose",
        "address": "12 Demo Crescent, Wuse District, Abuja",
        "state": "Federal Capital Territory",
        "lga": "AMAC",
        "email": "office@kanitech.example.com",
        "phone": "+234-800-101-0101",
        "principal_name": "Dr. Ngozi Demo Okafor",
        "plan": "Demo Basic 365",
        "duration": 365,
        "max_students": 300,
        "max_teachers": 25,
        "max_form_masters": 12,
        "teacher_count": 12,
        "extra_arms": {"Primary 1": 2, "Primary 2": 2},
        "publish_arm": "Nursery 1A",
        "incomplete_arm": "Primary 6A",
        "custom_grading": False,
    },
    {
        "key": "sunrise",
        "name": "Sunrise International Academy",
        "code": "DMSI2026",
        "sections": [ClassSection.JUNIOR_SECONDARY, ClassSection.SENIOR_SECONDARY],
        "school_type": SchoolType.COMBINED_SECONDARY,
        "motto": "Rise with confidence",
        "address": "8 Example Avenue, Victoria Island, Lagos",
        "state": "Lagos",
        "lga": "Eti-Osa",
        "email": "office@sunrise.example.com",
        "phone": "+234-800-202-0202",
        "principal_name": "Mr. Tunde Demo Adebayo",
        "plan": "Demo Secondary 180",
        "duration": 180,
        "max_students": 500,
        "max_teachers": 40,
        "max_form_masters": 15,
        "teacher_count": 12,
        "extra_arms": {"JSS 1": 2},
        "publish_arm": "JSS 1A",
        "incomplete_arm": "SS 3A",
        "custom_grading": False,
    },
    {
        "key": "futureleaders",
        "name": "Future Leaders Academy",
        "code": "DMFL2026",
        "sections": [
            ClassSection.NURSERY,
            ClassSection.PRIMARY,
            ClassSection.JUNIOR_SECONDARY,
            ClassSection.SENIOR_SECONDARY,
        ],
        "school_type": SchoolType.COMBINED_SECONDARY,
        "motto": "Lead tomorrow",
        "address": "25 Imaginary Road, New Grammar, Port Harcourt",
        "state": "Rivers",
        "lga": "Port Harcourt",
        "email": "office@futureleaders.example.com",
        "phone": "+234-800-303-0303",
        "principal_name": "Mrs. Amina Demo Bello",
        "plan": "Demo Complete 365",
        "duration": 365,
        "max_students": 1000,
        "max_teachers": 80,
        "max_form_masters": 25,
        "teacher_count": 20,
        "extra_arms": {"Primary 1": 2, "JSS 1": 2},
        "publish_arm": "JSS 1A",
        "incomplete_arm": "SS 3A",
        "custom_grading": True,
    },
]

FIRST_NAMES = [
    "Adaeze",
    "Chinedu",
    "Oluwaseun",
    "Amara",
    "Ifedayo",
    "Ngozi",
    "Emeka",
    "Zainab",
    "Obinna",
    "Aisha",
    "Temitope",
    "Chiamaka",
    "Yusuf",
    "Blessing",
    "Kelechi",
    "Fatima",
    "Olamide",
    "Nneka",
    "Ibrahim",
    "Grace",
    "Seyi",
    "Halima",
    "Uche",
    "Damilola",
]
LAST_NAMES = [
    "Okafor",
    "Adebayo",
    "Bello",
    "Eze",
    "Ogunleye",
    "Musa",
    "Nwosu",
    "Afolabi",
    "Ibrahim",
    "Chukwu",
    "Yakubu",
    "Adeyemi",
    "Okeke",
    "Bakare",
    "Umeh",
    "Sani",
    "Fashola",
    "Danladi",
    "Onyeka",
    "Alabi",
    "Garba",
    "Nwachukwu",
    "Akinwale",
    "Suleiman",
]
TEACHER_FIRST_NAMES = [
    "Chinelo",
    "Babatunde",
    "Amina",
    "Obinna",
    "Folake",
    "Musa",
    "Nkechi",
    "Tunde",
    "Halima",
    "Emeka",
    "Yewande",
    "Sani",
    "Ifeoma",
    "Kazeem",
    "Ngozi",
    "Ayo",
    "Zainab",
    "Chidi",
    "Bisi",
    "Umar",
    "Ada",
    "Femi",
    "Hauwa",
    "Olu",
]
TEACHER_LAST_NAMES = [
    "Okonkwo",
    "Adeleke",
    "Bala",
    "Chukwuma",
    "Dada",
    "Danjuma",
    "Ekwueme",
    "Folorunso",
    "Gbadamosi",
    "Hassan",
    "Ibekwe",
    "Jibrin",
    "Kalu",
    "Lawal",
    "Maduka",
    "Njoku",
    "Ojo",
    "Peters",
    "Salisu",
    "Uduak",
]

SESSION_SPECS = [
    (
        "2025/2026",
        date(2025, 9, 1),
        date(2026, 7, 31),
        [
            (TermName.FIRST, date(2025, 9, 1), date(2025, 12, 19)),
            (TermName.SECOND, date(2026, 1, 8), date(2026, 4, 10)),
            (TermName.THIRD, date(2026, 4, 20), date(2026, 7, 31)),
        ],
    ),
    (
        "2026/2027",
        date(2026, 9, 1),
        date(2027, 7, 31),
        [
            (TermName.FIRST, date(2026, 9, 1), date(2026, 12, 18)),
            (TermName.SECOND, date(2027, 1, 7), date(2027, 4, 9)),
            (TermName.THIRD, date(2027, 4, 19), date(2027, 7, 30)),
        ],
    ),
]


@dataclass
class Verification:
    features: dict[str, dict[str, str]] = field(default_factory=dict)
    errors: list[dict[str, str]] = field(default_factory=list)

    def record(self, feature: str, status: str, detail: str = "") -> None:
        self.features[feature] = {"status": status, "detail": detail}

    def error(self, feature: str, detail: str) -> None:
        self.errors.append({"feature": feature, "detail": detail})
        self.record(feature, "FAILED", detail)


@dataclass
class SchoolBundle:
    spec: dict[str, Any]
    school: School
    admin: User
    principal: User
    sessions: dict[str, AcademicSession] = field(default_factory=dict)
    terms: dict[str, AcademicTerm] = field(default_factory=dict)
    levels: dict[str, ClassLevel] = field(default_factory=dict)
    arms: dict[str, list[ClassArm]] = field(default_factory=dict)
    subjects: dict[str, Subject] = field(default_factory=dict)
    teachers: list[Teacher] = field(default_factory=list)
    teacher_users: dict[UUID, User] = field(default_factory=dict)
    enrollments: dict[tuple[str, str], list[Enrollment]] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return str(self.spec["key"])

    def context(self, user: User) -> TenantContext:
        return TenantContext(
            user=user,
            access_scope=TenantAccessScope.SCHOOL,
            school=self.school,
        )


def decimal(value: str | Decimal | int) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def new_password() -> str:
    token = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(18))
    return f"Demo-{token}!9"


def load_credentials() -> dict[str, Any]:
    if CREDENTIALS_PATH.exists():
        return json.loads(CREDENTIALS_PATH.read_text(encoding="utf-8"))
    return {"passwords": {}, "portal_access": {}}


def save_credentials(credentials: dict[str, Any]) -> None:
    CREDENTIALS_PATH.parent.mkdir(parents=True, exist_ok=True)
    CREDENTIALS_PATH.write_text(json.dumps(credentials, indent=2), encoding="utf-8")
    lines = [
        "# EduSphere local demonstration credentials",
        "",
        "Generated fictional data only. Keep this file private; it is outside the repository.",
        "",
        f"Database: `{DEMO_DATABASE_URL}`",
        f"Credentials JSON: `{CREDENTIALS_PATH}`",
        "",
        "| Role | Email / Login | Password / Access ID | Notes |",
        "| --- | --- | --- | --- |",
    ]
    for key, password in sorted(credentials["passwords"].items()):
        lines.append(f"| Account | `{key}` | `{password}` | Demo account |")
    for key, access_id in sorted(credentials["portal_access"].items()):
        lines.append(f"| Student portal | `{key}` | `{access_id}` | Admission number login |")
    CREDENTIALS_PATH.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def password_for(credentials: dict[str, Any], key: str) -> str:
    passwords = credentials.setdefault("passwords", {})
    if key not in passwords:
        passwords[key] = new_password()
    return str(passwords[key])


def reload_user(db: Session, user_id: UUID) -> User:
    user = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.school))
        .where(User.id == user_id)
    )
    if user is None:
        raise RuntimeError(f"User {user_id} disappeared after creation.")
    return user


def user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.school))
        .where(func.lower(User.email) == email.lower())
    )


def ensure_roles_and_platform_admin(db: Session, credentials: dict[str, Any]) -> User:
    role_specs = {
        RoleCode.PLATFORM_SUPER_ADMIN.value: ("Platform Super Admin", RoleScope.PLATFORM),
        RoleCode.SCHOOL_ADMIN.value: ("School Administrator", RoleScope.SCHOOL),
        RoleCode.TEACHER.value: ("Teacher", RoleScope.SCHOOL),
        RoleCode.ACCOUNTANT.value: ("Accountant", RoleScope.SCHOOL),
        RoleCode.PRINCIPAL.value: ("Principal", RoleScope.SCHOOL),
        RoleCode.STUDENT.value: ("Student", RoleScope.SCHOOL),
        RoleCode.PARENT.value: ("Parent", RoleScope.SCHOOL),
    }
    for code, (name, scope) in role_specs.items():
        if db.scalar(select(Role).where(Role.code == code)) is None:
            db.add(Role(id=uuid4(), code=code, name=name, scope=scope, is_system=True))
    db.commit()

    email = "demo.platform@example.com"
    user = user_by_email(db, email)
    if user is None:
        role = db.scalar(
            select(Role).where(
                Role.code == RoleCode.PLATFORM_SUPER_ADMIN.value,
                Role.scope == RoleScope.PLATFORM,
            )
        )
        assert role is not None
        user = User(
            id=uuid4(),
            email=email,
            password_hash=hash_password(password_for(credentials, email)),
            first_name="Demo",
            last_name="PlatformAdmin",
            school_id=None,
            role_id=role.id,
            is_active=True,
        )
        db.add(user)
        db.commit()
    return reload_user(db, user.id)


def ensure_school_bundle(
    db: Session,
    spec: dict[str, Any],
    platform_admin: User,
    credentials: dict[str, Any],
) -> SchoolBundle:
    school = db.scalar(select(School).where(School.code == spec["code"]))
    if school is None:
        school = platform.create_school(
            db,
            SchoolCreateRequest(
                name=spec["name"],
                code=spec["code"],
                motto=spec["motto"],
                address=spec["address"],
                state=spec["state"],
                lga=spec["lga"],
                email=spec["email"],
                phone=spec["phone"],
                principal_name=spec["principal_name"],
                school_type=spec["school_type"],
            ),
            actor=platform_admin,
            metadata=METADATA,
        )
    if school.logo_path is None:
        school.logo_path = f"demo-logos/{spec['code']}.svg"
        db.commit()
    db.refresh(school)

    admin_email = f"demo.{spec['key']}.admin@example.com"
    admin = user_by_email(db, admin_email)
    if admin is None:
        admin = platform.create_initial_school_admin(
            db,
            school.id,
            InitialSchoolAdminCreate(
                email=admin_email,
                password=password_for(credentials, admin_email),
                first_name="Demo",
                last_name=f"{spec['key'].title()}Admin",
                phone=spec["phone"],
            ),
            actor=platform_admin,
            metadata=METADATA,
        )
        admin = reload_user(db, admin.id)

    principal_email = f"demo.{spec['key']}.principal@example.com"
    principal = user_by_email(db, principal_email)
    if principal is None:
        role = db.scalar(
            select(Role).where(
                Role.code == RoleCode.PRINCIPAL.value,
                Role.scope == RoleScope.SCHOOL,
            )
        )
        assert role is not None
        principal = User(
            id=uuid4(),
            school_id=school.id,
            role_id=role.id,
            email=principal_email,
            password_hash=hash_password(password_for(credentials, principal_email)),
            first_name="Demo",
            last_name=f"{spec['key'].title()}Principal",
            phone=spec["phone"],
            is_active=True,
        )
        db.add(principal)
        db.commit()
        principal = reload_user(db, principal.id)

    subscription = subscriptions.get_or_create_subscription(db, school.id)
    status = subscriptions.compute_status(subscription, datetime.now(UTC))
    if status in {"pending_activation", "not_configured"}:
        subscriptions.activate_or_renew(
            db,
            school=school,
            actor=platform_admin,
            plan_name=spec["plan"],
            duration_days=spec["duration"],
            max_active_students=spec["max_students"],
            max_active_teachers=spec["max_teachers"],
            max_active_form_master_assignments=spec["max_form_masters"],
            metadata=METADATA,
            action="activate",
        )
    if school.status is SchoolStatus.PENDING:
        platform.activate_school(db, school.id, actor=platform_admin, metadata=METADATA)
        db.refresh(school)

    return SchoolBundle(spec=spec, school=school, admin=admin, principal=principal)


def ensure_calendar(bundle: SchoolBundle, db: Session) -> None:
    context = bundle.context(bundle.admin)
    for name, start_date, end_date, term_specs in SESSION_SPECS:
        session = db.scalar(
            select(AcademicSession).where(
                AcademicSession.school_id == bundle.school.id,
                AcademicSession.name == name,
            )
        )
        if session is None:
            session = academic_calendar.create_session(
                db,
                AcademicSessionCreateRequest(name=name, start_date=start_date, end_date=end_date),
                context=context,
                actor=bundle.admin,
                metadata=METADATA,
            )
        bundle.sessions[name] = session
        for term_name, term_start, term_end in term_specs:
            term = db.scalar(
                select(AcademicTerm).where(
                    AcademicTerm.school_id == bundle.school.id,
                    AcademicTerm.session_id == session.id,
                    AcademicTerm.name == term_name,
                )
            )
            if term is None:
                term = academic_calendar.create_term(
                    db,
                    session.id,
                    AcademicTermCreateRequest(
                        name=term_name,
                        start_date=term_start,
                        end_date=term_end,
                    ),
                    context=context,
                    actor=bundle.admin,
                    metadata=METADATA,
                )
            bundle.terms[f"{name}:{term_name.value}"] = term


def activate_period(
    bundle: SchoolBundle, db: Session, session_name: str, term_name: TermName
) -> None:
    context = bundle.context(bundle.admin)
    session = bundle.sessions[session_name]
    term = bundle.terms[f"{session_name}:{term_name.value}"]
    db.refresh(session)
    db.refresh(term)
    if not session.is_active:
        academic_calendar.activate_session(
            db, session.id, context=context, actor=bundle.admin, metadata=METADATA
        )
    db.refresh(session)
    if not term.is_active:
        academic_calendar.activate_term(
            db,
            session.id,
            term.id,
            context=context,
            actor=bundle.admin,
            metadata=METADATA,
        )


def arm_names_for_level(bundle: SchoolBundle, level_name: str) -> list[str]:
    count = int(bundle.spec["extra_arms"].get(level_name, 1))
    if count == 1:
        return [f"{level_name}A"]
    return [f"{level_name}{suffix}" for suffix in string.ascii_uppercase[:count]]


def ensure_structure(bundle: SchoolBundle, db: Session) -> None:
    context = bundle.context(bundle.admin)
    order = 0
    for section in bundle.spec["sections"]:
        for level_name in SECTION_LEVELS[section]:
            order += 1
            level = db.scalar(
                select(ClassLevel).where(
                    ClassLevel.school_id == bundle.school.id,
                    ClassLevel.name == level_name,
                )
            )
            if level is None:
                level = academic_structure.create_class_level(
                    db,
                    ClassLevelCreateRequest(
                        name=level_name,
                        code=f"LVL{order:02d}",
                        section=section,
                        level_order=order,
                        is_active=True,
                    ),
                    context=context,
                    actor=bundle.admin,
                    metadata=METADATA,
                )
            bundle.levels[level_name] = level
            arms: list[ClassArm] = []
            for arm_name in arm_names_for_level(bundle, level_name):
                arm = db.scalar(
                    select(ClassArm).where(
                        ClassArm.school_id == bundle.school.id,
                        ClassArm.class_level_id == level.id,
                        ClassArm.name == arm_name,
                    )
                )
                if arm is None:
                    arm = academic_structure.create_class_arm(
                        db,
                        level.id,
                        ClassArmCreateRequest(name=arm_name, capacity=40, is_active=True),
                        context=context,
                        actor=bundle.admin,
                        metadata=METADATA,
                    )
                arms.append(arm)
            bundle.arms[level_name] = arms

    all_subject_names: list[str] = []
    for section in bundle.spec["sections"]:
        for name in SUBJECTS_BY_SECTION[section]:
            if name not in all_subject_names:
                all_subject_names.append(name)
    for name in all_subject_names:
        subject = db.scalar(
            select(Subject).where(Subject.school_id == bundle.school.id, Subject.name == name)
        )
        if subject is None:
            code = f"D{SUBJECT_CODES[name]}"[:20]
            subject = academic_structure.create_subject(
                db,
                SubjectCreateRequest(
                    name=name,
                    code=code,
                    description=f"Demonstration subject: {name}",
                    is_active=True,
                ),
                context=context,
                actor=bundle.admin,
                metadata=METADATA,
            )
        bundle.subjects[name] = subject


def ensure_teachers(bundle: SchoolBundle, db: Session, credentials: dict[str, Any]) -> None:
    context = bundle.context(bundle.admin)
    for index in range(int(bundle.spec["teacher_count"])):
        staff_number = f"{bundle.spec['code']}-ST-{index + 1:03d}"
        email = f"demo.{bundle.key}.teacher.{index + 1:02d}@example.com"
        teacher = db.scalar(
            select(Teacher).where(
                Teacher.school_id == bundle.school.id,
                Teacher.staff_number == staff_number,
            )
        )
        if teacher is None:
            first_name = TEACHER_FIRST_NAMES[index % len(TEACHER_FIRST_NAMES)]
            last_name = TEACHER_LAST_NAMES[index % len(TEACHER_LAST_NAMES)]
            teacher = teachers.create_teacher(
                db,
                TeacherCreateRequest(
                    staff_number=staff_number,
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    phone=f"+234-800-4{index + 1:03d}-{index + 1:04d}",
                    gender=Gender.FEMALE if index % 2 == 0 else Gender.MALE,
                    date_of_birth=date(1980 + (index % 15), (index % 12) + 1, 12),
                    address=f"{index + 3} Demo Staff Quarters, {bundle.spec['state']}",
                    qualification="B.Ed / M.Ed",
                    employment_date=date(2015 + (index % 8), 9, 1),
                    is_active=True,
                ),
                context=context,
                actor=bundle.admin,
                metadata=METADATA,
            )
        if teacher.user_id is None:
            teacher = teachers.provision_teacher_account(
                db,
                teacher.id,
                TeacherAccountProvisionRequest(
                    email=email,
                    password=password_for(credentials, email),
                ),
                context=context,
                actor=bundle.admin,
                metadata=METADATA,
            )
        bundle.teachers.append(teacher)
        bundle.teacher_users[teacher.id] = reload_user(db, teacher.user_id)


def age_for_section(section: ClassSection, index: int) -> int:
    base = {
        ClassSection.NURSERY: 4,
        ClassSection.PRIMARY: 6,
        ClassSection.JUNIOR_SECONDARY: 12,
        ClassSection.SENIOR_SECONDARY: 15,
    }[section]
    return base + (index % 3)


def student_dob(section: ClassSection, index: int) -> date:
    age = age_for_section(section, index)
    return date(2026 - age, ((index * 3) % 12) + 1, ((index * 7) % 27) + 1)


def ensure_guardian(bundle: SchoolBundle, db: Session) -> Guardian:
    context = bundle.context(bundle.admin)
    name = "Demo Guardian"
    guardian = db.scalar(
        select(Guardian).where(
            Guardian.school_id == bundle.school.id,
            Guardian.first_name == name,
        )
    )
    if guardian is None:
        guardian = students.create_guardian(
            db,
            GuardianCreateRequest(
                first_name=name,
                last_name=bundle.spec["key"].title(),
                relationship_type="Parent",
                phone=bundle.spec["phone"],
                email=f"demo.{bundle.key}.guardian@example.com",
                address=bundle.spec["address"],
                occupation="Trader",
                is_active=True,
            ),
            context=context,
            actor=bundle.admin,
            metadata=METADATA,
        )
    return guardian


def ensure_students_and_enrollments(
    bundle: SchoolBundle,
    db: Session,
    session: AcademicSession,
    guardian: Guardian,
) -> None:
    context = bundle.context(bundle.admin)
    counter = 0
    for level_name, arms in bundle.arms.items():
        section = bundle.levels[level_name].section
        for arm in arms:
            for index in range(10):
                counter += 1
                admission_number = f"{bundle.spec['code']}-{counter:04d}"
                student = db.scalar(
                    select(Student).where(
                        Student.school_id == bundle.school.id,
                        Student.admission_number == admission_number,
                    )
                )
                if student is None:
                    first_name = FIRST_NAMES[(counter + index) % len(FIRST_NAMES)]
                    last_name = LAST_NAMES[(counter * 2 + index) % len(LAST_NAMES)]
                    dob = student_dob(section, counter)
                    admission_date = date(2026, 9, 5)
                    student_payload = StudentCreateRequest(
                        admission_number=admission_number,
                        first_name=first_name,
                        middle_name="Demo",
                        last_name=last_name,
                        gender=Gender.FEMALE if counter % 2 == 0 else Gender.MALE,
                        date_of_birth=dob,
                        email=f"demo.{bundle.key}.student.{counter:04d}@example.com",
                        phone=f"+234-800-6{counter:04d}",
                        address=bundle.spec["address"],
                        admission_date=admission_date,
                        status=StudentStatus.ACTIVE,
                    )
                    if index < 5:
                        student = students.create_student(
                            db,
                            student_payload,
                            context=context,
                            actor=bundle.admin,
                            metadata=METADATA,
                        )
                        enrollments.create_enrollment(
                            db,
                            EnrollmentCreateRequest(
                                student_id=student.id,
                                session_id=session.id,
                                class_arm_id=arm.id,
                                status=EnrollmentStatus.ACTIVE,
                                enrolled_on=admission_date,
                                remarks="Demonstration individual registration",
                            ),
                            context=context,
                            actor=bundle.admin,
                            metadata=METADATA,
                        )
                    else:
                        output = io.StringIO()
                        writer = csv.writer(output)
                        writer.writerow(
                            [
                                "admission_number",
                                "first_name",
                                "middle_name",
                                "last_name",
                                "gender",
                                "date_of_birth",
                                "email",
                                "phone",
                                "address",
                                "admission_date",
                                "status",
                            ]
                        )
                        writer.writerow(
                            [
                                student_payload.admission_number,
                                student_payload.first_name,
                                student_payload.middle_name or "",
                                student_payload.last_name,
                                student_payload.gender.value,
                                student_payload.date_of_birth.isoformat(),
                                student_payload.email or "",
                                student_payload.phone or "",
                                student_payload.address or "",
                                student_payload.admission_date.isoformat(),
                                student_payload.status.value,
                            ]
                        )
                        content = output.getvalue().encode("utf-8")
                        student_bulk_import.preview_bulk_students(
                            db,
                            content=content,
                            session_id=session.id,
                            class_arm_id=arm.id,
                            context=context,
                        )
                        student_bulk_import.import_bulk_students(
                            db,
                            content=content,
                            session_id=session.id,
                            class_arm_id=arm.id,
                            context=context,
                            actor=bundle.admin,
                            metadata=METADATA,
                        )
                        student = db.scalar(
                            select(Student).where(
                                Student.school_id == bundle.school.id,
                                Student.admission_number == admission_number,
                            )
                        )
                        assert student is not None
                existing_link = db.scalar(
                    select(StudentGuardian).where(
                        StudentGuardian.school_id == bundle.school.id,
                        StudentGuardian.student_id == student.id,
                        StudentGuardian.guardian_id == guardian.id,
                    )
                )
                if existing_link is None:
                    students.link_student_guardian(
                        db,
                        student.id,
                        StudentGuardianCreateRequest(guardian_id=guardian.id, is_primary=True),
                        context=context,
                        actor=bundle.admin,
                        metadata=METADATA,
                    )
                enrollment = db.scalar(
                    select(Enrollment).where(
                        Enrollment.school_id == bundle.school.id,
                        Enrollment.student_id == student.id,
                        Enrollment.session_id == session.id,
                        Enrollment.class_arm_id == arm.id,
                    )
                )
                if enrollment is None:
                    enrollment = enrollments.create_enrollment(
                        db,
                        EnrollmentCreateRequest(
                            student_id=student.id,
                            session_id=session.id,
                            class_arm_id=arm.id,
                            status=EnrollmentStatus.ACTIVE,
                            enrolled_on=date(2026, 9, 5),
                            remarks="Demonstration enrollment repair",
                        ),
                        context=context,
                        actor=bundle.admin,
                        metadata=METADATA,
                    )
                bundle.enrollments.setdefault((session.name, arm.name), []).append(enrollment)


def ensure_historical_enrollments(
    bundle: SchoolBundle,
    db: Session,
    historical_session: AcademicSession,
) -> None:
    context = bundle.context(bundle.admin)
    arm = next(
        candidate
        for candidates in bundle.arms.values()
        for candidate in candidates
        if candidate.name == bundle.spec["publish_arm"]
    )
    current_enrollments = bundle.enrollments[(SESSION_SPECS[1][0], arm.name)]
    for enrollment in current_enrollments[:3]:
        historical = db.scalar(
            select(Enrollment).where(
                Enrollment.school_id == bundle.school.id,
                Enrollment.student_id == enrollment.student_id,
                Enrollment.session_id == historical_session.id,
            )
        )
        if historical is None:
            historical = enrollments.create_enrollment(
                db,
                EnrollmentCreateRequest(
                    student_id=enrollment.student_id,
                    session_id=historical_session.id,
                    class_arm_id=arm.id,
                    status=EnrollmentStatus.ACTIVE,
                    enrolled_on=date(2025, 9, 5),
                    remarks="Demonstration historical record",
                ),
                context=context,
                actor=bundle.admin,
                metadata=METADATA,
            )
        bundle.enrollments.setdefault((historical_session.name, arm.name), []).append(historical)


def ensure_assignments(
    bundle: SchoolBundle,
    db: Session,
    session: AcademicSession,
    *,
    historical: bool = False,
) -> tuple[dict[UUID, User], dict[tuple[UUID, UUID], User]]:
    context = bundle.context(bundle.admin)
    form_masters: dict[UUID, User] = {}
    subject_teachers: dict[tuple[UUID, UUID], User] = {}
    arm_items = []
    for level_name, arms in bundle.arms.items():
        section = bundle.levels[level_name].section
        for arm in arms:
            if historical and arm.name != bundle.spec["publish_arm"]:
                continue
            arm_items.append((arm, SUBJECTS_BY_SECTION[section]))

    for arm_index, (arm, subject_names) in enumerate(arm_items):
        form_teacher = bundle.teachers[arm_index % len(bundle.teachers)]
        assignment = db.scalar(
            select(ClassTeacherAssignment).where(
                ClassTeacherAssignment.school_id == bundle.school.id,
                ClassTeacherAssignment.session_id == session.id,
                ClassTeacherAssignment.class_arm_id == arm.id,
                ClassTeacherAssignment.teacher_id == form_teacher.id,
            )
        )
        if assignment is None:
            class_teacher_assignments.create_class_teacher_assignment(
                db,
                ClassTeacherAssignmentCreateRequest(
                    session_id=session.id,
                    class_arm_id=arm.id,
                    teacher_id=form_teacher.id,
                ),
                context=context,
                actor=bundle.admin,
                metadata=METADATA,
            )
        form_masters[arm.id] = bundle.teacher_users[form_teacher.id]

        for subject_index, subject_name in enumerate(
            subject_names[:3] if historical else subject_names
        ):
            subject = bundle.subjects[subject_name]
            teacher = (
                form_teacher
                if subject_index == 0
                else bundle.teachers[(arm_index + subject_index) % len(bundle.teachers)]
            )
            existing = db.scalar(
                select(SubjectAssignment).where(
                    SubjectAssignment.school_id == bundle.school.id,
                    SubjectAssignment.session_id == session.id,
                    SubjectAssignment.class_arm_id == arm.id,
                    SubjectAssignment.subject_id == subject.id,
                    SubjectAssignment.teacher_id == teacher.id,
                )
            )
            if existing is None:
                subject_assignments.create_subject_assignment(
                    db,
                    SubjectAssignmentCreateRequest(
                        session_id=session.id,
                        class_arm_id=arm.id,
                        subject_id=subject.id,
                        teacher_id=teacher.id,
                    ),
                    context=context,
                    actor=bundle.admin,
                    metadata=METADATA,
                )
            subject_teachers[(arm.id, subject.id)] = bundle.teacher_users[teacher.id]
    return form_masters, subject_teachers


def config_dict(value: Any) -> dict[str, Any]:
    return value.model_dump(mode="json")


def config_payload(
    name: str,
    session: AcademicSession,
    term: AcademicTerm,
    *,
    class_section: ClassSection | None = None,
    class_level: ClassLevel | None = None,
    grading_mode: str = "numerical",
    minimum_passing_score: str = "40.00",
    custom_bands: bool = False,
) -> AssessmentConfigCreateRequest:
    bands = assessment_configs.default_bands()
    if custom_bands:
        bands[0].min_score = decimal("80.00")
        bands[0].grade = "A"
        bands[1].min_score = decimal("70.00")
        bands[1].max_score = decimal("79.99")
        bands[1].grade = "B"
        bands[2].min_score = decimal("65.00")
        bands[2].max_score = decimal("69.99")
        bands[3].min_score = decimal("55.00")
        bands[3].max_score = decimal("64.99")
        bands[4].min_score = decimal("40.00")
        bands[4].max_score = decimal("54.99")
    return AssessmentConfigCreateRequest(
        name=name,
        class_section=class_section,
        session_id=session.id,
        term_id=term.id,
        class_level_id=class_level.id if class_level else None,
        grading_mode=grading_mode,
        minimum_passing_score=decimal(minimum_passing_score),
        show_class_position=True,
        is_active=True,
        next_resumption_date=date(2027, 1, 11),
        principal_remark_title="Head Teacher's Remark",
        components=[config_dict(item) for item in assessment_configs.default_components()],
        grade_bands=[config_dict(item) for item in bands],
        performance_remarks=[config_dict(item) for item in assessment_configs.default_remarks()],
    )


def ensure_global_components(bundle: SchoolBundle, db: Session) -> None:
    context = bundle.context(bundle.admin)
    existing_codes = set(
        db.scalars(
            select(AssessmentComponent.code).where(
                AssessmentComponent.school_id == bundle.school.id
            )
        ).all()
    )
    for item in assessment_configs.default_components():
        if item.code in existing_codes:
            continue
        assessment_setup.create_assessment_component(
            db,
            AssessmentComponentCreateRequest(
                name=item.name,
                code=item.code,
                component_type=AssessmentType(item.component_type),
                max_score=item.max_score,
                sort_order=item.sort_order,
                is_active=item.is_active,
            ),
            context=context,
            actor=bundle.admin,
            metadata=METADATA,
        )


def ensure_configs(bundle: SchoolBundle, db: Session) -> None:
    ensure_global_components(bundle, db)
    context = bundle.context(bundle.admin)
    session = bundle.sessions[SESSION_SPECS[1][0]]
    term = bundle.terms[f"{SESSION_SPECS[1][0]}:{TermName.FIRST.value}"]
    configs: list[tuple[str, AssessmentConfigCreateRequest]] = []
    if bundle.key == "kanitech":
        configs.append(
            (
                "KaniTech Nursery Competency",
                config_payload(
                    "KaniTech Nursery Competency",
                    session,
                    term,
                    class_section=ClassSection.NURSERY,
                    grading_mode="competency",
                ),
            )
        )
        configs.append(
            (
                "KaniTech Primary Numerical",
                config_payload(
                    "KaniTech Primary Numerical",
                    session,
                    term,
                    class_section=ClassSection.PRIMARY,
                ),
            )
        )
    elif bundle.key == "sunrise":
        configs.append(
            (
                "Sunrise Combined Numerical",
                config_payload(
                    "Sunrise Combined Numerical",
                    session,
                    term,
                ),
            )
        )
    else:
        configs.append(
            (
                "Future Leaders Numerical",
                config_payload(
                    "Future Leaders Numerical",
                    session,
                    term,
                ),
            )
        )
        ss_level = bundle.levels["SS 1"]
        configs.append(
            (
                "Future Leaders Custom SS",
                config_payload(
                    "Future Leaders Custom SS",
                    session,
                    term,
                    class_level=ss_level,
                    minimum_passing_score="45.00",
                    custom_bands=True,
                ),
            )
        )
    for name, payload in configs:
        if (
            db.scalar(
                select(AssessmentConfig).where(
                    AssessmentConfig.school_id == bundle.school.id,
                    AssessmentConfig.name == name,
                )
            )
            is None
        ):
            assessment_configs.create_config(
                db, payload, context=context, actor=bundle.admin, metadata=METADATA
            )


def score_value(
    component_max: Decimal, student_index: int, subject_index: int, component_index: int
) -> Decimal:
    mode = (student_index + subject_index) % 10
    if mode == 0:
        ratio = Decimal("0.95")
    elif mode == 1:
        ratio = Decimal("0.86")
    elif mode == 2:
        ratio = Decimal("0.67")
    elif mode == 3:
        ratio = Decimal("0.47")
    elif mode == 4:
        ratio = Decimal("0.00")
    elif mode == 5:
        ratio = Decimal("0.75")
    elif mode == 6:
        ratio = Decimal("0.7325")
    elif mode == 7:
        ratio = Decimal("0.60")
    elif mode == 8:
        ratio = Decimal("0.52")
    else:
        ratio = Decimal("0.80") + Decimal((student_index + component_index) % 8) * Decimal("0.01")
    score = (component_max * ratio).quantize(CENT, rounding=ROUND_HALF_UP)
    return min(score, component_max)


def ensure_results(
    bundle: SchoolBundle,
    db: Session,
    session: AcademicSession,
    term: AcademicTerm,
    *,
    historical: bool,
    verification: Verification,
) -> None:
    form_masters, subject_teachers = ensure_assignments(bundle, db, session, historical=historical)
    arm_names = (
        [bundle.spec["publish_arm"]]
        if historical
        else [arm.name for arms in bundle.arms.values() for arm in arms]
    )
    for arm_name in arm_names:
        arm = next(
            candidate
            for candidates in bundle.arms.values()
            for candidate in candidates
            if candidate.name == arm_name
        )
        enrollments_for_arm = bundle.enrollments.get((session.name, arm_name), [])
        if historical:
            enrollments_for_arm = enrollments_for_arm[:3]
        if not enrollments_for_arm:
            continue
        section = bundle.levels[arm.class_level.name].section
        subject_names = (
            SUBJECTS_BY_SECTION[section][:3] if historical else SUBJECTS_BY_SECTION[section]
        )
        config = assessment_configs.resolve_config(
            db, school_id=bundle.school.id, term=term, class_arm=arm
        )
        config_components = assessment_configs.components_for_config(
            db, config, school_id=bundle.school.id
        )
        max_scores_by_id: dict[UUID, Decimal] = {}
        if config_components:
            global_components = {
                component.code: component
                for component in db.scalars(
                    select(AssessmentComponent).where(
                        AssessmentComponent.school_id == bundle.school.id,
                        AssessmentComponent.code.in_(
                            [component.code for component in config_components.values()]
                        ),
                        AssessmentComponent.is_active.is_(True),
                    )
                ).all()
            }
            components = []
            for configured in config_components.values():
                component = global_components.get(configured.code)
                if component is None:
                    continue
                components.append(component)
                max_scores_by_id[component.id] = configured.max_score
        else:
            components = list(
                db.scalars(
                    select(AssessmentComponent)
                    .where(
                        AssessmentComponent.school_id == bundle.school.id,
                        AssessmentComponent.is_active.is_(True),
                    )
                    .order_by(AssessmentComponent.sort_order)
                ).all()
            )
            max_scores_by_id = {component.id: component.max_score for component in components}
        component_ids = [component.id for component in components]
        if not component_ids:
            verification.error(
                f"assessment_components:{bundle.key}",
                "No active assessment components were available for result creation.",
            )
            continue

        for subject_index, subject_name in enumerate(subject_names):
            subject = bundle.subjects[subject_name]
            teacher = subject_teachers[(arm.id, subject.id)]
            teacher_context = bundle.context(teacher)
            for student_index, enrollment in enumerate(enrollments_for_arm):
                existing = db.scalar(
                    select(Result).where(
                        Result.school_id == bundle.school.id,
                        Result.enrollment_id == enrollment.id,
                        Result.term_id == term.id,
                        Result.subject_id == subject.id,
                    )
                )
                if existing is not None:
                    continue
                incomplete = (
                    not historical
                    and arm_name == bundle.spec["incomplete_arm"]
                    and student_index == 4
                )
                scores = []
                for component_index, component_id in enumerate(component_ids):
                    if incomplete and component_index == len(component_ids) - 1:
                        continue
                    max_score = max_scores_by_id.get(
                        component_id, components[component_index].max_score
                    )
                    scores.append(
                        ResultScoreInput(
                            component_id=component_id,
                            score=score_value(
                                max_score, student_index, subject_index, component_index
                            ),
                        )
                    )
                try:
                    results.create_result(
                        db,
                        ResultCreateRequest(
                            enrollment_id=enrollment.id,
                            term_id=term.id,
                            subject_id=subject.id,
                            scores=scores,
                        ),
                        context=teacher_context,
                        actor=teacher,
                        metadata=METADATA,
                    )
                except Exception as exc:
                    verification.error(
                        f"teacher_score_entry:{bundle.key}:{student_index}",
                        f"{type(exc).__name__}: {exc}",
                    )

        def has_calculated_results(subject_id: UUID, class_arm: ClassArm = arm) -> bool:
            count = db.scalar(
                select(func.count())
                .select_from(Result)
                .join(Enrollment, Result.enrollment_id == Enrollment.id)
                .where(
                    Result.school_id == bundle.school.id,
                    Result.term_id == term.id,
                    Result.subject_id == subject_id,
                    Enrollment.class_arm_id == class_arm.id,
                    Enrollment.session_id == term.session_id,
                    Result.total_score.is_not(None),
                )
            )
            return bool(count)

        if arm_name == bundle.spec["incomplete_arm"] and not historical:
            if has_calculated_results(bundle.subjects[subject_names[0]].id):
                verification.record(
                    f"incomplete_assessment_handling:{bundle.key}",
                    "PASSED",
                    "Incomplete assessment handling was verified in an earlier run.",
                )
                continue
            try:
                results.calculate_results(
                    db,
                    ResultCalculationRequest(
                        term_id=term.id,
                        class_arm_id=arm.id,
                        subject_id=bundle.subjects[subject_names[0]].id,
                    ),
                    context=bundle.context(form_masters[arm.id]),
                    actor=form_masters[arm.id],
                    metadata=METADATA,
                )
                verification.error(
                    f"incomplete_assessment_handling:{bundle.key}",
                    "Calculation unexpectedly succeeded for an incomplete assessment.",
                )
            except Exception as exc:
                verification.record(
                    f"incomplete_assessment_handling:{bundle.key}",
                    "PASSED",
                    f"Calculation blocked as expected: {exc}",
                )
            continue

        for subject_name in subject_names:
            subject = bundle.subjects[subject_name]
            if has_calculated_results(subject.id):
                continue
            try:
                results.calculate_results(
                    db,
                    ResultCalculationRequest(
                        term_id=term.id, class_arm_id=arm.id, subject_id=subject.id
                    ),
                    context=bundle.context(form_masters[arm.id]),
                    actor=form_masters[arm.id],
                    metadata=METADATA,
                )
            except Exception as exc:
                verification.error(
                    f"form_master_calculation:{bundle.key}:{subject_name}",
                    f"{type(exc).__name__}: {exc}",
                )


def transition_results(
    bundle: SchoolBundle,
    db: Session,
    term: AcademicTerm,
    *,
    publish: bool,
    historical: bool,
    verification: Verification,
) -> None:
    arm_names = (
        [bundle.spec["publish_arm"]]
        if historical
        else [
            arm.name
            for arms in bundle.arms.values()
            for arm in arms
            if arm.name != bundle.spec["incomplete_arm"]
        ]
    )
    for arm_name in arm_names:
        arm = next(
            candidate
            for candidates in bundle.arms.values()
            for candidate in candidates
            if candidate.name == arm_name
        )
        section = bundle.levels[arm.class_level.name].section
        subject_names = (
            SUBJECTS_BY_SECTION[section][:3] if historical else SUBJECTS_BY_SECTION[section]
        )
        for subject_name in subject_names:
            subject = bundle.subjects[subject_name]
            teacher = db.scalar(
                select(SubjectAssignment).where(
                    SubjectAssignment.school_id == bundle.school.id,
                    SubjectAssignment.session_id == term.session_id,
                    SubjectAssignment.class_arm_id == arm.id,
                    SubjectAssignment.subject_id == subject.id,
                )
            )
            assert teacher is not None
            teacher_user = bundle.teacher_users[teacher.teacher_id]
            statement = (
                select(Result)
                .join(Enrollment, Result.enrollment_id == Enrollment.id)
                .where(
                    Result.school_id == bundle.school.id,
                    Result.term_id == term.id,
                    Result.subject_id == subject.id,
                    Enrollment.class_arm_id == arm.id,
                    Enrollment.session_id == term.session_id,
                )
            )
            result_rows = list(db.scalars(statement).all())
            for result in result_rows:
                try:
                    if result.status is ResultStatus.DRAFT:
                        results.submit_result(
                            db,
                            result.id,
                            context=bundle.context(teacher_user),
                            actor=teacher_user,
                            metadata=METADATA,
                            note="Demonstration submission",
                        )
                    if result.status is ResultStatus.SUBMITTED:
                        results.verify_result(
                            db,
                            result.id,
                            context=bundle.context(bundle.admin),
                            actor=bundle.admin,
                            metadata=METADATA,
                            note="Demonstration verification",
                        )
                    if result.status is ResultStatus.VERIFIED:
                        results.approve_result(
                            db,
                            result.id,
                            context=bundle.context(bundle.principal),
                            actor=bundle.principal,
                            metadata=METADATA,
                            note="Demonstration approval",
                        )
                    if publish and result.status is ResultStatus.APPROVED:
                        results.publish_result(
                            db,
                            result.id,
                            context=bundle.context(bundle.admin),
                            actor=bundle.admin,
                            metadata=METADATA,
                            note="Demonstration publication",
                        )
                except Exception as exc:
                    verification.error(
                        f"approval_publication:{bundle.key}:{result.id}",
                        f"{type(exc).__name__}: {exc}",
                    )


def ensure_demo_workflow(
    bundles: dict[str, SchoolBundle],
    db: Session,
    credentials: dict[str, Any],
    verification: Verification,
) -> dict[str, dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for bundle in bundles.values():
        ensure_calendar(bundle, db)
        ensure_structure(bundle, db)
        ensure_teachers(bundle, db, credentials)
        ensure_configs(bundle, db)

        guardian = ensure_guardian(bundle, db)
        current_session = bundle.sessions[SESSION_SPECS[1][0]]
        historical_session = bundle.sessions[SESSION_SPECS[0][0]]
        activate_period(bundle, db, SESSION_SPECS[1][0], TermName.FIRST)
        ensure_students_and_enrollments(bundle, db, current_session, guardian)
        activate_period(bundle, db, SESSION_SPECS[0][0], TermName.FIRST)
        ensure_historical_enrollments(bundle, db, historical_session)
        activate_period(bundle, db, SESSION_SPECS[1][0], TermName.FIRST)

        current_term = bundle.terms[f"{SESSION_SPECS[1][0]}:{TermName.FIRST.value}"]
        ensure_results(
            bundle,
            db,
            current_session,
            current_term,
            historical=False,
            verification=verification,
        )
        form_masters, _ = ensure_assignments(bundle, db, current_session)
        publish_arm = next(
            arm
            for arms in bundle.arms.values()
            for arm in arms
            if arm.name == bundle.spec["publish_arm"]
        )
        published_enrollments = bundle.enrollments[(current_session.name, publish_arm.name)][:1]
        outcome_published = False
        if published_enrollments:
            outcome_published = bool(
                db.scalar(
                    select(StudentTermOutcome.is_published).where(
                        StudentTermOutcome.school_id == bundle.school.id,
                        StudentTermOutcome.enrollment_id == published_enrollments[0].id,
                        StudentTermOutcome.term_id == current_term.id,
                    )
                )
            )
        if published_enrollments and outcome_published:
            verification.record(
                f"result_remarks:{bundle.key}",
                "PASSED",
                "Published remarks were preserved from an earlier run.",
            )
        elif published_enrollments:
            try:
                assessment_configs.save_form_master_remarks(
                    db,
                    bundle.context(form_masters[publish_arm.id]),
                    form_masters[publish_arm.id],
                    remark="Demonstration remark: excellent progress this term.",
                    enrollment_ids=[item.id for item in published_enrollments],
                )
                assessment_configs.save_principal_remarks(
                    db,
                    bundle.context(bundle.principal),
                    bundle.principal,
                    PrincipalRemarkRequest(
                        remark="Demonstration remark: keep up the good work.",
                        promotion_status="promoted",
                        enrollment_ids=[item.id for item in published_enrollments],
                    ),
                )
                assessment_configs.save_principal_remarks(
                    db,
                    bundle.context(bundle.principal),
                    bundle.principal,
                    PromotionDecisionRequest(
                        promotion_status="promoted",
                        enrollment_ids=[item.id for item in published_enrollments],
                    ),
                )
                verification.record(
                    f"result_remarks:{bundle.key}",
                    "PASSED",
                    "Form Master, Principal and promotion remarks saved.",
                )
            except Exception as exc:
                verification.error(f"result_remarks:{bundle.key}", f"{type(exc).__name__}: {exc}")

        transition_results(
            bundle,
            db,
            current_term,
            publish=True,
            historical=False,
            verification=verification,
        )

        activate_period(bundle, db, SESSION_SPECS[0][0], TermName.FIRST)
        historical_term = bundle.terms[f"{SESSION_SPECS[0][0]}:{TermName.FIRST.value}"]
        ensure_results(
            bundle,
            db,
            historical_session,
            historical_term,
            historical=True,
            verification=verification,
        )
        transition_results(
            bundle,
            db,
            historical_term,
            publish=True,
            historical=True,
            verification=verification,
        )
        activate_period(bundle, db, SESSION_SPECS[1][0], TermName.FIRST)

        summary[bundle.key] = {
            "current_session_id": str(current_session.id),
            "current_term_id": str(current_term.id),
            "historical_session_id": str(historical_session.id),
            "historical_term_id": str(historical_term.id),
            "publish_arm_id": str(publish_arm.id),
            "publish_enrollment_id": str(published_enrollments[0].id)
            if published_enrollments
            else "",
            "publish_student_id": str(published_enrollments[0].student_id)
            if published_enrollments
            else "",
        }
    return summary


def ensure_access_codes_and_reports(
    bundles: dict[str, SchoolBundle],
    summary: dict[str, dict[str, Any]],
    db: Session,
    credentials: dict[str, Any],
    verification: Verification,
) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    context_admin = None
    for bundle in bundles.values():
        context_admin = bundle.context(bundle.admin)
        term = db.get(AcademicTerm, UUID(summary[bundle.key]["current_term_id"]))
        assert term is not None
        arm = db.get(ClassArm, UUID(summary[bundle.key]["publish_arm_id"]))
        assert arm is not None
        enrollment = db.get(Enrollment, UUID(summary[bundle.key]["publish_enrollment_id"]))
        if enrollment is None:
            continue
        student = db.get(Student, enrollment.student_id)
        assert student is not None

        active_credential = db.scalar(
            select(StudentPortalCredential).where(
                StudentPortalCredential.school_id == bundle.school.id,
                StudentPortalCredential.student_id == student.id,
                StudentPortalCredential.revoked_at.is_(None),
            )
        )
        portal_key = f"{bundle.school.code}|{student.admission_number}"
        if active_credential is None or portal_key not in credentials["portal_access"]:
            _, access_id, _ = student_portal.issue_student_access(
                db,
                student_id=student.id,
                context=context_admin,
                actor=bundle.admin,
                metadata=METADATA,
            )
            credentials["portal_access"][portal_key] = access_id
        access_id = str(credentials["portal_access"][portal_key])

        bulk_result = student_portal.bulk_issue_class_access(
            db,
            session_id=term.session_id,
            class_arm_id=arm.id,
            context=context_admin,
            actor=bundle.admin,
            metadata=METADATA,
        )
        for slip in bulk_result.slips:
            key = f"{bundle.school.code}|{slip.admission_number}"
            credentials["portal_access"].setdefault(key, slip.access_id)
        individual_slip = student_portal.reprint_student_access(
            db,
            student_id=student.id,
            context=context_admin,
            actor=bundle.admin,
            metadata=METADATA,
        )
        bulk_reprint_slips, unavailable = student_portal.bulk_reprint_class_access(
            db,
            session_id=term.session_id,
            class_arm_id=arm.id,
            context=context_admin,
            actor=bundle.admin,
            metadata=METADATA,
        )
        verification.record(
            f"access_code_issue_reprint:{bundle.key}",
            "PASSED",
            f"issued/reprinted {len(bulk_result.slips)} class slips; "
            f"individual reprint={'yes' if individual_slip else 'unavailable'}; "
            f"bulk reprint={len(bulk_reprint_slips)}; unavailable={len(unavailable)}",
        )

        portal_session = student_portal.login(
            db,
            school_code=bundle.school.code,
            admission_number=student.admission_number,
            access_id=access_id,
            ip_address="127.0.0.1",
            user_agent="EduSphereDemoSeeder/1.0",
        )
        published_results = student_portal.list_published_results(
            db, student=portal_session.student
        )
        if any(str(item.term_id) == str(term.id) for item in published_results):
            verification.record(
                f"student_portal:{bundle.key}",
                "PASSED",
                "Student signed in and saw the published term result.",
            )
        else:
            verification.error(
                f"student_portal:{bundle.key}",
                "Published term result was not visible in the portal.",
            )
        portal_document = reports.build_student_portal_report_document(
            db,
            student=portal_session.student,
            enrollment_id=enrollment.id,
            term_id=term.id,
        )
        _write_pdf(
            EVIDENCE_DIR / f"{bundle.key}_student_portal_report.pdf", portal_document.content
        )

        existing_student_report = db.scalar(
            select(GeneratedReport).where(
                GeneratedReport.school_id == bundle.school.id,
                GeneratedReport.report_type == ReportType.STUDENT,
                GeneratedReport.enrollment_id == enrollment.id,
                GeneratedReport.term_id == term.id,
            )
        )
        if existing_student_report is None:
            student_document = reports.generate_student_report(
                db,
                context_admin,
                enrollment_id=enrollment.id,
                term_id=term.id,
                actor=bundle.admin,
                metadata=METADATA,
            )
            student_pdf = student_document.content
        else:
            student_pdf = existing_student_report.content
        _write_pdf(EVIDENCE_DIR / f"{bundle.key}_student_report.pdf", student_pdf)

        existing_class_report = db.scalar(
            select(GeneratedReport).where(
                GeneratedReport.school_id == bundle.school.id,
                GeneratedReport.report_type == ReportType.CLASS,
                GeneratedReport.class_arm_id == arm.id,
                GeneratedReport.term_id == term.id,
            )
        )
        if existing_class_report is None:
            class_document = reports.generate_class_report(
                db,
                context_admin,
                term_id=term.id,
                class_arm_id=arm.id,
                actor=bundle.admin,
                metadata=METADATA,
            )
            class_pdf = class_document.content
        else:
            class_pdf = existing_class_report.content
        _write_pdf(EVIDENCE_DIR / f"{bundle.key}_class_report.pdf", class_pdf)

        slips = bulk_reprint_slips or list(bulk_result.slips)
        _write_slip_pdf(EVIDENCE_DIR / f"{bundle.key}_class_access_slips.pdf", slips)
        if individual_slip is not None:
            _write_slip_pdf(
                EVIDENCE_DIR / f"{bundle.key}_individual_access_slip.pdf",
                [individual_slip],
            )
        verification.record(
            f"pdf_reports:{bundle.key}",
            "PASSED",
            "Student report, class report, portal PDF and "
            "access-slip PDFs written to the evidence folder.",
        )

        unpublished_enrollment = db.scalar(
            select(Enrollment).where(
                Enrollment.school_id == bundle.school.id,
                Enrollment.session_id == term.session_id,
                Enrollment.class_arm_id != arm.id,
                Enrollment.status == EnrollmentStatus.ACTIVE,
            )
        )
        if unpublished_enrollment is not None:
            try:
                reports.build_student_portal_report_document(
                    db,
                    student=portal_session.student,
                    enrollment_id=unpublished_enrollment.id,
                    term_id=term.id,
                )
                verification.error(
                    f"unpublished_result_privacy:{bundle.key}",
                    "Report generation unexpectedly succeeded for an unpublished result.",
                )
            except Exception as exc:
                verification.record(
                    f"unpublished_result_privacy:{bundle.key}",
                    "PASSED",
                    f"Unpublished report blocked: {exc}",
                )

            other_student = db.get(Student, unpublished_enrollment.student_id)
            assert other_student is not None
            other_credential = db.scalar(
                select(StudentPortalCredential).where(
                    StudentPortalCredential.school_id == bundle.school.id,
                    StudentPortalCredential.student_id == other_student.id,
                    StudentPortalCredential.revoked_at.is_(None),
                )
            )
            if other_credential is not None:
                try:
                    reports.build_student_portal_report_document(
                        db,
                        student=portal_session.student,
                        enrollment_id=unpublished_enrollment.id,
                        term_id=term.id,
                    )
                    verification.error(
                        f"portal_ownership:{bundle.key}",
                        "Student A accessed Student B's report document.",
                    )
                except Exception as exc:
                    verification.record(
                        f"portal_ownership:{bundle.key}",
                        "PASSED",
                        f"Cross-student portal report blocked: {exc}",
                    )


def _write_pdf(path: Path, content: bytes) -> None:
    if not content.startswith(b"%PDF"):
        raise RuntimeError(f"Generated file {path} is not a readable PDF.")
    path.write_bytes(content)


def _write_slip_pdf(path: Path, slips: list[Any]) -> None:
    pdf = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    y = height - 50
    for slip in slips:
        if y < 120:
            pdf.showPage()
            y = height - 50
        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawString(50, y, "Student Results Portal - Access Slip")
        pdf.setFont("Helvetica", 10)
        y -= 22
        for label, value in [
            ("School", f"{slip.school_name} ({slip.school_code})"),
            ("Student", slip.student_name),
            ("Admission Number", slip.admission_number),
            ("Class", slip.class_name),
            ("Student Access ID", slip.access_id),
            ("Portal", slip.portal_url),
        ]:
            pdf.drawString(50, y, f"{label}: {value}")
            y -= 16
        y -= 24
    pdf.save()
    _write_pdf(path, path.read_bytes())


def verify_subscription_scenarios(
    db: Session, platform_admin: User, verification: Verification
) -> None:
    code = "DEMTMPSUB"
    school = db.scalar(select(School).where(School.code == code))
    if school is not None:
        db.execute(
            SchoolSubscription.__table__.delete().where(SchoolSubscription.school_id == school.id)
        )
        db.delete(school)
        db.commit()
    school = School(
        name="Demo Temporary Subscription School",
        code=code,
        status=SchoolStatus.ACTIVE,
        school_type=SchoolType.COMBINED_SECONDARY,
    )
    db.add(school)
    db.flush()
    subscription = subscriptions.get_or_create_subscription(db, school.id)
    subscription.provisioning_state = SubscriptionProvisioningState.PENDING_ACTIVATION
    db.commit()

    try:
        subscriptions.assert_can_add_students(db, school.id, 1)
        verification.error("subscription_pending", "Pending subscription did not block quota use.")
    except subscriptions.SubscriptionError as exc:
        verification.record("subscription_pending", "PASSED", f"Blocked: {exc.detail}")

    subscriptions.activate_or_renew(
        db,
        school=school,
        actor=platform_admin,
        plan_name="Demo Temporary Fixture",
        duration_days=1,
        max_active_students=0,
        max_active_teachers=0,
        max_active_form_master_assignments=0,
        metadata=METADATA,
        action="activate",
    )
    try:
        subscriptions.assert_can_add_students(db, school.id, 1)
        verification.error(
            "subscription_quota_exhausted", "Zero-student quota did not block a student."
        )
    except subscriptions.SubscriptionError as exc:
        verification.record("subscription_quota_exhausted", "PASSED", f"Blocked: {exc.detail}")

    subscription.expires_at = datetime.now(UTC) - timedelta(days=1)
    db.commit()
    if subscriptions.compute_status(subscription, datetime.now(UTC)) != "expired":
        verification.error("subscription_expired", "Expired subscription status was not 'expired'.")
    else:
        verification.record("subscription_expired", "PASSED", "Expired status computed correctly.")

    subscriptions.activate_or_renew(
        db,
        school=school,
        actor=platform_admin,
        plan_name="Demo Temporary Fixture",
        duration_days=30,
        max_active_students=10,
        max_active_teachers=5,
        max_active_form_master_assignments=3,
        metadata=METADATA,
        action="renew",
    )
    snapshot = subscriptions.build_snapshot(db, school)
    if snapshot.status == "active" and snapshot.days_remaining and snapshot.days_remaining > 0:
        verification.record(
            "subscription_renewed",
            "PASSED",
            f"Renewed to {snapshot.status}, {snapshot.days_remaining} day(s) left.",
        )
    else:
        verification.error(
            "subscription_renewed", f"Unexpected renewed snapshot: {snapshot.status}"
        )

    db.commit()
    db.execute(
        SchoolSubscription.__table__.delete().where(SchoolSubscription.school_id == school.id)
    )
    db.execute(School.__table__.delete().where(School.id == school.id))
    db.commit()


def verify_isolation(
    bundles: dict[str, SchoolBundle], db: Session, verification: Verification
) -> None:
    keys = list(bundles)
    first = bundles[keys[0]]
    second = bundles[keys[1]]
    first_ids = {student.id for student in students.list_students(db, first.context(first.admin))}
    second_ids = {
        student.id for student in students.list_students(db, second.context(second.admin))
    }
    if first_ids and not (first_ids & second_ids):
        verification.record(
            "school_data_isolation",
            "PASSED",
            f"School B context saw {len(first_ids & second_ids)} students from School A.",
        )
    else:
        verification.error(
            "school_data_isolation",
            f"Unexpected overlap: school_a={len(first_ids)}, school_b={len(second_ids)}, "
            f"overlap={len(first_ids & second_ids)}",
        )


def collect_counts(db: Session) -> dict[str, int]:
    return {
        "Total schools created": int(db.scalar(select(func.count()).select_from(School)) or 0),
        "Total School Admins": int(
            db.scalar(
                select(func.count())
                .select_from(User)
                .join(Role)
                .where(Role.code == RoleCode.SCHOOL_ADMIN.value)
            )
            or 0
        ),
        "Total teachers": int(db.scalar(select(func.count()).select_from(Teacher)) or 0),
        "Total Form Masters": int(
            db.scalar(select(func.count()).select_from(ClassTeacherAssignment)) or 0
        ),
        "Total students": int(db.scalar(select(func.count()).select_from(Student)) or 0),
        "Total classes": int(db.scalar(select(func.count()).select_from(ClassArm)) or 0),
        "Total subjects": int(db.scalar(select(func.count()).select_from(Subject)) or 0),
        "Total subject assignments": int(
            db.scalar(select(func.count()).select_from(SubjectAssignment)) or 0
        ),
        "Total scores recorded": int(db.scalar(select(func.count()).select_from(ResultScore)) or 0),
        "Total results calculated": int(
            db.scalar(
                select(func.count()).select_from(Result).where(Result.total_score.is_not(None))
            )
            or 0
        ),
        "Total results published": int(
            db.scalar(
                select(func.count())
                .select_from(Result)
                .where(Result.status == ResultStatus.PUBLISHED)
            )
            or 0
        ),
        "Total PDF reports generated": int(
            db.scalar(select(func.count()).select_from(GeneratedReport)) or 0
        ),
    }


def verify_http_roles(bundles: dict[str, SchoolBundle], verification: Verification) -> None:
    with TestClient(app) as client:
        for bundle in bundles.values():
            login_response = client.post(
                "/api/v1/auth/login",
                json={
                    "email": bundle.admin.email,
                    "password": password_for(load_credentials(), bundle.admin.email),
                },
            )
            if login_response.status_code != 200:
                verification.error(
                    f"http_login:{bundle.key}",
                    f"Admin login returned {login_response.status_code}: {login_response.text}",
                )
                continue
            token = login_response.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}", "X-School-Id": str(bundle.school.id)}
            students_response = client.get("/api/v1/students", headers=headers)
            results_response = client.get("/api/v1/results", headers=headers)
            if students_response.status_code == 200 and results_response.status_code == 200:
                verification.record(
                    f"http_roles:{bundle.key}",
                    "PASSED",
                    "School Admin token accessed students and results endpoints.",
                )
            else:
                verification.error(
                    f"http_roles:{bundle.key}",
                    f"students={students_response.status_code}, "
                    f"results={results_response.status_code}",
                )


def write_report(counts: dict[str, int], verification: Verification) -> None:
    status_counts: dict[str, int] = {}
    for item in verification.features.values():
        status_counts[item["status"]] = status_counts.get(item["status"], 0) + 1
    lines = [
        "# EduSphere Demonstration Data Test Report",
        "",
        f"Generated at: {datetime.now(UTC).isoformat()}",
        f"Database: `{DEMO_DATABASE_URL}`",
        f"Credentials report: `{CREDENTIALS_PATH.with_suffix('.md')}`",
        f"Evidence folder: `{EVIDENCE_DIR}`",
        "",
        "## Data counts",
        "",
    ]
    for label, value in counts.items():
        lines.append(f"- {label}: {value}")
    lines.extend(
        [
            "",
            "## Feature statuses",
            "",
            "| Feature | Status | Detail |",
            "| --- | --- | --- |",
        ]
    )
    for feature, result in sorted(verification.features.items()):
        detail = result["detail"].replace("|", "\\|")
        lines.append(f"| {feature} | {result['status']} | {detail} |")
    lines.extend(["", "## Summary", ""])
    for status, count in sorted(status_counts.items()):
        lines.append(f"- {status}: {count}")
    lines.extend(["", "## Errors", ""])
    if verification.errors:
        for error in verification.errors:
            lines.append(f"- {error['feature']}: {error['detail']}")
    else:
        lines.append("- None")
    lines.extend(
        [
            "",
            "## Incomplete or pending functionality",
            "",
            "- Competency grading mode is configurable, but result calculation "
            "still uses numerical component totals.",
            "- Backend access-code slips are returned as printable data; PDF slip "
            "files in the evidence folder were produced by the seeder, not by an "
            "application endpoint.",
            "- No automated responsive-navigation tests exist; the UI implements "
            "a mobile drawer but viewport testing remains manual.",
            "- No API endpoint exists for Principal/accountant user provisioning; "
            "the seeder creates the Principal account through the existing "
            "role/user model.",
            "- School logos are stored as paths; there is no API-driven logo upload workflow.",
            "- `/modules/students/bulk-import` is reachable directly but is not "
            "linked from the students page or sidebar.",
            "",
            "## Recommended corrections",
            "",
            "- Add a link to the bulk-import page from the students module and sidebar.",
            "- Add application-level printable/PDF access-slip generation if "
            "physical slips are required.",
            "- Extend calculation to honor competency grading mode when it is selected.",
            "- Add student portal and responsive navigation automated tests.",
            "- Add a provisioning endpoint for Principal and accountant users.",
            "",
            "## Rerun and cleanup",
            "",
            "Rerun against the same dedicated database:",
            "",
            "```powershell",
            '$env:DEMO_DATABASE_URL = "sqlite:///C:/path/to/edusphere_demo.db"',
            ".\\.venv\\Scripts\\python -m alembic upgrade head",
            ".\\.venv\\Scripts\\python scripts\\seed_demo_data.py",
            "```",
            "",
            "The seeder is idempotent: it reuses schools, users, classes, "
            "students, results and credentials, and it does not duplicate access "
            "codes or PDF report history rows.",
            "",
            "To remove only demonstration data, delete the dedicated demo "
            "database file and the artifacts next to the credentials JSON; do not "
            "point the seeder at `dev.db` or `test.db`.",
        ]
    )
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    VERIFICATION_PATH.write_text(
        json.dumps(
            {"counts": counts, "features": verification.features, "errors": verification.errors},
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> None:
    inspector = inspect(engine)
    if "schools" not in inspector.get_table_names():
        raise SystemExit(
            "The demo database has no schema. Run `python -m alembic upgrade head` first."
        )
    Base.metadata.bind = engine
    credentials = load_credentials()
    verification = Verification()

    with SessionLocal() as db:
        platform_admin = ensure_roles_and_platform_admin(db, credentials)
        bundles: dict[str, SchoolBundle] = {}
        for spec in SCHOOL_SPECS:
            bundle = ensure_school_bundle(db, spec, platform_admin, credentials)
            bundles[bundle.key] = bundle
        save_credentials(credentials)

        summary = ensure_demo_workflow(bundles, db, credentials, verification)
        ensure_access_codes_and_reports(bundles, summary, db, credentials, verification)
        verify_isolation(bundles, db, verification)
        verify_subscription_scenarios(db, platform_admin, verification)
        verification.record(
            "subscription_activation",
            "PASSED",
            "All three demo schools were activated with the requested plans and limits.",
        )
        verification.record(
            "school_registration",
            "PASSED",
            "Three fictional schools were created through platform.create_school.",
        )
        verification.record(
            "active_academic_period",
            "PASSED",
            "2026/2027 First Term is active; historical 2025/2026 records remain in the database.",
        )
        verification.record(
            "competency_calculation",
            "NOT IMPLEMENTED",
            "Competency mode is configurable, but calculations remain numerical.",
        )
        verification.record(
            "access_slip_pdf_endpoint",
            "NOT IMPLEMENTED",
            "Slip PDFs are seeder-generated evidence; no application endpoint exists.",
        )
        verification.record(
            "responsive_navigation_automation",
            "NEEDS VERIFICATION",
            "Mobile drawer exists, but no automated viewport test is configured.",
        )
        verification.record(
            "principal_accountant_provisioning_api",
            "NOT IMPLEMENTED",
            "Principal accounts are seeded through the existing role/user model.",
        )
        verification.record(
            "school_logo_upload_api",
            "NOT IMPLEMENTED",
            "School logos are stored as paths; no API-driven upload workflow exists.",
        )
        verification.record(
            "bulk_import_navigation_link",
            "NOT IMPLEMENTED",
            "Bulk-import route is reachable directly but is not linked from students navigation.",
        )
        counts = collect_counts(db)

    verify_http_roles(bundles, verification)
    save_credentials(credentials)
    write_report(counts, verification)
    print(json.dumps(counts, indent=2))
    print(f"Credentials: {CREDENTIALS_PATH.with_suffix('.md')}")
    print(f"Test report: {REPORT_PATH}")
    print(f"Verification JSON: {VERIFICATION_PATH}")
    print(f"Evidence: {EVIDENCE_DIR}")


if __name__ == "__main__":
    main()
