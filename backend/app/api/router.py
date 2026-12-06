from fastapi import APIRouter

from app.api.routes import (
    academic_calendar,
    academic_structure,
    assessment_configs,
    assessment_setup,
    attendance,
    auth,
    class_teacher_assignments,
    dashboard,
    enrollments,
    fees,
    health,
    payments,
    platform,
    report_verification,
    reports,
    results,
    school_settings,
    student_bulk_import,
    student_portal,
    students,
    subject_assignments,
    subscriptions,
    teachers,
    tenant,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(tenant.router)
api_router.include_router(platform.router)
api_router.include_router(subscriptions.router)
api_router.include_router(school_settings.router)
api_router.include_router(academic_calendar.router)
api_router.include_router(academic_structure.router)
api_router.include_router(teachers.router)
api_router.include_router(student_bulk_import.router)
api_router.include_router(students.router)
api_router.include_router(enrollments.router)
api_router.include_router(subject_assignments.router)
api_router.include_router(class_teacher_assignments.router)
api_router.include_router(assessment_setup.router)
api_router.include_router(assessment_configs.router)
api_router.include_router(attendance.router)
api_router.include_router(dashboard.router)
api_router.include_router(fees.router)
api_router.include_router(payments.router)
api_router.include_router(results.router)
api_router.include_router(reports.router)
api_router.include_router(report_verification.router)
api_router.include_router(student_portal.router)
api_router.include_router(health.router)
