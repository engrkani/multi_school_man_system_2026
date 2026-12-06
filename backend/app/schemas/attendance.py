from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import AttendanceStatus, TermName


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _normalize_notes(value: object) -> object:
    if not isinstance(value, str):
        return value
    normalized = value.strip()
    return normalized or None


class AttendanceRecordCreateRequest(_StrictRequest):
    enrollment_id: UUID
    term_id: UUID
    attendance_date: date
    status: AttendanceStatus
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, value: object) -> object:
        return _normalize_notes(value)


class AttendanceRecordUpdateRequest(_StrictRequest):
    status: AttendanceStatus | None = None
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, value: object) -> object:
        return _normalize_notes(value)

    @model_validator(mode="after")
    def reject_null_status(self) -> "AttendanceRecordUpdateRequest":
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("status cannot be null.")
        return self


class AttendanceStudentSummary(_Profile):
    id: UUID
    admission_number: str
    first_name: str
    last_name: str


class AttendanceEnrollmentSummary(_Profile):
    id: UUID
    student: AttendanceStudentSummary
    session_id: UUID
    class_arm_id: UUID


class AttendanceTermSummary(_Profile):
    id: UUID
    name: TermName
    start_date: date
    end_date: date


class AttendanceRecorderSummary(_Profile):
    id: UUID
    first_name: str
    last_name: str


class AttendanceRecordProfile(_Profile):
    id: UUID
    school_id: UUID
    enrollment_id: UUID
    term_id: UUID
    attendance_date: date
    status: AttendanceStatus
    notes: str | None
    recorded_by_id: UUID | None
    enrollment: AttendanceEnrollmentSummary
    term: AttendanceTermSummary
    recorded_by: AttendanceRecorderSummary | None
    created_at: datetime
    updated_at: datetime


class AttendanceSummaryProfile(BaseModel):
    total_records: int
    present: int
    absent: int
    late: int
    excused: int
    attendance_rate: Decimal
