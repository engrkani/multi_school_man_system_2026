from __future__ import annotations

from datetime import date
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import AcademicSession, ClassArm, ClassLevel
from app.models.enrollment import Enrollment
from app.models.enums import ClassSection, Gender, RoleCode, RoleScope, SchoolStatus, SchoolType, StudentStatus
from app.models.identity import Role, User
from app.models.people import Student
from app.models.school import School
from app.tenancy.dependencies import TENANT_HEADER_NAME
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    enable_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(db):
    def _override():
        try:
            yield db
        finally:
            pass
    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> str:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _seed(db: Session):
    roles = {c: Role(code=c.value, name=c.value, scope=RoleScope.PLATFORM if c==RoleCode.PLATFORM_SUPER_ADMIN else RoleScope.SCHOOL, is_system=True) for c in [RoleCode.SCHOOL_ADMIN, RoleCode.TEACHER, RoleCode.PRINCIPAL, RoleCode.ACCOUNTANT, RoleCode.PLATFORM_SUPER_ADMIN]}
    db.add_all(roles.values())
    school_a = School(name="Alpha", code="ALPHA", school_type=SchoolType.COMBINED_SECONDARY, status=SchoolStatus.ACTIVE)
    school_b = School(name="Beta", code="BETA", school_type=SchoolType.SENIOR_SECONDARY, status=SchoolStatus.ACTIVE)
    db.add_all([school_a, school_b]); db.flush()
    pw = hash_password(PASSWORD)
    admin_a = User(school_id=school_a.id, role_id=roles[RoleCode.SCHOOL_ADMIN].id, email="admin-a@alpha.example.com", password_hash=pw, first_name="A", last_name="Admin", is_active=True)
    admin_b = User(school_id=school_b.id, role_id=roles[RoleCode.SCHOOL_ADMIN].id, email="admin-b@beta.example.com", password_hash=pw, first_name="B", last_name="Admin", is_active=True)
    teacher_a = User(school_id=school_a.id, role_id=roles[RoleCode.TEACHER].id, email="teacher-a@alpha.example.com", password_hash=pw, first_name="T", last_name="A", is_active=True)
    db.add_all([admin_a, admin_b, teacher_a])
    session_a = AcademicSession(school_id=school_a.id, name="2026/2027", start_date=date(2026,9,1), end_date=date(2027,7,31), is_active=True)
    session_b = AcademicSession(school_id=school_b.id, name="2026/2027", start_date=date(2026,9,1), end_date=date(2027,7,31), is_active=True)
    db.add_all([session_a, session_b]); db.flush()
    level_a = ClassLevel(school_id=school_a.id, name="Nursery 1", code="NUR1", section=ClassSection.NURSERY, level_order=1, is_active=True)
    level_b = ClassLevel(school_id=school_b.id, name="JSS 1", code="JSS1", section=ClassSection.JUNIOR_SECONDARY, level_order=1, is_active=True)
    db.add_all([level_a, level_b]); db.flush()
    arm_a = ClassArm(school_id=school_a.id, class_level_id=level_a.id, name="A", is_active=True)
    arm_b = ClassArm(school_id=school_b.id, class_level_id=level_b.id, name="A", is_active=True)
    db.add_all([arm_a, arm_b])
    existing = Student(school_id=school_a.id, admission_number="EXIST001", first_name="Existing", last_name="Student", gender=Gender.MALE, status=StudentStatus.ACTIVE)
    db.add(existing)
    db.commit()
    return {"school_a": school_a, "school_b": school_b, "admin_a": admin_a, "admin_b": admin_b, "teacher_a": teacher_a, "session_a": session_a, "session_b": session_b, "arm_a": arm_a, "arm_b": arm_b}


def _csv(text: str) -> dict:
    return {"file": ("students.csv", BytesIO(text.encode("utf-8")), "text/csv")}


def test_bulk_import_template_download(client, db):
    data = _seed(db)
    token = _login(client, data["admin_a"].email)
    r = client.get("/api/v1/students/bulk-import/template", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert "admission_number,first_name" in r.text
    assert "00123" in r.text


def test_bulk_import_preview_and_import_success(client, db):
    data = _seed(db)
    token = _login(client, data["admin_a"].email)
    csv = "admission_number,first_name,middle_name,last_name,gender,date_of_birth,email,phone,address,admission_date,status\n00123,Ada,Chidinma,Okafor,female,2012-05-14,ada@example.com,0801,Addr,2026-09-01,active\n00124,Bola,,Ade,male,,,,, ,active\n"
    form = {"session_id": str(data["session_a"].id), "class_arm_id": str(data["arm_a"].id)}
    preview = client.post("/api/v1/students/bulk-import/preview", headers={"Authorization": f"Bearer {token}"}, data=form, files=_csv(csv))
    assert preview.status_code == 200
    body = preview.json()
    assert body["valid_rows"] == 2
    assert body["invalid_rows"] == 0
    assert body["rows"][0]["admission_number"] == "00123"

    imp = client.post("/api/v1/students/bulk-import", headers={"Authorization": f"Bearer {token}"}, data=form, files=_csv(csv))
    assert imp.status_code == 200
    assert imp.json()["created_count"] == 2

    students = db.scalars(select(Student).where(Student.school_id == data["school_a"].id).order_by(Student.admission_number)).all()
    assert [s.admission_number for s in students] == ["00123", "00124", "EXIST001"]
    enrollments = db.scalars(select(Enrollment).where(Enrollment.school_id == data["school_a"].id)).all()
    assert len(enrollments) == 2
    assert all(e.class_arm_id == data["arm_a"].id for e in enrollments)


def test_bulk_import_invalid_duplicate_and_repeat_submission(client, db):
    data = _seed(db)
    token = _login(client, data["admin_a"].email)
    form = {"session_id": str(data["session_a"].id), "class_arm_id": str(data["arm_a"].id)}
    bad_csv = "admission_number,first_name,middle_name,last_name,gender,date_of_birth,email,phone,address,admission_date,status\n, , , ,male,,,,,,active\nEXIST001,Ada,,Okafor,female,,,,,,active\nDUP1,Bola,,Ade,male,,,,,,active\nDUP1,Chidi,,Eze,male,,,,,,active\n"
    preview = client.post("/api/v1/students/bulk-import/preview", headers={"Authorization": f"Bearer {token}"}, data=form, files=_csv(bad_csv))
    assert preview.status_code == 200
    body = preview.json()
    assert body["invalid_rows"] >= 3
    assert body["valid_rows"] == 0
    msgs = " ".join(err for row in body["errors"] for err in row["errors"])
    assert "admission_number" in msgs or "required" in msgs.lower()
    assert "already exists" in msgs
    assert "Duplicate admission number in file" in msgs or "also row" in msgs

    imp = client.post("/api/v1/students/bulk-import", headers={"Authorization": f"Bearer {token}"}, data=form, files=_csv(bad_csv))
    assert imp.status_code == 422
    count = db.scalar(select(func.count()).select_from(Student).where(Student.school_id == data["school_a"].id))
    assert count == 1  # only existing

    good_csv = "admission_number,first_name,last_name,gender,status\nN001,New,One,male,active\n"
    first = client.post("/api/v1/students/bulk-import", headers={"Authorization": f"Bearer {token}"}, data=form, files=_csv(good_csv))
    assert first.status_code == 200
    second = client.post("/api/v1/students/bulk-import", headers={"Authorization": f"Bearer {token}"}, data=form, files=_csv(good_csv))
    assert second.status_code == 422
    count2 = db.scalar(select(func.count()).select_from(Student).where(Student.school_id == data["school_a"].id))
    assert count2 == 2


def test_bulk_import_rejects_other_school_class_and_role(client, db):
    data = _seed(db)
    admin_a = _login(client, data["admin_a"].email)
    teacher = _login(client, data["teacher_a"].email)
    form = {"session_id": str(data["session_b"].id), "class_arm_id": str(data["arm_b"].id)}
    csv = "admission_number,first_name,last_name,gender,status\nX1,Test,User,male,active\n"
    r = client.post("/api/v1/students/bulk-import/preview", headers={"Authorization": f"Bearer {admin_a}"}, data=form, files=_csv(csv))
    assert r.status_code in (404, 422)

    r2 = client.post("/api/v1/students/bulk-import/preview", headers={"Authorization": f"Bearer {teacher}"}, data={"session_id": str(data["session_a"].id), "class_arm_id": str(data["arm_a"].id)}, files=_csv(csv))
    assert r2.status_code == 403
