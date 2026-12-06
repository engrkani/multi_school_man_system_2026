from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import SubscriptionProvisioningState


class SubscriptionUsageProfile(BaseModel):
    active_students: int
    active_teachers: int
    active_form_master_assignments: int


class SchoolSubscriptionProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    school_id: UUID
    plan_name: str | None = None
    duration_days: int | None = None
    max_active_students: int | None = None
    max_active_teachers: int | None = None
    max_active_form_master_assignments: int | None = None
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    provisioning_state: SubscriptionProvisioningState
    status: str
    days_remaining: int | None = None
    timezone: str
    starts_at_local: datetime | None = None
    expires_at_local: datetime | None = None
    usage: SubscriptionUsageProfile
    renewal_notice: bool = False


class SchoolSubscriptionManageRequest(BaseModel):
    plan_name: str = Field(min_length=1, max_length=120)
    duration_days: int = Field(gt=0, le=3650)
    max_active_students: int = Field(ge=0)
    max_active_teachers: int = Field(ge=0)
    max_active_form_master_assignments: int = Field(ge=0)
