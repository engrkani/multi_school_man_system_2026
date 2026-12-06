from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from app.models.enums import ClassSection


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ClassTeacherAssignmentCreateRequest(_StrictRequest):
    session_id: UUID
    class_arm_id: UUID
    teacher_id: UUID
    signature_path: str | None = None


class ClassTeacherAssignmentUpdateRequest(_StrictRequest):
    teacher_id: UUID
    signature_path: str | None = None

    @model_validator(mode="after")
    def reject_null_teacher(self) -> "ClassTeacherAssignmentUpdateRequest":
        if "teacher_id" in self.model_fields_set and self.teacher_id is None:
            raise ValueError("teacher_id cannot be null.")
        return self


class ClassTeacherAssignmentSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    start_date: date
    end_date: date
    is_active: bool


class ClassTeacherAssignmentClassLevelSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str | None
    section: ClassSection
    level_order: int
    is_active: bool


class ClassTeacherAssignmentClassArmSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    class_level_id: UUID
    name: str
    capacity: int | None
    is_active: bool
    class_level: ClassTeacherAssignmentClassLevelSummary


class ClassTeacherAssignmentTeacherSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    staff_number: str
    first_name: str
    last_name: str
    email: str | None
    is_active: bool


class ClassTeacherAssignmentProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    class_arm_id: UUID
    teacher_id: UUID
    signature_path: str | None
    session: ClassTeacherAssignmentSessionSummary
    class_arm: ClassTeacherAssignmentClassArmSummary
    teacher: ClassTeacherAssignmentTeacherSummary
    created_at: datetime
    updated_at: datetime
