import json
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.academic import AcademicSession, AcademicTerm, ClassArm, ClassLevel
from app.models.assessment import GradeBand, GradingScale, Result
from app.models.assessment_config import (
    AssessmentConfig,
    AssessmentConfigComponent,
    PerformanceRemarkTemplate,
    StudentTermOutcome,
)
from app.models.assignments import ClassTeacherAssignment
from app.models.enrollment import Enrollment
from app.models.enums import ClassSection, EnrollmentStatus, ResultStatus, RoleCode
from app.models.identity import User
from app.models.people import Teacher
from app.schemas.assessment_config import (
    AssessmentConfigComponentInput,
    AssessmentConfigCreateRequest,
    AssessmentConfigProfile,
    AssessmentConfigUpdateRequest,
    GradeBandInput,
    PerformanceRemarkInput,
    PrincipalRemarkRequest,
    PromotionDecisionRequest,
)
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import scoped_select

CENT = Decimal("0.01")
HUNDRED = Decimal("100.00")

DEFAULT_COMPONENTS = (
    ("CA1", "First Continuous Assessment", "continuous_assessment", "10.00", 1),
    ("CA2", "Second Continuous Assessment", "continuous_assessment", "10.00", 2),
    ("CA3", "Third Continuous Assessment", "continuous_assessment", "10.00", 3),
    ("EXAM", "Examination", "examination", "70.00", 4),
)
DEFAULT_BANDS = (
    ("75.00", "100.00", "A", "Excellent", 1),
    ("65.00", "74.99", "B", "Very Good", 2),
    ("55.00", "64.99", "C", "Good", 3),
    ("45.00", "54.99", "D", "Fair", 4),
    ("40.00", "44.99", "E", "Pass", 5),
    ("0.00", "39.99", "F", "Fail", 6),
)
DEFAULT_REMARKS = (
    ("95.00", "100.00", "Outstanding performance. Keep it up!", 1),
    ("85.00", "94.99", "Excellent performance. Maintain the standard.", 2),
    ("75.00", "84.99", "Excellent result. Keep working hard.", 3),
    ("65.00", "74.99", "Very good performance. Aim higher.", 4),
    ("55.00", "64.99", "Good performance. Keep improving.", 5),
    ("45.00", "54.99", "Fair performance. More effort is required.", 6),
    ("40.00", "44.99", "Satisfactory performance. Greater effort is encouraged.", 7),
    (
        "0.00",
        "39.99",
        "Performance needs improvement. Additional academic support is recommended.",
        8,
    ),
)
FORM_MASTER_REMARK_OPTIONS = (
    "An excellent and hardworking student.",
    "A disciplined and dedicated learner.",
    "Demonstrates steady academic improvement.",
    "Participates actively in classroom activities.",
    "Shows great potential and should remain focused.",
    "Needs to improve concentration during lessons.",
    "Requires more practice and consistent study.",
    "Would benefit from additional academic guidance.",
)
PRINCIPAL_REMARK_OPTIONS = {
    "A": "Exceptional achievement. Congratulations!",
    "B": "An impressive result. Keep it up.",
    "C": "An impressive result. Keep it up.",
    "D": "Commendable performance. Aim for excellence.",
    "E": "Good progress. Keep working hard.",
    "F": "Encouraged to put more effort into studies.",
}
PRINCIPAL_REMARK_BY_GRADE = {
    "A": "Exceptional achievement. Congratulations!",
    "B": "An impressive result. Keep it up.",
    "C": "Commendable performance. Aim for excellence.",
    "D": "Good progress. Keep working hard.",
    "E": "Encouraged to put more effort into studies.",
    "F": "Additional guidance and academic support are recommended.",
}
DEFAULT_PRINCIPAL_TITLES = {
    ClassSection.NURSERY: "Head Teacher's Remark",
    ClassSection.PRIMARY: "Head Teacher's Remark",
    ClassSection.JUNIOR_SECONDARY: "Principal's Remark",
    ClassSection.SENIOR_SECONDARY: "Principal's Remark",
}


class AssessmentConfigError(Exception):
    status_code = 400
    default_detail = "Assessment configuration error."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


def _decimal(value: object) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def default_components() -> list[AssessmentConfigComponentInput]:
    return [
        AssessmentConfigComponentInput(
            name=name,
            code=code,
            component_type=component_type,
            max_score=max_score,
            sort_order=sort_order,
        )
        for code, name, component_type, max_score, sort_order in DEFAULT_COMPONENTS
    ]


def default_bands() -> list[GradeBandInput]:
    return [
        GradeBandInput(
            min_score=min_score,
            max_score=max_score,
            grade=grade,
            interpretation=interpretation,
            sort_order=sort_order,
        )
        for min_score, max_score, grade, interpretation, sort_order in DEFAULT_BANDS
    ]


def default_remarks() -> list[PerformanceRemarkInput]:
    return [
        PerformanceRemarkInput(
            min_score=min_score, max_score=max_score, remark=remark, sort_order=sort_order
        )
        for min_score, max_score, remark, sort_order in DEFAULT_REMARKS
    ]


def _validate_components(components: list[AssessmentConfigComponentInput]) -> None:
    codes = [item.code for item in components]
    if len(codes) != len(set(codes)):
        raise AssessmentConfigError("Assessment component codes must be unique.")
    total = sum((item.max_score for item in components if item.is_active), Decimal("0.00"))
    if total != HUNDRED:
        raise AssessmentConfigError(
            "Active assessment component maximum scores must add up to 100."
        )


def _validate_ranges(items: list, label: str) -> None:
    ordered = sorted(items, key=lambda item: item.min_score)
    if not ordered:
        raise AssessmentConfigError(f"At least one {label} is required.")
    if ordered[0].min_score != Decimal("0.00"):
        raise AssessmentConfigError(f"{label.capitalize()} must start at 0.")
    if ordered[-1].max_score != HUNDRED:
        raise AssessmentConfigError(f"{label.capitalize()} must end at 100.")
    for current, following in zip(ordered, ordered[1:], strict=False):
        if current.min_score > current.max_score:
            raise AssessmentConfigError(f"{label.capitalize()} ranges are invalid.")
        expected_next_min = (current.max_score + CENT).quantize(CENT)
        if following.min_score != expected_next_min:
            raise AssessmentConfigError(
                f"{label.capitalize()} must cover every score from 0 to 100 "
                "without gaps or overlaps."
            )


def _validate_bands(bands: list[GradeBandInput]) -> None:
    grades = [item.grade for item in bands]
    if len(grades) != len(set(grades)):
        raise AssessmentConfigError("Grade labels must be unique.")
    _validate_ranges(bands, "grade band")


def _validate_remarks(remarks: list[PerformanceRemarkInput]) -> None:
    _validate_ranges([item for item in remarks if item.is_active], "performance remark")


def _create_grading_scale(
    db: Session,
    school_id: UUID,
    name: str,
    bands: list[GradeBandInput],
) -> GradingScale:
    scale = GradingScale(
        school_id=school_id,
        name=name[:100],
        description="School-configured grading scale.",
        is_default=False,
    )
    db.add(scale)
    db.flush()
    _replace_bands(db, school_id, scale.id, bands)
    return scale


def _replace_bands(
    db: Session, school_id: UUID, scale_id: UUID, bands: list[GradeBandInput]
) -> None:
    db.execute(
        delete(GradeBand).where(
            GradeBand.school_id == school_id, GradeBand.grading_scale_id == scale_id
        )
    )
    for band in sorted(bands, key=lambda item: item.min_score):
        db.add(
            GradeBand(
                school_id=school_id,
                grading_scale_id=scale_id,
                grade=band.grade,
                min_score=band.min_score,
                max_score=band.max_score,
                remark=band.interpretation,
                sort_order=band.sort_order,
            )
        )


def _replace_components(
    db: Session,
    school_id: UUID,
    config_id: UUID,
    components: list[AssessmentConfigComponentInput],
) -> None:
    db.execute(
        delete(AssessmentConfigComponent).where(
            AssessmentConfigComponent.school_id == school_id,
            AssessmentConfigComponent.assessment_config_id == config_id,
        )
    )
    for item in components:
        db.add(
            AssessmentConfigComponent(
                school_id=school_id,
                assessment_config_id=config_id,
                name=item.name,
                code=item.code,
                component_type=item.component_type,
                max_score=item.max_score,
                sort_order=item.sort_order,
                is_active=item.is_active,
            )
        )


def _replace_remarks(
    db: Session,
    school_id: UUID,
    config_id: UUID,
    remarks: list[PerformanceRemarkInput],
) -> None:
    db.execute(
        delete(PerformanceRemarkTemplate).where(
            PerformanceRemarkTemplate.school_id == school_id,
            PerformanceRemarkTemplate.assessment_config_id == config_id,
        )
    )
    for item in remarks:
        db.add(
            PerformanceRemarkTemplate(
                school_id=school_id,
                assessment_config_id=config_id,
                min_score=item.min_score,
                max_score=item.max_score,
                remark=item.remark,
                sort_order=item.sort_order,
                is_active=item.is_active,
            )
        )


def create_config(
    db: Session,
    payload: AssessmentConfigCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AssessmentConfigProfile:
    components = payload.components
    bands = payload.grade_bands
    remarks = payload.performance_remarks or default_remarks()
    _validate_components(components)
    _validate_bands(bands)
    _validate_remarks(remarks)
    school_id = context.school_id

    scale_id = payload.grading_scale_id
    if scale_id:
        selected_scale = db.scalar(
            scoped_select(GradingScale, context).where(GradingScale.id == scale_id)
        )
        if selected_scale is None:
            raise AssessmentConfigError("The selected grading scale does not exist.")
        _replace_bands(db, school_id, scale_id, bands)
    else:
        scale_id = _create_grading_scale(db, school_id, f"{payload.name} grading scale", bands).id

    config = AssessmentConfig(
        school_id=school_id,
        name=payload.name,
        class_section=payload.class_section.value if payload.class_section else None,
        session_id=payload.session_id,
        term_id=payload.term_id,
        class_level_id=payload.class_level_id,
        grading_scale_id=scale_id,
        grading_mode=payload.grading_mode,
        minimum_passing_score=payload.minimum_passing_score,
        max_obtainable_score=HUNDRED,
        show_class_position=payload.show_class_position,
        is_active=payload.is_active,
        next_resumption_date=payload.next_resumption_date,
        principal_remark_title=payload.principal_remark_title,
    )
    db.add(config)
    db.flush()
    _replace_components(db, school_id, config.id, components)
    _replace_remarks(db, school_id, config.id, remarks)
    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.assessment_config_created",
        entity_type="assessment_config",
        entity_id=str(config.id),
        details={"name": config.name, "class_section": config.class_section},
        metadata=metadata,
    )
    db.commit()
    db.refresh(config)
    return get_config(db, config.id, context)


def get_config(db: Session, config_id: UUID, context: TenantContext) -> AssessmentConfigProfile:
    config = db.scalar(
        scoped_select(AssessmentConfig, context).where(AssessmentConfig.id == config_id)
    )
    if config is None:
        raise AssessmentConfigError("Assessment configuration not found.")
    return _profile(db, config)


def list_configs(db: Session, context: TenantContext) -> list[AssessmentConfigProfile]:
    configs = db.scalars(
        scoped_select(AssessmentConfig, context).order_by(
            AssessmentConfig.name, AssessmentConfig.id
        )
    ).all()
    return [_profile(db, config) for config in configs]


def _profile(db: Session, config: AssessmentConfig) -> AssessmentConfigProfile:
    components = db.scalars(
        select(AssessmentConfigComponent)
        .where(
            AssessmentConfigComponent.school_id == config.school_id,
            AssessmentConfigComponent.assessment_config_id == config.id,
        )
        .order_by(AssessmentConfigComponent.sort_order, AssessmentConfigComponent.code)
    ).all()
    bands: list[GradeBand] = []
    if config.grading_scale_id:
        bands = db.scalars(
            select(GradeBand)
            .where(
                GradeBand.school_id == config.school_id,
                GradeBand.grading_scale_id == config.grading_scale_id,
            )
            .order_by(GradeBand.sort_order, GradeBand.min_score)
        ).all()
    remarks = db.scalars(
        select(PerformanceRemarkTemplate)
        .where(
            PerformanceRemarkTemplate.school_id == config.school_id,
            PerformanceRemarkTemplate.assessment_config_id == config.id,
        )
        .order_by(PerformanceRemarkTemplate.sort_order, PerformanceRemarkTemplate.min_score)
    ).all()
    return AssessmentConfigProfile.model_validate(
        {
            **{column.name: getattr(config, column.name) for column in config.__table__.columns},
            "components": components,
            "grade_bands": bands,
            "performance_remarks": remarks,
        }
    )


def update_config(
    db: Session,
    config_id: UUID,
    payload: AssessmentConfigUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> AssessmentConfigProfile:
    config = db.scalar(
        scoped_select(AssessmentConfig, context).where(AssessmentConfig.id == config_id)
    )
    if config is None:
        raise AssessmentConfigError("Assessment configuration not found.")
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    nested = {
        key: changes.pop(key)
        for key in ("components", "grade_bands", "performance_remarks")
        if key in changes
    }
    for key, value in changes.items():
        if key == "class_section" and value is not None:
            value = value.value if isinstance(value, ClassSection) else value
        setattr(config, key, value)

    if "components" in nested:
        _validate_components(nested["components"])
        _replace_components(db, config.school_id, config.id, nested["components"])
    if "grade_bands" in nested:
        _validate_bands(nested["grade_bands"])
        if not config.grading_scale_id:
            scale = _create_grading_scale(
                db, config.school_id, f"{config.name} grading scale", nested["grade_bands"]
            )
            config.grading_scale_id = scale.id
        else:
            _replace_bands(db, config.school_id, config.grading_scale_id, nested["grade_bands"])
    if "performance_remarks" in nested:
        _validate_remarks(nested["performance_remarks"])
        _replace_remarks(db, config.school_id, config.id, nested["performance_remarks"])

    from app.services.results import invalidate_result_calculations

    invalidate_result_calculations(db, school_id=config.school_id, term_id=config.term_id)
    write_audit(
        db,
        actor=actor,
        school_id=config.school_id,
        action="school.assessment_config_updated",
        entity_type="assessment_config",
        entity_id=str(config.id),
        details={"changed_fields": sorted(changes.keys()) + sorted(nested.keys())},
        metadata=metadata,
    )
    db.commit()
    db.refresh(config)
    return _profile(db, config)


def resolve_config(
    db: Session,
    *,
    school_id: UUID,
    term: AcademicTerm,
    class_arm: ClassArm | None,
) -> AssessmentConfig | None:
    level = None
    if class_arm is not None:
        level = db.get(ClassLevel, class_arm.class_level_id)
    section = level.section.value if level and getattr(level.section, "value", None) else None
    if section is None and level is not None:
        section = str(level.section)
    candidates = db.scalars(
        select(AssessmentConfig).where(
            AssessmentConfig.school_id == school_id,
            AssessmentConfig.is_active.is_(True),
        )
    ).all()

    def score(config: AssessmentConfig) -> int:
        value = 0
        if config.term_id == term.id:
            value += 8
        elif config.term_id is None:
            value += 2
        if config.session_id == term.session_id:
            value += 4
        elif config.session_id is None:
            value += 1
        if class_arm is not None and config.class_level_id == class_arm.class_level_id:
            value += 2
        if section and config.class_section == section:
            value += 1
        return value

    ranked = [config for config in candidates if score(config) >= 2]
    if not ranked:
        return None
    return sorted(ranked, key=lambda config: (score(config), config.created_at), reverse=True)[0]


def components_for_config(
    db: Session,
    config: AssessmentConfig | None,
    *,
    school_id: UUID,
) -> dict[UUID, AssessmentConfigComponent]:
    if config is None:
        return {}
    return {
        item.id: item
        for item in db.scalars(
            select(AssessmentConfigComponent).where(
                AssessmentConfigComponent.school_id == school_id,
                AssessmentConfigComponent.assessment_config_id == config.id,
                AssessmentConfigComponent.is_active.is_(True),
            )
        ).all()
    }


def bands_for_config(
    db: Session,
    config: AssessmentConfig | None,
    *,
    school_id: UUID,
) -> list[GradeBand]:
    if config is None or not config.grading_scale_id:
        return []
    return list(
        db.scalars(
            select(GradeBand)
            .where(
                GradeBand.school_id == school_id,
                GradeBand.grading_scale_id == config.grading_scale_id,
            )
            .order_by(GradeBand.sort_order, GradeBand.min_score)
        ).all()
    )


def remarks_for_config(
    db: Session,
    config: AssessmentConfig | None,
    *,
    school_id: UUID,
) -> list[PerformanceRemarkTemplate]:
    if config is None:
        return []
    return list(
        db.scalars(
            select(PerformanceRemarkTemplate)
            .where(
                PerformanceRemarkTemplate.school_id == school_id,
                PerformanceRemarkTemplate.assessment_config_id == config.id,
                PerformanceRemarkTemplate.is_active.is_(True),
            )
            .order_by(PerformanceRemarkTemplate.sort_order, PerformanceRemarkTemplate.min_score)
        ).all()
    )


def automatic_remark(percentage: Decimal, templates: list[PerformanceRemarkTemplate]) -> str | None:
    for template in sorted(templates, key=lambda item: item.min_score):
        if template.min_score <= percentage <= template.max_score:
            return template.remark
    return None


def principal_title(config: AssessmentConfig | None, section: str | None) -> str:
    if config and config.principal_remark_title:
        return config.principal_remark_title
    try:
        return DEFAULT_PRINCIPAL_TITLES[ClassSection(section)]
    except (ValueError, KeyError):
        return "Principal's Remark"


def _form_master_class_arms(
    db: Session,
    actor: User,
    school_id: UUID,
    session_id: UUID | None = None,
) -> set[UUID]:
    teacher = db.scalar(
        select(Teacher).where(Teacher.school_id == school_id, Teacher.user_id == actor.id)
    )
    if teacher is None:
        return set()
    if session_id is None:
        session_id = db.scalar(
            select(AcademicSession.id).where(
                AcademicSession.school_id == school_id,
                AcademicSession.is_active.is_(True),
            )
        )
    if session_id is None:
        return set()
    return set(
        db.scalars(
            select(ClassTeacherAssignment.class_arm_id).where(
                ClassTeacherAssignment.school_id == school_id,
                ClassTeacherAssignment.teacher_id == teacher.id,
                ClassTeacherAssignment.session_id == session_id,
            )
        ).all()
    )


def form_master_class_arm_ids(
    db: Session,
    actor: User,
    school_id: UUID,
    session_id: UUID | None = None,
) -> set[UUID]:
    return _form_master_class_arms(db, actor, school_id, session_id)


def _require_editable_outcome(outcome: StudentTermOutcome) -> None:
    if outcome.is_published:
        raise AssessmentConfigError("Published results are historical and cannot be changed.")


def _upsert_outcome(
    db: Session,
    *,
    school_id: UUID,
    enrollment_id: UUID,
    term_id: UUID,
    **values: object,
) -> StudentTermOutcome:
    outcome = db.scalar(
        select(StudentTermOutcome).where(
            StudentTermOutcome.school_id == school_id,
            StudentTermOutcome.enrollment_id == enrollment_id,
            StudentTermOutcome.term_id == term_id,
        )
    )
    if outcome is None:
        outcome = StudentTermOutcome(
            school_id=school_id,
            enrollment_id=enrollment_id,
            term_id=term_id,
        )
        db.add(outcome)
        db.flush()
    _require_editable_outcome(outcome)
    for key, value in values.items():
        setattr(outcome, key, value)
    return outcome


def save_form_master_remarks(
    db: Session,
    context: TenantContext,
    actor: User,
    *,
    remark: str,
    enrollment_ids: list[UUID] | None,
    enrollment_id: UUID | None = None,
) -> list[StudentTermOutcome]:
    if actor.role.code != RoleCode.TEACHER:
        raise AssessmentConfigError("Only assigned Form Masters may save Form Master remarks.")
    school_id = context.school_id
    allowed = _form_master_class_arms(db, actor, school_id)
    if not allowed:
        raise AssessmentConfigError("No active Form Master assignment was found.")
    target_ids = enrollment_ids or ([enrollment_id] if enrollment_id else [])
    if not target_ids:
        raise AssessmentConfigError("Select at least one student.")
    enrollments = db.scalars(
        select(Enrollment).where(
            Enrollment.school_id == school_id,
            Enrollment.id.in_(target_ids),
        )
    ).all()
    if len(enrollments) != len(set(target_ids)) or any(
        item.class_arm_id not in allowed or item.status != EnrollmentStatus.ACTIVE
        for item in enrollments
    ):
        raise AssessmentConfigError("Some students are outside your assigned classes.")
    term = db.scalar(
        select(AcademicTerm).where(
            AcademicTerm.school_id == school_id,
            AcademicTerm.is_active.is_(True),
        )
    )
    if term is None:
        raise AssessmentConfigError("No active academic term is configured.")
    outcomes = []
    for enrollment in enrollments:
        outcomes.append(
            _upsert_outcome(
                db,
                school_id=school_id,
                enrollment_id=enrollment.id,
                term_id=term.id,
                class_arm_id=enrollment.class_arm_id,
                session_id=enrollment.session_id,
                form_master_remark=remark,
                form_master_reviewed_by_id=actor.id,
                form_master_reviewed_at=datetime.now(UTC),
            )
        )
    return outcomes


def save_principal_remarks(
    db: Session,
    context: TenantContext,
    actor: User,
    payload: PrincipalRemarkRequest | PromotionDecisionRequest,
) -> list[StudentTermOutcome]:
    if actor.role.code not in (RoleCode.SCHOOL_ADMIN, RoleCode.PRINCIPAL):
        raise AssessmentConfigError("Only the school admin or principal may save this remark.")
    school_id = context.school_id
    target_ids = payload.enrollment_ids or []
    if not target_ids:
        raise AssessmentConfigError("Select at least one student.")
    enrollments = db.scalars(
        select(Enrollment.id).where(
            Enrollment.school_id == school_id, Enrollment.id.in_(target_ids)
        )
    ).all()
    if len(enrollments) != len(set(target_ids)):
        raise AssessmentConfigError("Some students do not belong to this school.")
    term = db.scalar(
        select(AcademicTerm).where(
            AcademicTerm.school_id == school_id,
            AcademicTerm.is_active.is_(True),
        )
    )
    if term is None:
        raise AssessmentConfigError("No active academic term is configured.")
    values: dict[str, object] = {}
    if isinstance(payload, PrincipalRemarkRequest):
        values["principal_remark"] = payload.remark
        values["principal_remark_by_id"] = actor.id
        values["principal_remark_at"] = datetime.now(UTC)
        if payload.promotion_status:
            values["promotion_status"] = payload.promotion_status
    else:
        values["promotion_status"] = payload.promotion_status
    return [
        _upsert_outcome(
            db,
            school_id=school_id,
            enrollment_id=enrollment_id,
            term_id=term.id,
            **values,
        )
        for enrollment_id in target_ids
    ]


def build_class_outcomes(
    db: Session,
    *,
    school_id: UUID,
    term: AcademicTerm,
    class_arm: ClassArm,
    results: list,
    config: AssessmentConfig | None,
    components: dict[UUID, AssessmentConfigComponent],
    bands: list[GradeBand],
    remarks: list[PerformanceRemarkTemplate],
) -> list[StudentTermOutcome]:
    by_enrollment: dict[UUID, list] = {}
    for result in results:
        by_enrollment.setdefault(result.enrollment_id, []).append(result)
    group = list(
        db.scalars(
            select(Enrollment).where(
                Enrollment.school_id == school_id,
                Enrollment.class_arm_id == class_arm.id,
                Enrollment.session_id == term.session_id,
                Enrollment.status == EnrollmentStatus.ACTIVE,
            )
        ).all()
    )
    maximum = sum((item.max_score for item in components.values()), Decimal("0.00")) or HUNDRED
    draft: list[tuple[StudentTermOutcome, Decimal]] = []
    for enrollment in group:
        enrollment_results = by_enrollment.get(enrollment.id, [])
        obtained = sum(
            (item.total_score or Decimal("0.00") for item in enrollment_results), Decimal("0.00")
        )
        offered = len(enrollment_results)
        total_obtainable = maximum * offered
        percentage = (
            (obtained / total_obtainable * HUNDRED).quantize(CENT, rounding=ROUND_HALF_UP)
            if total_obtainable
            else Decimal("0.00")
        )
        band = next(
            (item for item in bands if item.min_score <= percentage <= item.max_score),
            None,
        )
        minimum = config.minimum_passing_score if config else Decimal("40.00")
        passed = sum(
            1
            for item in enrollment_results
            if item.total_score is not None and item.total_score >= minimum
        )
        snapshot = {
            "config_id": str(config.id) if config else None,
            "grading_scale_id": str(config.grading_scale_id) if config else None,
            "components": [
                {"id": str(item.id), "code": item.code, "max_score": str(item.max_score)}
                for item in components.values()
            ],
            "bands": [
                {
                    "grade": item.grade,
                    "min_score": str(item.min_score),
                    "max_score": str(item.max_score),
                    "interpretation": item.remark,
                }
                for item in bands
            ],
            "minimum_passing_score": str(config.minimum_passing_score) if config else "40.00",
        }
        outcome = _upsert_outcome(
            db,
            school_id=school_id,
            enrollment_id=enrollment.id,
            term_id=term.id,
            class_arm_id=class_arm.id,
            session_id=term.session_id,
            total_obtained=obtained,
            total_obtainable=total_obtainable,
            percentage=percentage,
            overall_grade=band.grade if band else None,
            overall_grade_remark=band.remark if band else None,
            automatic_remark=automatic_remark(percentage, remarks),
            subjects_offered=offered,
            subjects_passed=passed,
            subjects_failed=offered - passed,
            next_resumption_date=config.next_resumption_date if config else None,
            grading_snapshot=json.dumps(snapshot, sort_keys=True),
        )
        draft.append((outcome, percentage))

    if config is None or config.show_class_position:
        ordered = sorted(draft, key=lambda item: (-item[1], str(item[0].enrollment_id)))
        position = 0
        previous: Decimal | None = None
        for index, (outcome, percentage) in enumerate(ordered, start=1):
            if previous is None or percentage != previous:
                position = index
                previous = percentage
            outcome.class_position = position
    else:
        for outcome, _ in draft:
            outcome.class_position = None
    return [item[0] for item in draft]


def mark_published_if_complete(
    db: Session,
    *,
    school_id: UUID,
    enrollment_id: UUID,
    term_id: UUID,
) -> None:
    outcome = db.scalar(
        select(StudentTermOutcome).where(
            StudentTermOutcome.school_id == school_id,
            StudentTermOutcome.enrollment_id == enrollment_id,
            StudentTermOutcome.term_id == term_id,
        )
    )
    if outcome is None or outcome.is_published:
        return
    published_count = db.scalar(
        select(func.count()).where(
            Result.school_id == school_id,
            Result.enrollment_id == enrollment_id,
            Result.term_id == term_id,
            Result.status == ResultStatus.PUBLISHED,
        )
    )
    if published_count and published_count >= outcome.subjects_offered:
        outcome.is_published = True
