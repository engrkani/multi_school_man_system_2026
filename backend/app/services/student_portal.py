from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from secrets import choice, token_urlsafe
from threading import Lock
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import security
from app.core.config import get_settings
from app.models.academic import AcademicSession, AcademicTerm, ClassArm
from app.models.assessment import Result
from app.models.enrollment import Enrollment
from app.models.enums import EnrollmentStatus, ResultStatus, SchoolStatus, StudentStatus
from app.models.identity import AuditLog, User
from app.models.people import Student
from app.models.school import School
from app.models.student_portal import StudentPortalCredential, StudentPortalSession
from app.services.audit import RequestMetadata, write_audit
from app.services.student_portal_crypto import decrypt_access_id, encrypt_access_id
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record

_INVALID_CREDENTIALS = "Invalid school code, admission number, or access ID."
_ACCESS_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class StudentPortalError(Exception):
    status_code = 401
    default_detail = _INVALID_CREDENTIALS

    def __init__(self, detail: str | None = None, status_code: int | None = None) -> None:
        self.detail = detail or self.default_detail
        self.status_code = status_code or self.status_code
        super().__init__(self.detail)


class StudentPortalRateLimitError(StudentPortalError):
    status_code = 429
    default_detail = "Too many sign-in attempts. Please try again later."


@dataclass(frozen=True)
class StudentPortalIssuedSession:
    raw_token: str
    expires_at: datetime
    session: StudentPortalSession
    student: Student
    school: School


@dataclass(frozen=True)
class StudentPortalResultView:
    enrollment_id: UUID
    term_id: UUID
    academic_session: str
    term_name: str
    class_name: str
    subject_count: int
    published_at: datetime | None


@dataclass(frozen=True)
class StudentPortalIssuedSlip:
    student_id: UUID
    student_name: str
    admission_number: str
    class_name: str
    access_id: str
    school_name: str
    school_code: str
    portal_url: str
    issued_at: datetime


@dataclass(frozen=True)
class StudentPortalBulkIssueResult:
    issued_count: int
    skipped_active_count: int
    failed_count: int
    failures: list[str]
    slips: list[StudentPortalIssuedSlip]


_login_attempts: dict[str, list[float]] = {}
_login_attempts_lock = Lock()


def issue_student_access(
    db: Session,
    *,
    student_id: UUID,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> tuple[Student, str, datetime]:
    student = get_tenant_record(db, Student, student_id, context)
    return _issue_for_student(db, student=student, actor=actor, metadata=metadata)


def issue_student_access_after_enrollment(
    db: Session,
    *,
    student: Student,
    actor: User,
    metadata: RequestMetadata,
) -> str | None:
    if _active_credential(db, student.id) is not None:
        return None
    _, access_id, _ = _issue_for_student(db, student=student, actor=actor, metadata=metadata)
    return access_id


def bulk_issue_class_access(
    db: Session,
    *,
    session_id: UUID,
    class_arm_id: UUID,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> StudentPortalBulkIssueResult:
    session = get_tenant_record(db, AcademicSession, session_id, context)
    class_arm = get_tenant_record(db, ClassArm, class_arm_id, context)
    if class_arm.school_id != context.school_id:
        raise StudentPortalError(status_code=404, detail="Resource not found.")

    school = db.get(School, context.school_id)
    if school is None:
        raise StudentPortalError(status_code=404, detail="Resource not found.")

    enrollments = list(
        db.scalars(
            select(Enrollment)
            .options(
                selectinload(Enrollment.student),
                selectinload(Enrollment.class_arm).selectinload(ClassArm.class_level),
            )
            .where(
                Enrollment.school_id == context.school_id,
                Enrollment.session_id == session.id,
                Enrollment.class_arm_id == class_arm.id,
                Enrollment.status == EnrollmentStatus.ACTIVE,
            )
            .order_by(Enrollment.created_at.asc())
        ).all()
    )

    issued = 0
    skipped = 0
    failed = 0
    failures: list[str] = []
    slips: list[StudentPortalIssuedSlip] = []
    settings = get_settings()
    portal_url = settings.student_portal_frontend_url

    for enrollment in enrollments:
        student = enrollment.student
        if student is None or student.status != StudentStatus.ACTIVE:
            skipped += 1
            continue
        try:
            if _active_credential(db, student.id) is not None:
                skipped += 1
                continue
            _, access_id, issued_at = _issue_for_student(
                db, student=student, actor=actor, metadata=metadata
            )
            issued += 1
            slips.append(
                StudentPortalIssuedSlip(
                    student_id=student.id,
                    student_name=f"{student.first_name} {student.last_name}".strip(),
                    admission_number=student.admission_number,
                    class_name=_class_name(enrollment.class_arm),
                    access_id=access_id,
                    school_name=school.name,
                    school_code=school.code,
                    portal_url=portal_url,
                    issued_at=issued_at,
                )
            )
        except Exception:
            db.rollback()
            failed += 1
            failures.append(f"{student.admission_number}: issuance failed")

    return StudentPortalBulkIssueResult(
        issued_count=issued,
        skipped_active_count=skipped,
        failed_count=failed,
        failures=failures,
        slips=slips,
    )


def get_student_access_status(db: Session, *, student_id: UUID, context: TenantContext):
    get_tenant_record(db, Student, student_id, context)
    credential = _active_credential(db, student_id)
    if credential is None:
        return None, False
    can_reprint = decrypt_access_id(credential.access_id_encrypted or "") is not None
    return credential, can_reprint


def login(
    db: Session,
    *,
    school_code: str,
    admission_number: str,
    access_id: str,
    ip_address: str | None,
    user_agent: str | None,
) -> StudentPortalIssuedSession:
    _enforce_login_rate_limit(ip_address, admission_number, school_code)
    school = db.scalar(select(School).where(func.upper(School.code) == school_code.strip().upper()))
    if school is None or school.status != SchoolStatus.ACTIVE:
        security.verify_dummy_password(access_id)
        raise StudentPortalError()

    student = db.scalar(
        select(Student).where(
            Student.school_id == school.id,
            func.lower(Student.admission_number) == admission_number.strip().lower(),
        )
    )
    if student is None or student.status != StudentStatus.ACTIVE:
        security.verify_dummy_password(access_id)
        raise StudentPortalError()

    credential = _active_credential(db, student.id)
    if credential is None:
        security.verify_dummy_password(access_id)
        raise StudentPortalError()

    valid, needs_rehash = security.verify_password(access_id, credential.access_id_hash)
    if not valid:
        raise StudentPortalError()
    if needs_rehash:
        credential.access_id_hash = security.hash_password(access_id)

    now = datetime.now(UTC)
    raw_token, token_hash, expires_at = _issue_session_token(now)
    session = StudentPortalSession(
        school_id=student.school_id,
        student_id=student.id,
        credential_id=credential.id,
        token_hash=token_hash,
        expires_at=expires_at,
        ip_address=_truncate(ip_address, 45),
        user_agent=_truncate(user_agent, 500),
    )
    db.add(session)
    db.add(
        AuditLog(
            school_id=student.school_id,
            user_id=None,
            action="student_portal.login",
            entity_type="student",
            entity_id=str(student.id),
            details={"method": "student_portal"},
            ip_address=_truncate(ip_address, 45),
            user_agent=_truncate(user_agent, 500),
        )
    )
    _commit(db)
    db.refresh(session)
    return StudentPortalIssuedSession(
        raw_token=raw_token,
        expires_at=expires_at,
        session=session,
        student=student,
        school=school,
    )


def authenticate_session(
    db: Session, raw_token: str | None
) -> tuple[StudentPortalSession, Student, School] | None:
    if not raw_token:
        return None
    now = datetime.now(UTC)
    token_hash = security.hash_refresh_token(raw_token.strip())
    session = db.scalar(
        select(StudentPortalSession).where(StudentPortalSession.token_hash == token_hash)
    )
    if session is None or session.revoked_at is not None:
        return None
    if _as_utc(session.expires_at) <= now:
        session.revoked_at = now
        _commit(db)
        return None
    student = db.get(Student, session.student_id)
    school = db.get(School, session.school_id)
    if student is None or school is None:
        return None
    if student.status != StudentStatus.ACTIVE or school.status != SchoolStatus.ACTIVE:
        return None
    credential = db.get(StudentPortalCredential, session.credential_id)
    if credential is None or credential.revoked_at is not None:
        session.revoked_at = now
        _commit(db)
        return None
    if student.school_id != session.school_id or school.id != session.school_id:
        return None
    return session, student, school


def logout(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    token_hash = security.hash_refresh_token(raw_token.strip())
    session = db.scalar(
        select(StudentPortalSession).where(StudentPortalSession.token_hash == token_hash)
    )
    if session is None or session.revoked_at is not None:
        return
    session.revoked_at = datetime.now(UTC)
    _commit(db)


def list_published_results(db: Session, *, student: Student) -> list[StudentPortalResultView]:
    enrollments = list(
        db.scalars(
            select(Enrollment)
            .options(
                selectinload(Enrollment.session),
                selectinload(Enrollment.class_arm).selectinload(ClassArm.class_level),
            )
            .where(Enrollment.student_id == student.id, Enrollment.school_id == student.school_id)
            .order_by(Enrollment.enrolled_on.desc(), Enrollment.created_at.desc())
        ).all()
    )
    views: list[StudentPortalResultView] = []
    for enrollment in enrollments:
        terms = list(
            db.scalars(
                select(AcademicTerm)
                .options(selectinload(AcademicTerm.session))
                .where(
                    AcademicTerm.session_id == enrollment.session_id,
                    AcademicTerm.school_id == student.school_id,
                )
                .order_by(AcademicTerm.start_date.desc(), AcademicTerm.created_at.desc())
            ).all()
        )
        for term in terms:
            results = list(
                db.scalars(
                    select(Result).where(
                        Result.school_id == student.school_id,
                        Result.enrollment_id == enrollment.id,
                        Result.term_id == term.id,
                    )
                ).all()
            )
            if not results:
                continue
            if any(r.status != ResultStatus.PUBLISHED for r in results):
                continue
            if any(r.total_score is None or r.grade is None for r in results):
                continue
            published_at = max((r.updated_at for r in results), default=None)
            views.append(
                StudentPortalResultView(
                    enrollment_id=enrollment.id,
                    term_id=term.id,
                    academic_session=term.session.name,
                    term_name=term.name.value,
                    class_name=_class_name(enrollment.class_arm),
                    subject_count=len(results),
                    published_at=published_at,
                )
            )
    views.sort(key=lambda v: (v.academic_session, v.term_name, str(v.term_id)), reverse=True)
    return views


def _issue_for_student(
    db: Session,
    *,
    student: Student,
    actor: User,
    metadata: RequestMetadata,
) -> tuple[Student, str, datetime]:
    now = datetime.now(UTC)
    _revoke_active_credentials(db, student.id, now)
    _revoke_student_sessions(db, student.id, now)
    access_id = _generate_access_id()
    credential = StudentPortalCredential(
        school_id=student.school_id,
        student_id=student.id,
        access_id_hash=security.hash_password(access_id),
        access_id_encrypted=encrypt_access_id(access_id),
        issued_by_id=actor.id,
        last_issued_at=now,
    )
    db.add(credential)
    db.flush()
    write_audit(
        db,
        actor=actor,
        school_id=student.school_id,
        action="school.student_portal_access_issued",
        entity_type="student_portal_credential",
        entity_id=str(credential.id),
        details={
            "student_id": str(student.id),
            "admission_number": student.admission_number,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(student)
    return student, access_id, now


def _active_credential(db: Session, student_id: UUID) -> StudentPortalCredential | None:
    return db.scalar(
        select(StudentPortalCredential)
        .where(
            StudentPortalCredential.student_id == student_id,
            StudentPortalCredential.revoked_at.is_(None),
        )
        .order_by(StudentPortalCredential.created_at.desc())
    )


def _revoke_active_credentials(db: Session, student_id: UUID, now: datetime) -> None:
    for credential in db.scalars(
        select(StudentPortalCredential).where(
            StudentPortalCredential.student_id == student_id,
            StudentPortalCredential.revoked_at.is_(None),
        )
    ).all():
        credential.revoked_at = now
        credential.access_id_encrypted = None


def _revoke_student_sessions(db: Session, student_id: UUID, now: datetime) -> None:
    for session in db.scalars(
        select(StudentPortalSession).where(
            StudentPortalSession.student_id == student_id,
            StudentPortalSession.revoked_at.is_(None),
        )
    ).all():
        session.revoked_at = now


def _issue_session_token(now: datetime) -> tuple[str, str, datetime]:
    settings = get_settings()
    raw = token_urlsafe(48)
    expires = now + timedelta(minutes=settings.student_portal_session_expire_minutes)
    return raw, security.hash_refresh_token(raw), expires


def _generate_access_id() -> str:
    return "".join(choice(_ACCESS_ALPHABET) for _ in range(12))


def _enforce_login_rate_limit(
    ip_address: str | None, admission_number: str, school_code: str
) -> None:
    settings = get_settings()
    key = (
        f"{ip_address or 'unknown'}:{school_code.strip().upper()}:"
        f"{admission_number.strip().lower()}"
    )
    now = datetime.now(UTC).timestamp()
    window = settings.student_portal_login_window_seconds
    max_attempts = settings.student_portal_login_max_attempts
    with _login_attempts_lock:
        attempts = [t for t in _login_attempts.get(key, []) if now - t < window]
        if len(attempts) >= max_attempts:
            _login_attempts[key] = attempts
            raise StudentPortalRateLimitError()
        attempts.append(now)
        _login_attempts[key] = attempts


def _class_name(class_arm: ClassArm | None) -> str:
    if class_arm is None:
        return "-"
    level = class_arm.class_level.name if class_arm.class_level else ""
    return f"{level} {class_arm.name}".strip()


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _truncate(value: str | None, length: int) -> str | None:
    return value[:length] if value else None


def _commit(db: Session) -> None:
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


def reprint_student_access(
    db: Session,
    *,
    student_id: UUID,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> StudentPortalIssuedSlip | None:
    student = get_tenant_record(db, Student, student_id, context)
    school = db.get(School, context.school_id)
    if school is None:
        raise StudentPortalError(status_code=404, detail="Resource not found.")
    credential = _active_credential(db, student.id)
    if credential is None:
        raise StudentPortalError(status_code=404, detail="No active access code found.")
    access_id = decrypt_access_id(credential.access_id_encrypted or "")
    if access_id is None:
        return None
    enrollment = db.scalar(
        select(Enrollment)
        .options(selectinload(Enrollment.class_arm).selectinload(ClassArm.class_level))
        .where(Enrollment.student_id == student.id, Enrollment.school_id == student.school_id)
        .order_by(Enrollment.enrolled_on.desc(), Enrollment.created_at.desc())
    )
    class_name = _class_name(enrollment.class_arm) if enrollment else "-"
    settings = get_settings()
    write_audit(
        db,
        actor=actor,
        school_id=student.school_id,
        action="school.student_portal_access_reprinted",
        entity_type="student_portal_credential",
        entity_id=str(credential.id),
        details={
            "student_id": str(student.id),
            "admission_number": student.admission_number,
            "scope": "individual",
        },
        metadata=metadata,
    )
    _commit(db)
    return StudentPortalIssuedSlip(
        student_id=student.id,
        student_name=f"{student.first_name} {student.last_name}".strip(),
        admission_number=student.admission_number,
        class_name=class_name,
        access_id=access_id,
        school_name=school.name,
        school_code=school.code,
        portal_url=settings.student_portal_frontend_url,
        issued_at=credential.last_issued_at,
    )


def bulk_reprint_class_access(
    db: Session,
    *,
    session_id: UUID,
    class_arm_id: UUID,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
):
    session = get_tenant_record(db, AcademicSession, session_id, context)
    class_arm = get_tenant_record(db, ClassArm, class_arm_id, context)
    school = db.get(School, context.school_id)
    if school is None:
        raise StudentPortalError(status_code=404, detail="Resource not found.")
    enrollments = list(
        db.scalars(
            select(Enrollment)
            .options(
                selectinload(Enrollment.student),
                selectinload(Enrollment.class_arm).selectinload(ClassArm.class_level),
            )
            .where(
                Enrollment.school_id == context.school_id,
                Enrollment.session_id == session.id,
                Enrollment.class_arm_id == class_arm.id,
                Enrollment.status == EnrollmentStatus.ACTIVE,
            )
            .order_by(Enrollment.created_at.asc())
        ).all()
    )
    slips: list[StudentPortalIssuedSlip] = []
    unavailable: list[dict[str, str]] = []
    settings = get_settings()
    for enrollment in enrollments:
        student = enrollment.student
        if student is None:
            continue
        credential = _active_credential(db, student.id)
        if credential is None:
            unavailable.append(
                {"admission_number": student.admission_number, "reason": "No active access code"}
            )
            continue
        access_id = decrypt_access_id(credential.access_id_encrypted or "")
        if access_id is None:
            unavailable.append(
                {
                    "admission_number": student.admission_number,
                    "reason": "Original code unavailable for reprint",
                }
            )
            continue
        slips.append(
            StudentPortalIssuedSlip(
                student_id=student.id,
                student_name=f"{student.first_name} {student.last_name}".strip(),
                admission_number=student.admission_number,
                class_name=_class_name(enrollment.class_arm),
                access_id=access_id,
                school_name=school.name,
                school_code=school.code,
                portal_url=settings.student_portal_frontend_url,
                issued_at=credential.last_issued_at,
            )
        )
    if slips or unavailable:
        write_audit(
            db,
            actor=actor,
            school_id=context.school_id,
            action="school.student_portal_access_reprinted",
            entity_type="student_portal_credential",
            entity_id=str(class_arm.id),
            details={
                "scope": "class",
                "session_id": str(session.id),
                "class_arm_id": str(class_arm.id),
                "reprinted_count": len(slips),
                "unavailable_count": len(unavailable),
            },
            metadata=metadata,
        )
        _commit(db)
    return slips, unavailable
