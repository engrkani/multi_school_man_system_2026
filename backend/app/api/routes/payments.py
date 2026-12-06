from datetime import date
from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import PaymentMethod, RoleCode
from app.models.identity import User
from app.schemas.fees import PaymentCreateRequest, PaymentProfile
from app.services import fees as service
from app.services.audit import RequestMetadata
from app.services.receipts import render_payment_receipt
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_active_subscription_school_context, get_school_scope_context

READ_ROLES = (
    RoleCode.SCHOOL_ADMIN,
    RoleCode.PRINCIPAL,
    RoleCode.TEACHER,
    RoleCode.ACCOUNTANT,
)

router = APIRouter(
    prefix="/payments",
    tags=["Payments"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
PaymentWriterDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN, RoleCode.ACCOUNTANT)),
]


@router.get("", response_model=list[PaymentProfile])
def list_payments(
    context: SchoolContextDependency,
    db: DbSession,
    student_fee_id: Annotated[UUID | None, Query()] = None,
    enrollment_id: Annotated[UUID | None, Query()] = None,
    method: Annotated[PaymentMethod | None, Query()] = None,
    from_date: Annotated[date | None, Query()] = None,
    to_date: Annotated[date | None, Query()] = None,
) -> list[PaymentProfile]:
    try:
        payments = service.list_payments(
            db,
            context,
            student_fee_id=student_fee_id,
            enrollment_id=enrollment_id,
            method=method,
            from_date=from_date,
            to_date=to_date,
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return [PaymentProfile.model_validate(payment) for payment in payments]


@router.post(
    "",
    response_model=PaymentProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_payment(
    payload: PaymentCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    writer: PaymentWriterDependency,
    db: DbSession,
) -> PaymentProfile:
    try:
        payment = service.create_payment(
            db,
            context,
            payload,
            actor=writer,
            metadata=_request_metadata(request),
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return PaymentProfile.model_validate(payment)


@router.get("/{payment_id}/receipt")
def download_receipt(
    payment_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> Response:
    try:
        payment = service.get_payment(db, context, payment_id)
        school = service.get_school(db, context)
        content = render_payment_receipt(school=school, payment=payment)
    except service.FeeError as exc:
        _raise_fee_error(exc)
    filename = payment.receipt_number.replace(" ", "-")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="receipt-{filename}.pdf"',
            "X-Receipt-Number": payment.receipt_number,
            "X-Payment-Id": str(payment.id),
        },
    )


@router.get("/{payment_id}", response_model=PaymentProfile)
def read_payment(
    payment_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> PaymentProfile:
    try:
        payment = service.get_payment(db, context, payment_id)
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return PaymentProfile.model_validate(payment)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_fee_error(exc: service.FeeError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
