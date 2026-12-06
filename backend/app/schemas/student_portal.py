from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StudentPortalLoginRequest(_StrictRequest):
    school_code: str = Field(min_length=1, max_length=20)
    admission_number: str = Field(min_length=1, max_length=50)
    access_id: str = Field(min_length=8, max_length=128)

    @field_validator("school_code", mode="before")
    @classmethod
    def normalize_school_code(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("admission_number", "access_id", mode="before")
    @classmethod
    def normalize_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class StudentPortalSchoolProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str


class StudentPortalStudentProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    admission_number: str
    first_name: str
    middle_name: str | None
    last_name: str
    full_name: str


class StudentPortalSessionResponse(BaseModel):
    student: StudentPortalStudentProfile
    school: StudentPortalSchoolProfile
    expires_at: datetime


class StudentPortalResultItem(BaseModel):
    enrollment_id: UUID
    term_id: UUID
    academic_session: str
    term_name: str
    class_name: str
    subject_count: int
    published_at: datetime | None = None


class StudentPortalAccessStatus(BaseModel):
    has_active_access: bool
    issued_at: datetime | None = None
    can_reprint: bool = False


class StudentPortalIssueResponse(BaseModel):
    student_id: UUID
    access_id: str
    issued_at: datetime


class StudentPortalBulkIssueRequest(_StrictRequest):
    session_id: UUID
    class_arm_id: UUID


class StudentPortalIssuedSlip(BaseModel):
    student_id: UUID
    student_name: str
    admission_number: str
    class_name: str
    access_id: str
    school_name: str
    school_code: str
    portal_url: str
    issued_at: datetime


class StudentPortalBulkIssueResponse(BaseModel):
    issued_count: int
    skipped_active_count: int
    failed_count: int
    failures: list[str]
    slips: list[StudentPortalIssuedSlip]


class StudentPortalReprintUnavailable(BaseModel):
    admission_number: str
    reason: str


class StudentPortalBulkReprintResponse(BaseModel):
    slips: list[StudentPortalIssuedSlip]
    unavailable: list[StudentPortalReprintUnavailable]
