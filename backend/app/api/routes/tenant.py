from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.school import SchoolProfile
from app.schemas.tenant import TenantContextResponse, TenantUserProfile
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_school_context, get_tenant_context
from app.tenancy.queries import school_has_active_principal

router = APIRouter(prefix="/tenant", tags=["Tenant context"])

TenantContextDependency = Annotated[TenantContext, Depends(get_tenant_context)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_context)]
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/context", response_model=TenantContextResponse)
def read_tenant_context(context: TenantContextDependency, db: DbSession) -> TenantContextResponse:
    return TenantContextResponse(
        scope=context.access_scope,
        school=(
            SchoolProfile.model_validate(context.school) if context.school is not None else None
        ),
        user=TenantUserProfile(
            id=context.user.id,
            email=context.user.email,
            full_name=context.user.full_name,
            role_code=context.user.role.code,
            role_scope=context.user.role.scope,
        ),
        selected_by_platform=context.selected_by_platform,
        has_principal=(
            school_has_active_principal(db, context.school_id)
            if context.school_id is not None
            else False
        ),
    )


@router.get("/school", response_model=SchoolProfile)
def read_tenant_school(context: SchoolContextDependency) -> SchoolProfile:
    if context.school is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A school context is required.",
        )
    return SchoolProfile.model_validate(context.school)
