from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from re import sub
from uuid import UUID

import reportlab
from fastapi import HTTPException, status
from reportlab.graphics.barcode.qr import QrCode
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.academic import AcademicTerm, ClassArm
from app.models.assessment import Result, ResultScore
from app.models.assessment_config import AssessmentConfig, StudentTermOutcome
from app.models.assignments import ClassTeacherAssignment
from app.models.enrollment import Enrollment
from app.models.enums import ReportType, ResultStatus, RoleCode
from app.models.identity import User
from app.models.people import Student, Teacher
from app.models.reports import GeneratedReport
from app.models.school import School
from app.services import assessment_configs
from app.services.attendance import AttendanceStats, get_attendance_stats
from app.services.audit import RequestMetadata, write_audit
from app.services.report_verification import (
    create_report_verification_link,
    resolve_report_asset_path,
)
from app.services.school_settings import get_school_settings
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select

_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_FONTS_REGISTERED = False
_REPORT_PAGE_MARGIN_X = 18 * mm
_REPORT_CONTENT_WIDTH = A4[0] - 2 * _REPORT_PAGE_MARGIN_X
_REPORT_TABLE_PADDING_X = 2 * mm
_REPORT_TABLE_PADDING_Y = 2 * mm
_REPORT_TABLE_FONT_SIZE = 8
_REPORT_TABLE_LEADING = 10


class ReportError(Exception):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The report cannot be generated."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class ReportAuthorizationError(ReportError):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "You are not authorized to access reports for this class."


@dataclass(frozen=True)
class ReportDocument:
    content: bytes
    filename: str
    student_count: int
    metadata: dict[str, object]


_ENROLLMENT_OPTIONS = (
    selectinload(Enrollment.student),
    selectinload(Enrollment.session),
    selectinload(Enrollment.class_arm).selectinload(ClassArm.class_level),
)

_RESULT_OPTIONS = (
    selectinload(Result.enrollment),
    selectinload(Result.term),
    selectinload(Result.subject),
    selectinload(Result.scores).selectinload(ResultScore.component),
)


def _authorize_report_access(
    db: Session,
    context: TenantContext,
    actor: User,
    *,
    session_id: UUID,
    class_arm_id: UUID,
) -> None:
    if actor.role.code in {
        RoleCode.SCHOOL_ADMIN.value,
        RoleCode.PRINCIPAL.value,
        RoleCode.ACCOUNTANT.value,
    }:
        return
    if actor.role.code != RoleCode.TEACHER.value:
        raise ReportAuthorizationError
    teacher = db.scalar(
        select(Teacher).where(
            Teacher.school_id == context.school_id,
            Teacher.user_id == actor.id,
            Teacher.is_active.is_(True),
        )
    )
    if teacher is None:
        raise ReportAuthorizationError
    assignment_id = db.scalar(
        select(ClassTeacherAssignment.id).where(
            ClassTeacherAssignment.school_id == context.school_id,
            ClassTeacherAssignment.session_id == session_id,
            ClassTeacherAssignment.class_arm_id == class_arm_id,
            ClassTeacherAssignment.teacher_id == teacher.id,
        )
    )
    if assignment_id is None:
        raise ReportAuthorizationError


def _teacher_assigned_class_arm_ids(
    db: Session, context: TenantContext, actor: User
) -> set[UUID] | None:
    if actor.role.code in {
        RoleCode.SCHOOL_ADMIN.value,
        RoleCode.PRINCIPAL.value,
        RoleCode.ACCOUNTANT.value,
    }:
        return None
    if actor.role.code != RoleCode.TEACHER.value:
        return set()
    teacher = db.scalar(
        select(Teacher).where(
            Teacher.school_id == context.school_id,
            Teacher.user_id == actor.id,
            Teacher.is_active.is_(True),
        )
    )
    if teacher is None:
        return set()
    rows = db.scalars(
        select(ClassTeacherAssignment.class_arm_id).where(
            ClassTeacherAssignment.school_id == context.school_id,
            ClassTeacherAssignment.teacher_id == teacher.id,
        )
    ).all()
    return set(rows)


def generate_student_report(
    db: Session,
    context: TenantContext,
    *,
    enrollment_id: UUID,
    term_id: UUID,
    actor: User,
    metadata: RequestMetadata,
) -> ReportDocument:
    enrollment = _get_enrollment(db, enrollment_id, context)
    term = _get_term(db, term_id, context)
    _authorize_report_access(
        db,
        context,
        actor,
        session_id=term.session_id,
        class_arm_id=enrollment.class_arm_id,
    )
    outcome = _student_term_outcome(db, context.school_id, enrollment.id, term.id)
    assessment_config = _report_assessment_config(db, context.school_id, term, enrollment)
    document = build_student_report_document(
        db,
        context,
        enrollment_id=enrollment_id,
        term_id=term_id,
        outcome=outcome,
        assessment_config=assessment_config,
    )
    generated_at = datetime.now(UTC).isoformat()
    history = _build_history_record(
        document=document,
        context=context,
        actor=actor,
        report_type=ReportType.STUDENT,
        term_id=term_id,
        enrollment_id=enrollment.id,
        class_arm_id=enrollment.class_arm_id,
    )
    _finalize_report(
        db,
        context=context,
        actor=actor,
        history=history,
        action="school.report_generated",
        entity_type="report",
        entity_id=str(term_id),
        details={
            "term_id": str(term_id),
            "enrollment_ids": [str(enrollment_id)],
            "student_count": 1,
            "generated_at": generated_at,
        },
        metadata=metadata,
    )
    return document


def build_student_report_document(
    db: Session,
    context: TenantContext,
    *,
    enrollment_id: UUID,
    term_id: UUID,
    outcome: StudentTermOutcome | None = None,
    assessment_config: AssessmentConfig | None = None,
) -> ReportDocument:
    enrollment = _get_enrollment(db, enrollment_id, context)
    term = _get_term(db, term_id, context)
    _require_matching_session(enrollment, term)
    results = _published_results(db, context, enrollment.id, term.id)
    if outcome is None:
        outcome = _student_term_outcome(db, context.school_id, enrollment.id, term.id)
    if assessment_config is None:
        assessment_config = _report_assessment_config(db, context.school_id, term, enrollment)
    school = _get_school(db, context)
    settings = get_school_settings(db, context.school_id)
    positions = (
        _class_positions(db, context, term.id, enrollment.class_arm_id, term.session_id)
        if settings.show_class_position
        else {}
    )
    attendance_stats_by_enrollment = (
        {
            enrollment.id: get_attendance_stats(
                db,
                context,
                enrollment_id=enrollment.id,
                term_id=term.id,
            )
        }
        if settings.show_attendance
        else {}
    )
    verification_url = _verification_url_for_enrollment(
        db,
        school=school,
        settings=settings,
        assessment_config=assessment_config,
        enrollment=enrollment,
        term_id=term.id,
        report_type=ReportType.STUDENT,
    )
    return _render_pdf(
        school=school,
        settings=settings,
        term=term,
        enrollments=[enrollment],
        results_by_enrollment={enrollment.id: results},
        outcomes_by_enrollment={enrollment.id: outcome},
        assessment_config=assessment_config,
        class_positions=positions,
        attendance_stats_by_enrollment=attendance_stats_by_enrollment,
        verification_urls_by_enrollment={enrollment.id: verification_url},
        filename=f"report-{_safe_filename(enrollment.student.admission_number)}-{term.name.value}.pdf",
    )


def build_student_portal_report_document(
    db: Session,
    *,
    student: Student,
    enrollment_id: UUID,
    term_id: UUID,
) -> ReportDocument:
    enrollment = db.scalar(
        select(Enrollment)
        .options(*_ENROLLMENT_OPTIONS)
        .where(
            Enrollment.id == enrollment_id,
            Enrollment.school_id == student.school_id,
            Enrollment.student_id == student.id,
        )
    )
    if enrollment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")

    term = db.scalar(
        select(AcademicTerm)
        .options(selectinload(AcademicTerm.session))
        .where(AcademicTerm.id == term_id, AcademicTerm.school_id == student.school_id)
    )
    if term is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    _require_matching_session(enrollment, term)

    results = list(
        db.scalars(
            select(Result)
            .options(*_RESULT_OPTIONS)
            .where(
                Result.school_id == student.school_id,
                Result.enrollment_id == enrollment.id,
                Result.term_id == term.id,
            )
        ).all()
    )
    if not results or any(result.status != ResultStatus.PUBLISHED for result in results):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    if any(result.total_score is None or result.grade is None for result in results):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    results = sorted(results, key=lambda result: (result.subject.name, result.subject.code))
    outcome = _student_term_outcome(db, student.school_id, enrollment.id, term.id)
    if outcome is None or not outcome.is_published:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    assessment_config = _report_assessment_config(db, student.school_id, term, enrollment)

    school = db.get(School, student.school_id)
    if school is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found.")
    settings = get_school_settings(db, student.school_id)
    positions = (
        _student_portal_class_positions(
            db, student.school_id, term.id, enrollment.class_arm_id, term.session_id
        )
        if settings.show_class_position
        else {}
    )
    attendance_stats_by_enrollment = (
        {
            enrollment.id: _student_portal_attendance_stats(
                db, student.school_id, enrollment.id, term.id
            )
        }
        if settings.show_attendance
        else {}
    )
    verification_url = _verification_url_for_enrollment(
        db,
        school=school,
        settings=settings,
        assessment_config=assessment_config,
        enrollment=enrollment,
        term_id=term.id,
        report_type=ReportType.STUDENT,
    )
    document = _render_pdf(
        school=school,
        settings=settings,
        term=term,
        enrollments=[enrollment],
        results_by_enrollment={enrollment.id: results},
        outcomes_by_enrollment={enrollment.id: outcome},
        assessment_config=assessment_config,
        class_positions=positions,
        attendance_stats_by_enrollment=attendance_stats_by_enrollment,
        verification_urls_by_enrollment={enrollment.id: verification_url},
        filename=f"report-{_safe_filename(enrollment.student.admission_number)}-{term.name.value}.pdf",
    )
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return document


def generate_class_report(
    db: Session,
    context: TenantContext,
    *,
    term_id: UUID,
    class_arm_id: UUID,
    actor: User,
    metadata: RequestMetadata,
) -> ReportDocument:
    term = _get_term(db, term_id, context)
    class_arm = get_tenant_record(db, ClassArm, class_arm_id, context)
    _authorize_report_access(
        db,
        context,
        actor,
        session_id=term.session_id,
        class_arm_id=class_arm.id,
    )
    enrollments = list(
        db.scalars(
            scoped_select(Enrollment, context)
            .options(*_ENROLLMENT_OPTIONS)
            .join(Student, Enrollment.student_id == Student.id)
            .where(
                Enrollment.class_arm_id == class_arm.id,
                Enrollment.session_id == term.session_id,
            )
            .order_by(Student.last_name, Student.first_name, Student.admission_number)
        ).all()
    )
    if not enrollments:
        raise ReportError("No enrollments were found for this class arm and term.")

    results_by_enrollment = {
        enrollment.id: _published_results(db, context, enrollment.id, term.id)
        for enrollment in enrollments
    }
    outcomes_by_enrollment = {
        enrollment.id: _student_term_outcome(db, context.school_id, enrollment.id, term.id)
        for enrollment in enrollments
    }
    assessment_config = _report_assessment_config(db, context.school_id, term, enrollments[0])
    school = _get_school(db, context)
    settings = get_school_settings(db, context.school_id)
    positions = (
        _class_positions(db, context, term.id, class_arm.id, term.session_id)
        if settings.show_class_position
        else {}
    )
    attendance_stats_by_enrollment = (
        {
            enrollment.id: get_attendance_stats(
                db,
                context,
                enrollment_id=enrollment.id,
                term_id=term.id,
            )
            for enrollment in enrollments
        }
        if settings.show_attendance
        else {}
    )
    verification_urls_by_enrollment = {
        enrollment.id: _verification_url_for_enrollment(
            db,
            school=school,
            settings=settings,
            assessment_config=assessment_config,
            enrollment=enrollment,
            term_id=term.id,
            report_type=ReportType.CLASS,
        )
        for enrollment in enrollments
    }
    document = _render_pdf(
        school=school,
        settings=settings,
        term=term,
        enrollments=enrollments,
        results_by_enrollment=results_by_enrollment,
        outcomes_by_enrollment=outcomes_by_enrollment,
        assessment_config=assessment_config,
        class_positions=positions,
        attendance_stats_by_enrollment=attendance_stats_by_enrollment,
        verification_urls_by_enrollment=verification_urls_by_enrollment,
        filename=f"class-report-{_safe_filename(class_arm.name)}-{term.name.value}.pdf",
    )
    generated_at = datetime.now(UTC).isoformat()
    history = _build_history_record(
        document=document,
        context=context,
        actor=actor,
        report_type=ReportType.CLASS,
        term_id=term.id,
        class_arm_id=class_arm.id,
    )
    _finalize_report(
        db,
        context=context,
        actor=actor,
        history=history,
        action="school.reports_generated",
        entity_type="report_batch",
        entity_id=str(term.id),
        details={
            "term_id": str(term.id),
            "class_arm_id": str(class_arm.id),
            "enrollment_ids": [str(enrollment.id) for enrollment in enrollments],
            "student_count": len(enrollments),
            "generated_at": generated_at,
        },
        metadata=metadata,
    )
    return document


def list_generated_reports(
    db: Session,
    context: TenantContext,
    *,
    actor: User | None = None,
    report_type: ReportType | None = None,
    term_id: UUID | None = None,
    class_arm_id: UUID | None = None,
    enrollment_id: UUID | None = None,
) -> list[GeneratedReport]:
    statement = scoped_select(GeneratedReport, context)
    if report_type is not None:
        statement = statement.where(GeneratedReport.report_type == report_type)
    if term_id is not None:
        statement = statement.where(GeneratedReport.term_id == term_id)
    if class_arm_id is not None:
        statement = statement.where(GeneratedReport.class_arm_id == class_arm_id)
    if enrollment_id is not None:
        statement = statement.where(GeneratedReport.enrollment_id == enrollment_id)
    if actor is not None:
        allowed_class_arms = _teacher_assigned_class_arm_ids(db, context, actor)
        if allowed_class_arms is not None:
            if not allowed_class_arms:
                return []
            statement = statement.where(GeneratedReport.class_arm_id.in_(allowed_class_arms))
    return list(
        db.scalars(statement.order_by(GeneratedReport.created_at.desc(), GeneratedReport.id)).all()
    )


def get_generated_report(
    db: Session,
    context: TenantContext,
    report_id: UUID,
    *,
    actor: User | None = None,
) -> GeneratedReport:
    report = get_tenant_record(db, GeneratedReport, report_id, context)
    if actor is not None:
        allowed_class_arms = _teacher_assigned_class_arm_ids(db, context, actor)
        if allowed_class_arms is not None and report.class_arm_id not in allowed_class_arms:
            raise ReportAuthorizationError
    return report


def _get_enrollment(
    db: Session,
    enrollment_id: UUID,
    context: TenantContext,
) -> Enrollment:
    enrollment = db.scalar(
        scoped_select(Enrollment, context)
        .options(*_ENROLLMENT_OPTIONS)
        .where(Enrollment.id == enrollment_id)
    )
    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return enrollment


def _get_term(
    db: Session,
    term_id: UUID,
    context: TenantContext,
) -> AcademicTerm:
    term = db.scalar(
        scoped_select(AcademicTerm, context)
        .options(selectinload(AcademicTerm.session))
        .where(AcademicTerm.id == term_id)
    )
    if term is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return term


def _get_school(db: Session, context: TenantContext) -> School:
    school = db.get(School, context.school_id)
    if school is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return school


def _student_term_outcome(
    db: Session,
    school_id: UUID,
    enrollment_id: UUID,
    term_id: UUID,
) -> StudentTermOutcome | None:
    return db.scalar(
        select(StudentTermOutcome).where(
            StudentTermOutcome.school_id == school_id,
            StudentTermOutcome.enrollment_id == enrollment_id,
            StudentTermOutcome.term_id == term_id,
        )
    )


def _report_assessment_config(
    db: Session,
    school_id: UUID,
    term: AcademicTerm,
    enrollment: Enrollment,
) -> AssessmentConfig | None:
    config = assessment_configs.resolve_config(
        db,
        school_id=school_id,
        term=term,
        class_arm=enrollment.class_arm,
    )
    if config is not None:
        return config
    section = _class_section(enrollment)
    if section is None:
        return None
    return db.scalar(
        select(AssessmentConfig)
        .where(
            AssessmentConfig.school_id == school_id,
            AssessmentConfig.is_active.is_(True),
            AssessmentConfig.class_section == section,
        )
        .order_by(AssessmentConfig.created_at.desc(), AssessmentConfig.id)
    )


def _class_section(enrollment: Enrollment) -> str | None:
    section = getattr(enrollment.class_arm.class_level, "section", None)
    if section is None:
        return None
    return getattr(section, "value", None) or str(section)


def _verification_url_for_enrollment(
    db: Session,
    *,
    school: School,
    settings: object,
    assessment_config: AssessmentConfig | None,
    enrollment: Enrollment,
    term_id: UUID,
    report_type: ReportType,
) -> str:
    form_master = db.scalar(
        select(ClassTeacherAssignment)
        .options(selectinload(ClassTeacherAssignment.teacher))
        .where(
            ClassTeacherAssignment.school_id == school.id,
            ClassTeacherAssignment.session_id == enrollment.session_id,
            ClassTeacherAssignment.class_arm_id == enrollment.class_arm_id,
        )
    )
    teacher = form_master.teacher if form_master is not None else None
    form_master_name = (
        f"{teacher.first_name} {teacher.last_name}".strip() if teacher is not None else None
    )
    _, url = create_report_verification_link(
        db,
        school_id=school.id,
        report_type=report_type,
        term_id=term_id,
        enrollment_id=enrollment.id,
        class_arm_id=enrollment.class_arm_id,
        principal_name=school.principal_name,
        principal_title=assessment_configs.principal_title(
            assessment_config, _class_section(enrollment)
        ),
        principal_signature_path=getattr(settings, "principal_signature_path", None),
        school_stamp_path=getattr(settings, "school_stamp_path", None),
        form_master_teacher_id=teacher.id if teacher is not None else None,
        form_master_name=form_master_name or None,
        form_master_signature_path=(
            getattr(form_master, "signature_path", None) if form_master is not None else None
        ),
    )
    return url


def _require_matching_session(enrollment: Enrollment, term: AcademicTerm) -> None:
    if term.session_id != enrollment.session_id:
        raise ReportError("The term does not belong to the enrollment's academic session.")


def _published_results(
    db: Session,
    context: TenantContext,
    enrollment_id: UUID,
    term_id: UUID,
) -> list[Result]:
    results = list(
        db.scalars(
            scoped_select(Result, context)
            .options(*_RESULT_OPTIONS)
            .where(Result.enrollment_id == enrollment_id, Result.term_id == term_id)
        ).all()
    )
    if not results:
        raise ReportError("No results were found for this student and term.")
    if any(result.status != ResultStatus.PUBLISHED for result in results):
        raise ReportError("All results must be published before a report can be generated.")
    if any(result.total_score is None or result.grade is None for result in results):
        raise ReportError("Published results are missing calculated values.")
    return sorted(results, key=lambda result: (result.subject.name, result.subject.code))


def _class_positions(
    db: Session,
    context: TenantContext,
    term_id: UUID,
    class_arm_id: UUID,
    session_id: UUID,
) -> dict[UUID, int]:
    return _positions_for_scope(db, context.school_id, term_id, class_arm_id, session_id)


def _student_portal_class_positions(
    db: Session,
    school_id: UUID,
    term_id: UUID,
    class_arm_id: UUID,
    session_id: UUID,
) -> dict[UUID, int]:
    return _positions_for_scope(db, school_id, term_id, class_arm_id, session_id)


def _positions_for_scope(
    db: Session,
    school_id: UUID | None,
    term_id: UUID,
    class_arm_id: UUID,
    session_id: UUID,
) -> dict[UUID, int]:
    if school_id is None:
        return {}
    rows = db.execute(
        select(Result.enrollment_id, func.sum(Result.total_score))
        .join(Enrollment, Result.enrollment_id == Enrollment.id)
        .where(
            Result.school_id == school_id,
            Result.term_id == term_id,
            Enrollment.class_arm_id == class_arm_id,
            Enrollment.session_id == session_id,
            Result.status == ResultStatus.PUBLISHED,
            Result.total_score.is_not(None),
        )
        .group_by(Result.enrollment_id)
    ).all()
    totals = [(enrollment_id, Decimal(str(total))) for enrollment_id, total in rows]
    totals.sort(key=lambda item: (-item[1], str(item[0])))
    positions: dict[UUID, int] = {}
    previous_total: Decimal | None = None
    position = 0
    for index, (enrollment_id, total) in enumerate(totals, start=1):
        if previous_total is None or total != previous_total:
            position = index
        positions[enrollment_id] = position
        previous_total = total
    return positions


def _student_portal_attendance_stats(
    db: Session, school_id: UUID, enrollment_id: UUID, term_id: UUID
) -> AttendanceStats:
    from app.models.attendance import AttendanceRecord
    from app.models.enums import AttendanceStatus

    rows = db.execute(
        select(AttendanceRecord.status, func.count(AttendanceRecord.id))
        .where(
            AttendanceRecord.school_id == school_id,
            AttendanceRecord.enrollment_id == enrollment_id,
            AttendanceRecord.term_id == term_id,
        )
        .group_by(AttendanceRecord.status)
    ).all()
    counts = {status: int(count) for status, count in rows}
    return AttendanceStats(
        total_records=sum(counts.values()),
        present=counts.get(AttendanceStatus.PRESENT, 0),
        absent=counts.get(AttendanceStatus.ABSENT, 0),
        late=counts.get(AttendanceStatus.LATE, 0),
        excused=counts.get(AttendanceStatus.EXCUSED, 0),
    )


def _cell_markup(value: object) -> str:
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return _escape(text).replace("\n", "<br/>")


def _measured_line_width(text: str, font_name: str, font_size: int) -> float:
    lines = text.replace("<br/>", "\n").split("\n")
    return max(
        (pdfmetrics.stringWidth(line, font_name, font_size) for line in lines),
        default=0.0,
    )


def _numeric_column_width(
    values: list[object], *, minimum: float, maximum: float, font_name: str | None = None
) -> float:
    measured_font = font_name or _FONT_REGULAR
    required = max(
        (
            pdfmetrics.stringWidth(str(value), measured_font, _REPORT_TABLE_FONT_SIZE)
            for value in values
        ),
        default=0.0,
    )
    return min(maximum, max(minimum, required + 2 * _REPORT_TABLE_PADDING_X + 1))


def _fit_widths(widths: list[float], *, minimums: list[float] | None = None) -> list[float]:
    floors = minimums or [0.0] * len(widths)
    total = sum(widths)
    if total <= _REPORT_CONTENT_WIDTH:
        return widths
    floor_total = sum(floors)
    adjustable = total - floor_total
    available_adjustable = _REPORT_CONTENT_WIDTH - floor_total
    if adjustable <= 0 or available_adjustable <= 0:
        scale = _REPORT_CONTENT_WIDTH / total
        return [width * scale for width in widths]
    scale = available_adjustable / adjustable
    return [floors[index] + (width - floors[index]) * scale for index, width in enumerate(widths)]


def _result_column_widths(
    rows: list[list[object]], *, component_count: int, show_subject_position: bool
) -> list[float]:
    numeric_widths = [
        _numeric_column_width(
            [row[index] for row in rows[1:]],
            minimum=16 * mm,
            maximum=26 * mm,
        )
        for index in range(1, component_count + 1)
    ]
    numeric_widths.append(
        _numeric_column_width(
            [row[component_count + 1] for row in rows[1:]],
            minimum=16 * mm,
            maximum=24 * mm,
        )
    )
    numeric_widths.append(
        _numeric_column_width(
            [row[component_count + 2] for row in rows[1:]],
            minimum=12 * mm,
            maximum=18 * mm,
        )
    )
    if show_subject_position:
        numeric_widths.append(
            _numeric_column_width(
                [row[component_count + 4] for row in rows[1:]],
                minimum=10 * mm,
                maximum=16 * mm,
            )
        )

    subject_width = 32 * mm
    remark_width = _REPORT_CONTENT_WIDTH - subject_width - sum(numeric_widths)
    if remark_width < 28 * mm:
        subject_width = max(22 * mm, subject_width - (28 * mm - remark_width))
        remark_width = _REPORT_CONTENT_WIDTH - subject_width - sum(numeric_widths)
    if remark_width < 24 * mm:
        allowed_numeric = _REPORT_CONTENT_WIDTH - subject_width - 24 * mm
        scale = allowed_numeric / sum(numeric_widths)
        numeric_widths = [max(10 * mm, width * scale) for width in numeric_widths]
        remark_width = _REPORT_CONTENT_WIDTH - subject_width - sum(numeric_widths)

    widths = [
        subject_width,
        *numeric_widths[:component_count],
        numeric_widths[component_count],
        numeric_widths[component_count + 1],
        max(remark_width, 24 * mm),
    ]
    if show_subject_position:
        widths.append(numeric_widths[-1])
    return _fit_widths(widths, minimums=[12 * mm] * len(widths))


def _build_wrapped_table(
    rows: list[list[object]],
    col_widths: list[float],
    *,
    column_styles: list[ParagraphStyle],
    header_styles: list[ParagraphStyle] | None = None,
    header_rows: int = 0,
    header_background: bool = False,
) -> Table:
    prepared_rows: list[list[list[Paragraph]]] = []
    row_heights: list[float] = []
    for row_index, row in enumerate(rows):
        prepared_cells: list[list[Paragraph]] = []
        tallest_content = 0.0
        for column_index, value in enumerate(row):
            style = (
                header_styles[column_index]
                if header_styles is not None and row_index < header_rows
                else column_styles[column_index]
            )
            paragraph = Paragraph(_cell_markup(value), style)
            content_width = max(
                col_widths[column_index] - 2 * _REPORT_TABLE_PADDING_X,
                1.0,
            )
            _available_width, content_height = paragraph.wrap(content_width, 100000)
            tallest_content = max(tallest_content, content_height)
            prepared_cells.append([paragraph])
        prepared_rows.append(prepared_cells)
        row_heights.append(tallest_content + 2 * _REPORT_TABLE_PADDING_Y + 1)

    table = Table(
        prepared_rows,
        colWidths=col_widths,
        rowHeights=row_heights,
        repeatRows=header_rows,
        splitByRow=1,
        splitInRow=1,
        hAlign="LEFT",
    )
    commands = [
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#94A3B8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), _REPORT_TABLE_PADDING_X),
        ("RIGHTPADDING", (0, 0), (-1, -1), _REPORT_TABLE_PADDING_X),
        ("TOPPADDING", (0, 0), (-1, -1), _REPORT_TABLE_PADDING_Y),
        ("BOTTOMPADDING", (0, 0), (-1, -1), _REPORT_TABLE_PADDING_Y),
    ]
    if header_rows:
        commands.append(("NOSPLIT", (0, 0), (-1, header_rows - 1)))
    if header_background:
        commands.append(("BACKGROUND", (0, 0), (-1, header_rows - 1), colors.HexColor("#E2E8F0")))
    table.setStyle(TableStyle(commands))
    return table


def _render_pdf(
    *,
    school: School,
    settings: object,
    term: AcademicTerm,
    enrollments: list[Enrollment],
    results_by_enrollment: dict[UUID, list[Result]],
    class_positions: dict[UUID, int],
    attendance_stats_by_enrollment: dict[UUID, AttendanceStats],
    verification_urls_by_enrollment: dict[UUID, str] | None = None,
    filename: str,
    outcomes_by_enrollment: dict[UUID, StudentTermOutcome | None] | None = None,
    assessment_config: AssessmentConfig | None = None,
) -> ReportDocument:
    _ensure_fonts()
    styles = _styles()
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=_REPORT_PAGE_MARGIN_X,
        rightMargin=_REPORT_PAGE_MARGIN_X,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"{school.name} report cards",
        author=school.name,
        pageCompression=0,
    )
    story: list[object] = []
    for index, enrollment in enumerate(enrollments):
        if index:
            story.append(PageBreak())
        story.extend(
            _student_card(
                school=school,
                settings=settings,
                term=term,
                enrollment=enrollment,
                results=results_by_enrollment[enrollment.id],
                outcome=(outcomes_by_enrollment or {}).get(enrollment.id),
                assessment_config=assessment_config,
                class_position=class_positions.get(enrollment.id),
                attendance_stats=attendance_stats_by_enrollment.get(enrollment.id),
                verification_url=(verification_urls_by_enrollment or {}).get(enrollment.id),
                styles=styles,
            )
        )
    document.build(story)

    show_class_position = bool(getattr(settings, "show_class_position", False))
    show_subject_position = bool(getattr(settings, "show_subject_position", False))
    show_attendance = bool(getattr(settings, "show_attendance", False))
    metadata: dict[str, object] = {
        "school_id": str(school.id),
        "logo_path": school.logo_path,
        "term_id": str(term.id),
        "enrollment_ids": [str(enrollment.id) for enrollment in enrollments],
        "student_count": len(enrollments),
        "pass_mark": str(getattr(settings, "result_pass_mark", "")),
        "show_class_position": show_class_position,
        "show_subject_position": show_subject_position,
        "show_attendance": show_attendance,
        "footer_note": getattr(settings, "report_card_footer_note", None),
        "verification_urls": verification_urls_by_enrollment or {},
    }
    return ReportDocument(
        content=buffer.getvalue(),
        filename=filename,
        student_count=len(enrollments),
        metadata=metadata,
    )


def _school_logo_image(school: School) -> Image | None:
    path = resolve_report_asset_path(school.logo_path)
    if path is None:
        return None
    try:
        image = Image(str(path))
    except Exception:
        return None
    max_height = 20 * mm
    scale = min(
        _REPORT_CONTENT_WIDTH / image.imageWidth,
        max_height / image.imageHeight,
    )
    image.drawWidth = image.imageWidth * scale
    image.drawHeight = image.imageHeight * scale
    image.hAlign = "CENTER"
    return image


def _student_card(
    *,
    school: School,
    settings: object,
    term: AcademicTerm,
    enrollment: Enrollment,
    results: list[Result],
    class_position: int | None,
    attendance_stats: AttendanceStats | None,
    verification_url: str | None,
    styles: dict[str, ParagraphStyle],
    outcome: StudentTermOutcome | None = None,
    assessment_config: AssessmentConfig | None = None,
) -> list[object]:
    story: list[object] = []
    logo = _school_logo_image(school)
    if logo is not None:
        story.extend([logo, Spacer(1, 3 * mm)])
    story.extend(
        [
            Paragraph(_escape(school.name), styles["school"]),
            Paragraph(_escape(school.motto or ""), styles["motto"]),
            Paragraph(
                _escape(", ".join(filter(None, [school.address, school.state, school.lga]))),
                styles["small"],
            ),
            Spacer(1, 5 * mm),
            Paragraph("STUDENT REPORT CARD", styles["title"]),
            Paragraph(
                f"{_escape(term.name.value)} term · {_escape(term.session.name)}",
                styles["subtitle"],
            ),
            Spacer(1, 4 * mm),
        ]
    )

    student = enrollment.student
    class_arm = enrollment.class_arm
    class_name = f"{class_arm.class_level.name} {class_arm.name}"
    info_rows = [
        ["Student", f"{student.first_name} {student.last_name}"],
        ["Admission number", student.admission_number],
        ["Class", class_name],
        ["Term", term.name.value.title()],
        ["Academic session", term.session.name],
    ]
    if getattr(settings, "show_class_position", False):
        info_rows.append(["Class position", str(class_position or "-")])
    info_widths = _fit_widths([42 * mm, _REPORT_CONTENT_WIDTH - 42 * mm])
    info_table = _build_wrapped_table(
        info_rows,
        info_widths,
        column_styles=[styles["table_label"], styles["table_text"]],
    )
    story.extend([info_table, Spacer(1, 5 * mm)])

    components = _components(results)
    headers = ["Subject"]
    headers.extend(component.code for component in components)
    headers.append("Total")
    headers.append("Grade")
    headers.append("Remark")
    if getattr(settings, "show_subject_position", False):
        headers.append("Pos")
    rows = [headers]
    for result in results:
        score_by_component = {score.component_id: score for score in result.scores}
        row = [result.subject.name]
        for component in components:
            score = score_by_component.get(component.id)
            if score is None:
                row.append("-")
            else:
                row.append(f"{_decimal(score.score)}/{_decimal(component.max_score)}")
        row.extend(
            [
                _decimal(result.total_score),
                result.grade or "",
                result.grade_remark or "",
            ]
        )
        if getattr(settings, "show_subject_position", False):
            row.append(str(result.subject_position or "-"))
        rows.append(row)

    show_subject_position = bool(getattr(settings, "show_subject_position", False))
    widths = _result_column_widths(
        rows,
        component_count=len(components),
        show_subject_position=show_subject_position,
    )
    header_styles = (
        [styles["table_header"]]
        + [styles["table_header_number"]] * len(components)
        + [
            styles["table_header_number"],
            styles["table_header_center"],
            styles["table_header"],
        ]
        + ([styles["table_header_center"]] if show_subject_position else [])
    )
    column_styles = (
        [styles["table_text"]]
        + [styles["table_number"]] * len(components)
        + [styles["table_number"], styles["table_center"], styles["table_text"]]
        + ([styles["table_center"]] if show_subject_position else [])
    )
    result_table = _build_wrapped_table(
        rows,
        widths,
        column_styles=column_styles,
        header_styles=header_styles,
        header_rows=1,
        header_background=True,
    )
    story.extend([result_table, Spacer(1, 4 * mm)])
    pass_mark = _decimal(getattr(settings, "result_pass_mark", Decimal("0")))
    story.append(Paragraph(f"Pass mark: {pass_mark}", styles["body"]))
    if getattr(settings, "show_attendance", False):
        stats = attendance_stats or AttendanceStats(0, 0, 0, 0, 0)
        attendance_summary = (
            f"Present: {stats.present}, Absent: {stats.absent}, Late: {stats.late}, "
            f"Excused: {stats.excused}, Rate: {stats.attendance_rate}%"
        )
        story.append(Paragraph(attendance_summary, styles["body"]))
    story.append(Spacer(1, 4 * mm))
    story.extend(
        _summary_block(
            settings=settings,
            enrollment=enrollment,
            results=results,
            components=components,
            outcome=outcome,
            class_position=class_position,
            assessment_config=assessment_config,
            styles=styles,
        )
    )
    footer_note = getattr(settings, "report_card_footer_note", None)
    if footer_note:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph(_escape(footer_note), styles["footer"]))
    story.append(Spacer(1, 8 * mm))
    story.extend(_signature_block(school=school, verification_url=verification_url, styles=styles))
    return story


def _summary_block(
    *,
    settings: object,
    enrollment: Enrollment,
    results: list[Result],
    components: list[object],
    outcome: StudentTermOutcome | None,
    class_position: int | None,
    assessment_config: AssessmentConfig | None,
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    total_obtained = (
        outcome.total_obtained
        if outcome is not None
        else sum((result.total_score or Decimal("0") for result in results), Decimal("0"))
    )
    total_obtainable = (
        outcome.total_obtainable
        if outcome is not None
        else sum(
            (getattr(component, "max_score", Decimal("0")) for component in components),
            Decimal("0"),
        )
        * len(results)
    )
    percentage = (
        outcome.percentage
        if outcome is not None
        else (
            (total_obtained / total_obtainable * Decimal("100")).quantize(Decimal("0.01"))
            if total_obtainable
            else Decimal("0.00")
        )
    )
    grade = outcome.overall_grade if outcome is not None else None
    interpretation = outcome.overall_grade_remark if outcome is not None else None
    grade_text = " - ".join(filter(None, [grade, interpretation])) or "-"
    automatic_remark = (outcome.automatic_remark if outcome is not None else None) or "-"
    form_master_remark = (outcome.form_master_remark if outcome is not None else None) or "-"
    principal_remark = (outcome.principal_remark if outcome is not None else None) or "-"
    resumption_date = (
        outcome.next_resumption_date
        if outcome is not None and outcome.next_resumption_date is not None
        else (assessment_config.next_resumption_date if assessment_config is not None else None)
    )
    rows = [
        [
            "Overall average",
            f"{_decimal(percentage)}% ({_decimal(total_obtained)}/{_decimal(total_obtainable)})",
        ],
        ["Overall grade", grade_text],
        ["Automatic academic performance remark", automatic_remark],
        ["Form Master's remark", form_master_remark],
        [
            assessment_configs.principal_title(assessment_config, _class_section(enrollment)),
            principal_remark,
        ],
    ]
    if outcome is not None and outcome.promotion_status:
        rows.append(["Promotion status", outcome.promotion_status])
    if resumption_date is not None:
        rows.append(["Next term resumption date", str(resumption_date)])
    if getattr(settings, "show_class_position", False):
        position = (
            outcome.class_position
            if outcome is not None and outcome.class_position is not None
            else class_position
        )
        rows.append(["Class position", str(position if position is not None else "-")])
    summary_widths = _fit_widths([58 * mm, _REPORT_CONTENT_WIDTH - 58 * mm])
    table = _build_wrapped_table(
        rows,
        summary_widths,
        column_styles=[styles["table_label"], styles["table_text"]],
    )
    return [Paragraph("TERM SUMMARY", styles["subtitle"]), Spacer(1, 2 * mm), table]


def _signature_block(
    *,
    school: School,
    verification_url: str | None,
    styles: dict[str, ParagraphStyle],
) -> list[object]:
    if not verification_url:
        return []

    qr_code = QrCode(
        value=verification_url,
        width=28 * mm,
        height=28 * mm,
        qrBorder=2,
        qrLevel="M",
    )
    table = Table([[qr_code]], colWidths=[28 * mm], rowHeights=[28 * mm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return [
        KeepTogether(
            [
                table,
                Spacer(1, 2 * mm),
                Paragraph("Scan to verify signatures and school stamp.", styles["qr_caption"]),
            ]
        )
    ]


def _components(results: list[Result]) -> list[object]:
    components: dict[UUID, object] = {}
    for result in results:
        for score in result.scores:
            components[score.component_id] = score.component
    return sorted(
        components.values(),
        key=lambda component: (component.sort_order, component.code, component.name),
    )


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "school": ParagraphStyle(
            "ReportSchool",
            parent=base["Normal"],
            fontName=_FONT_BOLD,
            fontSize=16,
            leading=19,
            alignment=TA_CENTER,
        ),
        "motto": ParagraphStyle(
            "ReportMotto",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=9,
            leading=12,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#475569"),
        ),
        "small": ParagraphStyle(
            "ReportSmall",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=8,
            leading=10,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#64748B"),
        ),
        "title": ParagraphStyle(
            "ReportTitle",
            parent=base["Normal"],
            fontName=_FONT_BOLD,
            fontSize=12,
            leading=15,
            alignment=TA_CENTER,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=9,
            leading=12,
            alignment=TA_CENTER,
        ),
        "body": ParagraphStyle(
            "ReportBody",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=9,
            leading=12,
        ),
        "footer": ParagraphStyle(
            "ReportFooter",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#475569"),
        ),
        "table_header": ParagraphStyle(
            "ReportTableHeader",
            parent=base["Normal"],
            fontName=_FONT_BOLD,
            fontSize=_REPORT_TABLE_FONT_SIZE,
            leading=_REPORT_TABLE_LEADING,
            alignment=TA_LEFT,
            wordWrap=None,
            splitLongWords=1,
            textColor=colors.HexColor("#0F172A"),
        ),
        "table_header_center": ParagraphStyle(
            "ReportTableHeaderCenter",
            parent=base["Normal"],
            fontName=_FONT_BOLD,
            fontSize=_REPORT_TABLE_FONT_SIZE,
            leading=_REPORT_TABLE_LEADING,
            alignment=TA_CENTER,
            wordWrap=None,
            splitLongWords=1,
            textColor=colors.HexColor("#0F172A"),
        ),
        "table_header_number": ParagraphStyle(
            "ReportTableHeaderNumber",
            parent=base["Normal"],
            fontName=_FONT_BOLD,
            fontSize=_REPORT_TABLE_FONT_SIZE,
            leading=_REPORT_TABLE_LEADING,
            alignment=TA_RIGHT,
            wordWrap=None,
            splitLongWords=1,
            textColor=colors.HexColor("#0F172A"),
        ),
        "table_text": ParagraphStyle(
            "ReportTableText",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=_REPORT_TABLE_FONT_SIZE,
            leading=_REPORT_TABLE_LEADING,
            alignment=TA_LEFT,
            wordWrap=None,
            splitLongWords=1,
            textColor=colors.HexColor("#0F172A"),
        ),
        "table_center": ParagraphStyle(
            "ReportTableCenter",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=_REPORT_TABLE_FONT_SIZE,
            leading=_REPORT_TABLE_LEADING,
            alignment=TA_CENTER,
            wordWrap=None,
            splitLongWords=1,
            textColor=colors.HexColor("#0F172A"),
        ),
        "table_number": ParagraphStyle(
            "ReportTableNumber",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=_REPORT_TABLE_FONT_SIZE,
            leading=_REPORT_TABLE_LEADING,
            alignment=TA_RIGHT,
            wordWrap=None,
            splitLongWords=1,
            textColor=colors.HexColor("#0F172A"),
        ),
        "table_label": ParagraphStyle(
            "ReportTableLabel",
            parent=base["Normal"],
            fontName=_FONT_BOLD,
            fontSize=_REPORT_TABLE_FONT_SIZE,
            leading=_REPORT_TABLE_LEADING,
            alignment=TA_LEFT,
            wordWrap=None,
            splitLongWords=1,
            textColor=colors.HexColor("#0F172A"),
        ),
        "qr_caption": ParagraphStyle(
            "ReportQrCaption",
            parent=base["Normal"],
            fontName=_FONT_REGULAR,
            fontSize=7,
            leading=9,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#475569"),
        ),
    }


def _ensure_fonts() -> None:
    global _FONT_REGULAR, _FONT_BOLD, _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    fonts_dir = Path(reportlab.__file__).parent / "fonts"
    regular = fonts_dir / "Vera.ttf"
    bold = fonts_dir / "VeraBd.ttf"
    if regular.exists() and bold.exists():
        pdfmetrics.registerFont(TTFont("Vera", str(regular)))
        pdfmetrics.registerFont(TTFont("Vera-Bold", str(bold)))
        _FONT_REGULAR = "Vera"
        _FONT_BOLD = "Vera-Bold"
    _FONTS_REGISTERED = True


def _build_history_record(
    *,
    document: ReportDocument,
    context: TenantContext,
    actor: User,
    report_type: ReportType,
    term_id: UUID,
    enrollment_id: UUID | None = None,
    class_arm_id: UUID | None = None,
) -> GeneratedReport:
    metadata = document.metadata
    return GeneratedReport(
        school_id=context.school_id,
        report_type=report_type,
        term_id=term_id,
        enrollment_id=enrollment_id,
        class_arm_id=class_arm_id,
        generated_by_id=actor.id,
        filename=document.filename,
        content=document.content,
        student_count=document.student_count,
        pass_mark=_optional_string(metadata.get("pass_mark")),
        show_class_position=bool(metadata.get("show_class_position", False)),
        show_subject_position=bool(metadata.get("show_subject_position", False)),
        show_attendance=bool(metadata.get("show_attendance", False)),
        footer_note=_optional_string(metadata.get("footer_note")),
    )


def _finalize_report(
    db: Session,
    *,
    context: TenantContext,
    actor: User,
    history: GeneratedReport,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict[str, object],
    metadata: RequestMetadata,
) -> None:
    write_audit(
        db,
        actor=actor,
        school_id=context.school_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        metadata=metadata,
    )
    db.add(history)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise


def _optional_string(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _escape(value: object) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _decimal(value: object) -> str:
    if value is None:
        return "-"
    return f"{Decimal(str(value)):.2f}"


def _safe_filename(value: str) -> str:
    normalized = sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._")
    return normalized or "report"
