from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import Gender, StudentStatus


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StudentBulkImportRowError(BaseModel):
    row_number: int
    admission_number: str | None = None
    errors: list[str]


class StudentBulkImportRow(BaseModel):
    row_number: int
    admission_number: str
    first_name: str
    last_name: str
    gender: Gender
    status: StudentStatus


class StudentBulkImportPreviewResponse(BaseModel):
    destination_class: str
    destination_session: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    errors: list[StudentBulkImportRowError]
    rows: list[StudentBulkImportRow]


class StudentBulkImportResponse(BaseModel):
    created_count: int
    destination_class: str
    destination_session: str


class StudentBulkImportRequestFields(_StrictRequest):
    session_id: UUID
    class_arm_id: UUID
