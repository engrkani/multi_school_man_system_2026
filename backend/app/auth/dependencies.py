from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.auth import security
from app.auth.exceptions import AccountUnavailableError
from app.auth.service import ensure_user_can_authenticate
from app.database.session import get_db
from app.models.enums import RoleCode
from app.models.identity import User

bearer_scheme = HTTPBearer(
    bearerFormat="JWT",
    scheme_name="BearerAuth",
    auto_error=False,
)


def get_current_user_allow_password_change(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Authentication is required.")

    try:
        token_payload = security.decode_access_token(credentials.credentials)
    except security.TokenError:
        raise _unauthorized("Invalid or expired access token.") from None

    user = db.scalar(
        select(User)
        .options(joinedload(User.role), joinedload(User.school))
        .where(User.id == token_payload.user_id)
    )
    if user is None:
        raise _unauthorized("Invalid or expired access token.")

    try:
        ensure_user_can_authenticate(user)
    except AccountUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.message,
        ) from None

    return user


def get_current_user(
    user: Annotated[User, Depends(get_current_user_allow_password_change)],
) -> User:
    if user.must_change_password:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password change required.",
        )
    return user


def require_roles(*allowed_roles: RoleCode) -> Callable[..., User]:
    allowed_codes = {role.value for role in allowed_roles}

    def role_dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.code not in allowed_codes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return role_dependency


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentUserAllowPasswordChange = Annotated[
    User, Depends(get_current_user_allow_password_change)
]
