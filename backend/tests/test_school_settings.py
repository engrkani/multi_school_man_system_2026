from base64 import b64decode
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import pytest
from app.auth.security import hash_password
from app.core.config import get_settings
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.enums import RoleCode, RoleScope, SchoolStatus, SchoolType
from app.models.identity import AuditLog, Role, User
from app.models.school import School, SchoolSetting
from app.services.school_settings import MAX_SCHOOL_LOGO_BYTES
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
SETTINGS_URL = "/api/v1/school/settings"
LOGO_URL = "/api/v1/school/logo"
PNG_LOGO_A = b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAYCAIAAAAUMWhjAAAANElEQVR4nGPkUbJgoCVgoqnpDKMWEAFG44AgGA0igmA0iAiC0SAiCEaDiCAYDSKCgOZBBACCLACWQV8wSwAAAABJRU5ErkJggg=="
)
PNG_LOGO_B = b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAYCAIAAAAUMWhjAAAANElEQVR4nGM8IafBQEvARFPTGUYtIAKMxgFBMBpEBMFoEBEEo0FEEIwGEUEwGkQEAc2DCAB5wgE+eny+fQAAAABJRU5ErkJggg=="
)
JPEG_LOGO = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"logo-bytes"


@dataclass(frozen=True)
class SettingsFixture:
    school_a: School
    school_b: School
    admin_a: User
    admin_b: User
    teacher_a: User
    platform_admin: User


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
def settings_data(db: Session) -> SettingsFixture:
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
    admin_b = User(
        school_id=school_b.id,
        role_id=school_admin_role.id,
        email="admin-b@beta.example.com",
        password_hash=password_hash,
        first_name="Bola",
        last_name="Beta",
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
    platform_admin = User(
        school_id=None,
        role_id=platform_role.id,
        email="platform@edusphere.example.com",
        password_hash=password_hash,
        first_name="Platform",
        last_name="Admin",
        is_active=True,
    )
    db.add_all([admin_a, admin_b, teacher_a, platform_admin])
    db.add(
        SchoolSetting(
            school_id=school_b.id,
            result_pass_mark=Decimal("55.00"),
            show_class_position=False,
            show_subject_position=True,
            show_attendance=False,
            report_card_footer_note="Beta footer",
        )
    )
    db.commit()

    return SettingsFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        admin_b=admin_b,
        teacher_a=teacher_a,
        platform_admin=platform_admin,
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


def _settings_count(db: Session, school_id: object) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(SchoolSetting)
            .where(SchoolSetting.school_id == school_id)
        )
        or 0
    )


def _upload_logo(
    client: TestClient,
    *,
    filename: str = "logo.png",
    content_type: str = "image/png",
    content: bytes = PNG_LOGO_A,
    headers: dict[str, str] | None = None,
):
    return client.post(
        LOGO_URL,
        files={"file": (filename, content, content_type)},
        headers=headers or {},
    )


def test_school_settings_require_authentication(client: TestClient) -> None:
    assert client.get(SETTINGS_URL).status_code == 401
    assert client.patch(SETTINGS_URL, json={"result_pass_mark": 50}).status_code == 401


def test_school_settings_reject_non_school_admin_roles(
    client: TestClient,
    settings_data: SettingsFixture,
) -> None:
    _login(client, settings_data.teacher_a.email)
    teacher_get = client.get(SETTINGS_URL)
    teacher_patch = client.patch(SETTINGS_URL, json={"result_pass_mark": 50})

    _login(client, settings_data.platform_admin.email)
    platform_headers = {TENANT_HEADER_NAME: str(settings_data.school_a.id)}
    platform_get = client.get(SETTINGS_URL, headers=platform_headers)
    platform_patch = client.patch(
        SETTINGS_URL,
        headers=platform_headers,
        json={"result_pass_mark": 50},
    )

    assert teacher_get.status_code == 403
    assert teacher_patch.status_code == 403
    assert platform_get.status_code == 403
    assert platform_patch.status_code == 403


def test_school_admin_reads_defaults_without_creating_a_row(
    client: TestClient,
    settings_data: SettingsFixture,
    db: Session,
) -> None:
    _login(client, settings_data.admin_a.email)

    response = client.get(SETTINGS_URL)

    assert response.status_code == 200
    payload = response.json()
    assert Decimal(str(payload["result_pass_mark"])) == Decimal("40.00")
    assert payload["show_class_position"] is True
    assert payload["show_subject_position"] is False
    assert payload["show_attendance"] is True
    assert payload["principal_signature_path"] is None
    assert payload["school_stamp_path"] is None
    assert payload["report_card_footer_note"] is None
    assert _settings_count(db, settings_data.school_a.id) == 0


def test_school_admin_cannot_cross_school_boundary(
    client: TestClient,
    settings_data: SettingsFixture,
    db: Session,
) -> None:
    _login(client, settings_data.admin_a.email)
    cross_headers = {TENANT_HEADER_NAME: str(settings_data.school_b.id)}

    read_response = client.get(SETTINGS_URL, headers=cross_headers)
    update_response = client.patch(
        SETTINGS_URL,
        headers=cross_headers,
        json={"result_pass_mark": 99},
    )

    assert read_response.status_code == 403
    assert update_response.status_code == 403

    db.expire_all()
    settings_b = db.scalar(
        select(SchoolSetting).where(SchoolSetting.school_id == settings_data.school_b.id)
    )
    assert settings_b is not None
    assert settings_b.result_pass_mark == Decimal("55.00")
    assert settings_b.report_card_footer_note == "Beta footer"

    denied_audits = db.scalars(
        select(AuditLog).where(AuditLog.action == "tenant.access_denied")
    ).all()
    assert len(denied_audits) == 2
    assert all(audit.school_id == settings_data.school_a.id for audit in denied_audits)


def test_school_admin_updates_settings_and_writes_audit(
    client: TestClient,
    settings_data: SettingsFixture,
    db: Session,
) -> None:
    _login(client, settings_data.admin_a.email)

    response = client.patch(
        SETTINGS_URL,
        json={
            "result_pass_mark": "50.5",
            "show_subject_position": True,
            "show_attendance": False,
            "report_card_footer_note": "  Keep striving for excellence.  ",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert Decimal(str(payload["result_pass_mark"])) == Decimal("50.50")
    assert payload["show_class_position"] is True
    assert payload["show_subject_position"] is True
    assert payload["show_attendance"] is False
    assert payload["report_card_footer_note"] == "Keep striving for excellence."

    db.expire_all()
    assert _settings_count(db, settings_data.school_a.id) == 1
    audit = db.scalar(select(AuditLog).where(AuditLog.action == "school.settings_updated"))
    assert audit is not None
    assert audit.user_id == settings_data.admin_a.id
    assert audit.school_id == settings_data.school_a.id
    assert audit.entity_type == "school_settings"
    assert audit.details["changed_fields"] == [
        "report_card_footer_note",
        "result_pass_mark",
        "show_attendance",
        "show_subject_position",
    ]

    read_response = client.get(SETTINGS_URL)
    assert read_response.status_code == 200
    assert Decimal(str(read_response.json()["result_pass_mark"])) == Decimal("50.50")
    assert read_response.json()["report_card_footer_note"] == "Keep striving for excellence."


def test_school_settings_noop_update_does_not_write_audit(
    client: TestClient,
    settings_data: SettingsFixture,
    db: Session,
) -> None:
    _login(client, settings_data.admin_a.email)
    first_response = client.patch(SETTINGS_URL, json={"result_pass_mark": "45.00"})
    assert first_response.status_code == 200

    second_response = client.patch(SETTINGS_URL, json={"result_pass_mark": "45"})
    assert second_response.status_code == 200

    db.expire_all()
    audits = db.scalars(select(AuditLog).where(AuditLog.action == "school.settings_updated")).all()
    assert len(audits) == 1


def test_school_settings_validation_rejects_invalid_values(
    client: TestClient,
    settings_data: SettingsFixture,
    db: Session,
) -> None:
    _login(client, settings_data.admin_a.email)

    invalid_payloads = (
        {"result_pass_mark": -1},
        {"result_pass_mark": 101},
        {"result_pass_mark": "49.555"},
        {"result_pass_mark": None},
        {"show_attendance": None},
        {"report_card_footer_note": "x" * 2001},
        {"unknown_field": True},
    )

    for payload in invalid_payloads:
        response = client.patch(SETTINGS_URL, json=payload)
        assert response.status_code == 422, payload

    assert _settings_count(db, settings_data.school_a.id) == 0


def test_school_admin_reads_own_settings_and_other_admin_isolated(
    client: TestClient,
    settings_data: SettingsFixture,
) -> None:
    _login(client, settings_data.admin_b.email)
    response_b = client.get(SETTINGS_URL)

    assert response_b.status_code == 200
    assert Decimal(str(response_b.json()["result_pass_mark"])) == Decimal("55.00")
    assert response_b.json()["show_class_position"] is False
    assert response_b.json()["show_subject_position"] is True
    assert response_b.json()["show_attendance"] is False

    _login(client, settings_data.admin_a.email)
    response_a = client.get(SETTINGS_URL)

    assert response_a.status_code == 200
    assert Decimal(str(response_a.json()["result_pass_mark"])) == Decimal("40.00")
    assert response_a.json()["show_subject_position"] is False


def test_platform_user_selected_school_cannot_manage_school_settings(
    client: TestClient,
    settings_data: SettingsFixture,
) -> None:
    _login(client, settings_data.platform_admin.email)
    headers = {TENANT_HEADER_NAME: str(settings_data.school_b.id)}

    response = client.patch(
        SETTINGS_URL,
        headers=headers,
        json={"result_pass_mark": 99},
    )

    assert response.status_code == 403


def test_school_admin_uploads_previews_and_replaces_logo(
    client: TestClient,
    settings_data: SettingsFixture,
    db: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "report_asset_root", str(tmp_path))
    _login(client, settings_data.admin_a.email)

    assert client.get(LOGO_URL).status_code == 404

    uploaded = _upload_logo(client)
    assert uploaded.status_code == 200
    payload = uploaded.json()
    assert payload["logo_path"].startswith("logos/")
    assert payload["logo_url"] == "/api/v1/school/logo"
    first_path = tmp_path / payload["logo_path"]
    assert first_path.is_file()
    assert first_path.read_bytes() == PNG_LOGO_A

    preview = client.get(LOGO_URL)
    assert preview.status_code == 200
    assert preview.content == PNG_LOGO_A
    assert preview.headers["content-type"].startswith("image/png")
    assert preview.headers["cache-control"] == "no-store, private"

    replaced = _upload_logo(
        client,
        filename="new-logo.jpg",
        content_type="image/jpeg",
        content=JPEG_LOGO,
    )
    assert replaced.status_code == 200
    second_path = tmp_path / replaced.json()["logo_path"]
    assert second_path != first_path
    assert second_path.is_file()
    assert second_path.read_bytes() == JPEG_LOGO
    assert not first_path.exists()

    saved = client.get(SETTINGS_URL)
    assert saved.status_code == 200
    assert saved.json()["logo_path"] == replaced.json()["logo_path"]
    assert client.get(LOGO_URL).content == JPEG_LOGO

    _login(client, settings_data.admin_a.email)
    reloaded = client.get(SETTINGS_URL)
    assert reloaded.status_code == 200
    assert reloaded.json()["logo_path"] == replaced.json()["logo_path"]

    audits = db.scalars(select(AuditLog).where(AuditLog.action == "school.logo_updated")).all()
    assert len(audits) == 2
    assert all(audit.school_id == settings_data.school_a.id for audit in audits)
    assert all(audit.user_id == settings_data.admin_a.id for audit in audits)
    assert audits[0].details == {"changed_fields": ["logo_path"]}


def test_invalid_logo_upload_keeps_previous_logo(
    client: TestClient,
    settings_data: SettingsFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "report_asset_root", str(tmp_path))
    _login(client, settings_data.admin_a.email)
    assert _upload_logo(client).status_code == 200
    original_path = client.get(SETTINGS_URL).json()["logo_path"]

    invalid_uploads = (
        ({"filename": "logo.gif", "content_type": "image/gif"}, 422),
        ({"filename": "logo.png", "content_type": "text/plain"}, 422),
        ({"content": b""}, 422),
        (
            {"content": PNG_LOGO_A[:8] + b"x" * (MAX_SCHOOL_LOGO_BYTES + 1)},
            413,
        ),
        ({"content": JPEG_LOGO, "content_type": "image/png"}, 422),
    )
    for overrides, expected_status in invalid_uploads:
        response = _upload_logo(client, **overrides)
        assert response.status_code == expected_status, overrides
        assert client.get(SETTINGS_URL).json()["logo_path"] == original_path
        assert client.get(LOGO_URL).content == PNG_LOGO_A

    assert len(list((tmp_path / "logos").iterdir())) == 1


def test_school_logo_requires_school_admin_and_school_scope(
    client: TestClient,
    settings_data: SettingsFixture,
    db: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "report_asset_root", str(tmp_path))

    assert _upload_logo(client).status_code == 401
    assert client.get(LOGO_URL).status_code == 401

    _login(client, settings_data.teacher_a.email)
    assert _upload_logo(client).status_code == 403
    assert client.get(LOGO_URL).status_code == 403

    _login(client, settings_data.platform_admin.email)
    platform_headers = {TENANT_HEADER_NAME: str(settings_data.school_b.id)}
    assert _upload_logo(client, headers=platform_headers).status_code == 403
    assert client.get(LOGO_URL, headers=platform_headers).status_code == 403

    _login(client, settings_data.admin_a.email)
    cross_headers = {TENANT_HEADER_NAME: str(settings_data.school_b.id)}
    assert _upload_logo(client, headers=cross_headers).status_code == 403
    assert client.get(LOGO_URL, headers=cross_headers).status_code == 403
    denied_audits = db.scalars(
        select(AuditLog).where(AuditLog.action == "tenant.access_denied")
    ).all()
    assert len(denied_audits) == 2

    _login(client, settings_data.admin_b.email)
    uploaded_b = _upload_logo(client, content=PNG_LOGO_B)
    assert uploaded_b.status_code == 200
    assert client.get(LOGO_URL).content == PNG_LOGO_B
    path_b = tmp_path / uploaded_b.json()["logo_path"]

    _login(client, settings_data.admin_a.email)
    assert client.get(LOGO_URL).status_code == 404
    uploaded_a = _upload_logo(client, content=PNG_LOGO_A)
    assert uploaded_a.status_code == 200
    assert client.get(LOGO_URL).content == PNG_LOGO_A

    db.expire_all()
    school_a = db.get(School, settings_data.school_a.id)
    school_b = db.get(School, settings_data.school_b.id)
    assert school_a is not None and school_b is not None
    assert school_a.logo_path != school_b.logo_path
    assert school_a.logo_path == uploaded_a.json()["logo_path"]
    assert school_b.logo_path == uploaded_b.json()["logo_path"]
    assert path_b.read_bytes() == PNG_LOGO_B
    assert client.get(LOGO_URL, headers=cross_headers).status_code == 403
