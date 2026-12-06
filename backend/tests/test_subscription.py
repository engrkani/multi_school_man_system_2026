from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import AcademicSession, AcademicTerm, ClassArm, ClassLevel, Subject
from app.models.enums import (
    ClassSection, RoleCode, RoleScope, SchoolStatus, SchoolType, SubscriptionProvisioningState, TermName,
)
from app.models.identity import Role, User
from app.models.school import School
from app.models.subscription import SchoolSubscription

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"


@pytest.fixture
def db() -> Iterator[Session]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    enable_sqlite_foreign_keys(engine)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> None:
    r = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"


def _mk_roles(db: Session) -> dict[RoleCode, Role]:
    codes = (RoleCode.PLATFORM_SUPER_ADMIN, RoleCode.SCHOOL_ADMIN, RoleCode.TEACHER)
    roles = {
        code: Role(code=code.value, name=code.value, scope=RoleScope.PLATFORM if code == RoleCode.PLATFORM_SUPER_ADMIN else RoleScope.SCHOOL, is_system=True)
        for code in codes
    }
    db.add_all(roles.values()); db.flush(); return roles


def _mk_school(db: Session, code='SCH-001', status=SchoolStatus.ACTIVE):
    school = School(name=f'School {code}', code=code, status=status, school_type=SchoolType.COMBINED_SECONDARY)
    db.add(school); db.flush(); return school


def _mk_admin(db: Session, roles, school, email='admin@example.test'):
    u = User(school_id=school.id, role_id=roles[RoleCode.SCHOOL_ADMIN].id, email=email, password_hash=hash_password(PASSWORD), first_name='A', last_name='Admin', is_active=True)
    db.add(u); db.flush(); return u


def _mk_platform_admin(db: Session, roles, email):
    u = User(
        school_id=None,
        role_id=roles[RoleCode.PLATFORM_SUPER_ADMIN].id,
        email=email,
        password_hash=hash_password(PASSWORD),
        first_name='P',
        last_name='Admin',
        is_active=True,
    )
    db.add(u)
    db.flush()
    return u


def _set_sub(db: Session, school, state, **kw):
    sub = db.scalar(select(SchoolSubscription).where(SchoolSubscription.school_id == school.id))
    if sub is None:
        sub = SchoolSubscription(school_id=school.id); db.add(sub)
    sub.provisioning_state = state
    for k, v in kw.items(): setattr(sub, k, v)
    db.flush(); return sub


def test_new_school_is_pending_and_blocks_quota_consuming_create(client: TestClient, db: Session) -> None:
    roles = _mk_roles(db)
    sa = User(school_id=None, role_id=roles[RoleCode.PLATFORM_SUPER_ADMIN].id, email='sa@platform.example.com', password_hash=hash_password(PASSWORD), first_name='Super', last_name='Admin', is_active=True)
    db.add(sa); db.commit()

    _login(client, 'sa@platform.example.com')
    resp = client.post('/api/v1/platform/schools', json={'name':'Pending School','code':'PEND-001','school_type':'combined_secondary'})
    assert resp.status_code == 201, resp.text
    school_id = resp.json()['id']

    sub = db.scalar(select(SchoolSubscription).where(SchoolSubscription.school_id == UUID(school_id)))
    assert sub is not None
    assert sub.provisioning_state == SubscriptionProvisioningState.PENDING_ACTIVATION

    school = db.get(School, UUID(school_id))
    admin = User(school_id=school.id, role_id=roles[RoleCode.SCHOOL_ADMIN].id, email='admin@pend.example.com', password_hash=hash_password(PASSWORD), first_name='A', last_name='Admin', is_active=True)
    db.add(admin); db.commit()
    _login(client, admin.email)
    r = client.post('/api/v1/students', json={'admission_number':'A1','first_name':'Ada','last_name':'Okafor','gender':'female','status':'active'})
    assert r.status_code == 409
    assert 'pending activation' in r.json()['detail'].lower()


def test_not_configured_existing_school_allows_access(client: TestClient, db: Session) -> None:
    roles = _mk_roles(db)
    school = School(name='NoCfg', code='NCFG-001', status=SchoolStatus.ACTIVE, school_type=SchoolType.COMBINED_SECONDARY)
    db.add(school); db.flush()
    admin = User(school_id=school.id, role_id=roles[RoleCode.SCHOOL_ADMIN].id, email='admin@ncfg.example.com', password_hash=hash_password(PASSWORD), first_name='A', last_name='Admin', is_active=True)
    db.add(admin); db.commit()
    _login(client, admin.email)
    r = client.post('/api/v1/students', json={'admission_number':'A1','first_name':'Ada','last_name':'Okafor','gender':'female','status':'active'})
    assert r.status_code == 201, r.text


def test_expired_plan_blocks_academic_write_but_allows_read(client: TestClient, db: Session) -> None:
    roles = _mk_roles(db)
    school = School(name='Expired', code='EXP-001', status=SchoolStatus.ACTIVE, school_type=SchoolType.COMBINED_SECONDARY)
    db.add(school); db.flush()
    db.add(SchoolSubscription(school_id=school.id, provisioning_state=SubscriptionProvisioningState.CONFIGURED,
                              plan_name='Term', duration_days=30, max_active_students=10, max_active_teachers=10,
                              max_active_form_master_assignments=10,
                              starts_at=datetime.now(UTC)-timedelta(days=60), expires_at=datetime.now(UTC)-timedelta(days=1)))
    admin = User(school_id=school.id, role_id=roles[RoleCode.SCHOOL_ADMIN].id, email='admin@exp.example.com', password_hash=hash_password(PASSWORD), first_name='A', last_name='Admin', is_active=True)
    db.add(admin); db.commit()
    _login(client, admin.email)
    r = client.get('/api/v1/students')
    assert r.status_code == 200
    r = client.post('/api/v1/students', json={'admission_number':'A1','first_name':'Ada','last_name':'Okafor','gender':'female','status':'active'})
    assert r.status_code == 403
    assert 'expired' in r.json()['detail'].lower()


def test_student_quota_blocks_activation_and_allows_within_limit(client: TestClient, db: Session) -> None:
    roles = _mk_roles(db)
    school = School(name='Quota', code='QTA-001', status=SchoolStatus.ACTIVE, school_type=SchoolType.COMBINED_SECONDARY)
    db.add(school); db.flush()
    db.add(SchoolSubscription(school_id=school.id, provisioning_state=SubscriptionProvisioningState.CONFIGURED,
                              plan_name='Term', duration_days=30, max_active_students=1, max_active_teachers=10,
                              max_active_form_master_assignments=10,
                              starts_at=datetime.now(UTC)-timedelta(days=1), expires_at=datetime.now(UTC)+timedelta(days=29)))
    admin = User(school_id=school.id, role_id=roles[RoleCode.SCHOOL_ADMIN].id, email='admin@qta.example.com', password_hash=hash_password(PASSWORD), first_name='A', last_name='Admin', is_active=True)
    db.add(admin); db.commit()
    _login(client, admin.email)
    r = client.post('/api/v1/students', json={'admission_number':'A1','first_name':'Ada','last_name':'Okafor','gender':'female','status':'active'})
    assert r.status_code == 201, r.text
    r = client.post('/api/v1/students', json={'admission_number':'A2','first_name':'Bisi','last_name':'Okafor','gender':'female','status':'active'})
    assert r.status_code == 409
    assert 'student limit' in r.json()['detail'].lower()
    # non-active student does not consume quota
    r = client.post('/api/v1/students', json={'admission_number':'A3','first_name':'Chidi','last_name':'Okafor','gender':'male','status':'suspended'})
    assert r.status_code == 201, r.text
    sid = r.json()['id']
    # reactivation should be blocked by quota
    r = client.patch(f'/api/v1/students/{sid}', json={'status':'active'})
    assert r.status_code == 409



def test_expired_plan_allows_dashboard_and_reports_read(client: TestClient, db: Session) -> None:
    roles = _mk_roles(db)
    school = _mk_school(db, 'EXP2-001')
    _set_sub(db, school, SubscriptionProvisioningState.CONFIGURED, plan_name='Term', duration_days=30,
             max_active_students=10, max_active_teachers=10, max_active_form_master_assignments=10,
             starts_at=datetime.now(UTC)-timedelta(days=60), expires_at=datetime.now(UTC)-timedelta(days=1))
    admin = _mk_admin(db, roles, school, 'admin@exp2.test.com'); db.commit()
    _login(client, admin.email)
    assert client.get('/api/v1/dashboard').status_code == 200
    assert client.get('/api/v1/reports/history').status_code == 200
    assert client.get('/api/v1/school/subscription').status_code == 200


def test_expired_plan_blocks_class_and_subject_write(client: TestClient, db: Session) -> None:
    roles = _mk_roles(db)
    school = _mk_school(db, 'EXP3-001')
    _set_sub(db, school, SubscriptionProvisioningState.CONFIGURED, plan_name='Term', duration_days=30,
             max_active_students=10, max_active_teachers=10, max_active_form_master_assignments=10,
             starts_at=datetime.now(UTC)-timedelta(days=60), expires_at=datetime.now(UTC)-timedelta(days=1))
    admin = _mk_admin(db, roles, school, 'admin@exp3.test.com'); db.commit()
    _login(client, admin.email)
    r = client.post('/api/v1/class-levels', json={'name':'JSS 1','code':'J1','section':'JUNIOR_SECONDARY','level_order':1,'is_active':True})
    assert r.status_code == 403
    r = client.post('/api/v1/subjects', json={'name':'Math','code':'MTH','is_active':True})
    assert r.status_code == 403


def test_teacher_quota_blocks_reactivation(client: TestClient, db: Session) -> None:
    roles = _mk_roles(db)
    school = _mk_school(db, 'TQ-001')
    _set_sub(db, school, SubscriptionProvisioningState.CONFIGURED, plan_name='Term', duration_days=30,
             max_active_students=10, max_active_teachers=1, max_active_form_master_assignments=10,
             starts_at=datetime.now(UTC)-timedelta(days=1), expires_at=datetime.now(UTC)+timedelta(days=29))
    admin = _mk_admin(db, roles, school, 'admin@tq.test.com'); db.commit()
    _login(client, admin.email)
    p = {'first_name':'T','last_name':'One','gender':'male','staff_number':'T1','email':'t1@teacher.test.com','is_active':True}
    assert client.post('/api/v1/teachers', json=p).status_code == 201
    p2 = {**p, 'staff_number':'T2', 'email':'t2@teacher.test.com', 'is_active':False}
    r = client.post('/api/v1/teachers', json=p2)
    assert r.status_code == 201, r.text
    tid = r.json()['id']
    r = client.patch(f'/api/v1/teachers/{tid}', json={'is_active':True})
    assert r.status_code == 409
    assert 'teacher limit' in r.json()['detail'].lower()


def _as_datetime(value):
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _assert_datetime_close(actual, expected):
    assert abs((_as_datetime(actual) - _as_datetime(expected)).total_seconds()) <= 2


def test_super_admin_subscription_actions_persist_and_are_idempotent(
    client: TestClient, db: Session
) -> None:
    roles = _mk_roles(db)
    platform = _mk_platform_admin(db, roles, 'pl@sub.example.com')
    school_a = _mk_school(db, 'SUBA-001')
    school_b = _mk_school(db, 'SUBB-001')
    sub_a = _set_sub(db, school_a, SubscriptionProvisioningState.PENDING_ACTIVATION)
    sub_b_expires = datetime.now(UTC) + timedelta(days=100)
    sub_b = _set_sub(
        db,
        school_b,
        SubscriptionProvisioningState.CONFIGURED,
        plan_name='Other Plan',
        duration_days=365,
        max_active_students=10,
        max_active_teachers=5,
        max_active_form_master_assignments=3,
        starts_at=datetime.now(UTC) - timedelta(days=1),
        expires_at=sub_b_expires,
    )
    admin_a = _mk_admin(db, roles, school_a, 'admin@suba.example.com')
    db.commit()
    _login(client, platform.email)

    base = f'/api/v1/platform/schools/{school_a.id}/subscription'
    payload = {
        'plan_name': 'Workflow Plan',
        'duration_days': 30,
        'max_active_students': 100,
        'max_active_teachers': 20,
        'max_active_form_master_assignments': 10,
    }
    activated = client.post(
        f'{base}/activate', json=payload, headers={'Idempotency-Key': 'act-workflow-1'}
    )
    assert activated.status_code == 200, activated.text
    assert activated.json()['status'] == 'active'
    expected_activation_expiry = datetime.now(UTC) + timedelta(days=30)
    _assert_datetime_close(activated.json()['expires_at'], expected_activation_expiry)

    activation_retry = client.post(
        f'{base}/activate', json=payload, headers={'Idempotency-Key': 'act-workflow-1'}
    )
    assert activation_retry.status_code == 200, activation_retry.text
    assert activation_retry.json()['starts_at'] == activated.json()['starts_at']
    assert activation_retry.json()['expires_at'] == activated.json()['expires_at']

    renewed = client.post(
        f'{base}/renew', json=payload, headers={'Idempotency-Key': 'ren-workflow-1'}
    )
    assert renewed.status_code == 200, renewed.text
    expected_renewal_expiry = _as_datetime(activated.json()['expires_at']) + timedelta(days=30)
    _assert_datetime_close(renewed.json()['expires_at'], expected_renewal_expiry)

    renewal_retry = client.post(
        f'{base}/renew', json=payload, headers={'Idempotency-Key': 'ren-workflow-1'}
    )
    assert renewal_retry.status_code == 200, renewal_retry.text
    assert renewal_retry.json()['expires_at'] == renewed.json()['expires_at']

    update_payload = {**payload, 'plan_name': 'Updated Workflow Plan', 'max_active_students': 250}
    updated = client.post(
        f'{base}/update', json=update_payload, headers={'Idempotency-Key': 'upd-workflow-1'}
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()['plan_name'] == 'Updated Workflow Plan'
    assert updated.json()['max_active_students'] == 250
    assert updated.json()['expires_at'] == renewed.json()['expires_at']

    duration_payload = {**update_payload, 'duration_days': 60}
    duration_updated = client.post(
        f'{base}/update', json=duration_payload, headers={'Idempotency-Key': 'upd-workflow-2'}
    )
    assert duration_updated.status_code == 200, duration_updated.text
    expected_duration_expiry = _as_datetime(renewed.json()['expires_at']) + timedelta(days=60)
    _assert_datetime_close(duration_updated.json()['expires_at'], expected_duration_expiry)

    db.refresh(sub_a)
    db.refresh(sub_b)
    assert sub_a.last_action == 'update'
    assert sub_a.plan_name == 'Updated Workflow Plan'
    assert sub_a.max_active_students == 250
    assert sub_b.plan_name == 'Other Plan'
    assert sub_b.max_active_students == 10
    assert _as_datetime(sub_b.expires_at) == sub_b_expires

    _login(client, admin_a.email)
    dashboard = client.get('/api/v1/dashboard')
    assert dashboard.status_code == 200, dashboard.text
    snapshot = dashboard.json()['subscription']
    assert snapshot['plan_name'] == duration_updated.json()['plan_name']
    assert snapshot['expires_at'] == duration_updated.json()['expires_at']
    assert abs(snapshot['days_remaining'] - duration_updated.json()['days_remaining']) <= 1


def test_renew_expired_subscription_starts_from_renewal_time(
    client: TestClient, db: Session
) -> None:
    roles = _mk_roles(db)
    platform = _mk_platform_admin(db, roles, 'pl2@sub.example.com')
    school = _mk_school(db, 'SUBEXP-001')
    sub = _set_sub(
        db,
        school,
        SubscriptionProvisioningState.CONFIGURED,
        plan_name='Expired Plan',
        duration_days=30,
        max_active_students=10,
        max_active_teachers=5,
        max_active_form_master_assignments=3,
        starts_at=datetime.now(UTC) - timedelta(days=60),
        expires_at=datetime.now(UTC) - timedelta(days=1),
    )
    db.commit()
    _login(client, platform.email)

    payload = {
        'plan_name': 'Expired Plan',
        'duration_days': 30,
        'max_active_students': 10,
        'max_active_teachers': 5,
        'max_active_form_master_assignments': 3,
    }
    response = client.post(f'/api/v1/platform/schools/{school.id}/subscription/renew', json=payload,
                           headers={'Idempotency-Key': 'ren-expired-1'})
    assert response.status_code == 200, response.text
    expected_expiry = datetime.now(UTC) + timedelta(days=30)
    _assert_datetime_close(response.json()['expires_at'], expected_expiry)
    assert response.json()['status'] == 'active'
    assert 29 <= response.json()['days_remaining'] <= 30

    retry = client.post(f'/api/v1/platform/schools/{school.id}/subscription/renew', json=payload,
                        headers={'Idempotency-Key': 'ren-expired-1'})
    assert retry.status_code == 200, retry.text
    assert retry.json()['expires_at'] == response.json()['expires_at']

    db.refresh(sub)
    assert sub.last_action == 'renew'


def test_subscription_actions_validate_input_and_preserve_school_scope(
    client: TestClient, db: Session
) -> None:
    roles = _mk_roles(db)
    platform = _mk_platform_admin(db, roles, 'pl3@sub.example.com')
    school_a = _mk_school(db, 'SUBVAL-001')
    school_b = _mk_school(db, 'SUBVAL-002')
    _set_sub(db, school_a, SubscriptionProvisioningState.PENDING_ACTIVATION)
    _set_sub(db, school_b, SubscriptionProvisioningState.NOT_CONFIGURED)
    admin_b = _mk_admin(db, roles, school_b, 'admin@subvalb.example.com')
    db.commit()
    _login(client, platform.email)

    base = f'/api/v1/platform/schools/{school_a.id}/subscription'
    invalid_duration = {
        'plan_name': 'Valid',
        'duration_days': 0,
        'max_active_students': 1,
        'max_active_teachers': 1,
        'max_active_form_master_assignments': 1,
    }
    invalid_limit = {**invalid_duration, 'duration_days': 30, 'max_active_students': -1}
    assert client.post(f'{base}/activate', json=invalid_duration).status_code == 422
    assert client.post(f'{base}/activate', json=invalid_limit).status_code == 422

    valid_payload = {**invalid_duration, 'duration_days': 30}
    update = client.post(f'{base}/update', json=valid_payload)
    assert update.status_code == 409
    assert 'must be activated' in update.json()['detail'].lower()

    _login(client, admin_b.email)
    forbidden = client.post(f'{base}/activate', json=valid_payload)
    assert forbidden.status_code == 403
