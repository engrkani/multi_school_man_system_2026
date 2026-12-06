from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SchoolSettingsProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    result_pass_mark: Decimal
    show_class_position: bool
    show_subject_position: bool
    show_attendance: bool
    principal_signature_path: str | None
    school_stamp_path: str | None
    logo_path: str | None
    logo_url: str | None
    report_card_footer_note: str | None


class SchoolSettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    result_pass_mark: Decimal | None = Field(
        default=None,
        ge=0,
        le=100,
        max_digits=5,
        decimal_places=2,
    )
    show_class_position: bool | None = None
    show_subject_position: bool | None = None
    show_attendance: bool | None = None
    report_card_footer_note: str | None = Field(default=None, max_length=2000)

    @field_validator("report_card_footer_note", mode="before")
    @classmethod
    def normalize_footer_note(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "SchoolSettingsUpdateRequest":
        for field_name in (
            "result_pass_mark",
            "show_class_position",
            "show_subject_position",
            "show_attendance",
        ):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self
