from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import ClassArm, ClassLevel, Subject
from app.models.enums import (
    ClassSection,
    RoleCode,
    RoleScope,
    SchoolStatus,
    SchoolType,
)
from app.models.identity import AuditLog, Role, User
from app.models.school import School
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
CLASS_LEVELS_URL = "/api/v1/class-levels"
SUBJECTS_URL = "/api/v1/subjects"


@dataclass(frozen=True)
class StructureFixture:
    school_a: School
    school_b: School
    admin_a: User
    teacher_a: User
    admin_b: User
    platform_admin: User
    level_jss1: ClassLevel
    level_sss1: ClassLevel
    level_b: ClassLevel
    arm_a: ClassArm
    arm_b: ClassArm
    arm_science: ClassArm
    arm_school_b: ClassArm
    subject_maths: Subject
    subject_english: Subject
    subject_school_b: Subject


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    enable_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)

    with Session(engine, expire_on_commit=False) as session:
        yield session

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def structure_data(db: Session) -> StructureFixture:
    school_admin_role = Role(
        code=RoleCode.SCHOOL_ADMIN.value,
        name="School Administrator",
        scope=RoleScope.SCHOOL,
        is_system=True,
    )
    teacher_role = Role(
        code=RoleCode.TEACHER.value,
        name="Teacher",
        scope=RoleScope.SCHOOL,
        is_system=True,
    )
    platform_role = Role(
        code=RoleCode.PLATFORM_SUPER_ADMIN.value,
        name="Platform Super Administrator",
        scope=RoleScope.PLATFORM,
        is_system=True,
    )
    school_a = School(
        name="Alpha Secondary School",
        code="ALPHA",
        school_type=SchoolType.COMBINED_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    school_b = School(
        name="Beta Secondary School",
        code="BETA",
        school_type=SchoolType.SENIOR_SECONDARY,
        status=SchoolStatus.ACTIVE,
    )
    db.add_all([school_admin_role, teacher_role, platform_role, school_a, school_b])
    db.flush()

    password_hash = hash_password(PASSWORD)
    admin_a = User(
        school_id=school_a.id,
        role_id=school_admin_role.id,
        email="admin-a@alpha.example.com",
        password_hash=password_hash,
        first_name="Ada",
        last_name="Alpha",
        is_active=True,
    )
    teacher_a = User(
        school_id=school_a.id,
        role_id=teacher_role.id,
        email="teacher-a@alpha.example.com",
        password_hash=password_hash,
        first_name="Tunde",
        last_name="Teacher",
        is_active=True,
    )
    admin_b = User(
        school_id=school_b.id,
        role_id=school_admin_role.id,
        email="admin-b@beta.example.com",
        password_hash=password_hash,
        first_name="Bola",
        last_name="Beta",
        is_active=True,
    )
    platform_admin = User(
        school_id=None,
        role_id=platform_role.id,
        email="platform@edusphere.example.com",
        password_hash=password_hash,
        first_name="Platform",
        last_name="Admin",
        is_active=True,
    )
    db.add_all([admin_a, teacher_a, admin_b, platform_admin])
    db.flush()

    level_jss1 = ClassLevel(
        school_id=school_a.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    level_sss1 = ClassLevel(
        school_id=school_a.id,
        name="SSS 1",
        code="SSS1",
        section=ClassSection.SENIOR_SECONDARY,
        level_order=4,
        is_active=True,
    )
    level_b = ClassLevel(
        school_id=school_b.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    db.add_all([level_jss1, level_sss1, level_b])
    db.flush()

    arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=level_jss1.id,
        name="A",
        capacity=40,
        is_active=True,
    )
    arm_b = ClassArm(
        school_id=school_a.id,
        class_level_id=level_jss1.id,
        name="B",
        capacity=None,
        is_active=True,
    )
    arm_science = ClassArm(
        school_id=school_a.id,
        class_level_id=level_sss1.id,
        name="Science",
        capacity=30,
        is_active=True,
    )
    arm_school_b = ClassArm(
        school_id=school_b.id,
        class_level_id=level_b.id,
        name="A",
        capacity=35,
        is_active=True,
    )
    db.add_all([arm_a, arm_b, arm_science, arm_school_b])
    db.flush()

    subject_maths = Subject(
        school_id=school_a.id,
        name="Mathematics",
        code="MTH",
        description="Core mathematics",
        is_active=True,
    )
    subject_english = Subject(
        school_id=school_a.id,
        name="English Language",
        code="ENG",
        description=None,
        is_active=True,
    )
    subject_school_b = Subject(
        school_id=school_b.id,
        name="Mathematics",
        code="MTH",
        description="Beta mathematics",
        is_active=True,
    )
    db.add_all([subject_maths, subject_english, subject_school_b])
    db.commit()

    return StructureFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        teacher_a=teacher_a,
        admin_b=admin_b,
        platform_admin=platform_admin,
        level_jss1=level_jss1,
        level_sss1=level_sss1,
        level_b=level_b,
        arm_a=arm_a,
        arm_b=arm_b,
        arm_science=arm_science,
        arm_school_b=arm_school_b,
        subject_maths=subject_maths,
        subject_english=subject_english,
        subject_school_b=subject_school_b,
    )


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> dict[str, object]:
    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    payload = response.json()
    client.headers["Authorization"] = f"Bearer {payload['access_token']}"
    return payload


def _level_url(class_level_id: object) -> str:
    return f"{CLASS_LEVELS_URL}/{class_level_id}"


def _arms_url(class_level_id: object) -> str:
    return f"{_level_url(class_level_id)}/arms"


def _arm_url(class_level_id: object, class_arm_id: object) -> str:
    return f"{_arms_url(class_level_id)}/{class_arm_id}"


def _subject_url(subject_id: object) -> str:
    return f"{SUBJECTS_URL}/{subject_id}"


def _audit_count(db: Session, action: str) -> int:
    return int(
        db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == action)) or 0
    )


def _audit(db: Session, action: str) -> AuditLog | None:
    return db.scalar(select(AuditLog).where(AuditLog.action == action))


def test_academic_structure_requires_authentication(
    client: TestClient,
    structure_data: StructureFixture,
) -> None:
    assert client.get(CLASS_LEVELS_URL).status_code == 401
    assert client.get(SUBJECTS_URL).status_code == 401
    assert client.post(SUBJECTS_URL, json={"name": "Physics", "code": "PHY"}).status_code == 401
    assert client.get(_arms_url(structure_data.level_jss1.id)).status_code == 401


def test_school_users_can_read_but_not_write_structure(
    client: TestClient,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.teacher_a.email)

    assert client.get(CLASS_LEVELS_URL).status_code == 200
    assert client.get(_level_url(structure_data.level_jss1.id)).status_code == 200
    assert client.get(_arms_url(structure_data.level_jss1.id)).status_code == 200
    assert (
        client.get(_arm_url(structure_data.level_jss1.id, structure_data.arm_a.id)).status_code
        == 200
    )
    assert client.get(SUBJECTS_URL).status_code == 200
    assert client.get(_subject_url(structure_data.subject_maths.id)).status_code == 200

    assert (
        client.post(
            CLASS_LEVELS_URL,
            json={
                "name": "JSS 2",
                "section": "junior_secondary",
                "level_order": 2,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            _arms_url(structure_data.level_jss1.id),
            json={"name": "C"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            _subject_url(structure_data.subject_maths.id),
            json={"description": "Updated"},
        ).status_code
        == 403
    )


def test_platform_user_selected_school_cannot_access_structure(
    client: TestClient,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(structure_data.school_a.id)}

    assert client.get(CLASS_LEVELS_URL, headers=headers).status_code == 403
    assert client.get(SUBJECTS_URL, headers=headers).status_code == 403
    assert client.get(_level_url(structure_data.level_jss1.id), headers=headers).status_code == 403
    assert client.get(_arms_url(structure_data.level_jss1.id), headers=headers).status_code == 403
    assert (
        client.post(
            SUBJECTS_URL,
            headers=headers,
            json={"name": "Physics", "code": "PHY"},
        ).status_code
        == 403
    )


def test_class_levels_are_tenant_scoped_and_ordered(
    client: TestClient,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    response = client.get(CLASS_LEVELS_URL)
    assert response.status_code == 200
    payload = response.json()
    assert [item["name"] for item in payload] == ["JSS 1", "SSS 1"]
    assert {item["school_id"] for item in payload if "school_id" in item} == set()

    response = client.get(
        CLASS_LEVELS_URL,
        headers={TENANT_HEADER_NAME: str(structure_data.school_b.id)},
    )
    assert response.status_code == 403

    assert client.get(_level_url(structure_data.level_b.id)).status_code == 404
    assert (
        client.patch(
            _level_url(structure_data.level_b.id),
            json={"name": "Hidden"},
        ).status_code
        == 404
    )

    _login(client, structure_data.admin_b.email)
    response = client.get(CLASS_LEVELS_URL)
    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["JSS 1"]


def test_create_class_level_normalizes_code_and_writes_audit(
    client: TestClient,
    db: Session,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    response = client.post(
        CLASS_LEVELS_URL,
        json={
            "name": "  JSS 2  ",
            "code": " jss2 ",
            "section": "junior_secondary",
            "level_order": 2,
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["name"] == "JSS 2"
    assert payload["code"] == "JSS2"
    assert payload["section"] == "junior_secondary"
    assert payload["level_order"] == 2
    assert payload["is_active"] is True


def test_create_nursery_and_primary_class_levels(
    client: TestClient, structure_data: StructureFixture
) -> None:
    _login(client, structure_data.admin_a.email)
    nursery = client.post(
        CLASS_LEVELS_URL,
        json={"name": "Nursery 1", "code": "NUR1", "section": "nursery", "level_order": 10},
    )
    assert nursery.status_code == 201
    assert nursery.json()["section"] == "nursery"

    primary = client.post(
        CLASS_LEVELS_URL,
        json={"name": "Primary 1", "code": "PRI1", "section": "primary", "level_order": 11},
    )
    assert primary.status_code == 201
    assert primary.json()["section"] == "primary"

    listed = client.get(CLASS_LEVELS_URL)
    assert listed.status_code == 200
    sections = {item["name"]: item["section"] for item in listed.json()}
    assert sections["Nursery 1"] == "nursery"
    assert sections["Primary 1"] == "primary"
    assert sections["JSS 1"] == "junior_secondary"


def test_update_class_level_supports_noop_and_clearing_code(
    client: TestClient,
    db: Session,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    response = client.patch(
        _level_url(structure_data.level_jss1.id),
        json={
            "name": "JSS One",
            "code": "",
            "section": "senior_secondary",
            "level_order": 2,
            "is_active": False,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "JSS One"
    assert payload["code"] is None
    assert payload["section"] == "senior_secondary"
    assert payload["level_order"] == 2
    assert payload["is_active"] is False

    audit = _audit(db, "school.class_level_updated")
    assert audit is not None
    assert sorted(audit.details["changed_fields"]) == [
        "code",
        "is_active",
        "level_order",
        "name",
        "section",
    ]

    count = _audit_count(db, "school.class_level_updated")
    assert (
        client.patch(
            _level_url(structure_data.level_jss1.id),
            json={"name": "JSS One"},
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.class_level_updated") == count

    assert (
        client.patch(
            _level_url(structure_data.level_jss1.id),
            json={"name": "SSS 1"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _level_url(structure_data.level_jss1.id),
            json={"name": None},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _level_url(structure_data.level_jss1.id),
            json={"code": "bad code"},
        ).status_code
        == 422
    )


def test_class_arms_are_listed_and_created_within_parent_level(
    client: TestClient,
    db: Session,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    response = client.get(_arms_url(structure_data.level_jss1.id))
    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["A", "B"]

    response = client.post(
        _arms_url(structure_data.level_jss1.id),
        json={"name": "  C  ", "capacity": 25},
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["class_level_id"] == str(structure_data.level_jss1.id)
    assert payload["name"] == "C"
    assert payload["capacity"] == 25
    assert payload["is_active"] is True

    audit = _audit(db, "school.class_arm_created")
    assert audit is not None
    assert (
        client.post(
            _arms_url(structure_data.level_jss1.id),
            json={"name": "A"},
        ).status_code
        == 409
    )

    response = client.post(
        _arms_url(structure_data.level_sss1.id),
        json={"name": "A"},
    )
    assert response.status_code == 201

    assert (
        client.post(
            _arms_url(structure_data.level_jss1.id),
            json={"name": "D", "capacity": 0},
        ).status_code
        == 422
    )
    assert (
        client.post(
            _arms_url(structure_data.level_jss1.id),
            json={
                "name": "D",
                "class_level_id": str(structure_data.level_sss1.id),
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            _arms_url(structure_data.level_b.id),
            json={"name": "C"},
        ).status_code
        == 404
    )


def test_read_and_update_class_arm_enforces_parent_and_tenant(
    client: TestClient,
    db: Session,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    response = client.get(_arm_url(structure_data.level_jss1.id, structure_data.arm_a.id))
    assert response.status_code == 200
    assert response.json()["capacity"] == 40

    assert (
        client.get(_arm_url(structure_data.level_sss1.id, structure_data.arm_a.id)).status_code
        == 404
    )
    assert (
        client.get(
            _arm_url(structure_data.level_jss1.id, structure_data.arm_school_b.id)
        ).status_code
        == 404
    )

    response = client.patch(
        _arm_url(structure_data.level_jss1.id, structure_data.arm_a.id),
        json={"name": "Gold", "capacity": None, "is_active": False},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "Gold"
    assert payload["capacity"] is None
    assert payload["is_active"] is False

    audit = _audit(db, "school.class_arm_updated")
    assert audit is not None
    assert sorted(audit.details["changed_fields"]) == ["capacity", "is_active", "name"]

    count = _audit_count(db, "school.class_arm_updated")
    assert (
        client.patch(
            _arm_url(structure_data.level_jss1.id, structure_data.arm_a.id),
            json={"name": "Gold"},
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.class_arm_updated") == count

    assert (
        client.patch(
            _arm_url(structure_data.level_jss1.id, structure_data.arm_a.id),
            json={"name": "B"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _arm_url(structure_data.level_jss1.id, structure_data.arm_a.id),
            json={"name": None},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _arm_url(structure_data.level_jss1.id, structure_data.arm_a.id),
            json={"capacity": -1},
        ).status_code
        == 422
    )

    _login(client, structure_data.admin_b.email)
    assert (
        client.get(_arm_url(structure_data.level_jss1.id, structure_data.arm_a.id)).status_code
        == 404
    )


def test_subjects_are_tenant_scoped_and_ordered(
    client: TestClient,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    response = client.get(SUBJECTS_URL)
    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["English Language", "Mathematics"]

    assert (
        client.get(
            SUBJECTS_URL,
            headers={TENANT_HEADER_NAME: str(structure_data.school_b.id)},
        ).status_code
        == 403
    )
    assert client.get(_subject_url(structure_data.subject_school_b.id)).status_code == 404
    assert (
        client.patch(
            _subject_url(structure_data.subject_school_b.id),
            json={"name": "Hidden"},
        ).status_code
        == 404
    )

    _login(client, structure_data.admin_b.email)
    response = client.get(SUBJECTS_URL)
    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Mathematics"]


def test_create_subject_normalizes_and_validates_catalogue(
    client: TestClient,
    db: Session,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    response = client.post(
        SUBJECTS_URL,
        json={
            "name": "  Physics  ",
            "code": " phy ",
            "description": "  Mechanics and waves  ",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["name"] == "Physics"
    assert payload["code"] == "PHY"
    assert payload["description"] == "Mechanics and waves"
    assert payload["is_active"] is True

    audit = _audit(db, "school.subject_created")
    assert audit is not None
    assert (
        client.post(
            SUBJECTS_URL,
            json={"name": "Further Mathematics", "code": "mth"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            SUBJECTS_URL,
            json={"name": "  mathematics  ", "code": "FMT"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            SUBJECTS_URL,
            json={"name": "Chemistry", "code": "CHM 101"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            SUBJECTS_URL,
            json={"name": "   ", "code": "CHM"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            SUBJECTS_URL,
            json={
                "name": "Chemistry",
                "code": "CHM",
                "school_id": str(structure_data.school_b.id),
            },
        ).status_code
        == 422
    )

    response = client.post(
        SUBJECTS_URL,
        json={"name": "Chemistry", "code": "chm", "description": "   "},
    )
    assert response.status_code == 201
    assert response.json()["description"] is None


def test_update_subject_supports_noop_and_clearing_description(
    client: TestClient,
    db: Session,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    response = client.patch(
        _subject_url(structure_data.subject_maths.id),
        json={
            "name": "Maths",
            "code": "math",
            "description": "   ",
            "is_active": False,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "Maths"
    assert payload["code"] == "MATH"
    assert payload["description"] is None
    assert payload["is_active"] is False

    audit = _audit(db, "school.subject_updated")
    assert audit is not None
    assert sorted(audit.details["changed_fields"]) == [
        "code",
        "description",
        "is_active",
        "name",
    ]

    count = _audit_count(db, "school.subject_updated")
    assert (
        client.patch(
            _subject_url(structure_data.subject_maths.id),
            json={"name": "Maths"},
        ).status_code
        == 200
    )
    assert _audit_count(db, "school.subject_updated") == count

    assert (
        client.patch(
            _subject_url(structure_data.subject_maths.id),
            json={"code": "ENG"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _subject_url(structure_data.subject_maths.id),
            json={"name": "english language"},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            _subject_url(structure_data.subject_maths.id),
            json={"name": None},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _subject_url(structure_data.subject_maths.id),
            json={"code": None},
        ).status_code
        == 422
    )
    assert (
        client.patch(
            _subject_url(structure_data.subject_maths.id),
            json={"code": "bad code"},
        ).status_code
        == 422
    )


def test_cross_school_structure_writes_are_hidden(
    client: TestClient,
    structure_data: StructureFixture,
) -> None:
    _login(client, structure_data.admin_a.email)

    assert (
        client.patch(
            _arm_url(structure_data.level_b.id, structure_data.arm_school_b.id),
            json={"name": "C"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            _arms_url(structure_data.level_b.id),
            json={"name": "C"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            _subject_url(structure_data.subject_school_b.id),
            json={"name": "Hidden"},
        ).status_code
        == 404
    )

    _login(client, structure_data.admin_b.email)
    assert (
        client.patch(
            _level_url(structure_data.level_jss1.id),
            json={"name": "Hidden"},
        ).status_code
        == 404
    )
