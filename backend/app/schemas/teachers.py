from datetime import date, datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    computed_field,
    field_validator,
    model_validator,
)

from app.models.enums import Gender


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TeacherCreateRequest(_StrictRequest):
    user_id: UUID | None = None
    staff_number: str = Field(min_length=1, max_length=50)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    gender: Gender
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=500)
    qualification: str | None = Field(default=None, max_length=200)
    employment_date: date | None = None
    is_active: bool = True

    @field_validator("staff_number", "first_name", "last_name", mode="before")
    @classmethod
    def normalize_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("phone", "address", "qualification", mode="before")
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


class TeacherUpdateRequest(_StrictRequest):
    user_id: UUID | None = None
    staff_number: str | None = Field(default=None, min_length=1, max_length=50)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    gender: Gender | None = None
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=500)
    qualification: str | None = Field(default=None, max_length=200)
    employment_date: date | None = None
    is_active: bool | None = None

    @field_validator("staff_number", "first_name", "last_name", mode="before")
    @classmethod
    def normalize_required_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("phone", "address", "qualification", mode="before")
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
    def reject_null_required_fields(self) -> "TeacherUpdateRequest":
        for field_name in ("staff_number", "first_name", "last_name", "gender", "is_active"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class TeacherAccountProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str
    is_active: bool
    last_login_at: datetime | None


class TeacherProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID | None
    staff_number: str
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    gender: Gender
    date_of_birth: date | None
    address: str | None
    qualification: str | None
    employment_date: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    user: TeacherAccountProfile | None = Field(default=None, exclude=True)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def linked_account(self) -> TeacherAccountProfile | None:
        return self.user


class TeacherAccountProvisionRequest(_StrictRequest):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value
