from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_application_health_returns_ok() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["environment"] == "testing"
    assert payload["service"]
    assert payload["version"]
    assert payload["timestamp"]


def test_database_health_returns_connected() -> None:
    response = client.get("/api/v1/health/database")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "connected"


def test_cors_allows_configured_origin() -> None:
    response = client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_exposes_report_download_headers() -> None:
    response = client.get(
        "/api/v1/health",
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200
    exposed_headers = response.headers["access-control-expose-headers"].lower()
    assert "content-disposition" in exposed_headers
    assert "x-report-id" in exposed_headers


def test_cors_allows_idempotency_key_preflight() -> None:
    response = client.options(
        "/api/v1/platform/schools/00000000-0000-0000-0000-000000000000/subscription/activate",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type,idempotency-key",
        },
    )

    assert response.status_code == 200
    assert "idempotency-key" in response.headers["access-control-allow-headers"].lower()


def test_cors_rejects_unknown_origin() -> None:
    response = client.get(
        "/api/v1/health",
        headers={"Origin": "https://untrusted.example.com"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_unknown_route_returns_404() -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
