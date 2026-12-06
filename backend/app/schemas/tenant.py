from uuid import UUID

from pydantic import BaseModel, EmailStr

from app.models.enums import RoleScope
from app.schemas.school import SchoolProfile
from app.tenancy.context import TenantAccessScope


class TenantUserProfile(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str
    role_code: str
    role_scope: RoleScope


class TenantContextResponse(BaseModel):
    scope: TenantAccessScope
    school: SchoolProfile | None
    user: TenantUserProfile
    selected_by_platform: bool
    has_principal: bool
