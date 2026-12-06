import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.enums import FeeStatus, PaymentMethod, enum_type
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.academic import AcademicSession, AcademicTerm, ClassLevel
    from app.models.enrollment import Enrollment
    from app.models.identity import User


class FeeCategory(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "fee_categories"
    __table_args__ = (
        UniqueConstraint("id", "school_id", name="uq_fee_categories_id_school_id"),
        UniqueConstraint("school_id", "code", name="uq_fee_categories_school_code"),
        CheckConstraint("length(trim(name)) >= 1", name="name_not_blank"),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    fee_structures: Mapped[list["FeeStructure"]] = relationship(
        back_populates="category",
        foreign_keys="FeeStructure.category_id",
    )


class FeeStructure(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "fee_structures"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "school_id"],
            ["academic_sessions.id", "academic_sessions.school_id"],
            name="fk_fee_structures_session_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["term_id", "school_id"],
            ["academic_terms.id", "academic_terms.school_id"],
            name="fk_fee_structures_term_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["class_level_id", "school_id"],
            ["class_levels.id", "class_levels.school_id"],
            name="fk_fee_structures_class_level_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["category_id", "school_id"],
            ["fee_categories.id", "fee_categories.school_id"],
            name="fk_fee_structures_category_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_fee_structures_id_school_id"),
        UniqueConstraint(
            "school_id",
            "session_id",
            "term_id",
            "class_level_id",
            "category_id",
            name="uq_fee_structures_school_period_level_category",
        ),
        CheckConstraint("amount >= 0", name="amount_non_negative"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    term_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    class_level_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    due_date: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str | None] = mapped_column(String(500))

    session: Mapped["AcademicSession"] = relationship(
        back_populates="fee_structures",
        foreign_keys=[session_id],
    )
    term: Mapped["AcademicTerm"] = relationship(
        back_populates="fee_structures",
        foreign_keys=[term_id],
    )
    class_level: Mapped["ClassLevel"] = relationship(
        back_populates="fee_structures",
        foreign_keys=[class_level_id],
    )
    category: Mapped[FeeCategory] = relationship(
        back_populates="fee_structures",
        foreign_keys=[category_id],
    )
    student_fees: Mapped[list["StudentFee"]] = relationship(
        back_populates="fee_structure",
        foreign_keys="StudentFee.fee_structure_id",
    )


class StudentFee(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "student_fees"
    __table_args__ = (
        ForeignKeyConstraint(
            ["enrollment_id", "school_id"],
            ["enrollments.id", "enrollments.school_id"],
            name="fk_student_fees_enrollment_school",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["fee_structure_id", "school_id"],
            ["fee_structures.id", "fee_structures.school_id"],
            name="fk_student_fees_fee_structure_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_student_fees_id_school_id"),
        UniqueConstraint(
            "school_id",
            "enrollment_id",
            "fee_structure_id",
            name="uq_student_fees_school_enrollment_structure",
        ),
        CheckConstraint("amount_due >= 0", name="amount_due_non_negative"),
        CheckConstraint("amount_paid >= 0", name="amount_paid_non_negative"),
        CheckConstraint("amount_paid <= amount_due", name="amount_paid_not_above_due"),
        Index("ix_student_fees_school_status", "school_id", "status"),
    )

    enrollment_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    fee_structure_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    amount_due: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    status: Mapped[FeeStatus] = mapped_column(
        enum_type(FeeStatus, "fee_status"),
        nullable=False,
        default=FeeStatus.PENDING,
    )

    enrollment: Mapped["Enrollment"] = relationship(
        back_populates="student_fees",
        foreign_keys=[enrollment_id],
    )
    fee_structure: Mapped[FeeStructure] = relationship(
        back_populates="student_fees",
        foreign_keys=[fee_structure_id],
    )
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="student_fee",
        foreign_keys="Payment.student_fee_id",
    )


class Payment(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["student_fee_id", "school_id"],
            ["student_fees.id", "student_fees.school_id"],
            name="fk_payments_student_fee_school",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "school_id", name="uq_payments_id_school_id"),
        UniqueConstraint("school_id", "reference", name="uq_payments_school_reference"),
        UniqueConstraint(
            "school_id",
            "receipt_number",
            name="uq_payments_school_receipt_number",
        ),
        CheckConstraint("amount > 0", name="amount_positive"),
        Index("ix_payments_school_paid_on", "school_id", "paid_on"),
    )

    student_fee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    method: Mapped[PaymentMethod] = mapped_column(
        enum_type(PaymentMethod, "payment_method"),
        nullable=False,
    )
    reference: Mapped[str] = mapped_column(String(100), nullable=False)
    receipt_number: Mapped[str] = mapped_column(String(100), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    received_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(String(500))

    student_fee: Mapped[StudentFee] = relationship(
        back_populates="payments",
        foreign_keys=[student_fee_id],
    )
    received_by: Mapped["User | None"] = relationship(foreign_keys=[received_by_id])
