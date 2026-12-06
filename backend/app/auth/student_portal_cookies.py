from datetime import UTC, datetime

from fastapi import Response

from app.core.config import get_settings

STUDENT_PORTAL_COOKIE_NAME = "edusphere_student_portal"


def set_student_portal_cookie(response: Response, raw_token: str, expires_at: datetime) -> None:
    settings = get_settings()
    max_age = max(1, int((expires_at - datetime.now(UTC)).total_seconds()))
    response.set_cookie(
        key=STUDENT_PORTAL_COOKIE_NAME,
        value=raw_token,
        max_age=max_age,
        path=_cookie_path(),
        secure=settings.environment == "production",
        httponly=True,
        samesite="lax",
    )


def clear_student_portal_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=STUDENT_PORTAL_COOKIE_NAME,
        path=_cookie_path(),
        secure=settings.environment == "production",
        httponly=True,
        samesite="lax",
    )


def _cookie_path() -> str:
    settings = get_settings()
    return f"{settings.api_v1_prefix.rstrip('/')}/student-portal"
