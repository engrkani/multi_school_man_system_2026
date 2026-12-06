from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import SchoolStatus


class SchoolProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str
    status: SchoolStatus
