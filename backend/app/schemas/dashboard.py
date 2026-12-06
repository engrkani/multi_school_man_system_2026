from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.models.enums import PaymentMethod, ReportType, ResultStatus
from app.schemas.subscription import SchoolSubscriptionProfile


class DashboardOverview(BaseModel):
    students: int
    active_students: int
    enrollments: int
    active_enrollments: int
    teachers: int
    active_teachers: int
    subjects: int
    active_subjects: int
    class_arms: int
    active_class_arms: int
    fee_structures: int
    student_fees: int
    payments: int
    published_results: int
    generated_reports: int


class AttendanceTrendPoint(BaseModel):
    period: str
    total: int
    present: int
    absent: int
    late: int
    excused: int
    attendance_rate: Decimal


class AttendanceDashboard(BaseModel):
    total_records: int
    present: int
    absent: int
    late: int
    excused: int
    attendance_rate: Decimal
    trend: list[AttendanceTrendPoint]


class PaymentTrendPoint(BaseModel):
    period: str
    payment_count: int
    total_amount: Decimal


class PaymentMethodBreakdown(BaseModel):
    method: PaymentMethod
    payment_count: int
    total_amount: Decimal


class FinanceDashboard(BaseModel):
    student_fee_count: int
    total_due: Decimal
    total_paid: Decimal
    total_balance: Decimal
    collection_rate: Decimal
    pending: int
    partial: int
    paid: int
    waived: int
    payment_trend: list[PaymentTrendPoint]
    payments_by_method: list[PaymentMethodBreakdown]


class ResultStatusCount(BaseModel):
    status: ResultStatus
    count: int


class GradeCount(BaseModel):
    grade: str
    count: int


class PerformanceItem(BaseModel):
    id: UUID
    label: str
    result_count: int
    average_score: Decimal


class ResultsDashboard(BaseModel):
    pass_mark: Decimal
    published_results: int
    passed_results: int
    pass_rate: Decimal
    results_by_status: list[ResultStatusCount]
    grade_distribution: list[GradeCount]
    subject_performance: list[PerformanceItem]
    class_performance: list[PerformanceItem]


class ReportTypeCount(BaseModel):
    report_type: ReportType
    count: int


class ReportsDashboard(BaseModel):
    total_reports: int
    student_reports: int
    class_reports: int
    total_students_printed: int
    reports_by_type: list[ReportTypeCount]


class DashboardProfile(BaseModel):
    generated_at: datetime
    trend_months: int
    overview: DashboardOverview
    attendance: AttendanceDashboard
    finance: FinanceDashboard
    results: ResultsDashboard
    reports: ReportsDashboard
    subscription: SchoolSubscriptionProfile | None = None
