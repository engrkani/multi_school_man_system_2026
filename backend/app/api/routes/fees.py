from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import FeeStatus, RoleCode
from app.models.identity import User
from app.schemas.fees import (
    FeeAllocationProfile,
    FeeCategoryCreateRequest,
    FeeCategoryProfile,
    FeeCategoryUpdateRequest,
    FeeStructureCreateRequest,
    FeeStructureProfile,
    FeeStructureUpdateRequest,
    FeeSummaryProfile,
    StudentFeeCreateRequest,
    StudentFeeProfile,
    StudentFeeUpdateRequest,
)
from app.services import fees as service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_active_subscription_school_context, get_school_scope_context

READ_ROLES = (
    RoleCode.SCHOOL_ADMIN,
    RoleCode.PRINCIPAL,
    RoleCode.TEACHER,
    RoleCode.ACCOUNTANT,
)

router = APIRouter(
    prefix="/fees",
    tags=["Fees"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
FeeAdminDependency = Annotated[User, Depends(require_roles(RoleCode.SCHOOL_ADMIN))]


@router.get("/categories", response_model=list[FeeCategoryProfile])
def list_categories(
    context: SchoolContextDependency,
    db: DbSession,
) -> list[FeeCategoryProfile]:
    categories = service.list_categories(db, context)
    return [FeeCategoryProfile.model_validate(category) for category in categories]


@router.post(
    "/categories",
    response_model=FeeCategoryProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    payload: FeeCategoryCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: FeeAdminDependency,
    db: DbSession,
) -> FeeCategoryProfile:
    try:
        category = service.create_category(
            db,
            context,
            payload,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return FeeCategoryProfile.model_validate(category)


@router.get("/categories/{category_id}", response_model=FeeCategoryProfile)
def read_category(
    category_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> FeeCategoryProfile:
    try:
        category = service.get_category(db, context, category_id)
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return FeeCategoryProfile.model_validate(category)


@router.patch("/categories/{category_id}", response_model=FeeCategoryProfile)
def update_category(
    category_id: UUID,
    payload: FeeCategoryUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: FeeAdminDependency,
    db: DbSession,
) -> FeeCategoryProfile:
    try:
        category = service.update_category(
            db,
            category_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return FeeCategoryProfile.model_validate(category)


@router.get("/structures", response_model=list[FeeStructureProfile])
def list_structures(
    context: SchoolContextDependency,
    db: DbSession,
    session_id: Annotated[UUID | None, Query()] = None,
    term_id: Annotated[UUID | None, Query()] = None,
    class_level_id: Annotated[UUID | None, Query()] = None,
    category_id: Annotated[UUID | None, Query()] = None,
) -> list[FeeStructureProfile]:
    structures = service.list_structures(
        db,
        context,
        session_id=session_id,
        term_id=term_id,
        class_level_id=class_level_id,
        category_id=category_id,
    )
    return [FeeStructureProfile.model_validate(structure) for structure in structures]


@router.post(
    "/structures",
    response_model=FeeStructureProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_structure(
    payload: FeeStructureCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: FeeAdminDependency,
    db: DbSession,
) -> FeeStructureProfile:
    try:
        structure = service.create_structure(
            db,
            context,
            payload,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return FeeStructureProfile.model_validate(structure)


@router.get("/structures/{structure_id}", response_model=FeeStructureProfile)
def read_structure(
    structure_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> FeeStructureProfile:
    try:
        structure = service.get_structure(db, context, structure_id)
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return FeeStructureProfile.model_validate(structure)


@router.patch("/structures/{structure_id}", response_model=FeeStructureProfile)
def update_structure(
    structure_id: UUID,
    payload: FeeStructureUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: FeeAdminDependency,
    db: DbSession,
) -> FeeStructureProfile:
    try:
        structure = service.update_structure(
            db,
            structure_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return FeeStructureProfile.model_validate(structure)


@router.post(
    "/structures/{structure_id}/allocate",
    response_model=FeeAllocationProfile,
    status_code=status.HTTP_201_CREATED,
)
def allocate_structure(
    structure_id: UUID,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: FeeAdminDependency,
    db: DbSession,
) -> FeeAllocationProfile:
    try:
        structure, created, skipped_count = service.allocate_structure(
            db,
            structure_id,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return FeeAllocationProfile(
        fee_structure_id=structure.id,
        created_count=len(created),
        skipped_count=skipped_count,
        created=[StudentFeeProfile.model_validate(fee) for fee in created],
    )


@router.get("/student", response_model=list[StudentFeeProfile])
def list_student_fees(
    context: SchoolContextDependency,
    db: DbSession,
    enrollment_id: Annotated[UUID | None, Query()] = None,
    fee_structure_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[FeeStatus | None, Query()] = None,
    class_arm_id: Annotated[UUID | None, Query()] = None,
    term_id: Annotated[UUID | None, Query()] = None,
    session_id: Annotated[UUID | None, Query()] = None,
) -> list[StudentFeeProfile]:
    fees = service.list_student_fees(
        db,
        context,
        enrollment_id=enrollment_id,
        fee_structure_id=fee_structure_id,
        status=status,
        class_arm_id=class_arm_id,
        term_id=term_id,
        session_id=session_id,
    )
    return [StudentFeeProfile.model_validate(fee) for fee in fees]


@router.get("/student/{student_fee_id}", response_model=StudentFeeProfile)
def read_student_fee(
    student_fee_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> StudentFeeProfile:
    try:
        fee = service.get_student_fee(db, context, student_fee_id)
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return StudentFeeProfile.model_validate(fee)


@router.post(
    "/student",
    response_model=StudentFeeProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_student_fee(
    payload: StudentFeeCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: FeeAdminDependency,
    db: DbSession,
) -> StudentFeeProfile:
    try:
        fee = service.create_student_fee(
            db,
            context,
            payload,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return StudentFeeProfile.model_validate(fee)


@router.patch("/student/{student_fee_id}", response_model=StudentFeeProfile)
def update_student_fee(
    student_fee_id: UUID,
    payload: StudentFeeUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: FeeAdminDependency,
    db: DbSession,
) -> StudentFeeProfile:
    try:
        fee = service.update_student_fee(
            db,
            student_fee_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.FeeError as exc:
        _raise_fee_error(exc)
    return StudentFeeProfile.model_validate(fee)


@router.get("/summary", response_model=FeeSummaryProfile)
def summarize_fees(
    context: SchoolContextDependency,
    db: DbSession,
    enrollment_id: Annotated[UUID | None, Query()] = None,
    fee_structure_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[FeeStatus | None, Query()] = None,
    class_arm_id: Annotated[UUID | None, Query()] = None,
    term_id: Annotated[UUID | None, Query()] = None,
    session_id: Annotated[UUID | None, Query()] = None,
) -> FeeSummaryProfile:
    summary = service.summarize_fees(
        db,
        context,
        enrollment_id=enrollment_id,
        fee_structure_id=fee_structure_id,
        status=status,
        class_arm_id=class_arm_id,
        term_id=term_id,
        session_id=session_id,
    )
    return FeeSummaryProfile(**summary)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_fee_error(exc: service.FeeError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
