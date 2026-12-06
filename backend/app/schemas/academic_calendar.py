from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import TermName


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AcademicSessionCreateRequest(_StrictRequest):
    name: str = Field(min_length=1, max_length=20)
    start_date: date
    end_date: date

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_dates(self) -> "AcademicSessionCreateRequest":
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date.")
        return self


class AcademicSessionUpdateRequest(_StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=20)
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def reject_null_fields(self) -> "AcademicSessionUpdateRequest":
        for field_name in ("name", "start_date", "end_date"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class AcademicTermCreateRequest(_StrictRequest):
    name: TermName
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def validate_dates(self) -> "AcademicTermCreateRequest":
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date.")
        return self


class AcademicTermUpdateRequest(_StrictRequest):
    name: TermName | None = None
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="after")
    def reject_null_fields(self) -> "AcademicTermUpdateRequest":
        for field_name in ("name", "start_date", "end_date"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class AcademicSessionProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    start_date: date
    end_date: date
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AcademicTermProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    name: TermName
    start_date: date
    end_date: date
    is_active: bool
    created_at: datetime
    updated_at: datetime
