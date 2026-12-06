# Deployment and release readiness

Phase 21 adds production configuration, migration runbooks, and release checks. It does not change the API surface, database schema, or Alembic head (`f2e90acbce48`).

## Production configuration

### Backend

1. Copy `backend/.env.production.example` to `backend/.env`.
2. Replace every placeholder before startup.
3. Install production dependencies with `pip install -r requirements.txt`.
4. Start the API with an ASGI server from `backend/`:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Production startup validates that:

- `ENVIRONMENT=production` uses PostgreSQL, not SQLite.
- `JWT_SECRET_KEY` is at least 32 characters and contains no placeholder markers.
- `CORS_ORIGINS` excludes wildcards.
- `DEBUG=false`.
- `TRUSTED_HOSTS` contains explicit hostnames.

Optional controls:

| Variable | Default | Purpose |
| --- | --- | --- |
| `LOG_LEVEL` | `INFO` | Root logging level. |
| `DOCS_ENABLED` | `true` | Controls `/docs`, `/redoc`, and `/openapi.json`; set to `false` in production. |
| `TRUSTED_HOSTS` | `*` | Comma-separated allowed Host headers; must be explicit in production. |

The root endpoint reports `documentation: "disabled"` when docs are turned off. Health endpoints remain public:

- `GET /api/v1/health`
- `GET /api/v1/health/database`

### Frontend

1. Copy `frontend/.env.production.example` to `frontend/.env.local`.
2. Set `VITE_API_URL` to the hosted API base URL, including `/api/v1`.
3. Build the static site:

```powershell
npm ci
npm run build
```

Production builds fail at runtime if `VITE_API_URL` is missing. Serve the generated `frontend/dist` directory with any static host and redirect unknown routes to `index.html` for client-side routing.

## Database migrations

Migrations are never run automatically during application startup. Apply them as an explicit deployment step after taking a backup.

```powershell
cd backend
.\.venv\Scripts\alembic.exe current
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe check
```

The expected head is `f2e90acbce48`. The schema contains 30 application tables plus `alembic_version`. `alembic check` must report `No new upgrade operations detected`.

To review DDL without connecting to a database:

```powershell
$env:DATABASE_URL='postgresql+psycopg://USER:PASSWORD@HOST:5432/edusphere'
.\.venv\Scripts\python -m alembic upgrade head --sql
```

Rollback is destructive and requires a verified backup:

```powershell
.\.venv\Scripts\alembic.exe downgrade -1
.\.venv\Scripts\alembic.exe upgrade head
```

## Platform administrator bootstrap

Migrations create roles only when the bootstrap or local seed script is run; they do not create users. Use the production-safe bootstrap script:

```powershell
cd backend
.\.venv\Scripts\python bootstrap_platform_admin.py
```

Required environment variables:

- `PLATFORM_ADMIN_EMAIL`
- `PLATFORM_ADMIN_PASSWORD` (at least 16 characters)

Optional environment variables:

- `PLATFORM_ADMIN_FIRST_NAME` (default `Platform`)
- `PLATFORM_ADMIN_LAST_NAME` (default `Admin`)

The script creates system roles and a platform super admin only when the email does not already exist. It refuses to run outside production, rejects weak passwords, and never prints the password. `seed_local.py` now refuses to run in production.

## Release checklist

1. Confirm the target environment passes production validation.
2. Take a database backup and verify it can be restored.
3. Record the current Alembic revision with `alembic current`.
4. Apply `alembic upgrade head` and confirm `alembic check` is clean.
5. Run `bootstrap_platform_admin.py` only if no platform administrator exists.
6. Start the backend and confirm both health endpoints return `200`.
7. Confirm `/docs` is unavailable when `DOCS_ENABLED=false`.
8. Confirm CORS accepts only the configured frontend origin.
9. Build the frontend with `VITE_API_URL` set for the target environment.
10. Run the full backend and frontend verification suite.
11. Tag the release and write release notes before promoting it.

## Verification commands

```powershell
cd backend
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m ruff format --check .
.\.venv\Scripts\alembic.exe check
```

```powershell
cd frontend
npm run lint
npm run test:run
npm run build
```

## Known deployment limitations

- No container image, reverse-proxy configuration, CI/CD workflow, or zero-downtime migration strategy is included in this phase.
- Live PostgreSQL migration execution still requires a provisioned database; offline PostgreSQL DDL generation is verified.
- Scheduled cleanup of expired refresh tokens is not implemented.
- Rate limiting, MFA, password reset, and external email delivery remain future work.
