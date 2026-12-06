from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.enums import Gender, StudentStatus


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StudentCreateRequest(_StrictRequest):
    admission_number: str = Field(min_length=1, max_length=50)
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    gender: Gender
    date_of_birth: date | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    admission_date: date | None = None
    status: StudentStatus = StudentStatus.ACTIVE

    @field_validator("admission_number", "first_name", "last_name", mode="before")
    @classmethod
    def normalize_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("middle_name", "phone", "address", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip().lower()
        return normalized or None


class StudentUpdateRequest(_StrictRequest):
    admission_number: str | None = Field(default=None, min_length=1, max_length=50)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    gender: Gender | None = None
    date_of_birth: date | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    admission_date: date | None = None
    status: StudentStatus | None = None

    @field_validator("admission_number", "first_name", "last_name", mode="before")
    @classmethod
    def normalize_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("middle_name", "phone", "address", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip().lower()
        return normalized or None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "StudentUpdateRequest":
        for field_name in (
            "admission_number",
            "first_name",
            "last_name",
            "gender",
            "status",
        ):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class StudentProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_number: str
    first_name: str
    middle_name: str | None
    last_name: str
    gender: Gender
    date_of_birth: date | None
    email: str | None
    phone: str | None
    address: str | None
    photo_path: str | None
    admission_date: date | None
    status: StudentStatus
    has_active_portal_access: bool = False
    created_at: datetime
    updated_at: datetime


class GuardianCreateRequest(_StrictRequest):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    relationship_type: str = Field(min_length=1, max_length=50)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=500)
    occupation: str | None = Field(default=None, max_length=150)
    is_active: bool = True

    @field_validator("first_name", "last_name", "relationship_type", mode="before")
    @classmethod
    def normalize_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("phone", "address", "occupation", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip().lower()
        return normalized or None


class GuardianUpdateRequest(_StrictRequest):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    relationship_type: str | None = Field(default=None, min_length=1, max_length=50)
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr | None = None
    address: str | None = Field(default=None, max_length=500)
    occupation: str | None = Field(default=None, max_length=150)
    is_active: bool | None = None

    @field_validator("first_name", "last_name", "relationship_type", mode="before")
    @classmethod
    def normalize_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("phone", "address", "occupation", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip().lower()
        return normalized or None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "GuardianUpdateRequest":
        for field_name in (
            "first_name",
            "last_name",
            "relationship_type",
            "is_active",
        ):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class GuardianProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    first_name: str
    last_name: str
    relationship_type: str
    phone: str | None
    email: str | None
    address: str | None
    occupation: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StudentGuardianCreateRequest(_StrictRequest):
    guardian_id: UUID
    is_primary: bool = False


class StudentGuardianUpdateRequest(_StrictRequest):
    is_primary: bool | None = None

    @model_validator(mode="after")
    def reject_null_is_primary(self) -> "StudentGuardianUpdateRequest":
        if "is_primary" in self.model_fields_set and self.is_primary is None:
            raise ValueError("is_primary cannot be null.")
        return self


class StudentGuardianProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_id: UUID
    guardian_id: UUID
    is_primary: bool
    guardian: GuardianProfile
    created_at: datetime
    updated_at: datetime
