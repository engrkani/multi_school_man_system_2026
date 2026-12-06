from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import AcademicSession, AcademicTerm
from app.models.enums import RoleCode, RoleScope, SchoolStatus, SchoolType, TermName
from app.models.identity import AuditLog, Role, User
from app.models.school import School
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
SESSIONS_URL = "/api/v1/sessions"


@dataclass(frozen=True)
class CalendarFixture:
    school_a: School
    school_b: School
    admin_a: User
    teacher_a: User
    admin_b: User
    platform_admin: User
    session_old: AcademicSession
    session_new: AcademicSession
    session_b: AcademicSession
    term_first: AcademicTerm
    term_second: AcademicTerm
    term_b: AcademicTerm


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
def calendar_data(db: Session) -> CalendarFixture:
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

    session_old = AcademicSession(
        school_id=school_a.id,
        name="2024/2025",
        start_date=date(2024, 9, 1),
        end_date=date(2025, 7, 31),
        is_active=True,
    )
    session_new = AcademicSession(
        school_id=school_a.id,
        name="2025/2026",
        start_date=date(2025, 9, 1),
        end_date=date(2026, 7, 31),
        is_active=False,
    )
    session_b = AcademicSession(
        school_id=school_b.id,
        name="2025/2026",
        start_date=date(2025, 9, 1),
        end_date=date(2026, 7, 31),
        is_active=True,
    )
    db.add_all([session_old, session_new, session_b])
    db.flush()

    term_first = AcademicTerm(
        school_id=school_a.id,
        session_id=session_old.id,
        name=TermName.FIRST,
        start_date=date(2024, 9, 1),
        end_date=date(2024, 12, 20),
        is_active=False,
    )
    term_second = AcademicTerm(
        school_id=school_a.id,
        session_id=session_old.id,
        name=TermName.SECOND,
        start_date=date(2025, 1, 6),
        end_date=date(2025, 4, 4),
        is_active=True,
    )
    term_b = AcademicTerm(
        school_id=school_b.id,
        session_id=session_b.id,
        name=TermName.FIRST,
        start_date=date(2025, 9, 1),
        end_date=date(2025, 12, 19),
        is_active=True,
    )
    db.add_all([term_first, term_second, term_b])
    db.commit()

    return CalendarFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        teacher_a=teacher_a,
        admin_b=admin_b,
        platform_admin=platform_admin,
        session_old=session_old,
        session_new=session_new,
        session_b=session_b,
        term_first=term_first,
        term_second=term_second,
        term_b=term_b,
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


def _session_url(session_id: object) -> str:
    return f"{SESSIONS_URL}/{session_id}"


def _terms_url(session_id: object) -> str:
    return f"{SESSIONS_URL}/{session_id}/terms"


def _term_url(session_id: object, term_id: object) -> str:
    return f"{_terms_url(session_id)}/{term_id}"


def _audit(db: Session, action: str) -> AuditLog | None:
    return db.scalar(select(AuditLog).where(AuditLog.action == action))


def _audit_count(db: Session, action: str) -> int:
    return int(
        db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.action == action)) or 0
    )


def test_academic_calendar_requires_authentication(
    client: TestClient,
    calendar_data: CalendarFixture,
) -> None:
    payload = {
        "name": "2026/2027",
        "start_date": "2026-09-01",
        "end_date": "2027-07-31",
    }
    assert client.get(SESSIONS_URL).status_code == 401
    assert client.post(SESSIONS_URL, json=payload).status_code == 401
    assert client.get(_terms_url(calendar_data.session_old.id)).status_code == 401


def test_school_users_can_read_but_not_write_academic_calendar(
    client: TestClient,
    calendar_data: CalendarFixture,
) -> None:
    _login(client, calendar_data.teacher_a.email)

    assert client.get(SESSIONS_URL).status_code == 200
    assert client.get(_session_url(calendar_data.session_old.id)).status_code == 200
    assert client.get(_terms_url(calendar_data.session_old.id)).status_code == 200
    assert (
        client.get(_term_url(calendar_data.session_old.id, calendar_data.term_first.id)).status_code
        == 200
    )

    assert (
        client.post(
            SESSIONS_URL,
            json={
                "name": "2026/2027",
                "start_date": "2026-09-01",
                "end_date": "2027-07-31",
            },
        ).status_code
        == 403
    )
    assert (
        client.patch(
            _term_url(calendar_data.session_old.id, calendar_data.term_first.id),
            json={"end_date": "2024-12-15"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"{_term_url(calendar_data.session_old.id, calendar_data.term_first.id)}/activate"
        ).status_code
        == 403
    )


def test_platform_user_selected_school_cannot_access_academic_calendar(
    client: TestClient,
    calendar_data: CalendarFixture,
) -> None:
    _login(client, calendar_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(calendar_data.school_a.id)}

    assert client.get(SESSIONS_URL, headers=headers).status_code == 403
    assert client.get(_terms_url(calendar_data.session_old.id), headers=headers).status_code == 403
    assert (
        client.post(
            SESSIONS_URL,
            headers=headers,
            json={
                "name": "2026/2027",
                "start_date": "2026-09-01",
                "end_date": "2027-07-31",
            },
        ).status_code
        == 403
    )


def test_list_sessions_returns_only_the_active_school(
    client: TestClient,
    calendar_data: CalendarFixture,
) -> None:
    _login(client, calendar_data.admin_a.email)

    response = client.get(SESSIONS_URL)

    assert response.status_code == 200
    payload = response.json()
    assert [item["id"] for item in payload] == [
        str(calendar_data.session_new.id),
        str(calendar_data.session_old.id),
    ]
    assert str(calendar_data.session_b.id) not in {item["id"] for item in payload}


def test_create_session_starts_inactive_and_writes_audit(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    response = client.post(
        SESSIONS_URL,
        json={
            "name": "2026/2027",
            "start_date": "2026-09-01",
            "end_date": "2027-07-31",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["name"] == "2026/2027"
    assert payload["start_date"] == "2026-09-01"
    assert payload["end_date"] == "2027-07-31"
    assert payload["is_active"] is False

    db.expire_all()
    audit = _audit(db, "school.session_created")
    assert audit is not None
    assert audit.user_id == calendar_data.admin_a.id
    assert audit.school_id == calendar_data.school_a.id
    assert audit.entity_id == payload["id"]
    assert audit.details["name"] == "2026/2027"

    rejected = client.post(
        SESSIONS_URL,
        json={
            "name": "2027/2028",
            "start_date": "2027-09-01",
            "end_date": "2028-07-31",
            "is_active": True,
        },
    )
    assert rejected.status_code == 422


def test_create_session_rejects_duplicate_names_and_invalid_dates(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    duplicate = client.post(
        SESSIONS_URL,
        json={
            "name": "2024/2025",
            "start_date": "2028-09-01",
            "end_date": "2029-07-31",
        },
    )
    invalid_order = client.post(
        SESSIONS_URL,
        json={
            "name": "2028/2029",
            "start_date": "2028-09-01",
            "end_date": "2028-08-31",
        },
    )
    equal_dates = client.post(
        SESSIONS_URL,
        json={
            "name": "2029/2030",
            "start_date": "2029-09-01",
            "end_date": "2029-09-01",
        },
    )

    assert duplicate.status_code == 409
    assert invalid_order.status_code == 422
    assert equal_dates.status_code == 422
    assert _audit_count(db, "school.session_created") == 0


def test_update_session_reports_changes_and_noop_writes_no_audit(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    response = client.patch(
        _session_url(calendar_data.session_new.id),
        json={
            "name": "2025/2026 Revised",
            "start_date": "2025-09-15",
            "end_date": "2026-06-30",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "2025/2026 Revised"
    assert payload["start_date"] == "2025-09-15"
    assert payload["end_date"] == "2026-06-30"

    db.expire_all()
    audit = _audit(db, "school.session_updated")
    assert audit is not None
    assert audit.details["changed_fields"] == ["end_date", "name", "start_date"]

    noop = client.patch(
        _session_url(calendar_data.session_new.id),
        json={
            "name": "2025/2026 Revised",
            "start_date": "2025-09-15",
            "end_date": "2026-06-30",
        },
    )
    assert noop.status_code == 200
    db.expire_all()
    assert _audit_count(db, "school.session_updated") == 1


def test_update_session_rejects_invalid_dates_duplicates_and_term_conflicts(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    invalid_range = client.patch(
        _session_url(calendar_data.session_new.id),
        json={"end_date": "2025-08-31"},
    )
    duplicate_name = client.patch(
        _session_url(calendar_data.session_new.id),
        json={"name": "2024/2025"},
    )
    null_name = client.patch(
        _session_url(calendar_data.session_new.id),
        json={"name": None},
    )
    shrink_conflict = client.patch(
        _session_url(calendar_data.session_old.id),
        json={"start_date": "2024-10-01"},
    )

    assert invalid_range.status_code == 422
    assert duplicate_name.status_code == 409
    assert null_name.status_code == 422
    assert shrink_conflict.status_code == 409

    db.expire_all()
    session = db.get(AcademicSession, calendar_data.session_old.id)
    assert session is not None
    assert session.start_date == date(2024, 9, 1)
    assert _audit_count(db, "school.session_updated") == 0


def test_activate_session_deactivates_previous_session(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    response = client.post(f"{_session_url(calendar_data.session_new.id)}/activate")

    assert response.status_code == 200
    assert response.json()["is_active"] is True

    db.expire_all()
    old_session = db.get(AcademicSession, calendar_data.session_old.id)
    new_session = db.get(AcademicSession, calendar_data.session_new.id)
    assert old_session is not None and old_session.is_active is False
    assert new_session is not None and new_session.is_active is True

    audit = _audit(db, "school.session_activated")
    assert audit is not None
    assert audit.details["deactivated_session_ids"] == [str(calendar_data.session_old.id)]

    repeat = client.post(f"{_session_url(calendar_data.session_new.id)}/activate")
    assert repeat.status_code == 409


def test_cross_school_session_and_term_access_is_denied(
    client: TestClient,
    calendar_data: CalendarFixture,
) -> None:
    _login(client, calendar_data.admin_a.email)

    hidden_session = client.get(_session_url(calendar_data.session_b.id))
    hidden_terms = client.get(_terms_url(calendar_data.session_b.id))
    cross_header = client.get(
        _session_url(calendar_data.session_b.id),
        headers={TENANT_HEADER_NAME: str(calendar_data.school_b.id)},
    )
    hidden_activate = client.post(f"{_session_url(calendar_data.session_b.id)}/activate")
    hidden_term_activate = client.post(
        f"{_term_url(calendar_data.session_b.id, calendar_data.term_b.id)}/activate"
    )

    assert hidden_session.status_code == 404
    assert hidden_terms.status_code == 404
    assert hidden_activate.status_code == 404
    assert hidden_term_activate.status_code == 404
    assert cross_header.status_code == 403


def test_create_term_starts_inactive_and_allows_same_name_in_another_session(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    response = client.post(
        _terms_url(calendar_data.session_new.id),
        json={
            "name": "third",
            "start_date": "2026-04-13",
            "end_date": "2026-07-31",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["session_id"] == str(calendar_data.session_new.id)
    assert payload["name"] == "third"
    assert payload["is_active"] is False

    db.expire_all()
    audit = _audit(db, "school.term_created")
    assert audit is not None
    assert audit.details["name"] == "third"
    assert audit.details["session_id"] == str(calendar_data.session_new.id)

    same_name_other_session = client.post(
        _terms_url(calendar_data.session_old.id),
        json={
            "name": "third",
            "start_date": "2025-04-14",
            "end_date": "2025-07-31",
        },
    )
    assert same_name_other_session.status_code == 201


def test_create_term_rejects_duplicates_outside_dates_and_invalid_payloads(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    duplicate = client.post(
        _terms_url(calendar_data.session_old.id),
        json={
            "name": "first",
            "start_date": "2024-09-01",
            "end_date": "2024-12-20",
        },
    )
    outside_session = client.post(
        _terms_url(calendar_data.session_new.id),
        json={
            "name": "first",
            "start_date": "2025-08-01",
            "end_date": "2025-12-20",
        },
    )
    invalid_order = client.post(
        _terms_url(calendar_data.session_new.id),
        json={
            "name": "first",
            "start_date": "2026-07-01",
            "end_date": "2026-06-01",
        },
    )
    invalid_name = client.post(
        _terms_url(calendar_data.session_new.id),
        json={
            "name": "fourth",
            "start_date": "2025-09-01",
            "end_date": "2025-12-20",
        },
    )
    extra_field = client.post(
        _terms_url(calendar_data.session_new.id),
        json={
            "name": "first",
            "start_date": "2025-09-01",
            "end_date": "2025-12-20",
            "is_active": True,
        },
    )

    assert duplicate.status_code == 409
    assert outside_session.status_code == 422
    assert invalid_order.status_code == 422
    assert invalid_name.status_code == 422
    assert extra_field.status_code == 422
    assert _audit_count(db, "school.term_created") == 0


def test_list_and_read_terms_hide_wrong_session_and_cross_school_records(
    client: TestClient,
    calendar_data: CalendarFixture,
) -> None:
    _login(client, calendar_data.admin_a.email)

    response = client.get(_terms_url(calendar_data.session_old.id))
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [
        str(calendar_data.term_first.id),
        str(calendar_data.term_second.id),
    ]

    read_response = client.get(_term_url(calendar_data.session_old.id, calendar_data.term_first.id))
    assert read_response.status_code == 200
    assert read_response.json()["name"] == "first"

    wrong_session = client.get(_term_url(calendar_data.session_new.id, calendar_data.term_first.id))
    cross_school = client.get(_term_url(calendar_data.session_b.id, calendar_data.term_b.id))
    empty_terms = client.get(_terms_url(calendar_data.session_new.id))

    assert wrong_session.status_code == 404
    assert cross_school.status_code == 404
    assert empty_terms.status_code == 200
    assert empty_terms.json() == []


def test_update_term_reports_changes_and_enforces_session_bounds(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    response = client.patch(
        _term_url(calendar_data.session_old.id, calendar_data.term_first.id),
        json={"end_date": "2024-12-15"},
    )
    assert response.status_code == 200
    assert response.json()["end_date"] == "2024-12-15"

    db.expire_all()
    audit = _audit(db, "school.term_updated")
    assert audit is not None
    assert audit.details["changed_fields"] == ["end_date"]

    noop = client.patch(
        _term_url(calendar_data.session_old.id, calendar_data.term_first.id),
        json={"end_date": "2024-12-15"},
    )
    assert noop.status_code == 200
    db.expire_all()
    assert _audit_count(db, "school.term_updated") == 1

    outside_session = client.patch(
        _term_url(calendar_data.session_old.id, calendar_data.term_first.id),
        json={"end_date": "2025-09-01"},
    )
    before_session = client.patch(
        _term_url(calendar_data.session_old.id, calendar_data.term_first.id),
        json={"start_date": "2024-08-31"},
    )
    duplicate_name = client.patch(
        _term_url(calendar_data.session_old.id, calendar_data.term_first.id),
        json={"name": "second"},
    )
    null_name = client.patch(
        _term_url(calendar_data.session_old.id, calendar_data.term_first.id),
        json={"name": None},
    )

    assert outside_session.status_code == 422
    assert before_session.status_code == 422
    assert duplicate_name.status_code == 409
    assert null_name.status_code == 422


def test_activate_term_deactivates_previous_term(
    client: TestClient,
    calendar_data: CalendarFixture,
    db: Session,
) -> None:
    _login(client, calendar_data.admin_a.email)

    response = client.post(
        f"{_term_url(calendar_data.session_old.id, calendar_data.term_first.id)}/activate"
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is True

    db.expire_all()
    first = db.get(AcademicTerm, calendar_data.term_first.id)
    second = db.get(AcademicTerm, calendar_data.term_second.id)
    assert first is not None and first.is_active is True
    assert second is not None and second.is_active is False

    audit = _audit(db, "school.term_activated")
    assert audit is not None
    assert audit.details["deactivated_term_ids"] == [str(calendar_data.term_second.id)]

    repeat = client.post(
        f"{_term_url(calendar_data.session_old.id, calendar_data.term_first.id)}/activate"
    )
    assert repeat.status_code == 409
