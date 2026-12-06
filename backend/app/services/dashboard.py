from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import Enum
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.academic import ClassArm, ClassLevel, Subject
from app.models.assessment import Result
from app.models.attendance import AttendanceRecord
from app.models.enrollment import Enrollment
from app.models.enums import (
    AttendanceStatus,
    EnrollmentStatus,
    PaymentMethod,
    ReportType,
    ResultStatus,
    StudentStatus,
)
from app.models.finance import FeeStructure, Payment, StudentFee
from app.models.people import Student, Teacher
from app.models.reports import GeneratedReport
from app.services import attendance as attendance_service
from app.services import fees as fee_service
from app.services import school_settings as school_settings_service
from app.services import subscriptions as subscription_service
from app.tenancy.context import TenantContext


def build_dashboard(db: Session, context: TenantContext, *, months: int = 6) -> dict[str, object]:
    trend_keys, trend_start = _recent_months(months, date.today())
    overview = _overview(db, context)
    attendance = _attendance(db, context, trend_keys, trend_start)
    finance = _finance(db, context, trend_keys, trend_start)
    results = _results(db, context)
    reports = _reports(db, context)
    subscription = None
    if context.school is not None:
        snap = subscription_service.build_snapshot(db, context.school)
        subscription = {
            "school_id": snap.school_id,
            "plan_name": snap.plan_name,
            "duration_days": snap.duration_days,
            "max_active_students": snap.max_active_students,
            "max_active_teachers": snap.max_active_teachers,
            "max_active_form_master_assignments": snap.max_active_form_master_assignments,
            "starts_at": snap.starts_at,
            "expires_at": snap.expires_at,
            "provisioning_state": snap.provisioning_state,
            "status": snap.status,
            "days_remaining": snap.days_remaining,
            "timezone": snap.timezone,
            "starts_at_local": snap.starts_at_local,
            "expires_at_local": snap.expires_at_local,
            "usage": snap.usage.__dict__,
            "renewal_notice": snap.renewal_notice,
        }
    return {
        "generated_at": datetime.now(UTC),
        "trend_months": months,
        "overview": overview,
        "attendance": attendance,
        "finance": finance,
        "results": results,
        "reports": reports,
        "subscription": subscription,
    }


def _overview(db: Session, context: TenantContext) -> dict[str, int]:
    published_results = _count(db, Result, context, Result.status == ResultStatus.PUBLISHED.value)
    return {
        "students": _count(db, Student, context),
        "active_students": _count(
            db, Student, context, Student.status == StudentStatus.ACTIVE.value
        ),
        "enrollments": _count(db, Enrollment, context),
        "active_enrollments": _count(
            db, Enrollment, context, Enrollment.status == EnrollmentStatus.ACTIVE.value
        ),
        "teachers": _count(db, Teacher, context),
        "active_teachers": _count(db, Teacher, context, Teacher.is_active.is_(True)),
        "subjects": _count(db, Subject, context),
        "active_subjects": _count(db, Subject, context, Subject.is_active.is_(True)),
        "class_arms": _count(db, ClassArm, context),
        "active_class_arms": _count(db, ClassArm, context, ClassArm.is_active.is_(True)),
        "fee_structures": _count(db, FeeStructure, context),
        "student_fees": _count(db, StudentFee, context),
        "payments": _count(db, Payment, context),
        "published_results": published_results,
        "generated_reports": _count(db, GeneratedReport, context),
    }


def _attendance(
    db: Session,
    context: TenantContext,
    trend_keys: list[str],
    trend_start: date,
) -> dict[str, object]:
    stats = attendance_service.summarize_attendance(db, context)
    month_counts = {key: {status.value: 0 for status in AttendanceStatus} for key in trend_keys}
    rows = db.execute(
        select(AttendanceRecord.attendance_date, AttendanceRecord.status).where(
            AttendanceRecord.school_id == context.school_id,
            AttendanceRecord.attendance_date >= trend_start,
        )
    ).all()
    for attendance_date, status in rows:
        key = _month_key(attendance_date)
        if key in month_counts:
            month_counts[key][_value(status)] += 1
    trend = []
    for key in trend_keys:
        counts = month_counts[key]
        total = sum(counts.values())
        trend.append(
            {
                "period": key,
                "total": total,
                "present": counts[AttendanceStatus.PRESENT.value],
                "absent": counts[AttendanceStatus.ABSENT.value],
                "late": counts[AttendanceStatus.LATE.value],
                "excused": counts[AttendanceStatus.EXCUSED.value],
                "attendance_rate": _rate(
                    counts[AttendanceStatus.PRESENT.value] + counts[AttendanceStatus.LATE.value],
                    total,
                ),
            }
        )
    return {
        "total_records": stats.total_records,
        "present": stats.present,
        "absent": stats.absent,
        "late": stats.late,
        "excused": stats.excused,
        "attendance_rate": _rate(stats.present + stats.late, stats.total_records),
        "trend": trend,
    }


def _finance(
    db: Session,
    context: TenantContext,
    trend_keys: list[str],
    trend_start: date,
) -> dict[str, object]:
    fee_summary = fee_service.summarize_fees(db, context)
    month_totals = {
        key: {"payment_count": 0, "total_amount": Decimal("0.00")} for key in trend_keys
    }
    rows = db.execute(
        select(Payment.paid_on, Payment.amount).where(
            Payment.school_id == context.school_id,
            Payment.paid_on >= trend_start,
        )
    ).all()
    for paid_on, amount in rows:
        key = _month_key(paid_on)
        if key in month_totals:
            month_totals[key]["payment_count"] += 1
            month_totals[key]["total_amount"] += _decimal(amount)
    payment_trend = [
        {
            "period": key,
            "payment_count": month_totals[key]["payment_count"],
            "total_amount": _money(month_totals[key]["total_amount"]),
        }
        for key in trend_keys
    ]

    method_rows = db.execute(
        select(
            Payment.method,
            func.count(Payment.id),
            func.coalesce(func.sum(Payment.amount), 0),
        )
        .where(Payment.school_id == context.school_id)
        .group_by(Payment.method)
    ).all()
    method_totals = {
        _value(method): (count, _decimal(amount)) for method, count, amount in method_rows
    }
    payments_by_method = [
        {
            "method": method.value,
            "payment_count": method_totals.get(method.value, (0, Decimal("0.00")))[0],
            "total_amount": _money(method_totals.get(method.value, (0, Decimal("0.00")))[1]),
        }
        for method in PaymentMethod
    ]
    return {
        **fee_summary,
        "collection_rate": _rate(fee_summary["total_paid"], fee_summary["total_due"]),
        "payment_trend": payment_trend,
        "payments_by_method": payments_by_method,
    }


def _results(db: Session, context: TenantContext) -> dict[str, object]:
    status_rows = db.execute(
        select(Result.status, func.count(Result.id))
        .where(Result.school_id == context.school_id)
        .group_by(Result.status)
    ).all()
    status_counts = {_value(status): count for status, count in status_rows}
    results_by_status = [
        {"status": status.value, "count": status_counts.get(status.value, 0)}
        for status in ResultStatus
    ]

    grade_rows = db.execute(
        select(Result.grade, func.count(Result.id))
        .where(
            Result.school_id == context.school_id,
            Result.status == ResultStatus.PUBLISHED.value,
            Result.grade.is_not(None),
        )
        .group_by(Result.grade)
    ).all()
    grade_distribution = [
        {"grade": grade, "count": count}
        for grade, count in sorted(grade_rows, key=lambda row: str(row[0]))
    ]

    score_rows = db.execute(
        select(
            Result.total_score,
            Subject.id,
            Subject.name,
            ClassLevel.id,
            ClassLevel.name,
        )
        .join(Subject, Result.subject_id == Subject.id)
        .join(Enrollment, Result.enrollment_id == Enrollment.id)
        .join(ClassArm, Enrollment.class_arm_id == ClassArm.id)
        .join(ClassLevel, ClassArm.class_level_id == ClassLevel.id)
        .where(
            Result.school_id == context.school_id,
            Result.status == ResultStatus.PUBLISHED.value,
            Result.total_score.is_not(None),
        )
    ).all()

    subject_totals: dict[object, list[object]] = defaultdict(lambda: ["", 0, Decimal("0.00")])
    class_totals: dict[object, list[object]] = defaultdict(lambda: ["", 0, Decimal("0.00")])
    pass_mark = _money(
        school_settings_service.get_school_settings(db, context.school_id).result_pass_mark
    )
    passed_results = 0
    for score, subject_id, subject_name, class_level_id, class_level_name in score_rows:
        value = _decimal(score)
        if value >= pass_mark:
            passed_results += 1
        for totals, key, label in (
            (subject_totals, subject_id, subject_name),
            (class_totals, class_level_id, class_level_name),
        ):
            totals[key][0] = label
            totals[key][1] = int(totals[key][1]) + 1
            totals[key][2] = _decimal(totals[key][2]) + value
    published_results = status_counts.get(ResultStatus.PUBLISHED.value, 0)
    return {
        "pass_mark": pass_mark,
        "published_results": published_results,
        "passed_results": passed_results,
        "pass_rate": _rate(passed_results, len(score_rows)),
        "results_by_status": results_by_status,
        "grade_distribution": grade_distribution,
        "subject_performance": _performance_items(subject_totals),
        "class_performance": _performance_items(class_totals),
    }


def _reports(db: Session, context: TenantContext) -> dict[str, object]:
    type_rows = db.execute(
        select(GeneratedReport.report_type, func.count(GeneratedReport.id))
        .where(GeneratedReport.school_id == context.school_id)
        .group_by(GeneratedReport.report_type)
    ).all()
    type_counts = {_value(report_type): count for report_type, count in type_rows}
    total_students_printed = db.scalar(
        select(func.coalesce(func.sum(GeneratedReport.student_count), 0)).where(
            GeneratedReport.school_id == context.school_id
        )
    )
    return {
        "total_reports": sum(type_counts.values()),
        "student_reports": type_counts.get(ReportType.STUDENT.value, 0),
        "class_reports": type_counts.get(ReportType.CLASS.value, 0),
        "total_students_printed": int(total_students_printed or 0),
        "reports_by_type": [
            {"report_type": report_type.value, "count": type_counts.get(report_type.value, 0)}
            for report_type in ReportType
        ],
    }


def _count(db: Session, model: Any, context: TenantContext, *conditions: object) -> int:
    statement = select(func.count(model.id)).where(
        model.school_id == context.school_id,
        *conditions,
    )
    return int(db.scalar(statement) or 0)


def _performance_items(totals: dict[object, list[object]]) -> list[dict[str, object]]:
    items = []
    for item_id, values in totals.items():
        count = int(values[1])
        items.append(
            {
                "id": item_id,
                "label": str(values[0]),
                "result_count": count,
                "average_score": _money(_decimal(values[2]) / count),
            }
        )
    return sorted(items, key=lambda item: str(item["label"]).lower())


def _recent_months(months: int, today: date) -> tuple[list[str], date]:
    year = today.year
    month = today.month
    keys = []
    for _ in range(months):
        keys.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year -= 1
            month = 12
    keys.reverse()
    first_year, first_month = (int(part) for part in keys[0].split("-"))
    return keys, date(first_year, first_month, 1)


def _month_key(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


def _value(value: object) -> str:
    if isinstance(value, Enum):
        return str(value.value)
    return str(value)


def _decimal(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value))


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _rate(numerator: object, denominator: object) -> Decimal:
    total = _decimal(denominator)
    if not total:
        return Decimal("0.00")
    rate = _decimal(numerator) * Decimal(100) / total
    return _money(rate)
