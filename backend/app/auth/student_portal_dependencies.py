from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.student_portal_cookies import STUDENT_PORTAL_COOKIE_NAME
from app.database.session import get_db
from app.models.people import Student
from app.models.school import School
from app.models.student_portal import StudentPortalSession
from app.services.student_portal import authenticate_session

DbSession = Annotated[Session, Depends(get_db)]


def get_current_student_session(
    db: DbSession,
    student_portal_token: Annotated[str | None, Cookie(alias=STUDENT_PORTAL_COOKIE_NAME)] = None,
) -> tuple[StudentPortalSession, Student, School]:
    auth = authenticate_session(db, student_portal_token)
    if auth is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Student authentication required.",
        )
    return auth


CurrentStudentSession = Annotated[
    tuple[StudentPortalSession, Student, School], Depends(get_current_student_session)
]
