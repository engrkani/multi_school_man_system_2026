import pytest
from app.core.config import Settings
from pydantic import ValidationError


def build_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "development",
        "database_url": "sqlite:///./test.db",
        "jwt_secret_key": "development-only-secret-change-before-production",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_cors_origins_accept_comma_separated_values() -> None:
    settings = build_settings(
        cors_origins="http://localhost:5173, https://school.example.com",
    )

    assert settings.cors_origin_strings == [
        "http://localhost:5173",
        "https://school.example.com",
    ]


def test_cors_origins_are_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "http://localhost:5173,https://school.example.com",
    )

    settings = Settings(_env_file=None)

    assert settings.cors_origin_strings == [
        "http://localhost:5173",
        "https://school.example.com",
    ]


def test_production_rejects_sqlite() -> None:
    with pytest.raises(ValidationError, match="SQLite"):
        build_settings(
            environment="production",
            database_url="sqlite:///./production.db",
            jwt_secret_key="a" * 64,
        )


def test_production_rejects_development_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        build_settings(
            environment="production",
            database_url="postgresql+psycopg://user:pass@localhost:5432/edusphere",
        )


def test_production_rejects_placeholder_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        build_settings(
            environment="production",
            database_url="postgresql+psycopg://user:pass@localhost:5432/edusphere",
            jwt_secret_key="replace-with-a-long-random-secret-before-deploying",
        )


def test_production_requires_explicit_trusted_hosts() -> None:
    with pytest.raises(ValidationError, match="TRUSTED_HOSTS"):
        build_settings(
            environment="production",
            database_url="postgresql+psycopg://user:pass@localhost:5432/edusphere",
            jwt_secret_key="b" * 64,
        )


def test_production_rejects_debug_mode() -> None:
    with pytest.raises(ValidationError, match="DEBUG"):
        build_settings(
            environment="production",
            database_url="postgresql+psycopg://user:pass@localhost:5432/edusphere",
            jwt_secret_key="b" * 64,
            trusted_hosts=["api.example.com"],
            debug=True,
        )


def test_trusted_hosts_accept_comma_separated_values() -> None:
    settings = build_settings(trusted_hosts="api.example.com, admin.example.com")

    assert settings.trusted_hosts == ["api.example.com", "admin.example.com"]


def test_docs_and_log_level_can_be_configured() -> None:
    settings = build_settings(docs_enabled=False, log_level="WARNING")

    assert settings.docs_enabled is False
    assert settings.log_level == "WARNING"


def test_valid_production_settings_are_accepted() -> None:
    settings = build_settings(
        environment="production",
        database_url="postgresql+psycopg://user:pass@localhost:5432/edusphere",
        jwt_secret_key="b" * 64,
        trusted_hosts=["api.example.com"],
        docs_enabled=False,
    )

    assert settings.environment == "production"
    assert settings.database_url.startswith("postgresql+psycopg")
    assert settings.trusted_hosts == ["api.example.com"]
    assert settings.docs_enabled is False
