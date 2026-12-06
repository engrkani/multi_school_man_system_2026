import uuid
from dataclasses import dataclass
from enum import StrEnum

from app.models.identity import User
from app.models.school import School


class TenantAccessScope(StrEnum):
    PLATFORM = "platform"
    SCHOOL = "school"


@dataclass(frozen=True)
class TenantContext:
    user: User
    access_scope: TenantAccessScope
    school: School | None
    selected_by_platform: bool = False

    @property
    def school_id(self) -> uuid.UUID | None:
        return self.school.id if self.school is not None else None

    @property
    def has_school(self) -> bool:
        return self.school is not None

    @property
    def is_platform(self) -> bool:
        return self.access_scope == TenantAccessScope.PLATFORM
