from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    ClassSection,
    EnrollmentStatus,
    StudentStatus,
)


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EnrollmentCreateRequest(_StrictRequest):
    student_id: UUID
    session_id: UUID
    class_arm_id: UUID
    status: EnrollmentStatus = EnrollmentStatus.ACTIVE
    enrolled_on: date | None = None
    completed_on: date | None = None
    remarks: str | None = Field(default=None, max_length=500)

    @field_validator("remarks", mode="before")
    @classmethod
    def normalize_remarks(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def validate_dates(self) -> "EnrollmentCreateRequest":
        if (
            self.enrolled_on is not None
            and self.completed_on is not None
            and self.completed_on < self.enrolled_on
        ):
            raise ValueError("completed_on cannot be before enrolled_on.")
        return self


class EnrollmentUpdateRequest(_StrictRequest):
    session_id: UUID | None = None
    class_arm_id: UUID | None = None
    status: EnrollmentStatus | None = None
    enrolled_on: date | None = None
    completed_on: date | None = None
    remarks: str | None = Field(default=None, max_length=500)

    @field_validator("remarks", mode="before")
    @classmethod
    def normalize_remarks(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "EnrollmentUpdateRequest":
        for field_name in ("session_id", "class_arm_id", "status", "enrolled_on"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        if (
            self.enrolled_on is not None
            and self.completed_on is not None
            and self.completed_on < self.enrolled_on
        ):
            raise ValueError("completed_on cannot be before enrolled_on.")
        return self


class EnrollmentStudentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_number: str
    first_name: str
    last_name: str
    status: StudentStatus


class EnrollmentSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    start_date: date
    end_date: date
    is_active: bool


class EnrollmentClassLevelSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    section: ClassSection
    level_order: int
    is_active: bool


class EnrollmentClassArmSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    class_level_id: UUID
    name: str
    capacity: int | None
    is_active: bool
    class_level: EnrollmentClassLevelSummary


class EnrollmentProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_id: UUID
    session_id: UUID
    class_arm_id: UUID
    status: EnrollmentStatus
    enrolled_on: date
    completed_on: date | None
    remarks: str | None
    student: EnrollmentStudentSummary
    session: EnrollmentSessionSummary
    class_arm: EnrollmentClassArmSummary
    created_at: datetime
    updated_at: datetime
    issued_portal_access_id: str | None = None
