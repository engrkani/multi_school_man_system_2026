from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.cookies import (
    REFRESH_TOKEN_COOKIE_NAME,
    clear_refresh_cookie,
    set_refresh_cookie,
)
from app.auth.dependencies import CurrentUserAllowPasswordChange
from app.auth.exceptions import (
    AccountUnavailableError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
)
from app.database.session import get_db
from app.schemas.auth import (
    LoginRequest,
    PasswordChangeRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserProfile,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
) -> TokenResponse:
    ip_address, user_agent = _client_metadata(request)

    try:
        issued = service.login(
            db,
            email=str(payload.email),
            password=payload.password,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=exc.message,
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    except AccountUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.message,
        ) from None

    set_refresh_cookie(response, issued.refresh_token, issued.refresh_expires_at)
    return _token_response(issued)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    payload: RefreshTokenRequest | None = None,
) -> TokenResponse:
    raw_token = _refresh_token_from_request(request, payload)
    if not raw_token:
        raise _invalid_refresh_token()

    ip_address, user_agent = _client_metadata(request)

    try:
        issued = service.refresh(
            db,
            raw_token=raw_token,
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except InvalidRefreshTokenError as exc:
        raise _invalid_refresh_token() from exc
    except AccountUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.message,
        ) from None

    set_refresh_cookie(response, issued.refresh_token, issued.refresh_expires_at)
    return _token_response(issued)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: DbSession,
    payload: RefreshTokenRequest | None = None,
) -> None:
    service.logout(db, _refresh_token_from_request(request, payload))
    clear_refresh_cookie(response)


@router.post("/password", response_model=TokenResponse)
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    response: Response,
    current_user: CurrentUserAllowPasswordChange,
    db: DbSession,
) -> TokenResponse:
    ip_address, user_agent = _client_metadata(request)
    try:
        issued = service.change_password(
            db,
            user=current_user,
            current_password=payload.current_password,
            new_password=payload.new_password.get_secret_value(),
            ip_address=ip_address,
            user_agent=user_agent,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.message or "Current password is incorrect.",
        ) from None
    except AccountUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.message,
        ) from None

    set_refresh_cookie(response, issued.refresh_token, issued.refresh_expires_at)
    return _token_response(issued)


@router.get("/me", response_model=UserProfile)
def read_current_user(
    current_user: CurrentUserAllowPasswordChange,
) -> UserProfile:
    return UserProfile.model_validate(current_user)


def _token_response(issued: service.IssuedTokens) -> TokenResponse:
    return TokenResponse(
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        expires_in=issued.expires_in,
        user=UserProfile.model_validate(issued.user),
    )


def _refresh_token_from_request(
    request: Request,
    payload: RefreshTokenRequest | None,
) -> str | None:
    if payload is not None and payload.refresh_token:
        return payload.refresh_token
    return request.cookies.get(REFRESH_TOKEN_COOKIE_NAME)


def _client_metadata(request: Request) -> tuple[str | None, str | None]:
    ip_address = request.client.host if request.client else None
    return ip_address, request.headers.get("user-agent")


def _invalid_refresh_token() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token.",
        headers={"WWW-Authenticate": "Bearer"},
    )
