from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.academic import AcademicSession, ClassArm
from app.models.enrollment import Enrollment
from app.models.enums import EnrollmentStatus, Gender, StudentStatus
from app.models.identity import User
from app.models.people import Student
from app.schemas.students import StudentCreateRequest
from app.services import enrollments as enrollment_service
from app.services import student_portal as portal_service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record


class StudentBulkImportError(Exception):
    status_code = 400
    default_detail = "Bulk student import failed."

    def __init__(self, detail: str | None = None, status_code: int | None = None):
        self.detail = detail or self.default_detail
        self.status_code = status_code or self.status_code
        super().__init__(self.detail)


TEMPLATE_HEADERS = [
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
REQUIRED_HEADERS = {
    "admission_number",
    "first_name",
    "last_name",
    "gender",
}
OPTIONAL_HEADERS = set(TEMPLATE_HEADERS) - REQUIRED_HEADERS


@dataclass(frozen=True)
class BulkRowError:
    row_number: int
    admission_number: str | None
    errors: list[str]


@dataclass(frozen=True)
class BulkRowPreview:
    row_number: int
    admission_number: str
    first_name: str
    last_name: str
    gender: str
    status: str


@dataclass(frozen=True)
class BulkPreviewResult:
    destination_class: str
    destination_session: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    errors: list[BulkRowError]
    rows: list[BulkRowPreview]


@dataclass(frozen=True)
class ParsedRow:
    row_number: int
    raw: dict[str, str]
    payload: StudentCreateRequest | None
    errors: list[str]


def template_csv() -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(TEMPLATE_HEADERS)
    writer.writerow([
        "00123",
        "Ada",
        "Chidinma",
        "Okafor",
        "female",
        "2012-05-14",
        "ada.okafor@example.com",
        "08012345678",
        "12 Example Street, Lagos",
        "2026-09-01",
        "active",
    ])
    return output.getvalue()


def preview_bulk_students(
    db: Session,
    *,
    content: bytes,
    session_id: UUID,
    class_arm_id: UUID,
    context: TenantContext,
) -> BulkPreviewResult:
    session, class_arm = _resolve_destination(db, session_id, class_arm_id, context)
    parsed = _parse_and_validate(db, content=content, context=context)
    rows = [
        BulkRowPreview(
            row_number=p.row_number,
            admission_number=p.payload.admission_number,
            first_name=p.payload.first_name,
            last_name=p.payload.last_name,
            gender=p.payload.gender.value,
            status=p.payload.status.value,
        )
        for p in parsed
        if p.payload is not None and not p.errors
    ]
    errors = [
        BulkRowError(row_number=p.row_number, admission_number=_row_admission(p.raw), errors=p.errors)
        for p in parsed
        if p.errors
    ]
    return BulkPreviewResult(
        destination_class=_class_name(class_arm),
        destination_session=session.name,
        total_rows=len(parsed),
        valid_rows=len(rows),
        invalid_rows=len(errors),
        errors=errors,
        rows=rows,
    )


def import_bulk_students(
    db: Session,
    *,
    content: bytes,
    session_id: UUID,
    class_arm_id: UUID,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> dict[str, object]:
    session, class_arm = _resolve_destination(db, session_id, class_arm_id, context)
    parsed = _parse_and_validate(db, content=content, context=context)
    errors = [p for p in parsed if p.errors or p.payload is None]
    if errors:
        details = [
            {"row_number": p.row_number, "admission_number": _row_admission(p.raw), "errors": p.errors or ["Invalid row."]}
            for p in errors
        ]
        raise StudentBulkImportError(
            detail={
                "message": "Bulk import has validation errors. Correct the file and upload again.",
                "errors": details,
            },
            status_code=422,
        )

    school_id = context.school_id
    if school_id is None:
        raise StudentBulkImportError("School context is required.", 400)

    active_to_create = sum(1 for p in parsed if p.payload is not None and p.payload.status == StudentStatus.ACTIVE)
    if active_to_create:
        try:
            subscription_service.assert_can_add_students(db, school_id, active_to_create)
        except subscription_service.SubscriptionError as exc:
            raise StudentBulkImportError(detail=exc.detail, status_code=exc.status_code) from None

    created_students: list[Student] = []
    try:
        for p in parsed:
            payload = p.payload
            assert payload is not None
            # Recheck uniqueness inside transaction for safety.
            existing = db.scalar(
                select(Student.id).where(
                    Student.school_id == school_id,
                    Student.admission_number == payload.admission_number,
                )
            )
            if existing is not None:
                raise StudentBulkImportError(
                    detail={
                        "message": "Bulk import has validation errors. Correct the file and upload again.",
                        "errors": [{
                            "row_number": p.row_number,
                            "admission_number": payload.admission_number,
                            "errors": ["A student with this admission number already exists."],
                        }],
                    },
                    status_code=422,
                )
            student = Student(
                school_id=school_id,
                admission_number=payload.admission_number,
                first_name=payload.first_name,
                middle_name=payload.middle_name,
                last_name=payload.last_name,
                gender=payload.gender,
                date_of_birth=payload.date_of_birth,
                email=payload.email,
                phone=payload.phone,
                address=payload.address,
                admission_date=payload.admission_date,
                status=payload.status,
            )
            db.add(student)
            db.flush()

            write_audit(
                db,
                actor=actor,
                school_id=school_id,
                action="school.student_created",
                entity_type="student",
                entity_id=str(student.id),
                details={
                    "admission_number": student.admission_number,
                    "first_name": student.first_name,
                    "last_name": student.last_name,
                    "status": student.status.value,
                    "source": "bulk_import",
                },
                metadata=metadata,
            )

            # Enroll using same enrollment rules.
            enrolled_on = payload.admission_date
            enrollment = Enrollment(
                school_id=school_id,
                student_id=student.id,
                session_id=session.id,
                class_arm_id=class_arm.id,
                status=EnrollmentStatus.ACTIVE,
                enrolled_on=enrolled_on or __import__("datetime").date.today(),
                remarks="Bulk import",
            )
            # Validate assignment constraints via enrollment service helpers by constructing request-like checks.
            _validate_enrollment_for_import(student, session, class_arm)
            db.add(enrollment)
            db.flush()
            write_audit(
                db,
                actor=actor,
                school_id=school_id,
                action="school.enrollment_created",
                entity_type="enrollment",
                entity_id=str(enrollment.id),
                details={
                    "student_id": str(student.id),
                    "session_id": str(session.id),
                    "class_arm_id": str(class_arm.id),
                    "class_level_id": str(class_arm.class_level_id),
                    "status": enrollment.status.value,
                    "enrolled_on": enrollment.enrolled_on.isoformat(),
                    "source": "bulk_import",
                },
                metadata=metadata,
            )

            created_students.append(student)

        db.commit()
    except StudentBulkImportError:
        db.rollback()
        raise
    except IntegrityError:
        db.rollback()
        raise StudentBulkImportError(
            detail="Bulk import could not be completed due to a conflict. No records were created.",
            status_code=409,
        ) from None
    except SQLAlchemyError:
        db.rollback()
        raise

    # Post-commit portal access issuance (best effort, same behavior as enrollment route).
    for student in created_students:
        try:
            portal_service.issue_student_access_after_enrollment(
                db, student=student, actor=actor, metadata=metadata
            )
        except Exception:
            db.rollback()

    return {
        "created_count": len(created_students),
        "destination_class": _class_name(class_arm),
        "destination_session": session.name,
    }


def _validate_enrollment_for_import(student: Student, session: AcademicSession, class_arm: ClassArm) -> None:
    if student.status != StudentStatus.ACTIVE:
        raise StudentBulkImportError("Only active students can be enrolled.", 422)
    if not session.is_active:
        raise StudentBulkImportError("Enrollments require an active academic session.", 409)
    if not class_arm.is_active or not class_arm.class_level.is_active:
        raise StudentBulkImportError("The selected class must be active.", 409)
    # duplicate enrollment in same session should not happen for new student, but guard.
    # caller checks admission uniqueness; new student has no prior enrollments.


def _resolve_destination(db: Session, session_id: UUID, class_arm_id: UUID, context: TenantContext):
    session = get_tenant_record(db, AcademicSession, session_id, context)
    class_arm = db.scalar(
        select(ClassArm)
        .options(__import__("sqlalchemy.orm", fromlist=["joinedload"]).joinedload(ClassArm.class_level))
        .where(ClassArm.id == class_arm_id, ClassArm.school_id == context.school_id)
    )
    if class_arm is None:
        raise StudentBulkImportError("Resource not found.", 404)
    if not session.is_active:
        raise StudentBulkImportError("Enrollments require an active academic session.", 409)
    if not class_arm.is_active or not class_arm.class_level.is_active:
        raise StudentBulkImportError("The selected class must be active.", 409)
    return session, class_arm


def _parse_and_validate(db: Session, *, content: bytes, context: TenantContext) -> list[ParsedRow]:
    text = _decode_csv(content)
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise StudentBulkImportError("CSV file is missing a header row.", 422)

    normalized_headers = [_normalize_header(h) for h in reader.fieldnames if h is not None]
    header_set = set(normalized_headers)
    missing = sorted(REQUIRED_HEADERS - header_set)
    if missing:
        raise StudentBulkImportError(
            f"CSV is missing required columns: {', '.join(missing)}.", 422
        )

    # Build existing admission numbers map for school.
    school_id = context.school_id
    if school_id is None:
        raise StudentBulkImportError("School context is required.", 400)
    existing = {
        str(adm).strip().lower()
        for adm in db.scalars(select(Student.admission_number).where(Student.school_id == school_id)).all()
        if adm is not None
    }

    raw_rows: list[tuple[int, dict[str, str]]] = []
    for idx, raw_row in enumerate(reader, start=2):
        if raw_row is None:
            continue
        row = {_normalize_header(k): _cell(v) for k, v in raw_row.items() if k is not None}
        if all(v == "" for v in row.values()):
            continue
        raw_rows.append((idx, row))

    if not raw_rows:
        raise StudentBulkImportError("CSV file contains no student rows.", 422)

    occurrences: dict[str, list[int]] = {}
    for idx, row in raw_rows:
        admission = row.get("admission_number", "")
        if admission:
            occurrences.setdefault(admission.lower(), []).append(idx)

    parsed: list[ParsedRow] = []
    for idx, row in raw_rows:
        errors: list[str] = []
        admission = row.get("admission_number", "")
        if admission:
            key = admission.lower()
            dup_rows = [r for r in occurrences.get(key, []) if r != idx]
            if dup_rows:
                errors.append(f"Duplicate admission number in file (also row(s): {', '.join(map(str, dup_rows))}).")
            if key in existing:
                errors.append("A student with this admission number already exists.")
        payload = None
        try:
            data = {}
            for h in TEMPLATE_HEADERS:
                val = row.get(h, "")
                if val == "":
                    if h in REQUIRED_HEADERS:
                        data[h] = val
                    else:
                        continue
                else:
                    data[h] = val
            payload = StudentCreateRequest.model_validate(data)
        except Exception as exc:
            errors.extend(_format_validation_error(exc))
            payload = None
        parsed.append(ParsedRow(row_number=idx, raw=row, payload=payload, errors=errors))
    return parsed


def _decode_csv(content: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    raise StudentBulkImportError("Unable to decode CSV file. Use UTF-8 encoding.", 422)


def _normalize_header(value: str | None) -> str:
    return (value or "").strip().lower().replace(" ", "_")


def _cell(value: object) -> str:
    if value is None:
        return ""
    # preserve as text, including leading zeros
    return str(value).strip()


def _row_admission(row: dict[str, str]) -> str | None:
    val = row.get("admission_number", "").strip()
    return val or None


def _format_validation_error(exc: Exception) -> list[str]:
    from pydantic import ValidationError

    if isinstance(exc, ValidationError):
        msgs = []
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", []) if x != "__root__")
            msg = err.get("msg", "Invalid value")
            msgs.append(f"{loc}: {msg}" if loc else msg)
        return msgs or ["Invalid row data."]
    return [str(exc) or "Invalid row data."]


def _class_name(class_arm: ClassArm) -> str:
    level = class_arm.class_level
    level_name = level.name if level is not None else ""
    return f"{level_name} {class_arm.name}".strip()
