from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.assessment import AssessmentComponent, GradeBand, GradingScale
from app.models.identity import User
from app.schemas.assessment_setup import (
    AssessmentComponentCreateRequest,
    AssessmentComponentUpdateRequest,
    GradeBandCreateRequest,
    GradeBandUpdateRequest,
    GradingScaleCreateRequest,
    GradingScaleUpdateRequest,
)
from app.services.audit import RequestMetadata, write_audit
from app.services.results import invalidate_result_calculations
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select


class AssessmentSetupError(Exception):
    status_code = 400
    default_detail = "Assessment setup operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateAssessmentComponentCodeError(AssessmentSetupError):
    status_code = 409
    default_detail = "An assessment component with this code already exists."


class AssessmentComponentConflictError(AssessmentSetupError):
    status_code = 409
    default_detail = "The assessment component conflicts with an existing record."


class DuplicateGradingScaleNameError(AssessmentSetupError):
    status_code = 409
    default_detail = "A grading scale with this name already exists."


class GradingScaleConflictError(AssessmentSetupError):
    status_code = 409
    default_detail = "The grading scale conflicts with an existing record."


class DuplicateGradeError(AssessmentSetupError):
    status_code = 409
    default_detail = "A grade band with this grade already exists in the grading scale."


class GradeBandRangeError(AssessmentSetupError):
    status_code = 422
    default_detail = "max_score cannot be less than min_score."


class GradeBandOverlapError(AssessmentSetupError):
    status_code = 409
    default_detail = "The grade band overlaps an existing score range."


class GradeBandNotFoundError(AssessmentSetupError):
    status_code = 404
    default_detail = "Grade band not found."


UPDATABLE_COMPONENT_FIELDS = (
    "name",
    "code",
    "component_type",
    "max_score",
    "sort_order",
    "is_active",
)
UPDATABLE_GRADING_SCALE_FIELDS = ("name", "description", "is_default")
UPDATABLE_GRADE_BAND_FIELDS = ("grade", "min_score", "max_score", "remark", "sort_order")
DEFAULT_GRADING_SCALE_NAME = "Default grading scale"
DEFAULT_GRADE_BANDS = (
    ("A", "80.00", "100.00", "Excellent", 1),
    ("B", "70.00", "79.99", "Very good", 2),
    ("C", "60.00", "69.99", "Good", 3),
    ("D", "50.00", "59.99", "Fair", 4),
    ("F", "0.00", "49.99", "Fail", 5),
)


def create_default_grading_scale(db: Session, school_id: UUID) -> GradingScale | None:
    existing = db.scalar(
        select(GradingScale.id).where(
            GradingScale.school_id == school_id,
            GradingScale.is_default.is_(True),
        )
    )
    if existing is not None:
        return None

    scale = GradingScale(
        school_id=school_id,
        name=DEFAULT_GRADING_SCALE_NAME,
        description="School-wide grading scale used for result calculations.",
        is_default=True,
    )
    db.add(scale)
    db.flush()
    for grade, min_score, max_score, remark, sort_order in DEFAULT_GRADE_BANDS:
        db.add(
            GradeBand(
                school_id=school_id,
                grading_scale_id=scale.id,
                grade=grade,
                min_score=Decimal(min_score),
                max_score=Decimal(max_score),
                remark=remark,
                sort_order=sort_order,
            )
        )
    return scale


def list_assessment_components(
    db: Session,
    context: TenantContext,
) -> list[AssessmentComponent]:
    statement = scoped_select(AssessmentComponent, context).order_by(
        AssessmentComponent.sort_order,
        AssessmentComponent.code,
        AssessmentComponent.name,
    )
    return list(db.scalars(statement).all())


def get_assessment_component(
    db: Session,
    component_id: UUID,
    context: TenantContext,
) -> AssessmentComponent:
    return get_tenant_record(db, AssessmentComponent, component_id, context)


def create_assessment_component(
    db: Session,
    payload: AssessmentComponentCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AssessmentComponent:
    school_id = _school_id(context)
    _ensure_unique_component_code(db, school_id, payload.code)

    component = AssessmentComponent(
        school_id=school_id,
        name=payload.name,
        code=payload.code,
        component_type=payload.component_type,
        max_score=payload.max_score,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(component)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateAssessmentComponentCodeError from None

    invalidated = (
        invalidate_result_calculations(db, school_id=school_id) if component.is_active else 0
    )
    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.assessment_component_created",
        entity_type="assessment_component",
        entity_id=str(component.id),
        details={
            "name": component.name,
            "code": component.code,
            "component_type": component.component_type.value,
            "max_score": str(component.max_score),
            "sort_order": component.sort_order,
            "calculation_invalidated_count": invalidated,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise AssessmentComponentConflictError from None
    db.refresh(component)
    return component


def update_assessment_component(
    db: Session,
    component_id: UUID,
    payload: AssessmentComponentUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AssessmentComponent:
    component = get_assessment_component(db, component_id, context)
    changes = payload.model_dump(exclude_unset=True)

    if "code" in changes and changes["code"] != component.code:
        _ensure_unique_component_code(
            db,
            component.school_id,
            changes["code"],
            exclude_id=component.id,
        )

    changed_fields = _apply_changes(
        component,
        changes,
        UPDATABLE_COMPONENT_FIELDS,
    )
    if not changed_fields:
        return component

    invalidated = (
        invalidate_result_calculations(db, school_id=component.school_id)
        if {"is_active", "max_score"}.intersection(changed_fields)
        else 0
    )
    write_audit(
        db,
        actor=actor,
        school_id=component.school_id,
        action="school.assessment_component_updated",
        entity_type="assessment_component",
        entity_id=str(component.id),
        details={
            "changed_fields": sorted(changed_fields),
            "calculation_invalidated_count": invalidated,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateAssessmentComponentCodeError from None
    db.refresh(component)
    return component


def list_grading_scales(db: Session, context: TenantContext) -> list[GradingScale]:
    statement = (
        scoped_select(GradingScale, context)
        .options(selectinload(GradingScale.bands))
        .order_by(GradingScale.name)
    )
    return list(db.scalars(statement).all())


def get_grading_scale(
    db: Session,
    grading_scale_id: UUID,
    context: TenantContext,
) -> GradingScale:
    grading_scale = db.scalar(
        scoped_select(GradingScale, context)
        .options(selectinload(GradingScale.bands))
        .where(GradingScale.id == grading_scale_id)
        .execution_options(populate_existing=True)
    )
    if grading_scale is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return grading_scale


def create_grading_scale(
    db: Session,
    payload: GradingScaleCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> GradingScale:
    school_id = _school_id(context)
    _ensure_unique_grading_scale_name(db, school_id, payload.name)
    if payload.is_default:
        _demote_other_default_scales(db, school_id)

    grading_scale = GradingScale(
        school_id=school_id,
        name=payload.name,
        description=payload.description,
        is_default=payload.is_default,
    )
    db.add(grading_scale)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateGradingScaleNameError from None

    invalidated = (
        invalidate_result_calculations(db, school_id=school_id) if grading_scale.is_default else 0
    )
    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.grading_scale_created",
        entity_type="grading_scale",
        entity_id=str(grading_scale.id),
        details={
            "name": grading_scale.name,
            "is_default": grading_scale.is_default,
            "calculation_invalidated_count": invalidated,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise GradingScaleConflictError from None
    return get_grading_scale(db, grading_scale.id, context)


def update_grading_scale(
    db: Session,
    grading_scale_id: UUID,
    payload: GradingScaleUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> GradingScale:
    grading_scale = get_grading_scale(db, grading_scale_id, context)
    changes = payload.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] != grading_scale.name:
        _ensure_unique_grading_scale_name(
            db,
            grading_scale.school_id,
            changes["name"],
            exclude_id=grading_scale.id,
        )

    changed_fields = _apply_changes(
        grading_scale,
        changes,
        UPDATABLE_GRADING_SCALE_FIELDS,
    )
    if not changed_fields:
        return grading_scale

    if grading_scale.is_default:
        _demote_other_default_scales(
            db,
            grading_scale.school_id,
            exclude_id=grading_scale.id,
        )

    invalidated = (
        invalidate_result_calculations(db, school_id=grading_scale.school_id)
        if "is_default" in changed_fields
        else 0
    )
    write_audit(
        db,
        actor=actor,
        school_id=grading_scale.school_id,
        action="school.grading_scale_updated",
        entity_type="grading_scale",
        entity_id=str(grading_scale.id),
        details={
            "changed_fields": sorted(changed_fields),
            "calculation_invalidated_count": invalidated,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateGradingScaleNameError from None
    return get_grading_scale(db, grading_scale.id, context)


def list_grade_bands(
    db: Session,
    grading_scale_id: UUID,
    context: TenantContext,
) -> list[GradeBand]:
    grading_scale = get_grading_scale(db, grading_scale_id, context)
    statement = (
        scoped_select(GradeBand, context)
        .where(GradeBand.grading_scale_id == grading_scale.id)
        .order_by(GradeBand.sort_order, GradeBand.min_score.desc(), GradeBand.grade)
    )
    return list(db.scalars(statement).all())


def get_grade_band(
    db: Session,
    grading_scale_id: UUID,
    grade_band_id: UUID,
    context: TenantContext,
) -> GradeBand:
    grading_scale = get_grading_scale(db, grading_scale_id, context)
    grade_band = db.scalar(
        scoped_select(GradeBand, context).where(
            GradeBand.id == grade_band_id,
            GradeBand.grading_scale_id == grading_scale.id,
        )
    )
    if grade_band is None:
        raise GradeBandNotFoundError
    return grade_band


def create_grade_band(
    db: Session,
    grading_scale_id: UUID,
    payload: GradeBandCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> GradeBand:
    grading_scale = get_grading_scale(db, grading_scale_id, context)
    _ensure_unique_grade(
        db,
        grading_scale.school_id,
        grading_scale.id,
        payload.grade,
    )
    _ensure_no_overlap(
        db,
        grading_scale.school_id,
        grading_scale.id,
        payload.min_score,
        payload.max_score,
    )

    grade_band = GradeBand(
        school_id=grading_scale.school_id,
        grading_scale_id=grading_scale.id,
        grade=payload.grade,
        min_score=payload.min_score,
        max_score=payload.max_score,
        remark=payload.remark,
        sort_order=payload.sort_order,
    )
    db.add(grade_band)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateGradeError from None

    invalidated = (
        invalidate_result_calculations(db, school_id=grading_scale.school_id)
        if grading_scale.is_default
        else 0
    )
    write_audit(
        db,
        actor=actor,
        school_id=grading_scale.school_id,
        action="school.grade_band_created",
        entity_type="grade_band",
        entity_id=str(grade_band.id),
        details={
            "grading_scale_id": str(grading_scale.id),
            "grade": grade_band.grade,
            "min_score": str(grade_band.min_score),
            "max_score": str(grade_band.max_score),
            "sort_order": grade_band.sort_order,
            "calculation_invalidated_count": invalidated,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateGradeError from None
    db.refresh(grade_band)
    return grade_band


def update_grade_band(
    db: Session,
    grading_scale_id: UUID,
    grade_band_id: UUID,
    payload: GradeBandUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> GradeBand:
    grading_scale = get_grading_scale(db, grading_scale_id, context)
    grade_band = get_grade_band(db, grading_scale_id, grade_band_id, context)
    changes = payload.model_dump(exclude_unset=True)

    effective_min = changes.get("min_score", grade_band.min_score)
    effective_max = changes.get("max_score", grade_band.max_score)
    if effective_max < effective_min:
        raise GradeBandRangeError

    if "grade" in changes and changes["grade"] != grade_band.grade:
        _ensure_unique_grade(
            db,
            grading_scale.school_id,
            grading_scale.id,
            changes["grade"],
            exclude_id=grade_band.id,
        )
    if "min_score" in changes or "max_score" in changes:
        _ensure_no_overlap(
            db,
            grading_scale.school_id,
            grading_scale.id,
            effective_min,
            effective_max,
            exclude_id=grade_band.id,
        )

    changed_fields = _apply_changes(
        grade_band,
        changes,
        UPDATABLE_GRADE_BAND_FIELDS,
    )
    if not changed_fields:
        return grade_band

    invalidated = (
        invalidate_result_calculations(db, school_id=grading_scale.school_id)
        if grading_scale.is_default
        else 0
    )
    write_audit(
        db,
        actor=actor,
        school_id=grading_scale.school_id,
        action="school.grade_band_updated",
        entity_type="grade_band",
        entity_id=str(grade_band.id),
        details={
            "changed_fields": sorted(changed_fields),
            "calculation_invalidated_count": invalidated,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateGradeError from None
    db.refresh(grade_band)
    return grade_band


def _ensure_unique_component_code(
    db: Session,
    school_id: UUID,
    code: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(AssessmentComponent.id).where(
        AssessmentComponent.school_id == school_id,
        AssessmentComponent.code == code,
    )
    if exclude_id is not None:
        statement = statement.where(AssessmentComponent.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateAssessmentComponentCodeError


def _ensure_unique_grading_scale_name(
    db: Session,
    school_id: UUID,
    name: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(GradingScale.id).where(
        GradingScale.school_id == school_id,
        func.lower(GradingScale.name) == name.lower(),
    )
    if exclude_id is not None:
        statement = statement.where(GradingScale.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateGradingScaleNameError


def _ensure_unique_grade(
    db: Session,
    school_id: UUID,
    grading_scale_id: UUID,
    grade: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(GradeBand.id).where(
        GradeBand.school_id == school_id,
        GradeBand.grading_scale_id == grading_scale_id,
        GradeBand.grade == grade,
    )
    if exclude_id is not None:
        statement = statement.where(GradeBand.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateGradeError


def _ensure_no_overlap(
    db: Session,
    school_id: UUID,
    grading_scale_id: UUID,
    min_score: Decimal,
    max_score: Decimal,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(GradeBand).where(
        GradeBand.school_id == school_id,
        GradeBand.grading_scale_id == grading_scale_id,
    )
    if exclude_id is not None:
        statement = statement.where(GradeBand.id != exclude_id)

    for existing in db.scalars(statement).all():
        if min_score <= existing.max_score and max_score >= existing.min_score:
            raise GradeBandOverlapError


def _demote_other_default_scales(
    db: Session,
    school_id: UUID,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = update(GradingScale).where(
        GradingScale.school_id == school_id,
        GradingScale.is_default.is_(True),
    )
    if exclude_id is not None:
        statement = statement.where(GradingScale.id != exclude_id)
    db.execute(statement.values(is_default=False))


def _apply_changes(
    record: object,
    changes: dict[str, object],
    updatable_fields: tuple[str, ...],
) -> list[str]:
    changed_fields: list[str] = []
    for field_name in updatable_fields:
        if field_name not in changes:
            continue
        value = changes[field_name]
        if getattr(record, field_name) != value:
            setattr(record, field_name, value)
            changed_fields.append(field_name)
    return changed_fields


def _school_id(context: TenantContext) -> UUID:
    school_id = context.school_id
    if school_id is None:
        raise ValueError("A school context is required for assessment setup operations.")
    return school_id


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise
