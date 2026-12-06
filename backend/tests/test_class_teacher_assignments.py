from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import AcademicSession, ClassArm, ClassLevel
from app.models.enums import ClassSection, RoleCode, RoleScope, SchoolStatus, SchoolType
from app.models.identity import AuditLog, Role, User
from app.models.people import Teacher
from app.models.school import School
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
URL = "/api/v1/class-teacher-assignments"


@dataclass(frozen=True)
class Fx:
    admin_a: User
    teacher_user_a: User
    teacher_user_a2: User
    admin_b: User
    session_a: AcademicSession
    arm_a: ClassArm
    teacher_a: Teacher
    teacher_a2: Teacher
    teacher_b: Teacher


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    enable_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def _user(school_id, role_id, email, first, last):
    return User(
        school_id=school_id, role_id=role_id, email=email,
        password_hash=hash_password(PASSWORD), first_name=first, last_name=last, is_active=True,
    )


@pytest.fixture
def fx(db: Session) -> Fx:
    roles = {
        c: Role(code=c.value, name=c.value, scope=RoleScope.SCHOOL, is_system=True)
        for c in [RoleCode.SCHOOL_ADMIN, RoleCode.TEACHER]
    }
    sa = School(
        name="Alpha School", code="ALPHA",
        school_type=SchoolType.COMBINED_SECONDARY, status=SchoolStatus.ACTIVE,
    )
    sb = School(
        name="Beta School", code="BETA",
        school_type=SchoolType.SENIOR_SECONDARY, status=SchoolStatus.ACTIVE,
    )
    db.add_all([*roles.values(), sa, sb])
    db.flush()
    admin_a = _user(sa.id, roles[RoleCode.SCHOOL_ADMIN].id, "admin-a@alpha.example.com", "A", "A")
    tu_a = _user(sa.id, roles[RoleCode.TEACHER].id, "teacher-a@alpha.example.com", "T", "A")
    tu_a2 = _user(sa.id, roles[RoleCode.TEACHER].id, "teacher-a2@alpha.example.com", "T2", "A")
    admin_b = _user(sb.id, roles[RoleCode.SCHOOL_ADMIN].id, "admin-b@beta.example.com", "B", "B")
    db.add_all([admin_a, tu_a, tu_a2, admin_b])
    db.flush()
    t_a = Teacher(
        school_id=sa.id, user_id=tu_a.id, staff_number="STF-A1",
        first_name="T", last_name="A", gender="male", is_active=True,
    )
    t_a2 = Teacher(
        school_id=sa.id, user_id=tu_a2.id, staff_number="STF-A2",
        first_name="T2", last_name="A", gender="female", is_active=True,
    )
    t_b = Teacher(
        school_id=sb.id, staff_number="STF-B1",
        first_name="T", last_name="B", gender="male", is_active=True,
    )
    sess_a = AcademicSession(
        school_id=sa.id, name="2026/2027",
        start_date=date(2026, 9, 1), end_date=date(2027, 7, 31), is_active=True,
    )
    sess_b = AcademicSession(
        school_id=sb.id, name="2026/2027",
        start_date=date(2026, 9, 1), end_date=date(2027, 7, 31), is_active=True,
    )
    la = ClassLevel(
        school_id=sa.id, name="JSS 1", code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY, level_order=1, is_active=True,
    )
    lb = ClassLevel(
        school_id=sb.id, name="JSS 1", code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY, level_order=1, is_active=True,
    )
    db.add_all([t_a, t_a2, t_b, sess_a, sess_b, la, lb])
    db.flush()
    arm_a = ClassArm(school_id=sa.id, class_level_id=la.id, name="A", is_active=True)
    db.add_all([arm_a, ClassArm(school_id=sb.id, class_level_id=lb.id, name="A", is_active=True)])
    db.commit()
    for o in [admin_a, tu_a, tu_a2, admin_b, sess_a, arm_a, t_a, t_a2, t_b]:
        db.refresh(o)
    return Fx(admin_a, tu_a, tu_a2, admin_b, sess_a, arm_a, t_a, t_a2, t_b)


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login(client: TestClient, email: str) -> None:
    r = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert r.status_code == 200
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"


def test_class_teacher_assignment_crud_roles_and_tenant(client: TestClient, db: Session, fx: Fx):
    assert client.get(URL).status_code == 401
    payload = {
        "session_id": str(fx.session_a.id),
        "class_arm_id": str(fx.arm_a.id),
        "teacher_id": str(fx.teacher_a.id),
        "signature_path": "form-masters/jss1-a.png",
    }
    login(client, fx.teacher_user_a.email)
    assert client.post(URL, json=payload).status_code == 403

    login(client, fx.admin_a.email)
    created = client.post(URL, json=payload)
    assert created.status_code == 201
    aid = created.json()["id"]
    assert created.json()["signature_path"] == "form-masters/jss1-a.png"
    resp = client.post(URL, json={**payload, "teacher_id": str(fx.teacher_a2.id)})
    assert resp.status_code == 409
    assert len(client.get(URL).json()) == 1

    login(client, fx.teacher_user_a.email)
    assert [i["id"] for i in client.get(URL).json()] == [aid]
    login(client, fx.teacher_user_a2.email)
    assert client.get(URL).json() == []

    login(client, fx.admin_a.email)
    upd = client.patch(
        f"{URL}/{aid}",
        json={
            "teacher_id": str(fx.teacher_a2.id),
            "signature_path": "form-masters/jss1-a-updated.png",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["signature_path"] == "form-masters/jss1-a-updated.png"

    login(client, fx.admin_b.email)
    assert client.get(URL).json() == []
    assert client.get(f"{URL}/{aid}").status_code == 404
    cross_patch = client.patch(
        f"{URL}/{aid}", json={"teacher_id": str(fx.teacher_b.id)}
    )
    assert cross_patch.status_code == 404
    assert client.delete(f"{URL}/{aid}").status_code == 404

    login(client, fx.admin_a.email)
    assert client.delete(f"{URL}/{aid}").status_code == 204
    actions = {a.action for a in db.scalars(select(AuditLog)).all()}
    assert "school.class_teacher_assignment_created" in actions
    assert "school.class_teacher_assignment_updated" in actions
    assert "school.class_teacher_assignment_deleted" in actions
