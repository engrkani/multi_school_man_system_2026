from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.academic import AcademicTerm
from app.models.assignments import ClassTeacherAssignment
from app.models.attendance import AttendanceRecord
from app.models.enrollment import Enrollment
from app.models.enums import AttendanceStatus, EnrollmentStatus, RoleCode
from app.models.identity import User
from app.models.people import Student, Teacher
from app.schemas.attendance import (
    AttendanceRecordCreateRequest,
    AttendanceRecordUpdateRequest,
)
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select

_READ_OPTIONS = (
    selectinload(AttendanceRecord.enrollment).selectinload(Enrollment.student),
    selectinload(AttendanceRecord.term),
    selectinload(AttendanceRecord.recorded_by),
)


class AttendanceError(Exception):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Attendance operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class AttendanceAuthorizationError(AttendanceError):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "You are not assigned to record attendance for this class."


class AttendanceNotFoundError(AttendanceError):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Attendance record not found."


class DuplicateAttendanceError(AttendanceError):
    default_detail = "Attendance was already recorded for this student and date."


class InvalidAttendanceContextError(AttendanceError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_detail = "The term does not belong to the enrollment's academic session."


class InvalidAttendanceDateError(AttendanceError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_detail = "The attendance date is outside the allowed period."


class InactiveEnrollmentError(AttendanceError):
    default_detail = "Attendance can only be recorded for an active enrollment."


class AttendanceConflictError(AttendanceError):
    default_detail = "The attendance record was updated concurrently. Please retry."


@dataclass(frozen=True)
class AttendanceStats:
    total_records: int
    present: int
    absent: int
    late: int
    excused: int

    @property
    def attendance_rate(self) -> Decimal:
        if not self.total_records:
            return Decimal("0.00")
        attended = self.present + self.late
        rate = Decimal(attended) * Decimal(100) / Decimal(self.total_records)
        return rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def list_records(
    db: Session,
    context: TenantContext,
    *,
    class_arm_id: UUID | None = None,
    term_id: UUID | None = None,
    enrollment_id: UUID | None = None,
    attendance_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[AttendanceRecord]:
    statement = _record_statement(
        db,
        context,
        class_arm_id=class_arm_id,
        term_id=term_id,
        enrollment_id=enrollment_id,
        attendance_date=attendance_date,
        from_date=from_date,
        to_date=to_date,
    )
    return list(
        db.scalars(
            statement.order_by(
                AttendanceRecord.attendance_date.desc(),
                Student.last_name,
                Student.first_name,
                Student.admission_number,
            )
        ).all()
    )


def get_record(
    db: Session,
    context: TenantContext,
    record_id: UUID,
) -> AttendanceRecord:
    record = db.scalar(
        _record_statement(db, context)
        .options(*_READ_OPTIONS)
        .where(AttendanceRecord.id == record_id)
    )
    if record is None:
        raise AttendanceNotFoundError
    return record


def summarize_attendance(
    db: Session,
    context: TenantContext,
    *,
    class_arm_id: UUID | None = None,
    term_id: UUID | None = None,
    enrollment_id: UUID | None = None,
    attendance_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> AttendanceStats:
    statement = _record_statement(
        db,
        context,
        class_arm_id=class_arm_id,
        term_id=term_id,
        enrollment_id=enrollment_id,
        attendance_date=attendance_date,
        from_date=from_date,
        to_date=to_date,
    ).with_only_columns(AttendanceRecord.status, func.count(AttendanceRecord.id))
    statement = statement.group_by(AttendanceRecord.status)
    counts = {row[0]: row[1] for row in db.execute(statement).all()}
    return AttendanceStats(
        total_records=sum(counts.values()),
        present=counts.get(AttendanceStatus.PRESENT, 0),
        absent=counts.get(AttendanceStatus.ABSENT, 0),
        late=counts.get(AttendanceStatus.LATE, 0),
        excused=counts.get(AttendanceStatus.EXCUSED, 0),
    )


def get_attendance_stats(
    db: Session,
    context: TenantContext,
    *,
    enrollment_id: UUID,
    term_id: UUID,
) -> AttendanceStats:
    return summarize_attendance(db, context, enrollment_id=enrollment_id, term_id=term_id)


def create_record(
    db: Session,
    payload: AttendanceRecordCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AttendanceRecord:
    enrollment = get_tenant_record(db, Enrollment, payload.enrollment_id, context)
    term = get_tenant_record(db, AcademicTerm, payload.term_id, context)
    _validate_recording_context(enrollment, term, payload.attendance_date)
    _authorize_writer(db, context, actor, enrollment)

    duplicate = db.scalar(
        scoped_select(AttendanceRecord, context).where(
            AttendanceRecord.enrollment_id == enrollment.id,
            AttendanceRecord.attendance_date == payload.attendance_date,
        )
    )
    if duplicate is not None:
        raise DuplicateAttendanceError

    record = AttendanceRecord(
        school_id=context.school_id,
        enrollment_id=enrollment.id,
        term_id=term.id,
        attendance_date=payload.attendance_date,
        status=payload.status,
        notes=payload.notes,
        recorded_by_id=actor.id,
    )
    db.add(record)
    write_audit(
        db,
        actor=actor,
        school_id=context.school_id,
        action="school.attendance_record_created",
        entity_type="attendance_record",
        entity_id=str(record.id),
        details={
            "enrollment_id": str(enrollment.id),
            "term_id": str(term.id),
            "attendance_date": payload.attendance_date.isoformat(),
            "status": payload.status.value,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateAttendanceError from None
    db.refresh(record)
    return record


def update_record(
    db: Session,
    record_id: UUID,
    payload: AttendanceRecordUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AttendanceRecord:
    record = get_record(db, context, record_id)
    _authorize_writer(db, context, actor, record.enrollment)
    changes = payload.model_dump(exclude_unset=True)
    changed_fields: list[str] = []
    for field_name in ("status", "notes"):
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(record, field_name) != value:
            setattr(record, field_name, value)
            changed_fields.append(field_name)
    if not changed_fields:
        return record

    write_audit(
        db,
        actor=actor,
        school_id=context.school_id,
        action="school.attendance_record_updated",
        entity_type="attendance_record",
        entity_id=str(record.id),
        details={
            "enrollment_id": str(record.enrollment_id),
            "attendance_date": record.attendance_date.isoformat(),
            "changed_fields": sorted(changed_fields),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise AttendanceConflictError from None
    db.refresh(record)
    return record


def _record_statement(
    db: Session,
    context: TenantContext,
    *,
    class_arm_id: UUID | None = None,
    term_id: UUID | None = None,
    enrollment_id: UUID | None = None,
    attendance_date: date | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
):
    if from_date is not None and to_date is not None and from_date > to_date:
        raise InvalidAttendanceDateError("from_date cannot be after to_date.")
    statement = (
        scoped_select(AttendanceRecord, context)
        .options(*_READ_OPTIONS)
        .join(Enrollment, AttendanceRecord.enrollment_id == Enrollment.id)
        .join(Student, Enrollment.student_id == Student.id)
    )
    if class_arm_id is not None:
        statement = statement.where(Enrollment.class_arm_id == class_arm_id)
    if term_id is not None:
        statement = statement.where(AttendanceRecord.term_id == term_id)
    if enrollment_id is not None:
        statement = statement.where(AttendanceRecord.enrollment_id == enrollment_id)
    if attendance_date is not None:
        statement = statement.where(AttendanceRecord.attendance_date == attendance_date)
    if from_date is not None:
        statement = statement.where(AttendanceRecord.attendance_date >= from_date)
    if to_date is not None:
        statement = statement.where(AttendanceRecord.attendance_date <= to_date)
    return statement


def _validate_recording_context(
    enrollment: Enrollment,
    term: AcademicTerm,
    attendance_date: date,
) -> None:
    if term.session_id != enrollment.session_id:
        raise InvalidAttendanceContextError
    if attendance_date > date.today():
        raise InvalidAttendanceDateError("Future attendance dates are not allowed.")
    if attendance_date < term.start_date or attendance_date > term.end_date:
        raise InvalidAttendanceDateError
    if enrollment.status != EnrollmentStatus.ACTIVE.value:
        raise InactiveEnrollmentError
    if attendance_date < enrollment.enrolled_on:
        raise InvalidAttendanceDateError
    if enrollment.completed_on is not None and attendance_date > enrollment.completed_on:
        raise InvalidAttendanceDateError


def _authorize_writer(
    db: Session,
    context: TenantContext,
    actor: User,
    enrollment: Enrollment,
) -> None:
    if actor.role.code == RoleCode.SCHOOL_ADMIN.value:
        return
    if actor.role.code != RoleCode.TEACHER.value:
        raise AttendanceAuthorizationError

    teacher = db.scalar(
        select(Teacher).where(
            Teacher.school_id == context.school_id,
            Teacher.user_id == actor.id,
            Teacher.is_active.is_(True),
        )
    )
    if teacher is None:
        raise AttendanceAuthorizationError(
            "A linked active teacher profile is required to record attendance."
        )
    assignment_id = db.scalar(
        select(ClassTeacherAssignment.id).where(
            ClassTeacherAssignment.school_id == context.school_id,
            ClassTeacherAssignment.session_id == enrollment.session_id,
            ClassTeacherAssignment.class_arm_id == enrollment.class_arm_id,
            ClassTeacherAssignment.teacher_id == teacher.id,
        )
    )
    if assignment_id is None:
        raise AttendanceAuthorizationError(
            "The teacher is not assigned as class teacher for this enrollment."
        )


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
