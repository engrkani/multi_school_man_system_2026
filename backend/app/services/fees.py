from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.academic import AcademicSession, AcademicTerm, ClassArm, ClassLevel
from app.models.enrollment import Enrollment
from app.models.enums import EnrollmentStatus, FeeStatus, PaymentMethod
from app.models.finance import FeeCategory, FeeStructure, Payment, StudentFee
from app.models.identity import User
from app.models.school import School
from app.schemas.fees import (
    FeeCategoryCreateRequest,
    FeeCategoryUpdateRequest,
    FeeStructureCreateRequest,
    FeeStructureUpdateRequest,
    PaymentCreateRequest,
    StudentFeeCreateRequest,
    StudentFeeUpdateRequest,
)
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select

_FEE_STRUCTURE_OPTIONS = (
    selectinload(FeeStructure.session),
    selectinload(FeeStructure.term),
    selectinload(FeeStructure.class_level),
    selectinload(FeeStructure.category),
)

_STUDENT_FEE_OPTIONS = (
    selectinload(StudentFee.enrollment).selectinload(Enrollment.student),
    selectinload(StudentFee.fee_structure).options(*_FEE_STRUCTURE_OPTIONS),
)

_PAYMENT_OPTIONS = (selectinload(Payment.received_by),)


class FeeError(Exception):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Fee operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class FeeNotFoundError(FeeError):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "Fee record not found."


class DuplicateFeeCategoryCodeError(FeeError):
    default_detail = "A fee category with this code already exists."


class DuplicateFeeStructureError(FeeError):
    default_detail = "A fee structure already exists for this session, term, level, and category."


class DuplicateStudentFeeError(FeeError):
    default_detail = "This enrollment already has a fee for the selected structure."


class DuplicatePaymentError(FeeError):
    default_detail = "The payment reference or receipt number is already in use."


class InvalidFeeContextError(FeeError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_detail = "The fee targets are not compatible."


class InvalidPaymentError(FeeError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    default_detail = "The payment cannot be applied."


class WaivedFeePaymentError(FeeError):
    default_detail = "Payments cannot be recorded against a waived fee."


def list_categories(db: Session, context: TenantContext) -> list[FeeCategory]:
    return list(
        db.scalars(
            scoped_select(FeeCategory, context).order_by(FeeCategory.code, FeeCategory.name)
        ).all()
    )


def get_category(db: Session, context: TenantContext, category_id: UUID) -> FeeCategory:
    return get_tenant_record(db, FeeCategory, category_id, context)


def create_category(
    db: Session,
    context: TenantContext,
    payload: FeeCategoryCreateRequest,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> FeeCategory:
    if _category_code_exists(db, context, payload.code):
        raise DuplicateFeeCategoryCodeError
    category = FeeCategory(
        school_id=context.school_id,
        name=payload.name,
        code=payload.code,
        description=payload.description,
        is_active=True,
    )
    db.add(category)
    write_audit(
        db,
        actor=actor,
        school_id=context.school_id,
        action="school.fee_category_created",
        entity_type="fee_category",
        entity_id=str(category.id),
        details={"code": category.code},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateFeeCategoryCodeError from None
    db.refresh(category)
    return category


def update_category(
    db: Session,
    category_id: UUID,
    payload: FeeCategoryUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> FeeCategory:
    category = get_category(db, context, category_id)
    changes = payload.model_dump(exclude_unset=True)
    if (
        "code" in changes
        and changes["code"] != category.code
        and _category_code_exists(db, context, changes["code"], exclude_id=category.id)
    ):
        raise DuplicateFeeCategoryCodeError
    changed_fields = _apply_changes(category, changes, ("name", "code", "description", "is_active"))
    if changed_fields:
        write_audit(
            db,
            actor=actor,
            school_id=context.school_id,
            action="school.fee_category_updated",
            entity_type="fee_category",
            entity_id=str(category.id),
            details={"changed_fields": sorted(changed_fields)},
            metadata=metadata,
        )
        try:
            _commit(db)
        except IntegrityError:
            raise DuplicateFeeCategoryCodeError from None
        db.refresh(category)
    return category


def list_structures(
    db: Session,
    context: TenantContext,
    *,
    session_id: UUID | None = None,
    term_id: UUID | None = None,
    class_level_id: UUID | None = None,
    category_id: UUID | None = None,
) -> list[FeeStructure]:
    statement = (
        scoped_select(FeeStructure, context)
        .options(*_FEE_STRUCTURE_OPTIONS)
        .join(FeeCategory, FeeStructure.category_id == FeeCategory.id)
        .order_by(FeeStructure.created_at.desc(), FeeCategory.code)
    )
    if session_id is not None:
        statement = statement.where(FeeStructure.session_id == session_id)
    if term_id is not None:
        statement = statement.where(FeeStructure.term_id == term_id)
    if class_level_id is not None:
        statement = statement.where(FeeStructure.class_level_id == class_level_id)
    if category_id is not None:
        statement = statement.where(FeeStructure.category_id == category_id)
    return list(db.scalars(statement).all())


def get_structure(db: Session, context: TenantContext, structure_id: UUID) -> FeeStructure:
    structure = db.scalar(
        scoped_select(FeeStructure, context)
        .options(*_FEE_STRUCTURE_OPTIONS)
        .where(FeeStructure.id == structure_id)
    )
    if structure is None:
        raise FeeNotFoundError("Fee structure not found.")
    return structure


def create_structure(
    db: Session,
    context: TenantContext,
    payload: FeeStructureCreateRequest,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> FeeStructure:
    session = get_tenant_record(db, AcademicSession, payload.session_id, context)
    term = get_tenant_record(db, AcademicTerm, payload.term_id, context)
    class_level = get_tenant_record(db, ClassLevel, payload.class_level_id, context)
    category = get_tenant_record(db, FeeCategory, payload.category_id, context)
    _validate_structure_targets(session, term, class_level, category, payload.due_date)
    if _structure_exists(
        db,
        context,
        session.id,
        term.id,
        class_level.id,
        category.id,
    ):
        raise DuplicateFeeStructureError

    structure = FeeStructure(
        school_id=context.school_id,
        session_id=session.id,
        term_id=term.id,
        class_level_id=class_level.id,
        category_id=category.id,
        amount=_money(payload.amount),
        is_mandatory=payload.is_mandatory,
        due_date=payload.due_date,
        description=payload.description,
    )
    db.add(structure)
    write_audit(
        db,
        actor=actor,
        school_id=context.school_id,
        action="school.fee_structure_created",
        entity_type="fee_structure",
        entity_id=str(structure.id),
        details={
            "session_id": str(session.id),
            "term_id": str(term.id),
            "class_level_id": str(class_level.id),
            "category_id": str(category.id),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateFeeStructureError from None
    return get_structure(db, context, structure.id)


def update_structure(
    db: Session,
    structure_id: UUID,
    payload: FeeStructureUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> FeeStructure:
    structure = get_structure(db, context, structure_id)
    changes = payload.model_dump(exclude_unset=True)
    if "amount" in changes:
        changes["amount"] = _money(changes["amount"])
    if (
        "due_date" in changes
        and changes["due_date"] is not None
        and not (structure.term.start_date <= changes["due_date"] <= structure.term.end_date)
    ):
        raise InvalidFeeContextError("The due date must fall inside the term.")
    changed_fields = _apply_changes(
        structure,
        changes,
        ("amount", "is_mandatory", "due_date", "description"),
    )
    if changed_fields:
        write_audit(
            db,
            actor=actor,
            school_id=context.school_id,
            action="school.fee_structure_updated",
            entity_type="fee_structure",
            entity_id=str(structure.id),
            details={"changed_fields": sorted(changed_fields)},
            metadata=metadata,
        )
        _commit(db)
        db.refresh(structure)
    return structure


def allocate_structure(
    db: Session,
    structure_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> tuple[FeeStructure, list[StudentFee], int]:
    structure = get_structure(db, context, structure_id)
    enrollments = list(
        db.scalars(
            scoped_select(Enrollment, context)
            .options(selectinload(Enrollment.student))
            .join(ClassArm, Enrollment.class_arm_id == ClassArm.id)
            .where(
                Enrollment.session_id == structure.session_id,
                Enrollment.status == EnrollmentStatus.ACTIVE.value,
                ClassArm.class_level_id == structure.class_level_id,
            )
            .order_by(Enrollment.id)
        ).all()
    )
    existing_ids = set(
        db.scalars(
            select(StudentFee.enrollment_id).where(
                StudentFee.school_id == context.school_id,
                StudentFee.fee_structure_id == structure.id,
            )
        ).all()
    )
    created_fees: list[StudentFee] = []
    skipped_count = 0
    for enrollment in enrollments:
        if enrollment.id in existing_ids:
            skipped_count += 1
            continue
        fee = StudentFee(
            school_id=context.school_id,
            enrollment_id=enrollment.id,
            fee_structure_id=structure.id,
            amount_due=structure.amount,
            amount_paid=Decimal("0.00"),
            status=FeeStatus.PENDING,
        )
        db.add(fee)
        created_fees.append(fee)
    db.flush()
    created_ids = [fee.id for fee in created_fees]
    write_audit(
        db,
        actor=actor,
        school_id=context.school_id,
        action="school.fees_allocated",
        entity_type="fee_structure",
        entity_id=str(structure.id),
        details={"created_count": len(created_ids), "skipped_count": skipped_count},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateStudentFeeError from None
    created = [_get_student_fee_record(db, context, fee_id) for fee_id in created_ids]
    return structure, created, skipped_count


def list_student_fees(
    db: Session,
    context: TenantContext,
    *,
    enrollment_id: UUID | None = None,
    fee_structure_id: UUID | None = None,
    status: FeeStatus | None = None,
    class_arm_id: UUID | None = None,
    term_id: UUID | None = None,
    session_id: UUID | None = None,
) -> list[StudentFee]:
    statement = (
        scoped_select(StudentFee, context)
        .options(*_STUDENT_FEE_OPTIONS)
        .join(Enrollment, StudentFee.enrollment_id == Enrollment.id)
        .join(FeeStructure, StudentFee.fee_structure_id == FeeStructure.id)
        .order_by(StudentFee.created_at.desc(), StudentFee.id)
    )
    if enrollment_id is not None:
        statement = statement.where(StudentFee.enrollment_id == enrollment_id)
    if fee_structure_id is not None:
        statement = statement.where(StudentFee.fee_structure_id == fee_structure_id)
    if status is not None:
        statement = statement.where(StudentFee.status == status.value)
    if class_arm_id is not None:
        statement = statement.where(Enrollment.class_arm_id == class_arm_id)
    if term_id is not None:
        statement = statement.where(FeeStructure.term_id == term_id)
    if session_id is not None:
        statement = statement.where(FeeStructure.session_id == session_id)
    return list(db.scalars(statement).all())


def get_student_fee(db: Session, context: TenantContext, student_fee_id: UUID) -> StudentFee:
    return _get_student_fee_record(db, context, student_fee_id)


def create_student_fee(
    db: Session,
    context: TenantContext,
    payload: StudentFeeCreateRequest,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> StudentFee:
    enrollment = get_tenant_record(db, Enrollment, payload.enrollment_id, context)
    structure = get_structure(db, context, payload.fee_structure_id)
    _validate_student_fee_targets(enrollment, structure)
    if _student_fee_exists(db, context, enrollment.id, structure.id):
        raise DuplicateStudentFeeError
    amount_due = structure.amount if payload.amount_due is None else _money(payload.amount_due)
    fee = StudentFee(
        school_id=context.school_id,
        enrollment_id=enrollment.id,
        fee_structure_id=structure.id,
        amount_due=amount_due,
        amount_paid=Decimal("0.00"),
        status=FeeStatus.PENDING,
    )
    db.add(fee)
    write_audit(
        db,
        actor=actor,
        school_id=context.school_id,
        action="school.student_fee_created",
        entity_type="student_fee",
        entity_id=str(fee.id),
        details={
            "enrollment_id": str(enrollment.id),
            "fee_structure_id": str(structure.id),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateStudentFeeError from None
    return _get_student_fee_record(db, context, fee.id)


def update_student_fee(
    db: Session,
    student_fee_id: UUID,
    payload: StudentFeeUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> StudentFee:
    fee = _get_student_fee_record(db, context, student_fee_id)
    changes = payload.model_dump(exclude_unset=True)
    if "amount_due" in changes:
        changes["amount_due"] = _money(changes["amount_due"])
        if changes["amount_due"] < fee.amount_paid:
            raise InvalidFeeContextError("amount_due cannot be lower than amount_paid.")
    if "status" in changes and changes["status"] not in (
        FeeStatus.PENDING,
        FeeStatus.WAIVED,
    ):
        raise InvalidFeeContextError("Only pending and waived can be set manually.")
    changed_fields = _apply_changes(fee, changes, ("amount_due", "status"))
    if "amount_due" in changed_fields and "status" not in changed_fields:
        fee.status = _derived_status(fee)
        changed_fields.append("status")
    if changed_fields:
        write_audit(
            db,
            actor=actor,
            school_id=context.school_id,
            action="school.student_fee_updated",
            entity_type="student_fee",
            entity_id=str(fee.id),
            details={"changed_fields": sorted(set(changed_fields))},
            metadata=metadata,
        )
        _commit(db)
        db.refresh(fee)
    return fee


def summarize_fees(
    db: Session,
    context: TenantContext,
    *,
    enrollment_id: UUID | None = None,
    fee_structure_id: UUID | None = None,
    status: FeeStatus | None = None,
    class_arm_id: UUID | None = None,
    term_id: UUID | None = None,
    session_id: UUID | None = None,
) -> dict[str, object]:
    fees = list_student_fees(
        db,
        context,
        enrollment_id=enrollment_id,
        fee_structure_id=fee_structure_id,
        status=status,
        class_arm_id=class_arm_id,
        term_id=term_id,
        session_id=session_id,
    )
    counts = dict.fromkeys(FeeStatus, 0)
    total_due = Decimal("0.00")
    total_paid = Decimal("0.00")
    total_balance = Decimal("0.00")
    for fee in fees:
        counts[fee.status] += 1
        total_due += fee.amount_due
        total_paid += fee.amount_paid
        if fee.status != FeeStatus.WAIVED:
            total_balance += fee.amount_due - fee.amount_paid
    return {
        "student_fee_count": len(fees),
        "total_due": _money(total_due),
        "total_paid": _money(total_paid),
        "total_balance": _money(total_balance),
        "pending": counts[FeeStatus.PENDING],
        "partial": counts[FeeStatus.PARTIAL],
        "paid": counts[FeeStatus.PAID],
        "waived": counts[FeeStatus.WAIVED],
    }


def list_payments(
    db: Session,
    context: TenantContext,
    *,
    student_fee_id: UUID | None = None,
    enrollment_id: UUID | None = None,
    method: PaymentMethod | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[Payment]:
    if from_date is not None and to_date is not None and from_date > to_date:
        raise InvalidPaymentError("from_date cannot be after to_date.")
    statement = (
        scoped_select(Payment, context)
        .options(*_PAYMENT_OPTIONS)
        .join(StudentFee, Payment.student_fee_id == StudentFee.id)
        .order_by(Payment.paid_on.desc(), Payment.created_at.desc(), Payment.id)
    )
    if student_fee_id is not None:
        statement = statement.where(Payment.student_fee_id == student_fee_id)
    if enrollment_id is not None:
        statement = statement.where(StudentFee.enrollment_id == enrollment_id)
    if method is not None:
        statement = statement.where(Payment.method == method.value)
    if from_date is not None:
        statement = statement.where(Payment.paid_on >= from_date)
    if to_date is not None:
        statement = statement.where(Payment.paid_on <= to_date)
    return list(db.scalars(statement).all())


def get_payment(db: Session, context: TenantContext, payment_id: UUID) -> Payment:
    payment = db.scalar(
        scoped_select(Payment, context).options(*_PAYMENT_OPTIONS).where(Payment.id == payment_id)
    )
    if payment is None:
        raise FeeNotFoundError("Payment not found.")
    return payment


def create_payment(
    db: Session,
    context: TenantContext,
    payload: PaymentCreateRequest,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> Payment:
    fee = _get_student_fee_record(db, context, payload.student_fee_id)
    if fee.status == FeeStatus.WAIVED:
        raise WaivedFeePaymentError
    if payload.paid_on > date.today():
        raise InvalidPaymentError("Future payment dates are not allowed.")
    amount = _money(payload.amount)
    balance = fee.amount_due - fee.amount_paid
    if amount > balance:
        raise InvalidPaymentError("The payment exceeds the outstanding balance.")
    if _payment_identifier_exists(db, context, "reference", payload.reference):
        raise DuplicatePaymentError("The payment reference is already in use.")
    if _payment_identifier_exists(db, context, "receipt_number", payload.receipt_number):
        raise DuplicatePaymentError("The receipt number is already in use.")

    payment = Payment(
        school_id=context.school_id,
        student_fee_id=fee.id,
        amount=amount,
        method=payload.method,
        reference=payload.reference,
        receipt_number=payload.receipt_number,
        paid_on=payload.paid_on,
        received_by_id=actor.id,
        notes=payload.notes,
    )
    fee.amount_paid = _money(fee.amount_paid + amount)
    fee.status = _derived_status(fee)
    db.add(payment)
    write_audit(
        db,
        actor=actor,
        school_id=context.school_id,
        action="school.payment_recorded",
        entity_type="payment",
        entity_id=str(payment.id),
        details={
            "student_fee_id": str(fee.id),
            "amount": str(amount),
            "method": payload.method.value,
            "receipt_number": payload.receipt_number,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicatePaymentError from None
    return get_payment(db, context, payment.id)


def get_school(db: Session, context: TenantContext) -> School:
    school = db.scalar(select(School).where(School.id == context.school_id))
    if school is None:
        raise FeeNotFoundError("School not found.")
    return school


def _get_student_fee_record(
    db: Session,
    context: TenantContext,
    student_fee_id: UUID,
) -> StudentFee:
    fee = db.scalar(
        scoped_select(StudentFee, context)
        .options(*_STUDENT_FEE_OPTIONS)
        .where(StudentFee.id == student_fee_id)
    )
    if fee is None:
        raise FeeNotFoundError("Student fee not found.")
    return fee


def _validate_structure_targets(
    session: AcademicSession,
    term: AcademicTerm,
    class_level: ClassLevel,
    category: FeeCategory,
    due_date: date | None,
) -> None:
    if not session.is_active or not term.is_active:
        raise InvalidFeeContextError("Fee structures require active sessions and terms.")
    if not class_level.is_active or not category.is_active:
        raise InvalidFeeContextError("Fee structures require active class levels and categories.")
    if term.session_id != session.id:
        raise InvalidFeeContextError("The term does not belong to the selected session.")
    if not (session.start_date <= term.start_date and term.end_date <= session.end_date):
        raise InvalidFeeContextError("The term dates must fall inside the session dates.")
    if due_date is not None and not (term.start_date <= due_date <= term.end_date):
        raise InvalidFeeContextError("The due date must fall inside the term.")


def _validate_student_fee_targets(enrollment: Enrollment, structure: FeeStructure) -> None:
    if enrollment.status != EnrollmentStatus.ACTIVE.value:
        raise InvalidFeeContextError("Fees can only be assigned to active enrollments.")
    if enrollment.session_id != structure.session_id:
        raise InvalidFeeContextError("The fee structure must belong to the enrollment's session.")
    class_arm = enrollment.class_arm
    if class_arm is None or class_arm.class_level_id != structure.class_level_id:
        raise InvalidFeeContextError("The fee structure must match the enrollment's class level.")


def _derived_status(fee: StudentFee) -> FeeStatus:
    if fee.status == FeeStatus.WAIVED:
        return FeeStatus.WAIVED
    if fee.amount_paid <= Decimal("0.00"):
        return FeeStatus.PENDING
    if fee.amount_paid >= fee.amount_due:
        return FeeStatus.PAID
    return FeeStatus.PARTIAL


def _apply_changes(
    entity: object,
    changes: dict[str, object],
    allowed_fields: tuple[str, ...],
) -> list[str]:
    changed_fields: list[str] = []
    for field_name in allowed_fields:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(entity, field_name) != value:
            setattr(entity, field_name, value)
            changed_fields.append(field_name)
    return changed_fields


def _category_code_exists(
    db: Session,
    context: TenantContext,
    code: str,
    *,
    exclude_id: UUID | None = None,
) -> bool:
    statement = select(FeeCategory.id).where(
        FeeCategory.school_id == context.school_id,
        FeeCategory.code == code,
    )
    if exclude_id is not None:
        statement = statement.where(FeeCategory.id != exclude_id)
    return db.scalar(statement) is not None


def _structure_exists(
    db: Session,
    context: TenantContext,
    session_id: UUID,
    term_id: UUID,
    class_level_id: UUID,
    category_id: UUID,
) -> bool:
    return (
        db.scalar(
            select(FeeStructure.id).where(
                FeeStructure.school_id == context.school_id,
                FeeStructure.session_id == session_id,
                FeeStructure.term_id == term_id,
                FeeStructure.class_level_id == class_level_id,
                FeeStructure.category_id == category_id,
            )
        )
        is not None
    )


def _student_fee_exists(
    db: Session,
    context: TenantContext,
    enrollment_id: UUID,
    fee_structure_id: UUID,
) -> bool:
    return (
        db.scalar(
            select(StudentFee.id).where(
                StudentFee.school_id == context.school_id,
                StudentFee.enrollment_id == enrollment_id,
                StudentFee.fee_structure_id == fee_structure_id,
            )
        )
        is not None
    )


def _payment_identifier_exists(
    db: Session,
    context: TenantContext,
    field_name: str,
    value: str,
) -> bool:
    column = getattr(Payment, field_name)
    return (
        db.scalar(select(Payment.id).where(Payment.school_id == context.school_id, column == value))
        is not None
    )


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
