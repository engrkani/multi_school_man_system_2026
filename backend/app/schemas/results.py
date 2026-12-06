from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    AssessmentType,
    ClassSection,
    EnrollmentStatus,
    ResultStatus,
    TermName,
)


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResultScoreInput(_StrictRequest):
    component_id: UUID
    score: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)


def _validate_unique_components(scores: list[ResultScoreInput]) -> list[ResultScoreInput]:
    component_ids = [score.component_id for score in scores]
    if len(component_ids) != len(set(component_ids)):
        raise ValueError("Each component can only appear once.")
    return scores


class ResultCreateRequest(_StrictRequest):
    enrollment_id: UUID
    term_id: UUID
    subject_id: UUID
    scores: list[ResultScoreInput] = Field(default_factory=list, max_length=100)

    @field_validator("scores")
    @classmethod
    def reject_duplicate_components(
        cls,
        value: list[ResultScoreInput],
    ) -> list[ResultScoreInput]:
        return _validate_unique_components(value)


class ResultUpdateRequest(_StrictRequest):
    scores: list[ResultScoreInput] | None = Field(default=None, max_length=100)

    @field_validator("scores")
    @classmethod
    def reject_duplicate_components(
        cls,
        value: list[ResultScoreInput] | None,
    ) -> list[ResultScoreInput] | None:
        if value is None:
            return value
        return _validate_unique_components(value)

    @model_validator(mode="after")
    def reject_null_scores(self) -> "ResultUpdateRequest":
        if "scores" in self.model_fields_set and self.scores is None:
            raise ValueError("scores cannot be null.")
        return self


class ResultCalculationRequest(_StrictRequest):
    term_id: UUID
    class_arm_id: UUID
    subject_id: UUID


class ResultTransitionRequest(_StrictRequest):
    note: str | None = Field(default=None, max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def normalize_note(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None


class ResultStudentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_number: str
    first_name: str
    last_name: str


class ResultSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    start_date: date
    end_date: date
    is_active: bool


class ResultClassLevelSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    section: ClassSection
    level_order: int


class ResultClassArmSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    class_level_id: UUID
    name: str
    class_level: ResultClassLevelSummary


class ResultEnrollmentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_id: UUID
    session_id: UUID
    class_arm_id: UUID
    status: EnrollmentStatus
    enrolled_on: date
    student: ResultStudentSummary
    session: ResultSessionSummary
    class_arm: ResultClassArmSummary


class ResultTermSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    name: TermName
    start_date: date
    end_date: date
    is_active: bool


class ResultSubjectSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    is_active: bool


class ResultComponentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    component_type: AssessmentType
    max_score: Decimal
    sort_order: int
    is_active: bool


class ResultScoreProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    component_id: UUID
    score: Decimal
    component: ResultComponentSummary
    created_at: datetime
    updated_at: datetime


class ResultStatusHistoryProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_status: ResultStatus | None
    to_status: ResultStatus
    changed_by_id: UUID | None
    note: str | None
    created_at: datetime


class ResultProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    enrollment_id: UUID
    term_id: UUID
    subject_id: UUID
    status: ResultStatus
    total_score: Decimal | None
    grade: str | None
    grade_remark: str | None
    subject_position: int | None
    computed_at: datetime | None
    entered_by_id: UUID | None
    submitted_by_id: UUID | None
    verified_by_id: UUID | None
    approved_by_id: UUID | None
    published_by_id: UUID | None
    submitted_at: datetime | None
    verified_at: datetime | None
    approved_at: datetime | None
    published_at: datetime | None
    enrollment: ResultEnrollmentSummary
    term: ResultTermSummary
    subject: ResultSubjectSummary
    scores: list[ResultScoreProfile]
    status_history: list[ResultStatusHistoryProfile]
    created_at: datetime
    updated_at: datetime

    @field_validator("scores")
    @classmethod
    def sort_scores(cls, value: list[ResultScoreProfile]) -> list[ResultScoreProfile]:
        return sorted(
            value,
            key=lambda score: (
                score.component.sort_order,
                score.component.code,
                score.component.name,
            ),
        )

    @field_validator("status_history")
    @classmethod
    def sort_status_history(
        cls,
        value: list[ResultStatusHistoryProfile],
    ) -> list[ResultStatusHistoryProfile]:
        return sorted(value, key=lambda entry: (entry.created_at, str(entry.id)))
