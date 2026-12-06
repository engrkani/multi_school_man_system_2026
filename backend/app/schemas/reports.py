from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import ReportType


class GeneratedReportProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    school_id: UUID
    report_type: ReportType
    term_id: UUID
    enrollment_id: UUID | None
    class_arm_id: UUID | None
    generated_by_id: UUID
    filename: str
    student_count: int
    pass_mark: str | None
    show_class_position: bool
    show_subject_position: bool
    show_attendance: bool
    footer_note: str | None
    created_at: datetime
