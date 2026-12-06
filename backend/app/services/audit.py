from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.identity import AuditLog, User


@dataclass(frozen=True)
class RequestMetadata:
    ip_address: str | None
    user_agent: str | None


def write_audit(
    db: Session,
    *,
    actor: User,
    school_id: UUID | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    details: dict[str, object],
    metadata: RequestMetadata,
) -> None:
    db.add(
        AuditLog(
            school_id=school_id,
            user_id=actor.id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
            ip_address=truncate(metadata.ip_address, 45),
            user_agent=truncate(metadata.user_agent, 500),
        )
    )


def truncate(value: str | None, length: int) -> str | None:
    return value[:length] if value else None
