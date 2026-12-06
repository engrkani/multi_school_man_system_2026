from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database.session import get_db
from app.models.enums import RoleCode
from app.schemas.dashboard import DashboardProfile
from app.services import dashboard as service
from app.tenancy.context import TenantContext
from app.tenancy.dependencies import get_school_scope_context

READ_ROLES = (
    RoleCode.SCHOOL_ADMIN,
    RoleCode.PRINCIPAL,
    RoleCode.TEACHER,
    RoleCode.ACCOUNTANT,
)

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
    dependencies=[Depends(require_roles(*READ_ROLES))],
)

DbSession = Annotated[Session, Depends(get_db)]
SchoolContextDependency = Annotated[TenantContext, Depends(get_school_scope_context)]


@router.get("", response_model=DashboardProfile)
def read_dashboard(
    context: SchoolContextDependency,
    db: DbSession,
    months: Annotated[int, Query(ge=1, le=12)] = 6,
) -> DashboardProfile:
    return DashboardProfile(**service.build_dashboard(db, context, months=months))
