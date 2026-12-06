from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.academic import ClassArm, ClassLevel, Subject
from app.models.identity import User
from app.schemas.academic_structure import (
    ClassArmCreateRequest,
    ClassArmUpdateRequest,
    ClassLevelCreateRequest,
    ClassLevelUpdateRequest,
    SubjectCreateRequest,
    SubjectUpdateRequest,
)
from app.services.audit import RequestMetadata, write_audit
from app.tenancy.context import TenantContext
from app.tenancy.queries import get_tenant_record, scoped_select


class AcademicStructureError(Exception):
    status_code = 400
    default_detail = "Academic structure operation failed."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class DuplicateClassLevelNameError(AcademicStructureError):
    status_code = 409
    default_detail = "A class level with this name already exists."


class DuplicateClassArmNameError(AcademicStructureError):
    status_code = 409
    default_detail = "A class arm with this name already exists in the class level."


class DuplicateSubjectCodeError(AcademicStructureError):
    status_code = 409
    default_detail = "A subject with this code already exists."


class DuplicateSubjectNameError(AcademicStructureError):
    status_code = 409
    default_detail = "A subject with this name already exists."


class ClassArmNotFoundError(AcademicStructureError):
    status_code = 404
    default_detail = "Class arm not found."


UPDATABLE_CLASS_LEVEL_FIELDS = ("name", "code", "section", "level_order", "is_active")
UPDATABLE_CLASS_ARM_FIELDS = ("name", "capacity", "is_active")
UPDATABLE_SUBJECT_FIELDS = ("name", "code", "description", "is_active")


def list_class_levels(db: Session, context: TenantContext) -> list[ClassLevel]:
    statement = scoped_select(ClassLevel, context).order_by(
        ClassLevel.level_order,
        ClassLevel.name,
    )
    return list(db.scalars(statement).all())


def get_class_level(
    db: Session,
    class_level_id: UUID,
    context: TenantContext,
) -> ClassLevel:
    return get_tenant_record(db, ClassLevel, class_level_id, context)


def create_class_level(
    db: Session,
    payload: ClassLevelCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> ClassLevel:
    school_id = _school_id(context)
    _ensure_unique_class_level_name(db, school_id, payload.name)

    class_level = ClassLevel(
        school_id=school_id,
        name=payload.name,
        code=payload.code,
        section=payload.section,
        level_order=payload.level_order,
        is_active=payload.is_active,
    )
    db.add(class_level)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateClassLevelNameError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.class_level_created",
        entity_type="class_level",
        entity_id=str(class_level.id),
        details={
            "name": class_level.name,
            "code": class_level.code,
            "section": class_level.section.value,
            "level_order": class_level.level_order,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(class_level)
    return class_level


def update_class_level(
    db: Session,
    class_level_id: UUID,
    payload: ClassLevelUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> ClassLevel:
    class_level = get_class_level(db, class_level_id, context)
    changes = payload.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] != class_level.name:
        _ensure_unique_class_level_name(
            db,
            class_level.school_id,
            changes["name"],
            exclude_id=class_level.id,
        )

    changed_fields = _apply_changes(
        class_level,
        changes,
        UPDATABLE_CLASS_LEVEL_FIELDS,
    )
    if not changed_fields:
        return class_level

    write_audit(
        db,
        actor=actor,
        school_id=class_level.school_id,
        action="school.class_level_updated",
        entity_type="class_level",
        entity_id=str(class_level.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateClassLevelNameError from None
    db.refresh(class_level)
    return class_level


def list_class_arms(
    db: Session,
    class_level_id: UUID,
    context: TenantContext,
) -> list[ClassArm]:
    class_level = get_class_level(db, class_level_id, context)
    statement = (
        select(ClassArm)
        .where(
            ClassArm.school_id == class_level.school_id,
            ClassArm.class_level_id == class_level.id,
        )
        .order_by(ClassArm.name)
    )
    return list(db.scalars(statement).all())


def get_class_arm(
    db: Session,
    class_level_id: UUID,
    class_arm_id: UUID,
    context: TenantContext,
) -> ClassArm:
    class_arm = get_tenant_record(db, ClassArm, class_arm_id, context)
    if class_arm.class_level_id != class_level_id:
        raise ClassArmNotFoundError
    return class_arm


def create_class_arm(
    db: Session,
    class_level_id: UUID,
    payload: ClassArmCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> ClassArm:
    class_level = get_class_level(db, class_level_id, context)
    _ensure_unique_class_arm_name(
        db,
        class_level.school_id,
        class_level.id,
        payload.name,
    )

    class_arm = ClassArm(
        school_id=class_level.school_id,
        class_level_id=class_level.id,
        name=payload.name,
        capacity=payload.capacity,
        is_active=payload.is_active,
    )
    db.add(class_arm)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateClassArmNameError from None

    write_audit(
        db,
        actor=actor,
        school_id=class_level.school_id,
        action="school.class_arm_created",
        entity_type="class_arm",
        entity_id=str(class_arm.id),
        details={
            "class_level_id": str(class_level.id),
            "name": class_arm.name,
            "capacity": class_arm.capacity,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(class_arm)
    return class_arm


def update_class_arm(
    db: Session,
    class_level_id: UUID,
    class_arm_id: UUID,
    payload: ClassArmUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> ClassArm:
    class_level = get_class_level(db, class_level_id, context)
    class_arm = get_class_arm(db, class_level_id, class_arm_id, context)
    changes = payload.model_dump(exclude_unset=True)

    if "name" in changes and changes["name"] != class_arm.name:
        _ensure_unique_class_arm_name(
            db,
            class_level.school_id,
            class_level.id,
            changes["name"],
            exclude_id=class_arm.id,
        )

    changed_fields = _apply_changes(
        class_arm,
        changes,
        UPDATABLE_CLASS_ARM_FIELDS,
    )
    if not changed_fields:
        return class_arm

    write_audit(
        db,
        actor=actor,
        school_id=class_level.school_id,
        action="school.class_arm_updated",
        entity_type="class_arm",
        entity_id=str(class_arm.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateClassArmNameError from None
    db.refresh(class_arm)
    return class_arm


def list_subjects(db: Session, context: TenantContext) -> list[Subject]:
    statement = scoped_select(Subject, context).order_by(Subject.name, Subject.code)
    return list(db.scalars(statement).all())


def get_subject(
    db: Session,
    subject_id: UUID,
    context: TenantContext,
) -> Subject:
    return get_tenant_record(db, Subject, subject_id, context)


def create_subject(
    db: Session,
    payload: SubjectCreateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Subject:
    school_id = _school_id(context)
    _ensure_unique_subject_code(db, school_id, payload.code)
    _ensure_unique_subject_name(db, school_id, payload.name)

    subject = Subject(
        school_id=school_id,
        name=payload.name,
        code=payload.code,
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(subject)

    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise DuplicateSubjectCodeError from None

    write_audit(
        db,
        actor=actor,
        school_id=school_id,
        action="school.subject_created",
        entity_type="subject",
        entity_id=str(subject.id),
        details={
            "name": subject.name,
            "code": subject.code,
        },
        metadata=metadata,
    )
    _commit(db)
    db.refresh(subject)
    return subject


def update_subject(
    db: Session,
    subject_id: UUID,
    payload: SubjectUpdateRequest,
    *,
    context: TenantContext,
    actor: User,
    metadata: RequestMetadata,
) -> Subject:
    subject = get_subject(db, subject_id, context)
    changes = payload.model_dump(exclude_unset=True)

    if "code" in changes and changes["code"] != subject.code:
        _ensure_unique_subject_code(
            db,
            subject.school_id,
            changes["code"],
            exclude_id=subject.id,
        )
    if "name" in changes and changes["name"] != subject.name:
        _ensure_unique_subject_name(
            db,
            subject.school_id,
            changes["name"],
            exclude_id=subject.id,
        )

    changed_fields = _apply_changes(subject, changes, UPDATABLE_SUBJECT_FIELDS)
    if not changed_fields:
        return subject

    write_audit(
        db,
        actor=actor,
        school_id=subject.school_id,
        action="school.subject_updated",
        entity_type="subject",
        entity_id=str(subject.id),
        details={"changed_fields": sorted(changed_fields)},
        metadata=metadata,
    )
    try:
        _commit(db)
    except IntegrityError:
        raise DuplicateSubjectCodeError from None
    db.refresh(subject)
    return subject


def _ensure_unique_class_level_name(
    db: Session,
    school_id: UUID,
    name: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(ClassLevel.id).where(
        ClassLevel.school_id == school_id,
        ClassLevel.name == name,
    )
    if exclude_id is not None:
        statement = statement.where(ClassLevel.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateClassLevelNameError


def _ensure_unique_class_arm_name(
    db: Session,
    school_id: UUID,
    class_level_id: UUID,
    name: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(ClassArm.id).where(
        ClassArm.school_id == school_id,
        ClassArm.class_level_id == class_level_id,
        ClassArm.name == name,
    )
    if exclude_id is not None:
        statement = statement.where(ClassArm.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateClassArmNameError


def _ensure_unique_subject_code(
    db: Session,
    school_id: UUID,
    code: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(Subject.id).where(
        Subject.school_id == school_id,
        Subject.code == code,
    )
    if exclude_id is not None:
        statement = statement.where(Subject.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateSubjectCodeError


def _ensure_unique_subject_name(
    db: Session,
    school_id: UUID,
    name: str,
    *,
    exclude_id: UUID | None = None,
) -> None:
    statement = select(Subject.id).where(
        Subject.school_id == school_id,
        func.lower(Subject.name) == name.lower(),
    )
    if exclude_id is not None:
        statement = statement.where(Subject.id != exclude_id)
    if db.scalar(statement) is not None:
        raise DuplicateSubjectNameError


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
        raise ValueError("A school context is required for academic structure operations.")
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
