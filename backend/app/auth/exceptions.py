class AuthenticationError(Exception):
    """Base exception for authentication failures."""

    default_message = "Authentication failed."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)


class InvalidCredentialsError(AuthenticationError):
    default_message = "Invalid email or password."


class AccountUnavailableError(AuthenticationError):
    default_message = "Account is unavailable."


class InvalidRefreshTokenError(AuthenticationError):
    default_message = "Invalid or expired refresh token."
