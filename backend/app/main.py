import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware

from app.api.router import api_router
from app.core.config import get_settings

settings = get_settings()

logging.basicConfig(level=getattr(logging, settings.log_level))

docs_url = "/docs" if settings.docs_enabled else None
redoc_url = "/redoc" if settings.docs_enabled else None
openapi_url = "/openapi.json" if settings.docs_enabled else None

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="REST API for the EduSphere multi-school management platform.",
    docs_url=docs_url,
    redoc_url=redoc_url,
    openapi_url=openapi_url,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_strings,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-School-Id", "Idempotency-Key"],
    expose_headers=[
        "Content-Disposition",
        "X-Report-Id",
        "X-Report-Student-Count",
        "X-Report-Pass-Mark",
        "X-Report-Generated-At",
        "X-Report-Show-Class-Position",
        "X-Report-Show-Subject-Position",
        "X-Report-Show-Attendance",
    ],
)

if settings.trusted_hosts != ["*"]:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.middleware("http")
async def no_store_sensitive_responses(request: Request, call_next):
    response = await call_next(request)
    if getattr(request.state, "no_store", False):
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
    return response


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "documentation": "/docs" if settings.docs_enabled else "disabled",
    }
