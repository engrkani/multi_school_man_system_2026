from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.academic import AcademicSession, AcademicTerm, ClassArm, Subject
from app.models.assessment import (
    AssessmentComponent,
    GradeBand,
    GradingScale,
    Result,
    ResultScore,
    ResultStatusHistory,
)
from app.models.assignments import ClassTeacherAssignment, SubjectAssignment
from app.models.enrollment import Enrollment
from app.models.enums import EnrollmentStatus, ResultStatus, RoleCode
from app.models.identity import User
from app.models.people import Student, Teacher
from app.schemas.results import (
    ResultCalculationRequest,
    ResultCreateRequest,
    ResultScoreInput,
    ResultUpdateRequest,
)
from app.services import assessment_configs
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, school_has_active_principal, scoped_select


class ResultError(Exception):
    status_code = 400
    default_detail = "Result operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateResultError(ResultError):
    status_code = 409
    default_detail = "A result already exists for this enrollment, term, and subject."


class ResultNotAllowedError(ResultError):
    status_code = 409
    default_detail = "This result entry is not allowed."


class ResultAuthorizationError(ResultError):
    status_code = 403
    default_detail = "You are not authorized to enter results for this class and subject."


class ResultNotEditableError(ResultError):
    status_code = 409
    default_detail = "Only draft results can be edited."


class ResultScoreError(ResultError):
    status_code = 422
    default_detail = "A component score is invalid."


class ResultConflictError(ResultError):
    status_code = 409
    default_detail = "The result conflicts with an existing record."


class ResultCalculationError(ResultError):
    status_code = 409
    default_detail = "Results could not be calculated."


class ResultCalculationIncompleteError(ResultCalculationError):
    status_code = 422
    default_detail = "All active assessment components must have scores before calculating."


class ResultCalculationConfigurationError(ResultCalculationError):
    default_detail = "The school grading setup is incomplete."


class ResultTransitionError(ResultError):
    status_code = 409
    default_detail = "This result status transition is not allowed."


class ResultTransitionAuthorizationError(ResultError):
    status_code = 403
    default_detail = "You are not authorized to perform this result workflow action."


@dataclass(frozen=True)
class _TransitionSpec:
    previous_status: ResultStatus
    allowed_roles: tuple[RoleCode, ...]
    actor_field: str
    timestamp_field: str
    action: str
    default_note: str
    action_verb: str


_TRANSITION_SPECS: dict[ResultStatus, _TransitionSpec] = {
    ResultStatus.SUBMITTED: _TransitionSpec(
        previous_status=ResultStatus.DRAFT,
        allowed_roles=(RoleCode.TEACHER,),
        actor_field="submitted_by_id",
        timestamp_field="submitted_at",
        action="school.result_submitted",
        default_note="Submitted for verification.",
        action_verb="submitted",
    ),
    ResultStatus.VERIFIED: _TransitionSpec(
        previous_status=ResultStatus.SUBMITTED,
        allowed_roles=(RoleCode.SCHOOL_ADMIN,),
        actor_field="verified_by_id",
        timestamp_field="verified_at",
        action="school.result_verified",
        default_note="Verified by school administrator.",
        action_verb="verified",
    ),
    ResultStatus.APPROVED: _TransitionSpec(
        previous_status=ResultStatus.VERIFIED,
        allowed_roles=(RoleCode.PRINCIPAL, RoleCode.SCHOOL_ADMIN),
        actor_field="approved_by_id",
        timestamp_field="approved_at",
        action="school.result_approved",
        default_note="Approved by principal.",
        action_verb="approved",
    ),
    ResultStatus.PUBLISHED: _TransitionSpec(
        previous_status=ResultStatus.APPROVED,
        allowed_roles=(RoleCode.SCHOOL_ADMIN,),
        actor_field="published_by_id",
        timestamp_field="published_at",
        action="school.result_published",
        default_note="Published by school administrator.",
        action_verb="published",
    ),
}


def _teacher_result_scope(
    db: Session, context: TenantContext, actor: User
) -> tuple[set[tuple[UUID, UUID]], set[tuple[UUID, UUID, UUID]]] | None:
    if actor.role.code in {
        RoleCode.SCHOOL_ADMIN.value,
        RoleCode.PRINCIPAL.value,
        RoleCode.ACCOUNTANT.value,
    }:
        return None
    if actor.role.code != RoleCode.TEACHER.value:
        return set(), set()
    teacher = db.scalar(
        select(Teacher).where(
            Teacher.school_id == context.school_id,
            Teacher.user_id == actor.id,
            Teacher.is_active.is_(True),
        )
    )
    if teacher is None:
        return set(), set()
    form_pairs = {
        (row.session_id, row.class_arm_id)
        for row in db.scalars(
            select(ClassTeacherAssignment).where(
                ClassTeacherAssignment.school_id == context.school_id,
                ClassTeacherAssignment.teacher_id == teacher.id,
            )
        ).all()
    }
    subject_assignments = {
        (row.session_id, row.class_arm_id, row.subject_id)
        for row in db.scalars(
            select(SubjectAssignment).where(
                SubjectAssignment.school_id == context.school_id,
                SubjectAssignment.teacher_id == teacher.id,
            )
        ).all()
    }
    return form_pairs, subject_assignments


def _can_read_result(
    scope: tuple[set[tuple[UUID, UUID]], set[tuple[UUID, UUID, UUID]]] | None,
    result: Result,
) -> bool:
    if scope is None:
        return True
    form_pairs, subject_assignments = scope
    enrollment_pair = (result.enrollment.session_id, result.enrollment.class_arm_id)
    return (
        enrollment_pair in form_pairs
        or (
            *enrollment_pair,
            result.subject_id,
        )
        in subject_assignments
    )


def list_results(db: Session, context: TenantContext, *, actor: User | None = None) -> list[Result]:
    statement = (
        scoped_select(Result, context)
        .options(*_profile_options())
        .join(Enrollment, Result.enrollment_id == Enrollment.id)
        .join(Student, Enrollment.student_id == Student.id)
        .join(AcademicTerm, Result.term_id == AcademicTerm.id)
        .join(Subject, Result.subject_id == Subject.id)
        .order_by(
            AcademicTerm.start_date.desc(),
            Subject.name,
            Student.last_name,
            Student.first_name,
        )
    )
    results = list(db.scalars(statement).all())
    if actor is None:
        return results
    scope = _teacher_result_scope(db, context, actor)
    if scope is None:
        return results
    return [result for result in results if _can_read_result(scope, result)]


def get_result(
    db: Session,
    result_id: UUID,
    context: TenantContext,
    *,
    actor: User | None = None,
) -> Result:
    result = db.scalar(
        scoped_select(Result, context)
        .options(*_profile_options())
        .where(Result.id == result_id)
        .execution_options(populate_existing=True)
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    if actor is not None:
        scope = _teacher_result_scope(db, context, actor)
        if not _can_read_result(scope, result):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Resource not found.",
            )
    return result


def create_result(
    db: Session,
    payload: ResultCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Result:
    enrollment = _get_enrollment(db, payload.enrollment_id, context)
    term = get_tenant_record(db, AcademicTerm, payload.term_id, context)
    subject = get_tenant_record(db, Subject, payload.subject_id, context)

    if term.session_id != enrollment.session_id:
        raise ResultNotAllowedError(
            "The selected term does not belong to the enrollment's academic session."
        )
    if not subject.is_active:
        raise ResultNotAllowedError("Results can only be entered for an active subject.")
    _validate_active_score_period(enrollment, term)

    _authorize_result_writer(
        db,
        actor,
        school_id=enrollment.school_id,
        session_id=enrollment.session_id,
        class_arm_id=enrollment.class_arm_id,
        subject_id=subject.id,
    )
    _ensure_unique_result(
        db,
        enrollment.school_id,
        enrollment.id,
        term.id,
        subject.id,
    )
    components = _resolve_score_components(db, payload.scores, context)

    result = Result(
        school_id=enrollment.school_id,
        enrollment_id=enrollment.id,
        term_id=term.id,
        subject_id=subject.id,
        status=ResultStatus.DRAFT,
        entered_by_id=actor.id,
    )
    db.add(result)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateResultError from None

    for score_input in payload.scores:
        db.add(
            ResultScore(
                school_id=enrollment.school_id,
                result_id=result.id,
                component_id=score_input.component_id,
                score=score_input.score,
            )
        )
    db.add(
        ResultStatusHistory(
            school_id=enrollment.school_id,
            result_id=result.id,
            from_status=None,
            to_status=ResultStatus.DRAFT,
            changed_by_id=actor.id,
            note="Initial result entry.",
        )
    )

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ResultConflictError from None

    invalidated = invalidate_result_calculations(
        db,
        school_id=enrollment.school_id,
        term_id=term.id,
        class_arm_id=enrollment.class_arm_id,
        subject_id=subject.id,
    )
    write_audit(
        db,
        actor=actor,
        school_id=enrollment.school_id,
        action="school.result_created",
        entity_type="result",
        entity_id=str(result.id),
        details={
            "enrollment_id": str(enrollment.id),
            "student_id": str(enrollment.student_id),
            "session_id": str(enrollment.session_id),
            "term_id": str(term.id),
            "subject_id": str(subject.id),
            "class_arm_id": str(enrollment.class_arm_id),
            "status": result.status.value,
            "score_component_ids": sorted(str(item) for item in components),
            "score_count": len(components),
            "calculation_invalidated_count": invalidated,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateResultError from None
    return get_result(db, result.id, context)


def update_result(
    db: Session,
    result_id: UUID,
    payload: ResultUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Result:
    result = get_result(db, result_id, context)
    if result.status != ResultStatus.DRAFT:
        raise ResultNotEditableError

    _authorize_result_writer(
        db,
        actor,
        school_id=result.school_id,
        session_id=result.enrollment.session_id,
        class_arm_id=result.enrollment.class_arm_id,
        subject_id=result.subject_id,
    )
    _validate_active_score_period(result.enrollment, result.term)

    changes = payload.model_dump(exclude_unset=True)
    if "scores" not in changes:
        return result

    components = _resolve_score_components(db, payload.scores or [], context)
    changed = _replace_scores(db, result, payload.scores or [])
    if not changed:
        return result

    invalidated = invalidate_result_calculations(
        db,
        school_id=result.school_id,
        term_id=result.term_id,
        class_arm_id=result.enrollment.class_arm_id,
        subject_id=result.subject_id,
    )
    write_audit(
        db,
        actor=actor,
        school_id=result.school_id,
        action="school.result_updated",
        entity_type="result",
        entity_id=str(result.id),
        details={
            "changed_fields": ["scores"],
            "score_component_ids": sorted(str(item) for item in components),
            "score_count": len(components),
            "calculation_invalidated_count": invalidated,
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise ResultConflictError from None
    return get_result(db, result.id, context)


def calculate_results(
    db: Session,
    payload: ResultCalculationRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> list[Result]:
    term = get_tenant_record(db, AcademicTerm, payload.term_id, context)
    class_arm = get_tenant_record(db, ClassArm, payload.class_arm_id, context)
    subject = get_tenant_record(db, Subject, payload.subject_id, context)

    results = list(
        db.scalars(
            scoped_select(Result, context)
            .options(*_profile_options())
            .join(Enrollment, Result.enrollment_id == Enrollment.id)
            .where(
                Result.term_id == term.id,
                Result.subject_id == subject.id,
                Enrollment.school_id == term.school_id,
                Enrollment.class_arm_id == class_arm.id,
            )
            .order_by(Result.id)
        ).all()
    )
    if not results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No results found for the selected class arm, term, and subject.",
        )
    if any(result.status != ResultStatus.DRAFT for result in results):
        raise ResultCalculationError("Only draft results can be calculated.")

    if (
        actor.role.code != RoleCode.TEACHER
        or class_arm.id
        not in assessment_configs.form_master_class_arm_ids(
            db, actor, context.school_id, term.session_id
        )
    ):
        raise ResultCalculationError("Only the assigned Form Master may calculate class results.")
    session = db.get(AcademicSession, term.session_id)
    if not term.is_active or session is None or not session.is_active:
        raise ResultCalculationError(
            "Results can only be calculated for the active academic period."
        )

    config = assessment_configs.resolve_config(
        db,
        school_id=context.school_id,
        term=term,
        class_arm=class_arm,
    )
    config_components = assessment_configs.components_for_config(
        db, config, school_id=context.school_id
    )
    max_score_overrides: dict[UUID, Decimal] = {}
    if config_components:
        global_components = {
            component.code: component
            for component in db.scalars(
                scoped_select(AssessmentComponent, context).where(
                    AssessmentComponent.school_id == context.school_id,
                    AssessmentComponent.code.in_(
                        [component.code for component in config_components.values()]
                    ),
                    AssessmentComponent.is_active.is_(True),
                )
            ).all()
        }
        components = {}
        for configured in config_components.values():
            component = global_components.get(configured.code)
            if component is None:
                continue
            components[component.id] = component
            max_score_overrides[component.id] = configured.max_score
        if len(components) != len(config_components):
            raise ResultCalculationConfigurationError(
                "Configured assessment components are missing matching global components."
            )
    else:
        components = _active_components(db, context)
    if not components:
        raise ResultCalculationConfigurationError("No active assessment components are configured.")
    bands = assessment_configs.bands_for_config(db, config, school_id=context.school_id)
    grading_scale_id = config.grading_scale_id if config and config.grading_scale_id else None
    if not bands:
        grading_scale = _default_grading_scale(db, context)
        bands = grading_scale.bands
        grading_scale_id = grading_scale.id
    max_total = sum(
        (
            max_score_overrides.get(component_id, component.max_score)
            for component_id, component in components.items()
        ),
        Decimal("0.00"),
    )
    computed_at = datetime.now(UTC)
    calculations: list[tuple[Result, Decimal, GradeBand]] = []

    for result in results:
        total_score = _calculate_total_score(result, components, max_total, max_score_overrides)
        grade_band = _grade_band_from_bands(bands, total_score)
        calculations.append((result, total_score, grade_band))

    for result, total_score, grade_band in calculations:
        result.total_score = total_score
        result.grade = grade_band.grade
        result.grade_remark = grade_band.remark
        result.computed_at = computed_at

    _apply_subject_positions(results)
    assessment_configs.build_class_outcomes(
        db,
        school_id=context.school_id,
        term=term,
        class_arm=class_arm,
        results=results,
        config=config,
        components=config_components or components,
        bands=bands,
        remarks=assessment_configs.remarks_for_config(db, config, school_id=context.school_id),
    )

    write_audit(
        db,
        actor=actor,
        school_id=term.school_id,
        action="school.results_calculated",
        entity_type="result_group",
        entity_id=str(subject.id),
        details={
            "term_id": str(term.id),
            "class_arm_id": str(class_arm.id),
            "subject_id": str(subject.id),
            "grading_scale_id": str(grading_scale_id) if grading_scale_id else "",
            "assessment_component_ids": sorted(str(item) for item in components),
            "result_ids": sorted(str(result.id) for result in results),
            "calculated_count": len(results),
            "computed_at": computed_at.isoformat(),
        },
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise ResultCalculationError from None
    return sorted(
        results,
        key=lambda result: (
            result.subject_position or 0,
            result.enrollment.student.last_name,
            result.enrollment.student.first_name,
            str(result.id),
        ),
    )


def submit_result(
    db: Session,
    result_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
    note: str | None = None,
) -> Result:
    return _transition_result(
        db,
        result_id,
        target_status=ResultStatus.SUBMITTED,
        context=context,
        actor=actor,
        metadata=metadata,
        note=note,
    )


def verify_result(
    db: Session,
    result_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
    note: str | None = None,
) -> Result:
    return _transition_result(
        db,
        result_id,
        target_status=ResultStatus.VERIFIED,
        context=context,
        actor=actor,
        metadata=metadata,
        note=note,
    )


def approve_result(
    db: Session,
    result_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
    note: str | None = None,
) -> Result:
    if actor.role.code == RoleCode.SCHOOL_ADMIN:
        if context.school_id is None or school_has_active_principal(db, context.school_id):
            raise ResultTransitionAuthorizationError(
                "A principal must approve this result."
            )
        fallback_note = "Approved by school administrator because no principal is configured."
        note = f"{note} {fallback_note}" if note else fallback_note
    return _transition_result(
        db,
        result_id,
        target_status=ResultStatus.APPROVED,
        context=context,
        actor=actor,
        metadata=metadata,
        note=note,
    )


def publish_result(
    db: Session,
    result_id: UUID,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
    note: str | None = None,
) -> Result:
    return _transition_result(
        db,
        result_id,
        target_status=ResultStatus.PUBLISHED,
        context=context,
        actor=actor,
        metadata=metadata,
        note=note,
    )


def invalidate_result_calculations(
    db: Session,
    *,
    school_id: UUID,
    term_id: UUID | None = None,
    class_arm_id: UUID | None = None,
    subject_id: UUID | None = None,
) -> int:
    statement = update(Result).where(
        Result.school_id == school_id,
        Result.status != ResultStatus.PUBLISHED,
    )
    if term_id is not None:
        statement = statement.where(Result.term_id == term_id)
    if subject_id is not None:
        statement = statement.where(Result.subject_id == subject_id)
    if class_arm_id is not None:
        enrollment_ids = select(Enrollment.id).where(
            Enrollment.school_id == school_id,
            Enrollment.class_arm_id == class_arm_id,
        )
        statement = statement.where(Result.enrollment_id.in_(enrollment_ids))

    outcome = db.execute(
        statement.values(
            total_score=None,
            grade=None,
            grade_remark=None,
            subject_position=None,
            computed_at=None,
        )
    )
    return max(outcome.rowcount or 0, 0)


def _active_components(
    db: Session,
    context: TenantContext,
) -> dict[UUID, AssessmentComponent]:
    components = db.scalars(
        scoped_select(AssessmentComponent, context)
        .where(AssessmentComponent.is_active.is_(True))
        .order_by(AssessmentComponent.sort_order, AssessmentComponent.code)
    ).all()
    return {component.id: component for component in components}


def _default_grading_scale(
    db: Session,
    context: TenantContext,
) -> GradingScale:
    grading_scale = db.scalar(
        scoped_select(GradingScale, context)
        .options(selectinload(GradingScale.bands))
        .where(GradingScale.is_default.is_(True))
        .execution_options(populate_existing=True)
    )
    if grading_scale is None:
        raise ResultCalculationConfigurationError("No default grading scale is configured.")
    if not grading_scale.bands:
        raise ResultCalculationConfigurationError("The default grading scale has no grade bands.")
    return grading_scale


def _calculate_total_score(
    result: Result,
    components: dict[UUID, AssessmentComponent],
    max_total: Decimal,
    max_score_overrides: dict[UUID, Decimal] | None = None,
) -> Decimal:
    overrides = max_score_overrides or {}
    scores_by_component = {score.component_id: score for score in result.scores}
    extra_component_ids = set(scores_by_component) - set(components)
    if extra_component_ids:
        raise ResultCalculationError(
            f"Result {result.id} contains scores for inactive or unavailable components."
        )

    missing_component_ids = set(components) - set(scores_by_component)
    if missing_component_ids:
        missing_codes = sorted(components[item].code for item in missing_component_ids)
        raise ResultCalculationIncompleteError(
            f"Result {result.id} is missing scores for: {', '.join(missing_codes)}."
        )

    for component_id, component in components.items():
        maximum = overrides.get(component_id, component.max_score)
        if scores_by_component[component_id].score > maximum:
            raise ResultCalculationError(
                f"Result {result.id} has a score above the current maximum for "
                f"component {component.code}."
            )

    score_total = sum(
        (score.score for score in scores_by_component.values()),
        Decimal("0.00"),
    )
    return (score_total * Decimal("100.00") / max_total).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def _grade_band_from_bands(bands: list[GradeBand], total_score: Decimal) -> GradeBand:
    for band in sorted(bands, key=lambda item: (item.sort_order, -item.min_score, item.grade)):
        if band.min_score <= total_score <= band.max_score:
            return band
    raise ResultCalculationConfigurationError("No grade band covers the calculated score.")


def _grade_band_for_total(
    grading_scale: GradingScale,
    total_score: Decimal,
) -> GradeBand:
    bands = sorted(
        grading_scale.bands,
        key=lambda band: (band.sort_order, -band.min_score, band.grade),
    )
    for band in bands:
        if band.min_score <= total_score <= band.max_score:
            return band
    raise ResultCalculationConfigurationError("No grade band covers the calculated score.")


def _apply_subject_positions(results: list[Result]) -> None:
    ordered = sorted(
        results,
        key=lambda result: (
            -result.total_score,
            result.enrollment.student.last_name,
            result.enrollment.student.first_name,
            str(result.id),
        ),
    )
    previous_total: Decimal | None = None
    previous_position = 0
    for index, result in enumerate(ordered, start=1):
        if previous_total is None or result.total_score != previous_total:
            previous_position = index
            previous_total = result.total_score
        result.subject_position = previous_position


def _get_enrollment(
    db: Session,
    enrollment_id: UUID,
    context: TenantContext,
) -> Enrollment:
    enrollment = db.scalar(
        scoped_select(Enrollment, context)
        .options(
            joinedload(Enrollment.student),
            joinedload(Enrollment.session),
            joinedload(Enrollment.class_arm).joinedload(ClassArm.class_level),
        )
        .where(Enrollment.id == enrollment_id)
    )
    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return enrollment


def _validate_active_score_period(enrollment: Enrollment, term: AcademicTerm) -> None:
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise ResultNotAllowedError("Scores can only be entered for active enrollments.")
    if not enrollment.session.is_active:
        raise ResultNotAllowedError("Scores can only be entered for the active academic session.")
    if not term.is_active:
        raise ResultNotAllowedError("Scores can only be entered for the active academic term.")


def _authorize_result_writer(
    db: Session,
    actor: User,
    *,
    school_id: UUID,
    session_id: UUID,
    class_arm_id: UUID,
    subject_id: UUID,
) -> None:
    if actor.role.code != RoleCode.TEACHER.value:
        raise ResultAuthorizationError

    teacher = db.scalar(
        select(Teacher).where(
            Teacher.school_id == school_id,
            Teacher.user_id == actor.id,
        )
    )
    if teacher is None or not teacher.is_active:
        raise ResultAuthorizationError(
            "A linked active teacher profile is required to enter results."
        )

    assignment_id = db.scalar(
        select(SubjectAssignment.id).where(
            SubjectAssignment.school_id == school_id,
            SubjectAssignment.session_id == session_id,
            SubjectAssignment.class_arm_id == class_arm_id,
            SubjectAssignment.subject_id == subject_id,
            SubjectAssignment.teacher_id == teacher.id,
        )
    )
    if assignment_id is None:
        raise ResultAuthorizationError


def _ensure_unique_result(
    db: Session,
    school_id: UUID,
    enrollment_id: UUID,
    term_id: UUID,
    subject_id: UUID,
) -> None:
    statement = select(Result.id).where(
        Result.school_id == school_id,
        Result.enrollment_id == enrollment_id,
        Result.term_id == term_id,
        Result.subject_id == subject_id,
    )
    if db.scalar(statement) is not None:
        raise DuplicateResultError


def _resolve_score_components(
    db: Session,
    scores: list[ResultScoreInput],
    context: TenantContext,
) -> dict[UUID, AssessmentComponent]:
    component_ids = {score.component_id for score in scores}
    if not component_ids:
        return {}

    components = {
        component.id: component
        for component in db.scalars(
            scoped_select(AssessmentComponent, context).where(
                AssessmentComponent.id.in_(component_ids)
            )
        ).all()
    }
    if len(components) != len(component_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )

    for score_input in scores:
        component = components[score_input.component_id]
        if not component.is_active:
            raise ResultScoreError(f"Assessment component {component.code} is inactive.")
        _validate_score(score_input.score, component)

    return components


def _validate_score(score: Decimal, component: AssessmentComponent) -> None:
    if score > component.max_score:
        raise ResultScoreError(
            f"Score for component {component.code} cannot exceed its maximum score."
        )


def _replace_scores(
    db: Session,
    result: Result,
    scores: list[ResultScoreInput],
) -> bool:
    existing_by_component = {score.component_id: score for score in result.scores}
    input_by_component = {score.component_id: score for score in scores}
    changed = False

    for component_id, score_input in input_by_component.items():
        existing = existing_by_component.get(component_id)
        if existing is None:
            db.add(
                ResultScore(
                    school_id=result.school_id,
                    result_id=result.id,
                    component_id=component_id,
                    score=score_input.score,
                )
            )
            changed = True
        elif existing.score != score_input.score:
            existing.score = score_input.score
            changed = True

    for component_id, existing in existing_by_component.items():
        if component_id not in input_by_component:
            db.delete(existing)
            changed = True

    return changed


def _transition_result(
    db: Session,
    result_id: UUID,
    *,
    target_status: ResultStatus,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
    note: str | None,
) -> Result:
    spec = _TRANSITION_SPECS[target_status]
    _require_transition_role(actor, spec.allowed_roles)
    result = _get_result_for_transition(db, result_id, context)

    if result.status != spec.previous_status:
        raise ResultTransitionError(
            f"Only {spec.previous_status.value} results can be {spec.action_verb}."
        )

    if target_status is ResultStatus.SUBMITTED:
        if result.computed_at is None:
            raise ResultTransitionError("Only calculated results can be submitted.")
        enrollment = _get_enrollment(db, result.enrollment_id, context)
        _authorize_result_writer(
            db,
            actor,
            school_id=enrollment.school_id,
            session_id=enrollment.session_id,
            class_arm_id=enrollment.class_arm_id,
            subject_id=result.subject_id,
        )
        term = get_tenant_record(db, AcademicTerm, result.term_id, context)
        _validate_active_score_period(enrollment, term)

    previous_status = result.status
    acted_at = datetime.now(UTC)
    normalized_note = _normalize_transition_note(note)
    result.status = target_status
    setattr(result, spec.actor_field, actor.id)
    setattr(result, spec.timestamp_field, acted_at)
    if target_status is ResultStatus.PUBLISHED:
        assessment_configs.mark_published_if_complete(
            db,
            school_id=result.school_id,
            enrollment_id=result.enrollment_id,
            term_id=result.term_id,
        )
    db.add(
        ResultStatusHistory(
            school_id=result.school_id,
            result_id=result.id,
            from_status=previous_status,
            to_status=target_status,
            changed_by_id=actor.id,
            note=normalized_note or spec.default_note,
        )
    )

    details: dict[str, object] = {
        "result_id": str(result.id),
        "enrollment_id": str(result.enrollment_id),
        "term_id": str(result.term_id),
        "subject_id": str(result.subject_id),
        "from_status": previous_status.value,
        "to_status": target_status.value,
        "acted_at": acted_at.isoformat(),
    }
    if normalized_note:
        details["note"] = normalized_note
    write_audit(
        db,
        actor=actor,
        school_id=result.school_id,
        action=spec.action,
        entity_type="result",
        entity_id=str(result.id),
        details=details,
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise ResultTransitionError from None
    return get_result(db, result.id, context)


def _get_result_for_transition(
    db: Session,
    result_id: UUID,
    context: TenantContext,
) -> Result:
    result = db.scalar(
        scoped_select(Result, context).where(Result.id == result_id).with_for_update()
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resource not found.",
        )
    return result


def _require_transition_role(actor: User, allowed_roles: tuple[RoleCode, ...]) -> None:
    if actor.role.code not in {role.value for role in allowed_roles}:
        raise ResultTransitionAuthorizationError


def _normalize_transition_note(note: str | None) -> str | None:
    if note is None:
        return None
    return note.strip() or None


def _profile_options() -> tuple[object, ...]:
    return (
        joinedload(Result.enrollment).joinedload(Enrollment.student),
        joinedload(Result.enrollment).joinedload(Enrollment.session),
        joinedload(Result.enrollment)
        .joinedload(Enrollment.class_arm)
        .joinedload(ClassArm.class_level),
        joinedload(Result.term),
        joinedload(Result.subject),
        selectinload(Result.scores).joinedload(ResultScore.component),
        selectinload(Result.status_history),
    )


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise
