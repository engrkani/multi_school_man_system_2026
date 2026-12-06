from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User
from app.schemas.academic_structure import (
    ClassArmCreateRequest,
    ClassArmProfile,
    ClassArmUpdateRequest,
    ClassLevelCreateRequest,
    ClassLevelProfile,
    ClassLevelUpdateRequest,
    SubjectCreateRequest,
    SubjectProfile,
    SubjectUpdateRequest,
)
from app.services import academic_structure as service
from app.services import subscriptions as subscription_service
from app.services.audit import RequestMetadata
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_active_subscription_school_context, get_school_scope_context

router = APIRouter(tags=["Classes and subjects"])

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]
ActiveSchoolContextDependency = Annotated[TenantContext, Depends(get_active_subscription_school_context)]
SchoolAdminDependency = Annotated[
    User,
    Depends(require_roles(RoleCode.SCHOOL_ADMIN)),
]


@router.get("/class-levels", response_model=list[ClassLevelProfile])
def list_class_levels(
    context: SchoolContextDependency,
    db: DbSession,
) -> list[ClassLevelProfile]:
    class_levels = service.list_class_levels(db, context)
    return [ClassLevelProfile.model_validate(item) for item in class_levels]


@router.post(
    "/class-levels",
    response_model=ClassLevelProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_class_level(
    payload: ClassLevelCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> ClassLevelProfile:
    try:
        class_level = service.create_class_level(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicStructureError as exc:
        _raise_structure_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ClassLevelProfile.model_validate(class_level)


@router.get("/class-levels/{class_level_id}", response_model=ClassLevelProfile)
def read_class_level(
    class_level_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> ClassLevelProfile:
    class_level = service.get_class_level(db, class_level_id, context)
    return ClassLevelProfile.model_validate(class_level)


@router.patch("/class-levels/{class_level_id}", response_model=ClassLevelProfile)
def update_class_level(
    class_level_id: UUID,
    payload: ClassLevelUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> ClassLevelProfile:
    try:
        class_level = service.update_class_level(
            db,
            class_level_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicStructureError as exc:
        _raise_structure_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ClassLevelProfile.model_validate(class_level)


@router.get("/class-levels/{class_level_id}/arms", response_model=list[ClassArmProfile])
def list_class_arms(
    class_level_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> list[ClassArmProfile]:
    class_arms = service.list_class_arms(db, class_level_id, context)
    return [ClassArmProfile.model_validate(item) for item in class_arms]


@router.post(
    "/class-levels/{class_level_id}/arms",
    response_model=ClassArmProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_class_arm(
    class_level_id: UUID,
    payload: ClassArmCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> ClassArmProfile:
    try:
        class_arm = service.create_class_arm(
            db,
            class_level_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicStructureError as exc:
        _raise_structure_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ClassArmProfile.model_validate(class_arm)


@router.get(
    "/class-levels/{class_level_id}/arms/{class_arm_id}",
    response_model=ClassArmProfile,
)
def read_class_arm(
    class_level_id: UUID,
    class_arm_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> ClassArmProfile:
    try:
        class_arm = service.get_class_arm(db, class_level_id, class_arm_id, context)
    except service.AcademicStructureError as exc:
        _raise_structure_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ClassArmProfile.model_validate(class_arm)


@router.patch(
    "/class-levels/{class_level_id}/arms/{class_arm_id}",
    response_model=ClassArmProfile,
)
def update_class_arm(
    class_level_id: UUID,
    class_arm_id: UUID,
    payload: ClassArmUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> ClassArmProfile:
    try:
        class_arm = service.update_class_arm(
            db,
            class_level_id,
            class_arm_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicStructureError as exc:
        _raise_structure_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return ClassArmProfile.model_validate(class_arm)


@router.get("/subjects", response_model=list[SubjectProfile])
def list_subjects(
    context: SchoolContextDependency,
    db: DbSession,
) -> list[SubjectProfile]:
    subjects = service.list_subjects(db, context)
    return [SubjectProfile.model_validate(subject) for subject in subjects]


@router.post(
    "/subjects",
    response_model=SubjectProfile,
    status_code=status.HTTP_201_CREATED,
)
def create_subject(
    payload: SubjectCreateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> SubjectProfile:
    try:
        subject = service.create_subject(
            db,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicStructureError as exc:
        _raise_structure_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return SubjectProfile.model_validate(subject)


@router.get("/subjects/{subject_id}", response_model=SubjectProfile)
def read_subject(
    subject_id: UUID,
    context: SchoolContextDependency,
    db: DbSession,
) -> SubjectProfile:
    subject = service.get_subject(db, subject_id, context)
    return SubjectProfile.model_validate(subject)


@router.patch("/subjects/{subject_id}", response_model=SubjectProfile)
def update_subject(
    subject_id: UUID,
    payload: SubjectUpdateRequest,
    request: Request,
    context: ActiveSchoolContextDependency,
    admin: SchoolAdminDependency,
    db: DbSession,
) -> SubjectProfile:
    try:
        subject = service.update_subject(
            db,
            subject_id,
            payload,
            context=context,
            actor=admin,
            metadata=_request_metadata(request),
        )
    except service.AcademicStructureError as exc:
        _raise_structure_error(exc)
    except subscription_service.SubscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    return SubjectProfile.model_validate(subject)


def _request_metadata(request: Request) -> RequestMetadata:
    return RequestMetadata(
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


def _raise_structure_error(exc: service.AcademicStructureError) -> NoReturn:
    raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
