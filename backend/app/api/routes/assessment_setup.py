from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.assessment_setup import (
    AssessmentComponentCreateRequest,
    AssessmentComponentProfile,
    AssessmentComponentUpdateRequest,
    GradeBandCreateRequest,
    GradeBandProfile,
    GradeBandUpdateRequest,
    GradingScaleCreateRequest,
    GradingScaleProfile,
    GradingScaleUpdateRequest,
)
from app.services import assessment_setup as service
from app.services import subscriptions as subscription_service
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
    tags=["Assessment setup"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
SchoolAdminDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]


@router.get("/assessment-components", response_model=list[AssessmentComponentProfile])
def list_assessment_components(
    context: SchoolContextDependency,
    db: DbSession,
) -> list[AssessmentComponentProfile]:
    components = service.list_assessment_components(db, context)
    return [AssessmentComponentProfile.model_validate(item) for item in components]


@router.post(
    "/assessment-components",
    response_model=AssessmentComponentProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment_component(
    payload: AssessmentComponentCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> AssessmentComponentProfile:
    try:
        component = service.create_assessment_component(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AssessmentSetupError as exc:
        _raise_setup_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AssessmentComponentProfile.model_validate(component)


@router.get(
    "/assessment-components/{component_id}",
    response_model=AssessmentComponentProfile,
)
def read_assessment_component(
    component_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> AssessmentComponentProfile:
    component = service.get_assessment_component(db, component_id, context)
    return AssessmentComponentProfile.model_validate(component)


@router.patch(
    "/assessment-components/{component_id}",
    response_model=AssessmentComponentProfile,
)
def update_assessment_component(
    component_id: UUID,
    payload: AssessmentComponentUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> AssessmentComponentProfile:
    try:
        component = service.update_assessment_component(
            db,
            component_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AssessmentSetupError as exc:
        _raise_setup_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return AssessmentComponentProfile.model_validate(component)


@router.get("/grading-scales", response_model=list[GradingScaleProfile])
def list_grading_scales(
    context: SchoolContextDependency,
    db: DbSession,
) -> list[GradingScaleProfile]:
    grading_scales = service.list_grading_scales(db, context)
    return [GradingScaleProfile.model_validate(item) for item in grading_scales]


@router.post(
    "/grading-scales",
    response_model=GradingScaleProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_grading_scale(
    payload: GradingScaleCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> GradingScaleProfile:
    try:
        grading_scale = service.create_grading_scale(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AssessmentSetupError as exc:
        _raise_setup_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return GradingScaleProfile.model_validate(grading_scale)


@router.get("/grading-scales/{grading_scale_id}", response_model=GradingScaleProfile)
def read_grading_scale(
    grading_scale_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> GradingScaleProfile:
    grading_scale = service.get_grading_scale(db, grading_scale_id, context)
    return GradingScaleProfile.model_validate(grading_scale)


@router.patch("/grading-scales/{grading_scale_id}", response_model=GradingScaleProfile)
def update_grading_scale(
    grading_scale_id: UUID,
    payload: GradingScaleUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> GradingScaleProfile:
    try:
        grading_scale = service.update_grading_scale(
            db,
            grading_scale_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AssessmentSetupError as exc:
        _raise_setup_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return GradingScaleProfile.model_validate(grading_scale)


@router.get(
    "/grading-scales/{grading_scale_id}/bands",
    response_model=list[GradeBandProfile],
)
def list_grade_bands(
    grading_scale_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> list[GradeBandProfile]:
    grade_bands = service.list_grade_bands(db, grading_scale_id, context)
    return [GradeBandProfile.model_validate(item) for item in grade_bands]


@router.post(
    "/grading-scales/{grading_scale_id}/bands",
    response_model=GradeBandProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_grade_band(
    grading_scale_id: UUID,
    payload: GradeBandCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> GradeBandProfile:
    try:
        grade_band = service.create_grade_band(
            db,
            grading_scale_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AssessmentSetupError as exc:
        _raise_setup_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return GradeBandProfile.model_validate(grade_band)


@router.get(
    "/grading-scales/{grading_scale_id}/bands/{grade_band_id}",
    response_model=GradeBandProfile,
)
def read_grade_band(
    grading_scale_id: UUID,
    grade_band_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> GradeBandProfile:
    try:
        grade_band = service.get_grade_band(db, grading_scale_id, grade_band_id, context)
    except service.AssessmentSetupError as exc:
        _raise_setup_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return GradeBandProfile.model_validate(grade_band)


@router.patch(
    "/grading-scales/{grading_scale_id}/bands/{grade_band_id}",
    response_model=GradeBandProfile,
)
def update_grade_band(
    grading_scale_id: UUID,
    grade_band_id: UUID,
    payload: GradeBandUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> GradeBandProfile:
    try:
        grade_band = service.update_grade_band(
            db,
            grading_scale_id,
            grade_band_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AssessmentSetupError as exc:
        _raise_setup_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return GradeBandProfile.model_validate(grade_band)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_setup_error(exc: service.AssessmentSetupError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
