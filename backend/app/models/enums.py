from enum import StrEnum

from sqlalchemy import Enum


class SchoolStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class SchoolType(StrEnum):
    JUNIOR_SECONDARY = "junior_secondary"
    SENIOR_SECONDARY = "senior_secondary"
    COMBINED_SECONDARY = "combined_secondary"


class RoleScope(StrEnum):
    PLATFORM = "platform"
    SCHOOL = "school"


class RoleCode(StrEnum):
    PLATFORM_SUPER_ADMIN = "platform_super_admin"
    SCHOOL_ADMIN = "school_admin"
    TEACHER = "teacher"
    ACCOUNTANT = "accountant"
    PRINCIPAL = "principal"
    STUDENT = "student"
    PARENT = "parent"


class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class ClassSection(StrEnum):
    NURSERY = "nursery"
    PRIMARY = "primary"
    JUNIOR_SECONDARY = "junior_secondary"
    SENIOR_SECONDARY = "senior_secondary"


class TermName(StrEnum):
    FIRST = "first"
    SECOND = "second"
    THIRD = "third"


class EnrollmentStatus(StrEnum):
    ACTIVE = "active"
    PROMOTED = "promoted"
    REPEATED = "repeated"
    TRANSFERRED = "transferred"
    GRADUATED = "graduated"
    WITHDRAWN = "withdrawn"


class StudentStatus(StrEnum):
    ACTIVE = "active"
    GRADUATED = "graduated"
    TRANSFERRED = "transferred"
    WITHDRAWN = "withdrawn"
    SUSPENDED = "suspended"


class AssessmentType(StrEnum):
    CONTINUOUS_ASSESSMENT = "continuous_assessment"
    EXAMINATION = "examination"


class ResultStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    VERIFIED = "verified"
    APPROVED = "approved"
    PUBLISHED = "published"


class ReportType(StrEnum):
    STUDENT = "student"
    CLASS = "class"


class AttendanceStatus(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"
    LATE = "late"
    EXCUSED = "excused"


class FeeStatus(StrEnum):
    PENDING = "pending"
    PARTIAL = "partial"
    PAID = "paid"
    WAIVED = "waived"


class PaymentMethod(StrEnum):
    CASH = "cash"
    BANK_TRANSFER = "bank_transfer"
    CARD = "card"
    MOBILE_MONEY = "mobile_money"
    CHEQUE = "cheque"
    OTHER = "other"


class SubscriptionProvisioningState(StrEnum):
    NOT_CONFIGURED = "not_configured"
    PENDING_ACTIVATION = "pending_activation"
    CONFIGURED = "configured"


def enum_type(enum_class: type[StrEnum], name: str, length: int = 32) -> Enum:
    """Create a portable, value-backed enum column type."""

    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        length=length,
        create_constraint=True,
        validate_strings=True,
        values_callable=lambda cls: [item.value for item in cls],
    )
