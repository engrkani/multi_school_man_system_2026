from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.assessment_config import (
    AssessmentConfigCreateRequest,
    AssessmentConfigProfile,
    AssessmentConfigUpdateRequest,
    FormMasterRemarkRequest,
    PrincipalRemarkRequest,
    PromotionDecisionRequest,
    StudentTermOutcomeProfile,
)
from app.services import assessment_configs as service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import (
    get_active_subscription_school_context,
    get_school_scope_context,
)

READ_ROLES = (RoleCode.SCHOOL_ADMIN, RoleCode.PRINCIPAL, RoleCode.TEACHER, RoleCode.ACCOUNTANT)
router = APIRouter(
    tags=["Assessment configuration"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[
    TenantContext, Depends(get_active_subscription_school_context)
]
AdminDependency = Annotated[User, Depends(require_roles(RoleCode.SCHOOL_ADMIN))]
PrincipalDependency = Annotated[
    User, Depends(require_roles(RoleCode.SCHOOL_ADMIN, RoleCode.PRINCIPAL))
]
FormMasterDependency = Annotated[User, Depends(require_roles(RoleCode.TEACHER))]


@router.get("/assessment-configs", response_model=list[AssessmentConfigProfile])
def list_configs(context: SchoolContextDependency, db: DbSession) -> list[AssessmentConfigProfile]:
    return service.list_configs(db, context)


@router.get("/assessment-configs/{config_id}", response_model=AssessmentConfigProfile)
def read_config(
    config_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> AssessmentConfigProfile:
    return service.get_config(db, config_id, context)


@router.post(
    "/assessment-configs",
    response_model=AssessmentConfigProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_config(
    payload: AssessmentConfigCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: AdminDependency,
    db: DbSession,
) -> AssessmentConfigProfile:
    try:
        return service.create_config(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AssessmentConfigError as exc:
        _raise_config_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.patch("/assessment-configs/{config_id}", response_model=AssessmentConfigProfile)
def update_config(
    config_id: UUID,
    payload: AssessmentConfigUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: AdminDependency,
    db: DbSession,
) -> AssessmentConfigProfile:
    try:
        return service.update_config(
            db,
            config_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AssessmentConfigError as exc:
        _raise_config_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None


@router.get("/remark-options")
def remark_options() -> dict[str, object]:
    return {
        "form_master": list(service.FORM_MASTER_REMARK_OPTIONS),
        "principal": service.PRINCIPAL_REMARK_BY_GRADE,
        "head_teacher": service.PRINCIPAL_REMARK_BY_GRADE,
    }


@router.post(
    "/remarks/form-master",
    response_model=list[StudentTermOutcomeProfile],
)
def save_form_master_remarks(
    payload: FormMasterRemarkRequest,
    context: ActiveSchoolContextDependency,
    actor: FormMasterDependency,
    db: DbSession,
) -> list[StudentTermOutcomeProfile]:
    try:
        outcomes = service.save_form_master_remarks(
            db,
            context,
            actor,
            remark=payload.remark,
            enrollment_ids=payload.enrollment_ids,
        )
    except service.AssessmentConfigError as exc:
        _raise_config_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    db.commit()
    return [StudentTermOutcomeProfile.model_validate(item) for item in outcomes]


@router.post(
    "/remarks/principal",
    response_model=list[StudentTermOutcomeProfile],
)
def save_principal_remarks(
    payload: PrincipalRemarkRequest,
    context: ActiveSchoolContextDependency,
    actor: PrincipalDependency,
    db: DbSession,
) -> list[StudentTermOutcomeProfile]:
    try:
        outcomes = service.save_principal_remarks(db, context, actor, payload)
    except service.AssessmentConfigError as exc:
        _raise_config_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    db.commit()
    return [StudentTermOutcomeProfile.model_validate(item) for item in outcomes]


@router.post(
    "/remarks/promotion",
    response_model=list[StudentTermOutcomeProfile],
)
def save_promotion_decisions(
    payload: PromotionDecisionRequest,
    context: ActiveSchoolContextDependency,
    actor: PrincipalDependency,
    db: DbSession,
) -> list[StudentTermOutcomeProfile]:
    try:
        outcomes = service.save_principal_remarks(db, context, actor, payload)
    except service.AssessmentConfigError as exc:
        _raise_config_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    db.commit()
    return [StudentTermOutcomeProfile.model_validate(item) for item in outcomes]


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_config_error(exc: service.AssessmentConfigError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
