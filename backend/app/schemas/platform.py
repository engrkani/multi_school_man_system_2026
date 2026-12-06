from datetime import datetime
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

from app.models.enums import RoleScope, SchoolStatus, SchoolType


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SchoolCreateRequest(_StrictRequest):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(
        min_length=2,
        max_length=20,
        pattern=r"^[A-Z0-9][A-Z0-9_-]*$",
    )
    motto: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=500)
    state: str | None = Field(default=None, max_length=100)
    lga: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    principal_name: str | None = Field(default=None, max_length=200)
    school_type: SchoolType = SchoolType.COMBINED_SECONDARY

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator(
        "motto",
        "address",
        "state",
        "lga",
        "phone",
        "principal_name",
        mode="before",
    )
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


class SchoolUpdateRequest(_StrictRequest):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    motto: str | None = Field(default=None, max_length=255)
    address: str | None = Field(default=None, max_length=500)
    state: str | None = Field(default=None, max_length=100)
    lga: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    principal_name: str | None = Field(default=None, max_length=200)
    school_type: SchoolType | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator(
        "motto",
        "address",
        "state",
        "lga",
        "phone",
        "principal_name",
        mode="before",
    )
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
    def reject_null_required_fields(self) -> "SchoolUpdateRequest":
        for field_name in ("name", "school_type"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class InitialSchoolAdminCreate(_StrictRequest):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def normalize_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("phone", mode="before")
    @classmethod
    def normalize_phone(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None


class PlatformSchoolProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    motto: str | None
    address: str | None
    state: str | None
    lga: str | None
    email: str | None
    phone: str | None
    logo_path: str | None
    principal_name: str | None
    school_type: SchoolType
    status: SchoolStatus
    created_at: datetime
    updated_at: datetime


class PlatformSchoolSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str


class PlatformRoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    scope: RoleScope


class PlatformUserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    first_name: str
    last_name: str
    full_name: str
    is_active: bool
    must_change_password: bool = False
    last_login_at: datetime | None
    role: PlatformRoleSummary
    school: PlatformSchoolSummary | None


class UserPasswordResetRequest(_StrictRequest):
    temporary_password: SecretStr = Field(min_length=12, max_length=128)
    confirm_temporary_password: SecretStr = Field(min_length=12, max_length=128)

    @model_validator(mode="after")
    def passwords_match(self) -> "UserPasswordResetRequest":
        if (
            self.temporary_password.get_secret_value()
            != self.confirm_temporary_password.get_secret_value()
        ):
            raise ValueError("Temporary password and confirmation do not match.")
        return self
