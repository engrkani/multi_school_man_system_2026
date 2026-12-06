import hashlib
import mimetypes
import secrets
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.models.academic import AcademicTerm, ClassArm
from app.models.assessment import Result
from app.models.enrollment import Enrollment
from app.models.enums import ReportType, ResultStatus
from app.models.reports import ReportVerificationLink
from app.models.school import School

ApprovalStatus = Literal["recorded", "not_recorded", "unavailable"]
AssetType = Literal["form_master_signature", "principal_signature", "school_stamp"]

_ALLOWED_ASSET_SUFFIXES = {".gif", ".jpeg", ".jpg", ".png", ".svg", ".webp"}


class ApprovalItem(BaseModel):
    label: str
    status: ApprovalStatus
    detail: str
    image_url: str | None = None


class ReportVerificationResponse(BaseModel):
    school_name: str
    report_type: str
    class_name: str
    term_name: str
    session_name: str
    generated_at: datetime
    approvals: list[ApprovalItem]


def hash_report_reference(reference: str) -> str:
    return hashlib.sha256(reference.encode("utf-8")).hexdigest()


def build_report_verification_url(reference: str, settings: Settings | None = None) -> str:
    active_settings = settings or get_settings()
    base_url = str(active_settings.report_verification_base_url).rstrip("/")
    return f"{base_url}/{reference}"


def create_report_verification_link(
    db: Session,
    *,
    school_id,
    report_type: ReportType,
    term_id,
    enrollment_id,
    class_arm_id,
    principal_name: str | None,
    principal_title: str | None,
    principal_signature_path: str | None,
    school_stamp_path: str | None,
    form_master_teacher_id=None,
    form_master_name: str | None = None,
    form_master_signature_path: str | None = None,
    generated_report_id=None,
) -> tuple[ReportVerificationLink, str]:
    reference = secrets.token_urlsafe(24)
    link = ReportVerificationLink(
        school_id=school_id,
        reference_hash=hash_report_reference(reference),
        report_type=report_type,
        term_id=term_id,
        enrollment_id=enrollment_id,
        class_arm_id=class_arm_id,
        generated_report_id=generated_report_id,
        principal_name_snapshot=principal_name,
        principal_title_snapshot=principal_title,
        principal_signature_path_snapshot=principal_signature_path,
        school_stamp_path_snapshot=school_stamp_path,
        form_master_teacher_id_snapshot=form_master_teacher_id,
        form_master_name_snapshot=form_master_name,
        form_master_signature_path_snapshot=form_master_signature_path,
    )
    db.add(link)
    return link, build_report_verification_url(reference)


def normalize_report_asset_path(path: str | None, settings: Settings | None = None) -> str | None:
    if not path or not path.strip():
        return None
    active_settings = settings or get_settings()
    root = Path(active_settings.report_asset_root).resolve()
    candidate = Path(path.strip())
    if candidate.is_absolute():
        try:
            relative = candidate.resolve().relative_to(root)
        except ValueError:
            return None
    else:
        relative = candidate
    if not relative.parts or ".." in relative.parts:
        return None
    if relative.suffix.lower() not in _ALLOWED_ASSET_SUFFIXES:
        return None
    target = root.joinpath(relative).resolve()
    if root not in target.parents:
        return None
    return relative.as_posix()


def resolve_report_asset_path(path: str | None, settings: Settings | None = None) -> Path | None:
    normalized = normalize_report_asset_path(path, settings)
    if normalized is None:
        return None
    active_settings = settings or get_settings()
    target = Path(active_settings.report_asset_root).resolve().joinpath(normalized).resolve()
    if not target.is_file():
        return None
    return target


def _resolve_asset_path(path: str | None, settings: Settings | None = None) -> Path | None:
    return resolve_report_asset_path(path, settings)


def get_verification_link(db: Session, reference: str) -> ReportVerificationLink | None:
    return db.scalar(
        select(ReportVerificationLink).where(
            ReportVerificationLink.reference_hash == hash_report_reference(reference)
        )
    )


def _approval_item(
    *,
    label: str,
    path: str | None,
    asset_type: AssetType | None,
    reference: str | None,
    unavailable_detail: str | None = None,
) -> ApprovalItem:
    if not path or not path.strip():
        return ApprovalItem(
            label=label,
            status="not_recorded",
            detail="Not recorded",
        )
    if asset_type is None or reference is None or _resolve_asset_path(path) is None:
        return ApprovalItem(
            label=label,
            status="unavailable",
            detail=unavailable_detail or "Unavailable for this report.",
        )
    return ApprovalItem(
        label=label,
        status="recorded",
        detail="Recorded",
        image_url=f"/api/v1/report-verification/{reference}/assets/{asset_type}",
    )


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Report verification link not found.",
    )


def get_report_verification(db: Session, reference: str) -> ReportVerificationResponse:
    link = get_verification_link(db, reference)
    if link is None:
        raise _not_found()

    enrollment = db.scalar(
        select(Enrollment)
        .options(
            selectinload(Enrollment.student),
            selectinload(Enrollment.class_arm).selectinload(ClassArm.class_level),
        )
        .where(
            Enrollment.id == link.enrollment_id,
            Enrollment.school_id == link.school_id,
            Enrollment.class_arm_id == link.class_arm_id,
        )
    )
    term = db.scalar(
        select(AcademicTerm)
        .options(selectinload(AcademicTerm.session))
        .where(
            AcademicTerm.id == link.term_id,
            AcademicTerm.school_id == link.school_id,
        )
    )
    school = db.get(School, link.school_id)
    if enrollment is None or term is None or school is None:
        raise _not_found()
    if enrollment.session_id != term.session_id:
        raise _not_found()

    results = list(
        db.scalars(
            select(Result).where(
                Result.school_id == link.school_id,
                Result.enrollment_id == link.enrollment_id,
                Result.term_id == link.term_id,
            )
        ).all()
    )
    if (
        not results
        or any(result.status != ResultStatus.PUBLISHED for result in results)
        or any(result.total_score is None or result.grade is None for result in results)
    ):
        raise _not_found()

    class_arm = enrollment.class_arm
    class_name = f"{class_arm.class_level.name} {class_arm.name}"
    principal_label = link.principal_title_snapshot or "Principal/Head Teacher"
    approvals = [
        _approval_item(
            label="Form Master's signature",
            path=link.form_master_signature_path_snapshot,
            asset_type="form_master_signature",
            reference=reference,
        ),
        _approval_item(
            label=principal_label,
            path=link.principal_signature_path_snapshot,
            asset_type="principal_signature",
            reference=reference,
        ),
        _approval_item(
            label="School stamp",
            path=link.school_stamp_path_snapshot,
            asset_type="school_stamp",
            reference=reference,
        ),
    ]
    return ReportVerificationResponse(
        school_name=school.name,
        report_type=link.report_type.value,
        class_name=class_name,
        term_name=term.name.value.title(),
        session_name=term.session.name,
        generated_at=link.created_at,
        approvals=approvals,
    )


def resolve_verification_asset(
    db: Session, reference: str, asset_type: AssetType
) -> tuple[Path, str] | None:
    link = get_verification_link(db, reference)
    if link is None:
        return None
    if asset_type == "form_master_signature":
        path = link.form_master_signature_path_snapshot
    elif asset_type == "principal_signature":
        path = link.principal_signature_path_snapshot
    else:
        path = link.school_stamp_path_snapshot
    resolved = _resolve_asset_path(path)
    if resolved is None:
        return None
    media_type = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"
    return resolved, media_type
