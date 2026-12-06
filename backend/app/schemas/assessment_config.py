from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ClassSection

CODE_PATTERN = r"^[A-Z0-9][A-Z0-9_-]*$"


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AssessmentConfigComponentInput(_StrictRequest):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=30, pattern=CODE_PATTERN)
    component_type: Literal["continuous_assessment", "examination", "competency"] = (
        "continuous_assessment"
    )
    max_score: Decimal = Field(gt=0, le=100, max_digits=6, decimal_places=2)
    sort_order: int = Field(default=1, ge=1)
    is_active: bool = True

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value


class GradeBandInput(_StrictRequest):
    min_score: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    max_score: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    grade: str = Field(min_length=1, max_length=10)
    interpretation: str = Field(min_length=1, max_length=100)
    sort_order: int = Field(default=1, ge=1)

    @field_validator("grade", mode="before")
    @classmethod
    def normalize_grade(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("interpretation", mode="before")
    @classmethod
    def normalize_interpretation(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class PerformanceRemarkInput(_StrictRequest):
    min_score: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    max_score: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    remark: str = Field(min_length=1)
    sort_order: int = Field(default=1, ge=1)
    is_active: bool = True

    @field_validator("remark", mode="before")
    @classmethod
    def normalize_remark(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class AssessmentConfigCreateRequest(_StrictRequest):
    name: str = Field(min_length=1, max_length=100)
    class_section: ClassSection | None = None
    session_id: UUID | None = None
    term_id: UUID | None = None
    class_level_id: UUID | None = None
    grading_scale_id: UUID | None = None
    grading_mode: Literal["numerical", "competency"] = "numerical"
    minimum_passing_score: Decimal = Field(
        default=Decimal("40.00"), ge=0, le=100, max_digits=5, decimal_places=2
    )
    show_class_position: bool = True
    is_active: bool = True
    next_resumption_date: date | None = None
    principal_remark_title: str | None = Field(default=None, max_length=100)
    components: list[AssessmentConfigComponentInput] = Field(min_length=1)
    grade_bands: list[GradeBandInput] = Field(min_length=1)
    performance_remarks: list[PerformanceRemarkInput] = Field(default_factory=list)


class AssessmentConfigUpdateRequest(_StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    class_section: ClassSection | None = None
    session_id: UUID | None = None
    term_id: UUID | None = None
    class_level_id: UUID | None = None
    grading_scale_id: UUID | None = None
    grading_mode: Literal["numerical", "competency"] | None = None
    minimum_passing_score: Decimal | None = Field(
        default=None, ge=0, le=100, max_digits=5, decimal_places=2
    )
    show_class_position: bool | None = None
    is_active: bool | None = None
    next_resumption_date: date | None = None
    principal_remark_title: str | None = Field(default=None, max_length=100)
    components: list[AssessmentConfigComponentInput] | None = None
    grade_bands: list[GradeBandInput] | None = None
    performance_remarks: list[PerformanceRemarkInput] | None = None


class AssessmentConfigComponentProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    assessment_config_id: UUID
    name: str
    code: str
    component_type: str
    max_score: Decimal
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class GradeBandProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    grading_scale_id: UUID
    grade: str
    min_score: Decimal
    max_score: Decimal
    remark: str | None
    sort_order: int
    created_at: datetime
    updated_at: datetime


class PerformanceRemarkTemplateProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    assessment_config_id: UUID
    min_score: Decimal
    max_score: Decimal
    remark: str
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AssessmentConfigProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    school_id: UUID
    name: str
    class_section: str | None
    session_id: UUID | None
    term_id: UUID | None
    class_level_id: UUID | None
    grading_scale_id: UUID | None
    grading_mode: str
    minimum_passing_score: Decimal
    max_obtainable_score: Decimal
    show_class_position: bool
    is_active: bool
    next_resumption_date: date | None
    principal_remark_title: str | None
    components: list[AssessmentConfigComponentProfile]
    grade_bands: list[GradeBandProfile]
    performance_remarks: list[PerformanceRemarkTemplateProfile]
    created_at: datetime
    updated_at: datetime


class FormMasterRemarkRequest(_StrictRequest):
    remark: str = Field(min_length=1, max_length=1000)
    reviewed: bool = False
    enrollment_ids: list[UUID] | None = None

    @field_validator("remark", mode="before")
    @classmethod
    def normalize_remark(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("reviewed")
    @classmethod
    def require_review(cls, value: bool) -> bool:
        if not value:
            raise ValueError("The Form Master must confirm review before saving a remark.")
        return value


class PrincipalRemarkRequest(_StrictRequest):
    remark: str = Field(min_length=1, max_length=1000)
    promotion_status: Literal["promoted", "repeated", "graduated", "retained"] | None = None
    enrollment_ids: list[UUID] | None = None

    @field_validator("remark", mode="before")
    @classmethod
    def normalize_remark(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class PromotionDecisionRequest(_StrictRequest):
    promotion_status: Literal["promoted", "repeated", "graduated", "retained"]
    enrollment_ids: list[UUID] | None = None


class StudentTermOutcomeProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    school_id: UUID
    enrollment_id: UUID
    term_id: UUID
    class_arm_id: UUID | None
    session_id: UUID | None
    total_obtained: Decimal
    total_obtainable: Decimal
    percentage: Decimal
    overall_grade: str | None
    overall_grade_remark: str | None
    automatic_remark: str | None
    form_master_remark: str | None
    principal_remark: str | None
    promotion_status: str | None
    next_resumption_date: date | None
    class_position: int | None
    subjects_offered: int
    subjects_passed: int
    subjects_failed: int
    is_published: bool
    created_at: datetime
    updated_at: datetime
