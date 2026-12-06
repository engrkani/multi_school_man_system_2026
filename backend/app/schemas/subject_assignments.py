from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from app.models.enums import ClassSection


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SubjectAssignmentCreateRequest(_StrictRequest):
    session_id: UUID
    class_arm_id: UUID
    subject_id: UUID
    teacher_id: UUID


class SubjectAssignmentUpdateRequest(_StrictRequest):
    teacher_id: UUID

    @model_validator(mode="after")
    def reject_null_teacher(self) -> "SubjectAssignmentUpdateRequest":
        if "teacher_id" in self.model_fields_set and self.teacher_id is None:
            raise ValueError("teacher_id cannot be null.")
        return self


class SubjectAssignmentSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    start_date: date
    end_date: date
    is_active: bool


class SubjectAssignmentClassLevelSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str | None
    section: ClassSection
    level_order: int
    is_active: bool


class SubjectAssignmentClassArmSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    class_level_id: UUID
    name: str
    capacity: int | None
    is_active: bool
    class_level: SubjectAssignmentClassLevelSummary


class SubjectAssignmentSubjectSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    is_active: bool


class SubjectAssignmentTeacherSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    staff_number: str
    first_name: str
    last_name: str
    email: str | None
    is_active: bool


class SubjectAssignmentProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    class_arm_id: UUID
    subject_id: UUID
    teacher_id: UUID
    session: SubjectAssignmentSessionSummary
    class_arm: SubjectAssignmentClassArmSummary
    subject: SubjectAssignmentSubjectSummary
    teacher: SubjectAssignmentTeacherSummary
    created_at: datetime
    updated_at: datetime
