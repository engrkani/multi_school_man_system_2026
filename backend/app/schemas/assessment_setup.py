from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import AssessmentType

CODE_PATTERN = r"^[A-Z0-9][A-Z0-9_-]*$"


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AssessmentComponentCreateRequest(_StrictRequest):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=30, pattern=CODE_PATTERN)
    component_type: AssessmentType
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


class AssessmentComponentUpdateRequest(_StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(
        default=None,
        min_length=1,
        max_length=30,
        pattern=CODE_PATTERN,
    )
    component_type: AssessmentType | None = None
    max_score: Decimal | None = Field(
        default=None,
        gt=0,
        le=100,
        max_digits=6,
        decimal_places=2,
    )
    sort_order: int | None = Field(default=None, ge=1)
    is_active: bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "AssessmentComponentUpdateRequest":
        for field_name in (
            "name",
            "code",
            "component_type",
            "max_score",
            "sort_order",
            "is_active",
        ):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class AssessmentComponentProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    component_type: AssessmentType
    max_score: Decimal
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class GradingScaleCreateRequest(_StrictRequest):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    is_default: bool = False

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None


class GradingScaleUpdateRequest(_StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    is_default: bool | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "GradingScaleUpdateRequest":
        for field_name in ("name", "is_default"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class GradeBandCreateRequest(_StrictRequest):
    grade: str = Field(min_length=1, max_length=10)
    min_score: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    max_score: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    remark: str | None = Field(default=None, max_length=100)
    sort_order: int = Field(default=1, ge=1)

    @field_validator("grade", mode="before")
    @classmethod
    def normalize_grade(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("remark", mode="before")
    @classmethod
    def normalize_remark(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def validate_range(self) -> "GradeBandCreateRequest":
        if self.max_score < self.min_score:
            raise ValueError("max_score cannot be less than min_score.")
        return self


class GradeBandUpdateRequest(_StrictRequest):
    grade: str | None = Field(default=None, min_length=1, max_length=10)
    min_score: Decimal | None = Field(
        default=None,
        ge=0,
        le=100,
        max_digits=5,
        decimal_places=2,
    )
    max_score: Decimal | None = Field(
        default=None,
        ge=0,
        le=100,
        max_digits=5,
        decimal_places=2,
    )
    remark: str | None = Field(default=None, max_length=100)
    sort_order: int | None = Field(default=None, ge=1)

    @field_validator("grade", mode="before")
    @classmethod
    def normalize_grade(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("remark", mode="before")
    @classmethod
    def normalize_remark(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "GradeBandUpdateRequest":
        for field_name in ("grade", "min_score", "max_score", "sort_order"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        if (
            self.min_score is not None
            and self.max_score is not None
            and self.max_score < self.min_score
        ):
            raise ValueError("max_score cannot be less than min_score.")
        return self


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


class GradingScaleProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    is_default: bool
    bands: list[GradeBandProfile]
    created_at: datetime
    updated_at: datetime

    @field_validator("bands")
    @classmethod
    def sort_bands(cls, value: list[GradeBandProfile]) -> list[GradeBandProfile]:
        return sorted(value, key=lambda band: (band.sort_order, -band.min_score, band.grade))
