from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth.student_portal_cookies import (
    STUDENT_PORTAL_COOKIE_NAME,
    clear_student_portal_cookie,
    set_student_portal_cookie,
)
from app.auth.student_portal_dependencies import CurrentStudentSession
from app.database.session import get_db
from app.schemas.student_portal import (
    StudentPortalLoginRequest,
    StudentPortalResultItem,
    StudentPortalSchoolProfile,
    StudentPortalSessionResponse,
    StudentPortalStudentProfile,
)
from app.services import reports as report_service
from app.services import student_portal as service

router = APIRouter(prefix="/student-portal", tags=["Student portal"])
DbSession = Annotated[Session, Depends(get_db)]


@router.post("/auth/login", response_model=StudentPortalSessionResponse)
def login(
    payload: StudentPortalLoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> StudentPortalSessionResponse:
    try:
        issued = service.login(
            db,
            school_code=payload.school_code,
            admission_number=payload.admission_number,
            access_id=payload.access_id,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
    except service.StudentPortalError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    set_student_portal_cookie(response, issued.raw_token, issued.expires_at)
    return _session_response(issued.student, issued.school, issued.expires_at)


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: DbSession) -> None:
    service.logout(db, request.cookies.get(STUDENT_PORTAL_COOKIE_NAME))
    clear_student_portal_cookie(response)


@router.get("/auth/me", response_model=StudentPortalSessionResponse)
def me(current: CurrentStudentSession) -> StudentPortalSessionResponse:
    session, student, school = current
    return _session_response(student, school, session.expires_at)


@router.get("/results", response_model=list[StudentPortalResultItem])
def list_results(current: CurrentStudentSession, db: DbSession) -> list[StudentPortalResultItem]:
    _, student, _ = current
    results = service.list_published_results(db, student=student)
    return [
        StudentPortalResultItem(
            enrollment_id=item.enrollment_id,
            term_id=item.term_id,
            academic_session=item.academic_session,
            term_name=item.term_name,
            class_name=item.class_name,
            subject_count=item.subject_count,
            published_at=item.published_at,
        )
        for item in results
    ]


@router.get(
    "/results/{enrollment_id}/{term_id}/download",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def download_result(
    enrollment_id,
    term_id,
    current: CurrentStudentSession,
    db: DbSession,
) -> Response:
    from uuid import UUID

    _, student, _ = current
    try:
        document = report_service.build_student_portal_report_document(
            db,
            student=student,
            enrollment_id=UUID(str(enrollment_id)),
            term_id=UUID(str(term_id)),
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Resource not found."
        ) from None
    return Response(
        content=document.content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{document.filename}"'},
    )


def _session_response(student, school, expires_at) -> StudentPortalSessionResponse:
    return StudentPortalSessionResponse(
        student=StudentPortalStudentProfile(
            id=student.id,
            admission_number=student.admission_number,
            first_name=student.first_name,
            middle_name=student.middle_name,
            last_name=student.last_name,
            full_name=f"{student.first_name} {student.last_name}".strip(),
        ),
        school=StudentPortalSchoolProfile(id=school.id, name=school.name, code=school.code),
        expires_at=expires_at,
    )
