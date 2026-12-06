from functools import lru_cache
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and an optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "EduSphere API"
    app_version: str = "0.1.0"
    environment: Literal["development", "testing", "production"] = "development"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    docs_enabled: bool = True
    trusted_hosts: Annotated[list[str], NoDecode] = ["*"]
    api_v1_prefix: str = "/api/v1"

    database_url: str = "sqlite:///./dev.db"
    database_echo: bool = False

    cors_origins: Annotated[list[AnyHttpUrl], NoDecode] = [
        AnyHttpUrl("http://localhost:5173"),
        AnyHttpUrl("http://127.0.0.1:5173"),
    ]

    jwt_secret_key: str = "development-only-secret-change-before-production"
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_issuer: str = "edusphere-api"
    jwt_audience: str = "edusphere-web"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    student_portal_session_expire_minutes: int = 60
    student_portal_login_max_attempts: int = 8
    student_portal_login_window_seconds: int = 300
    student_portal_frontend_url: str = "http://127.0.0.1:5173/student-portal/login"
    student_portal_code_encryption_key: str = ""
    report_verification_base_url: AnyHttpUrl = AnyHttpUrl("https://edusphere.example/verify")
    report_asset_root: str = "./report-assets"

    @field_validator("report_verification_base_url")
    @classmethod
    def require_https_report_verification_url(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if value.scheme != "https":
            raise ValueError("REPORT_VERIFICATION_BASE_URL must use HTTPS.")
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("trusted_hosts", mode="before")
    @classmethod
    def parse_trusted_hosts(cls, value: object) -> object:
        if isinstance(value, str):
            return [host.strip() for host in value.split(",") if host.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        if self.environment != "production":
            return self

        if self.database_url.startswith("sqlite"):
            raise ValueError("SQLite cannot be used as the production database.")

        secret_lower = self.jwt_secret_key.lower()
        placeholder_markers = (
            "development",
            "replace-with",
            "replace_with",
            "changeme",
            "change-me",
            "example",
            "secret",
            "password",
        )
        if len(self.jwt_secret_key) < 32 or any(
            marker in secret_lower for marker in placeholder_markers
        ):
            raise ValueError("JWT_SECRET_KEY must be a strong, unique production secret.")
        if any(str(origin).rstrip("/") == "*" for origin in self.cors_origins):
            raise ValueError("Wildcard CORS origins are not allowed in production.")
        if self.debug:
            raise ValueError("DEBUG must be disabled in production.")
        if not self.trusted_hosts or any(host == "*" for host in self.trusted_hosts):
            raise ValueError("TRUSTED_HOSTS must contain explicit hosts in production.")
        return self

    @property
    def cors_origin_strings(self) -> list[str]:
        return [str(origin).rstrip("/") for origin in self.cors_origins]


@lru_cache
def get_settings() -> Settings:
    return Settings()
