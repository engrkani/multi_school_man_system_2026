from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta

import pytest
from app.auth.security import hash_password
from app.database.base import Base
from app.database.session import enable_sqlite_foreign_keys, get_db
from app.main import app
from app.models.academic import AcademicSession, AcademicTerm, ClassArm, ClassLevel
from app.models.enrollment import Enrollment
from app.models.enums import (
    ClassSection,
    EnrollmentStatus,
    Gender,
    PaymentMethod,
    RoleCode,
    RoleScope,
    SchoolStatus,
    SchoolType,
    StudentStatus,
    TermName,
)
from app.models.identity import AuditLog, Role, User
from app.models.people import Student
from app.models.school import School
from app.tenancy.dependencies import TENANT_HEADER_NAME
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

PASSWORD = "CorrectHorseBatteryStaple1!"
LOGIN_URL = "/api/v1/auth/login"
FEES_URL = "/api/v1/fees"
PAYMENTS_URL = "/api/v1/payments"


@dataclass(frozen=True)
class FeesFixture:
    school_a: School
    school_b: School
    admin_a: User
    admin_b: User
    principal_a: User
    accountant_a: User
    session_a: AcademicSession
    term_a: AcademicTerm
    level_a: ClassLevel
    arm_a: ClassArm
    student_a: Student
    student_b: Student
    enrollment_a: Enrollment
    enrollment_b: Enrollment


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
def fees_data(db: Session) -> FeesFixture:
    roles = {
        code: Role(
            code=code.value,
            name=code.value.replace("_", " ").title(),
            scope=RoleScope.PLATFORM if code is RoleCode.PLATFORM_SUPER_ADMIN else RoleScope.SCHOOL,
            is_system=True,
        )
        for code in (
            RoleCode.SCHOOL_ADMIN,
            RoleCode.PRINCIPAL,
            RoleCode.ACCOUNTANT,
            RoleCode.PLATFORM_SUPER_ADMIN,
        )
    }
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
    db.add_all([*roles.values(), school_a, school_b])
    db.flush()

    password_hash = hash_password(PASSWORD)

    def make_user(*, school_id: object | None, role: Role, email: str) -> User:
        return User(
            school_id=school_id,
            role_id=role.id,
            email=email,
            password_hash=password_hash,
            first_name=email.split("@")[0].title(),
            last_name="User",
            is_active=True,
        )

    admin_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-a@alpha.example.com",
    )
    admin_b = make_user(
        school_id=school_b.id,
        role=roles[RoleCode.SCHOOL_ADMIN],
        email="admin-b@beta.example.com",
    )
    principal_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.PRINCIPAL],
        email="principal-a@alpha.example.com",
    )
    accountant_a = make_user(
        school_id=school_a.id,
        role=roles[RoleCode.ACCOUNTANT],
        email="accountant-a@alpha.example.com",
    )
    db.add_all([admin_a, admin_b, principal_a, accountant_a])
    db.flush()

    session_a = AcademicSession(
        school_id=school_a.id,
        name="2026/2027",
        start_date=date(2026, 9, 1),
        end_date=date(2027, 7, 31),
        is_active=True,
    )
    level_a = ClassLevel(
        school_id=school_a.id,
        name="JSS 1",
        code="JSS1",
        section=ClassSection.JUNIOR_SECONDARY,
        level_order=1,
        is_active=True,
    )
    db.add_all([session_a, level_a])
    db.flush()

    term_a = AcademicTerm(
        school_id=school_a.id,
        session_id=session_a.id,
        name=TermName.FIRST,
        start_date=date(2026, 9, 1),
        end_date=date(2026, 12, 15),
        is_active=True,
    )
    arm_a = ClassArm(
        school_id=school_a.id,
        class_level_id=level_a.id,
        name="A",
        capacity=40,
        is_active=True,
    )
    db.add_all([term_a, arm_a])
    db.flush()

    student_a = Student(
        school_id=school_a.id,
        admission_number="ADM-001",
        first_name="Zara",
        last_name="Bello",
        gender=Gender.FEMALE,
        status=StudentStatus.ACTIVE,
    )
    student_b = Student(
        school_id=school_a.id,
        admission_number="ADM-002",
        first_name="Tobi",
        last_name="Ade",
        gender=Gender.MALE,
        status=StudentStatus.ACTIVE,
    )
    db.add_all([student_a, student_b])
    db.flush()

    enrollment_a = Enrollment(
        school_id=school_a.id,
        student_id=student_a.id,
        session_id=session_a.id,
        class_arm_id=arm_a.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2026, 9, 1),
    )
    enrollment_b = Enrollment(
        school_id=school_a.id,
        student_id=student_b.id,
        session_id=session_a.id,
        class_arm_id=arm_a.id,
        status=EnrollmentStatus.ACTIVE,
        enrolled_on=date(2026, 9, 1),
    )
    db.add_all([enrollment_a, enrollment_b])
    db.commit()

    return FeesFixture(
        school_a=school_a,
        school_b=school_b,
        admin_a=admin_a,
        admin_b=admin_b,
        principal_a=principal_a,
        accountant_a=accountant_a,
        session_a=session_a,
        term_a=term_a,
        level_a=level_a,
        arm_a=arm_a,
        student_a=student_a,
        student_b=student_b,
        enrollment_a=enrollment_a,
        enrollment_b=enrollment_b,
    )


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> None:
    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"


def _school_headers(school_id: object) -> dict[str, str]:
    return {TENANT_HEADER_NAME: str(school_id)}


def _create_category(
    client: TestClient,
    data: FeesFixture,
    *,
    code: str = "TUITION",
    name: str = "Tuition",
) -> dict[str, object]:
    response = client.post(
        f"{FEES_URL}/categories",
        json={"name": name, "code": code, "description": "  School fees  "},
        headers=_school_headers(data.school_a.id),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_structure(
    client: TestClient,
    data: FeesFixture,
    *,
    category_id: object | None = None,
    amount: str = "100.00",
) -> dict[str, object]:
    category = _create_category(client, data) if category_id is None else None
    response = client.post(
        f"{FEES_URL}/structures",
        json={
            "session_id": str(data.session_a.id),
            "term_id": str(data.term_a.id),
            "class_level_id": str(data.level_a.id),
            "category_id": str(category_id or category["id"]),
            "amount": amount,
            "is_mandatory": True,
            "due_date": "2026-10-01",
        },
        headers=_school_headers(data.school_a.id),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_student_fee(
    client: TestClient,
    data: FeesFixture,
    *,
    fee_structure_id: object,
    enrollment_id: object | None = None,
) -> dict[str, object]:
    response = client.post(
        f"{FEES_URL}/student",
        json={
            "enrollment_id": str(enrollment_id or data.enrollment_a.id),
            "fee_structure_id": str(fee_structure_id),
        },
        headers=_school_headers(data.school_a.id),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_payment(
    client: TestClient,
    data: FeesFixture,
    *,
    student_fee_id: object,
    amount: str = "40.00",
    reference: str = "REF-001",
    receipt_number: str = "RCP-001",
    paid_on: object | None = None,
    method: str = PaymentMethod.BANK_TRANSFER.value,
) -> dict[str, object]:
    response = client.post(
        PAYMENTS_URL,
        json={
            "student_fee_id": str(student_fee_id),
            "amount": amount,
            "method": method,
            "reference": reference,
            "receipt_number": receipt_number,
            "paid_on": paid_on or date.today().isoformat(),
            "notes": "  Bank transfer  ",
        },
        headers=_school_headers(data.school_a.id),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_admin_can_manage_categories_and_structures(
    client: TestClient,
    fees_data: FeesFixture,
    db: Session,
) -> None:
    _login(client, fees_data.admin_a.email)
    category = _create_category(client, fees_data)
    assert category["name"] == "Tuition"
    assert category["code"] == "TUITION"
    assert category["description"] == "School fees"
    assert category["is_active"] is True

    structure = _create_structure(client, fees_data, category_id=category["id"], amount="250.50")

    response = client.patch(
        f"{FEES_URL}/categories/{category['id']}",
        json={"name": " Tuition Fees "},
        headers=_school_headers(fees_data.school_a.id),
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Tuition Fees"
    assert response.json()["is_active"] is True
    assert structure["amount"] == "250.50"
    assert structure["category"]["code"] == "TUITION"
    assert structure["session"]["name"] == "2026/2027"

    response = client.patch(
        f"{FEES_URL}/structures/{structure['id']}",
        json={"amount": "275.50", "description": "  Revised  "},
        headers=_school_headers(fees_data.school_a.id),
    )
    assert response.status_code == 200
    assert response.json()["amount"] == "275.50"
    assert response.json()["description"] == "Revised"

    audit_count = db.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.action.in_(
                (
                    "school.fee_category_created",
                    "school.fee_category_updated",
                    "school.fee_structure_created",
                    "school.fee_structure_updated",
                )
            )
        )
    )
    assert audit_count == 4


def test_duplicate_category_and_structure_are_rejected(
    client: TestClient,
    fees_data: FeesFixture,
) -> None:
    _login(client, fees_data.admin_a.email)
    category = _create_category(client, fees_data)
    headers = _school_headers(fees_data.school_a.id)

    duplicate_category = client.post(
        f"{FEES_URL}/categories",
        json={"name": "Tuition", "code": " tuition "},
        headers=headers,
    )
    assert duplicate_category.status_code == 409

    structure_payload = {
        "session_id": str(fees_data.session_a.id),
        "term_id": str(fees_data.term_a.id),
        "class_level_id": str(fees_data.level_a.id),
        "category_id": str(category["id"]),
        "amount": "100.00",
    }
    first = client.post(f"{FEES_URL}/structures", json=structure_payload, headers=headers)
    second = client.post(f"{FEES_URL}/structures", json=structure_payload, headers=headers)
    assert first.status_code == 201
    assert second.status_code == 409


def test_structure_validation_rejects_bad_targets_and_dates(
    client: TestClient,
    fees_data: FeesFixture,
) -> None:
    _login(client, fees_data.admin_a.email)
    category = _create_category(client, fees_data)
    headers = _school_headers(fees_data.school_a.id)

    inactive_category = client.post(
        f"{FEES_URL}/categories",
        json={"name": "Lab", "code": "LAB"},
        headers=headers,
    ).json()
    assert (
        client.patch(
            f"{FEES_URL}/categories/{inactive_category['id']}",
            json={"is_active": False},
            headers=headers,
        ).status_code
        == 200
    )

    payload = {
        "session_id": str(fees_data.session_a.id),
        "term_id": str(fees_data.term_a.id),
        "class_level_id": str(fees_data.level_a.id),
        "category_id": str(inactive_category["id"]),
        "amount": "100.00",
    }
    assert client.post(f"{FEES_URL}/structures", json=payload, headers=headers).status_code == 422

    payload["category_id"] = str(category["id"])
    payload["due_date"] = "2026-08-20"
    assert client.post(f"{FEES_URL}/structures", json=payload, headers=headers).status_code == 422


def test_allocation_creates_fees_and_skips_existing(
    client: TestClient,
    fees_data: FeesFixture,
) -> None:
    _login(client, fees_data.admin_a.email)
    structure = _create_structure(client, fees_data)
    headers = _school_headers(fees_data.school_a.id)

    response = client.post(
        f"{FEES_URL}/structures/{structure['id']}/allocate",
        headers=headers,
    )
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["created_count"] == 2
    assert result["skipped_count"] == 0
    assert sorted(item["enrollment_id"] for item in result["created"]) == sorted(
        [str(fees_data.enrollment_a.id), str(fees_data.enrollment_b.id)]
    )

    response = client.post(
        f"{FEES_URL}/structures/{structure['id']}/allocate",
        headers=headers,
    )
    assert response.status_code == 201
    assert response.json()["created_count"] == 0
    assert response.json()["skipped_count"] == 2


def test_student_fee_creation_validation_and_summary(
    client: TestClient,
    fees_data: FeesFixture,
) -> None:
    _login(client, fees_data.admin_a.email)
    structure = _create_structure(client, fees_data)
    headers = _school_headers(fees_data.school_a.id)

    fee = _create_student_fee(
        client,
        fees_data,
        fee_structure_id=structure["id"],
        enrollment_id=fees_data.enrollment_a.id,
    )
    assert fee["amount_due"] == "100.00"
    assert fee["amount_paid"] == "0.00"
    assert fee["balance"] == "100.00"
    assert fee["status"] == "pending"
    assert fee["enrollment"]["student"]["admission_number"] == "ADM-001"

    duplicate = client.post(
        f"{FEES_URL}/student",
        json={
            "enrollment_id": str(fees_data.enrollment_a.id),
            "fee_structure_id": str(structure["id"]),
        },
        headers=headers,
    )
    assert duplicate.status_code == 409

    summary = client.get(
        f"{FEES_URL}/summary",
        params={"enrollment_id": str(fees_data.enrollment_a.id)},
        headers=headers,
    )
    assert summary.status_code == 200
    assert summary.json() == {
        "student_fee_count": 1,
        "total_due": "100.00",
        "total_paid": "0.00",
        "total_balance": "100.00",
        "pending": 1,
        "partial": 0,
        "paid": 0,
        "waived": 0,
    }


def test_payment_updates_balance_and_receipt_is_pdf(
    client: TestClient,
    fees_data: FeesFixture,
    db: Session,
) -> None:
    _login(client, fees_data.admin_a.email)
    structure = _create_structure(client, fees_data)
    fee = _create_student_fee(client, fees_data, fee_structure_id=structure["id"])
    payment = _create_payment(client, fees_data, student_fee_id=fee["id"], amount="40.00")

    assert payment["amount"] == "40.00"
    assert payment["method"] == PaymentMethod.BANK_TRANSFER.value
    assert payment["notes"] == "Bank transfer"
    assert payment["received_by"]["first_name"] == "Admin-A"
    assert payment["student_fee"]["balance"] == "60.00"

    updated_fee = client.get(
        f"{FEES_URL}/student/{fee['id']}",
        headers=_school_headers(fees_data.school_a.id),
    )
    assert updated_fee.json()["status"] == "partial"
    assert updated_fee.json()["amount_paid"] == "40.00"
    assert updated_fee.json()["balance"] == "60.00"

    receipt = client.get(
        f"{PAYMENTS_URL}/{payment['id']}/receipt",
        headers=_school_headers(fees_data.school_a.id),
    )
    assert receipt.status_code == 200
    assert receipt.headers["content-type"] == "application/pdf"
    assert receipt.content.startswith(b"%PDF")
    assert receipt.headers["x-receipt-number"] == "RCP-001"

    payment_audit = db.scalar(
        select(func.count(AuditLog.id)).where(AuditLog.action == "school.payment_recorded")
    )
    assert payment_audit == 1


def test_payment_validation_and_duplicates(
    client: TestClient,
    fees_data: FeesFixture,
) -> None:
    _login(client, fees_data.admin_a.email)
    structure = _create_structure(client, fees_data)
    fee = _create_student_fee(client, fees_data, fee_structure_id=structure["id"])

    overpay = client.post(
        PAYMENTS_URL,
        json={
            "student_fee_id": str(fee["id"]),
            "amount": "101.00",
            "method": PaymentMethod.CASH.value,
            "reference": "REF-OVER",
            "receipt_number": "RCP-OVER",
            "paid_on": date.today().isoformat(),
        },
        headers=_school_headers(fees_data.school_a.id),
    )
    assert overpay.status_code == 422

    future = client.post(
        PAYMENTS_URL,
        json={
            "student_fee_id": str(fee["id"]),
            "amount": "10.00",
            "method": PaymentMethod.CASH.value,
            "reference": "REF-FUTURE",
            "receipt_number": "RCP-FUTURE",
            "paid_on": (date.today() + timedelta(days=1)).isoformat(),
        },
        headers=_school_headers(fees_data.school_a.id),
    )
    assert future.status_code == 422

    _create_payment(client, fees_data, student_fee_id=fee["id"])
    duplicate = client.post(
        PAYMENTS_URL,
        json={
            "student_fee_id": str(fee["id"]),
            "amount": "10.00",
            "method": PaymentMethod.CASH.value,
            "reference": "REF-001",
            "receipt_number": "RCP-DUP",
            "paid_on": date.today().isoformat(),
        },
        headers=_school_headers(fees_data.school_a.id),
    )
    assert duplicate.status_code == 409


def test_waived_fee_has_zero_balance_and_rejects_payment(
    client: TestClient,
    fees_data: FeesFixture,
) -> None:
    _login(client, fees_data.admin_a.email)
    structure = _create_structure(client, fees_data)
    fee = _create_student_fee(client, fees_data, fee_structure_id=structure["id"])
    headers = _school_headers(fees_data.school_a.id)

    response = client.patch(
        f"{FEES_URL}/student/{fee['id']}",
        json={"status": "waived"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "waived"
    assert response.json()["balance"] == "0.00"

    payment = client.post(
        PAYMENTS_URL,
        json={
            "student_fee_id": str(fee["id"]),
            "amount": "10.00",
            "method": PaymentMethod.CASH.value,
            "reference": "REF-WAIVED",
            "receipt_number": "RCP-WAIVED",
            "paid_on": date.today().isoformat(),
        },
        headers=headers,
    )
    assert payment.status_code == 409


def test_read_roles_and_accountant_payment_permissions(
    client: TestClient,
    fees_data: FeesFixture,
) -> None:
    _login(client, fees_data.admin_a.email)
    structure = _create_structure(client, fees_data)
    fee = _create_student_fee(client, fees_data, fee_structure_id=structure["id"])
    client.headers.pop("Authorization")

    for email in (fees_data.principal_a.email, fees_data.accountant_a.email):
        _login(client, email)
        response = client.get(
            f"{FEES_URL}/categories",
            headers=_school_headers(fees_data.school_a.id),
        )
        assert response.status_code == 200
        assert len(response.json()) == 1
        response = client.get(f"{FEES_URL}/student", headers=_school_headers(fees_data.school_a.id))
        assert response.status_code == 200
        assert len(response.json()) == 1
        client.headers.pop("Authorization")

    _login(client, fees_data.principal_a.email)
    forbidden = client.post(
        f"{FEES_URL}/categories",
        json={"name": "Lab", "code": "LAB"},
        headers=_school_headers(fees_data.school_a.id),
    )
    assert forbidden.status_code == 403
    client.headers.pop("Authorization")

    _login(client, fees_data.accountant_a.email)
    forbidden = client.post(
        f"{FEES_URL}/categories",
        json={"name": "Lab", "code": "LAB"},
        headers=_school_headers(fees_data.school_a.id),
    )
    assert forbidden.status_code == 403

    allowed = _create_payment(
        client,
        fees_data,
        student_fee_id=fee["id"],
        reference="REF-ACC",
        receipt_number="RCP-ACC",
    )
    assert allowed["received_by"]["first_name"] == "Accountant-A"


def test_filters_return_expected_fees_and_payments(
    client: TestClient,
    fees_data: FeesFixture,
) -> None:
    _login(client, fees_data.admin_a.email)
    structure = _create_structure(client, fees_data)
    fee = _create_student_fee(client, fees_data, fee_structure_id=structure["id"])
    payment = _create_payment(client, fees_data, student_fee_id=fee["id"], amount="25.00")
    headers = _school_headers(fees_data.school_a.id)

    response = client.get(
        f"{FEES_URL}/student",
        params={
            "enrollment_id": str(fees_data.enrollment_a.id),
            "fee_structure_id": str(structure["id"]),
            "class_arm_id": str(fees_data.arm_a.id),
            "term_id": str(fees_data.term_a.id),
            "session_id": str(fees_data.session_a.id),
            "status": "partial",
        },
        headers=headers,
    )
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [fee["id"]]

    response = client.get(
        PAYMENTS_URL,
        params={
            "student_fee_id": str(fee["id"]),
            "enrollment_id": str(fees_data.enrollment_a.id),
            "method": PaymentMethod.BANK_TRANSFER.value,
            "from_date": date.today().isoformat(),
            "to_date": date.today().isoformat(),
        },
        headers=headers,
    )
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [payment["id"]]

    bad_range = client.get(
        PAYMENTS_URL,
        params={
            "from_date": (date.today() + timedelta(days=1)).isoformat(),
            "to_date": date.today().isoformat(),
        },
        headers=headers,
    )
    assert bad_range.status_code == 422


def test_school_isolation(client: TestClient, fees_data: FeesFixture) -> None:
    _login(client, fees_data.admin_a.email)
    structure = _create_structure(client, fees_data)
    fee = _create_student_fee(client, fees_data, fee_structure_id=structure["id"])

    _login(client, fees_data.admin_b.email)
    response = client.get(
        f"{FEES_URL}/student/{fee['id']}",
        headers=_school_headers(fees_data.school_b.id),
    )
    assert response.status_code == 404

    response = client.post(
        f"{FEES_URL}/categories",
        json={"name": "Lab", "code": "LAB"},
        headers=_school_headers(fees_data.school_a.id),
    )
    assert response.status_code == 403
