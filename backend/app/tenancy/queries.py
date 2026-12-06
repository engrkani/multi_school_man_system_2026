from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models.enums import RoleCode
from app.models.identity import Role, User
from app.tenancy.context import TenantContext


def scoped_select[ModelT](model: type[ModelT], context: TenantContext) -> Select[tuple[ModelT]]:
    school_id = context.school_id
    if school_id is None:
        raise ValueError("A school context is required for tenant-scoped queries.")

    school_id_column = getattr(model, "school_id", None)
    if school_id_column is None:
        raise TypeError(f"{model.__name__} does not define a school_id column.")

    return select(model).where(school_id_column == school_id)


def get_tenant_record[ModelT](
    db: Session,
    model: type[ModelT],
    entity_id: UUID,
    context: TenantContext,
) -> ModelT:
    entity_id_column = getattr(model, "id", None)
    if entity_id_column is None:
        raise TypeError(f"{model.__name__} does not define an id column.")

    record = db.scalar(scoped_select(model, context).where(entity_id_column == entity_id))
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return record


def require_tenant_assignment(context: TenantContext, school_id: UUID) -> None:
    if context.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A school context is required for tenant-owned records.",
        )
    if school_id != context.school_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-school assignment is not allowed.",
        )


def school_has_active_principal(db: Session, school_id: UUID) -> bool:
    principal_id = db.scalar(
        select(User.id)
        .join(Role, User.role_id == Role.id)
        .where(
            User.school_id == school_id,
            User.is_active.is_(True),
            Role.code == RoleCode.PRINCIPAL.value,
        )
        .limit(1)
    )
    return principal_id is not None
