from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

from app.models.enums import ClassSection, FeeStatus, PaymentMethod, TermName


class _StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _normalize_text(value: object) -> object:
    if not isinstance(value, str):
        return value
    normalized = value.strip()
    return normalized or None


class FeeCategoryCreateRequest(_StrictRequest):
    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=1, max_length=30)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        return _normalize_text(value)


class FeeCategoryUpdateRequest(_StrictRequest):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    code: str | None = Field(default=None, min_length=1, max_length=30)
    description: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def trim_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        return _normalize_text(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "FeeCategoryUpdateRequest":
        for field_name in ("name", "code", "is_active"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class FeeStructureCreateRequest(_StrictRequest):
    session_id: UUID
    term_id: UUID
    class_level_id: UUID
    category_id: UUID
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    is_mandatory: bool = True
    due_date: date | None = None
    description: str | None = Field(default=None, max_length=500)

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        return _normalize_text(value)


class FeeStructureUpdateRequest(_StrictRequest):
    amount: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    is_mandatory: bool | None = None
    due_date: date | None = None
    description: str | None = Field(default=None, max_length=500)

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: object) -> object:
        return _normalize_text(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "FeeStructureUpdateRequest":
        for field_name in ("amount", "is_mandatory"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class StudentFeeCreateRequest(_StrictRequest):
    enrollment_id: UUID
    fee_structure_id: UUID
    amount_due: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)

    @model_validator(mode="after")
    def reject_null_amount_due(self) -> "StudentFeeCreateRequest":
        if "amount_due" in self.model_fields_set and self.amount_due is None:
            raise ValueError("amount_due cannot be null.")
        return self


class StudentFeeUpdateRequest(_StrictRequest):
    amount_due: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    status: FeeStatus | None = None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "StudentFeeUpdateRequest":
        for field_name in ("amount_due", "status"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class PaymentCreateRequest(_StrictRequest):
    student_fee_id: UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    method: PaymentMethod
    reference: str = Field(min_length=1, max_length=100)
    receipt_number: str = Field(min_length=1, max_length=100)
    paid_on: date
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("reference")
    @classmethod
    def trim_reference(cls, value: str) -> str:
        return value.strip()

    @field_validator("receipt_number")
    @classmethod
    def normalize_receipt_number(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("notes", mode="before")
    @classmethod
    def normalize_notes(cls, value: object) -> object:
        return _normalize_text(value)


class FeeCategoryProfile(_Profile):
    id: UUID
    school_id: UUID
    name: str
    code: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AcademicSessionSummary(_Profile):
    id: UUID
    name: str
    start_date: date
    end_date: date


class AcademicTermSummary(_Profile):
    id: UUID
    name: TermName
    start_date: date
    end_date: date


class ClassLevelSummary(_Profile):
    id: UUID
    name: str
    code: str
    section: ClassSection


class FeeStructureProfile(_Profile):
    id: UUID
    school_id: UUID
    session_id: UUID
    term_id: UUID
    class_level_id: UUID
    category_id: UUID
    amount: Decimal
    is_mandatory: bool
    due_date: date | None
    description: str | None
    session: AcademicSessionSummary
    term: AcademicTermSummary
    class_level: ClassLevelSummary
    category: FeeCategoryProfile
    created_at: datetime
    updated_at: datetime


class FeeStudentSummary(_Profile):
    id: UUID
    admission_number: str
    first_name: str
    last_name: str


class FeeEnrollmentSummary(_Profile):
    id: UUID
    student: FeeStudentSummary
    session_id: UUID
    class_arm_id: UUID


class StudentFeeProfile(_Profile):
    id: UUID
    school_id: UUID
    enrollment_id: UUID
    fee_structure_id: UUID
    amount_due: Decimal
    amount_paid: Decimal
    status: FeeStatus
    enrollment: FeeEnrollmentSummary
    fee_structure: FeeStructureProfile
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def balance(self) -> Decimal:
        if self.status == FeeStatus.WAIVED:
            return Decimal("0.00")
        return self.amount_due - self.amount_paid


class StudentFeeSummary(_Profile):
    id: UUID
    enrollment_id: UUID
    fee_structure_id: UUID
    amount_due: Decimal
    amount_paid: Decimal
    status: FeeStatus

    @computed_field
    @property
    def balance(self) -> Decimal:
        if self.status == FeeStatus.WAIVED:
            return Decimal("0.00")
        return self.amount_due - self.amount_paid


class ReceivedBySummary(_Profile):
    id: UUID
    first_name: str
    last_name: str


class PaymentProfile(_Profile):
    id: UUID
    school_id: UUID
    student_fee_id: UUID
    amount: Decimal
    method: PaymentMethod
    reference: str
    receipt_number: str
    paid_on: date
    notes: str | None
    received_by_id: UUID | None
    received_by: ReceivedBySummary | None
    student_fee: StudentFeeSummary
    created_at: datetime
    updated_at: datetime


class FeeSummaryProfile(BaseModel):
    student_fee_count: int
    total_due: Decimal
    total_paid: Decimal
    total_balance: Decimal
    pending: int
    partial: int
    paid: int
    waived: int


class FeeAllocationProfile(BaseModel):
    fee_structure_id: UUID
    created_count: int
    skipped_count: int
    created: list[StudentFeeProfile]
