from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.identity import User
from app.models.school import School, SchoolSetting
from app.schemas.school_settings import SchoolSettingsUpdateRequest
from app.services.audit import RequestMetadata, write_audit
from app.services.report_verification import (
    normalize_report_asset_path,
    resolve_report_asset_path,
)

DEFAULT_RESULT_PASS_MARK = Decimal("40.00")
DEFAULT_SHOW_CLASS_POSITION = True
DEFAULT_SHOW_SUBJECT_POSITION = False
DEFAULT_SHOW_ATTENDANCE = True
MAX_SCHOOL_LOGO_BYTES = 2 * 1024 * 1024
SCHOOL_LOGO_SUFFIXES = {".jpeg", ".jpg", ".png"}
SCHOOL_LOGO_CONTENT_TYPES = {"image/jpeg", "image/png"}
SCHOOL_LOGO_MAGIC_BYTES = {
    ".jpeg": b"\xff\xd8\xff",
    ".jpg": b"\xff\xd8\xff",
    ".png": b"\x89PNG\r\n\x1a\n",
}

UPDATABLE_SETTING_FIELDS = (
    "result_pass_mark",
    "show_class_position",
    "show_subject_position",
    "show_attendance",
    "report_card_footer_note",
)


class SchoolLogoError(Exception):
    def __init__(self, detail: str, status_code: int = 422) -> None:
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def get_school_settings(db: Session, school_id: UUID) -> SchoolSetting:
    settings = db.scalar(select(SchoolSetting).where(SchoolSetting.school_id == school_id))
    if settings is None:
        return _default_school_settings(school_id)
    return settings


def create_default_school_settings(db: Session, school_id: UUID) -> SchoolSetting:
    settings = _default_school_settings(school_id)
    db.add(settings)
    return settings


def update_school_settings(
    db: Session,
    school_id: UUID,
    payload: SchoolSettingsUpdateRequest,
    *,
    actor: User,
    metadata: RequestMetadata,
) -> SchoolSetting:
    settings = db.scalar(select(SchoolSetting).where(SchoolSetting.school_id == school_id))
    created = False
    if settings is None:
        settings = create_default_school_settings(db, school_id)
        db.flush()
        created = True

    changes = payload.model_dump(exclude_unset=True)
    changed_fields: list[str] = []

    for field_name in UPDATABLE_SETTING_FIELDS:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(settings, field_name) != value:
            setattr(settings, field_name, value)
            changed_fields.append(field_name)

    if changed_fields:
        write_audit(
            db,
            actor=actor,
            school_id=school_id,
            action="school.settings_updated",
            entity_type="school_settings",
            entity_id=str(settings.id),
            details={"changed_fields": sorted(changed_fields)},
            metadata=metadata,
        )

    if changed_fields or created:
        _commit(db)
        db.refresh(settings)
    return settings


def get_school_logo_path(db: Session, school_id: UUID) -> Path | None:
    school = db.get(School, school_id)
    if school is None:
        return None
    return resolve_report_asset_path(school.logo_path)


def update_school_logo(
    db: Session,
    school_id: UUID,
    *,
    filename: str | None,
    content_type: str | None,
    content: bytes,
    actor: User,
    metadata: RequestMetadata,
) -> School:
    suffix = _validate_logo_upload(filename, content_type, content)
    active_settings = get_settings()
    root = Path(active_settings.report_asset_root).resolve()
    relative_path = Path("logos") / f"{school_id}-{uuid4().hex}{suffix}"
    target = root.joinpath(relative_path)

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    except OSError as exc:
        target.unlink(missing_ok=True)
        raise SchoolLogoError("The school logo could not be stored.", 500) from exc

    school = db.get(School, school_id)
    if school is None:
        target.unlink(missing_ok=True)
        raise SchoolLogoError("School not found.", 404)

    previous_path = school.logo_path
    school.logo_path = relative_path.as_posix()
    try:
        write_audit(
            db,
            actor=actor,
            school_id=school_id,
            action="school.logo_updated",
            entity_type="school",
            entity_id=str(school.id),
            details={"changed_fields": ["logo_path"]},
            metadata=metadata,
        )
        _commit(db)
    except SQLAlchemyError as exc:
        db.rollback()
        db.expire(school)
        target.unlink(missing_ok=True)
        raise SchoolLogoError("The school logo could not be saved.", 500) from exc

    db.refresh(school)
    _delete_replaced_logo(previous_path, current_path=school.logo_path, root=root)
    return school


def _validate_logo_upload(filename: str | None, content_type: str | None, content: bytes) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in SCHOOL_LOGO_SUFFIXES or content_type not in SCHOOL_LOGO_CONTENT_TYPES:
        raise SchoolLogoError("Please upload a PNG or JPEG image.")
    if not content:
        raise SchoolLogoError("The school logo file is empty.")
    if len(content) > MAX_SCHOOL_LOGO_BYTES:
        raise SchoolLogoError("The school logo must be 2 MB or smaller.", 413)
    if not content.startswith(SCHOOL_LOGO_MAGIC_BYTES[suffix]):
        raise SchoolLogoError("The uploaded file is not a valid PNG or JPEG image.")
    return suffix


def _delete_replaced_logo(
    previous_path: str | None, *, current_path: str | None, root: Path
) -> None:
    normalized = normalize_report_asset_path(previous_path)
    if normalized is None or normalized == current_path:
        return
    target = root.joinpath(normalized).resolve()
    if root in target.parents and target.is_file():
        target.unlink(missing_ok=True)


def _default_school_settings(school_id: UUID) -> SchoolSetting:
    return SchoolSetting(
        school_id=school_id,
        result_pass_mark=DEFAULT_RESULT_PASS_MARK,
        show_class_position=DEFAULT_SHOW_CLASS_POSITION,
        show_subject_position=DEFAULT_SHOW_SUBJECT_POSITION,
        show_attendance=DEFAULT_SHOW_ATTENDANCE,
    )


def _commit(db: Session) -> None:
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
