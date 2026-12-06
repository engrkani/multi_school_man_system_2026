# Development Progress

**Project:** EduSphere Multi-School Secondary School Management System

**Last updated:** 2026-11-19

**Current phase:** Phase 21 - Deployment (complete)

**Next phase:** None - all 21 planned phases are complete

---

## Phase status

| Phase | Module | Status |
| --- | --- | --- |
| 1 | Project initialization | Complete |
| 2 | Database architecture | Complete |
| 3 | Authentication | Complete |
| 4 | Multi-tenancy | Complete |
| 5 | Platform administration | Complete |
| 6 | School settings | Complete |
| 7 | Sessions and terms | Complete |
| 8 | Classes and subjects | Complete |
| 9 | Teachers | Complete |
| 10 | Students and guardians | Complete |
| 11 | Enrollment | Complete |
| 12 | Result entry | Complete |
| 13 | Result calculations | Complete |
| 14 | Result approval | Complete |
| 15 | PDF generation | Complete |
| 16 | Report centre | Complete |
| 17 | Attendance | Complete |
| 18 | Fees | Complete |
| 19 | Dashboard | Complete |
| 20 | Testing | Complete |
| 21 | Deployment | Complete |

---

## Phase 1 - Project initialization

**Completed:** 2026-11-03

### Features implemented

- React 19 + Vite 8 project with JavaScript/JSX.
- Tailwind CSS 4 configured through the Vite plugin.
- Professional responsive application shell with sidebar, top bar, and mobile drawer.
- Reusable page header, card, badge, button, spinner, empty, error, and health-pill components.
- Public overview, system status, roadmap, planned-module, and 404 pages.
- Explicit unavailable notices instead of fabricated dashboard statistics.
- FastAPI application with versioned `/api/v1` routing.
- Application and database health endpoints.
- Pydantic Settings with production validation:
  - Rejects SQLite.
  - Rejects weak or development JWT secrets.
  - Rejects invalid or wildcard CORS origins.
- CORS restricted to configured frontend origins.
- SQLAlchemy engine/session foundation with request-scoped sessions.
- Constraint naming convention for predictable migrations.
- Alembic initialized against application settings and metadata.
- PostgreSQL driver (`psycopg` 3) and SQLite local development support.
- Axios API client with timeout handling and normalized errors.
- 60-second health refresh with manual refresh and last-checked timestamps.
- Backend tests, frontend tests, linting, formatting, and production build.
- Root Git repository initialized on `main` with no commits.
- Environment examples, README, API/database/testing documentation, and ignore rules.

### Key files created

- `backend/app/main.py`
- `backend/app/core/config.py`
- `backend/app/database/base.py`
- `backend/app/database/session.py`
- `backend/app/api/router.py`
- `backend/app/api/routes/health.py`
- `backend/app/schemas/health.py`
- `backend/alembic.ini`
- `backend/alembic/env.py`
- `backend/tests/conftest.py`
- `backend/tests/test_health.py`
- `backend/tests/test_config.py`
- `backend/pyproject.toml`
- `backend/requirements.txt`
- `backend/requirements-dev.txt`
- `backend/.env.example`
- `frontend/src/` shell, context, hooks, services, routes, pages, and tests
- `README.md`
- `docs/DEVELOPMENT_PROGRESS.md`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `.gitignore`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | API identity and documentation link |
| `GET` | `/api/v1/health` | Application metadata and timestamp |
| `GET` | `/api/v1/health/database` | Live database connectivity check |

### Tests executed and outcomes

| Check | Result |
| --- | --- |
| Backend tests | **10 passed** |
| Backend lint | **Passed** |
| Backend format | **Passed** |
| Frontend lint | **Passed** |
| Frontend tests | **5 passed** |
| Frontend build | **Passed** |
| Uvicorn startup | **Passed** |
| API and database health | **200 OK** |
| CORS allowed and unknown origins | **Passed** |
| OpenAPI schema | **200 OK** |
| Vite dev startup | **200 OK** |

### Known limitations at the end of Phase 1

- Authentication and role-based access control did not exist yet.
- No database models, migrations, or tenant data existed yet.
- Planned module links intentionally route to an unavailable notice.
- No end-to-end browser automation suite existed.
- Git remained uncommitted.
- Frontend development dependencies reported moderate transitive `minimatch` advisories through ESLint tooling; no production dependency was affected.

---

## Phase 2 - Database architecture

**Completed:** 2026-11-03

### Features implemented

- SQLAlchemy model layer with 28 school-scoped tables.
- UUID primary keys and timezone-aware timestamps.
- Portable value-backed enums with database check constraints.
- School, settings, roles, users, and audit logs.
- Academic sessions, terms, class levels, class arms, and subjects.
- Teachers, students, guardians, and student-guardian links.
- Enrollment history, subject assignments, and class-teacher assignments.
- Assessment components, grading scales, grade bands, results, component scores, and result status history.
- Daily attendance records.
- Fee categories, fee structures, student fees, and payments.
- Bidirectional relationships with explicit foreign keys.
- Composite tenant foreign keys using `(entity_id, school_id)`.
- Matching `(id, school_id)` unique constraints on referenced tenant tables.
- Partial unique indexes for one active session, one active term, one default grading scale, and one primary guardian per student.
- Unique constraints for enrollments, assignments, results, scores, attendance, fees, payments, and business keys.
- Check constraints for date ordering, score ranges, non-negative fees, positive payments, and paid amounts within amounts due.
- SQLite foreign-key enforcement through `PRAGMA foreign_keys=ON`.
- Initial Alembic migration generated, reviewed, and verified.
- PostgreSQL offline DDL generation verified.

### Key files created or updated

- `backend/app/models/mixins.py`
- `backend/app/models/enums.py`
- `backend/app/models/school.py`
- `backend/app/models/identity.py`
- `backend/app/models/academic.py`
- `backend/app/models/people.py`
- `backend/app/models/enrollment.py`
- `backend/app/models/assignments.py`
- `backend/app/models/attendance.py`
- `backend/app/models/assessment.py`
- `backend/app/models/finance.py`
- `backend/app/models/__init__.py`
- `backend/app/database/session.py`
- `backend/alembic/env.py`
- `backend/alembic/versions/b85174069395_initial_schema.py`
- `backend/tests/test_schema.py`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### Database changes

- Created 28 application tables plus `alembic_version`.
- Added the initial migration `b85174069395_initial_schema.py`.
- Applied the migration to the local SQLite database.
- Verified upgrade, downgrade to base, and re-upgrade.
- Verified `alembic check` reports no pending operations.
- Generated PostgreSQL DDL offline successfully.
- No business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest -q` | **19 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| SQLite migration | `alembic upgrade head` | **Passed** |
| SQLite rollback | `alembic downgrade base` | **Passed** |
| SQLite re-upgrade | `alembic upgrade head` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL DDL | `alembic upgrade head --sql` | **Passed** |
| Foreign-key check | `PRAGMA foreign_key_check` | **No violations** |

Phase 2 tests covered all-table persistence, relationship configuration, cross-school composite-FK rejection, duplicate enrollment prevention, date and numeric checks, and partial unique indexes.

### Known limitations at the end of Phase 2

- No authentication, API authorization, or request-level tenant filtering existed.
- No CRUD endpoints or management screens existed.
- No live PostgreSQL instance was available for migration execution tests.
- Cross-entity period consistency still required application-level validation.
- Fee allocation, result calculation, grading, and status-transition rules were not implemented.
- No seed data or roles were inserted by design.
- Git remained initialized without commits.

---

## Phase 3 - Authentication

**Completed:** 2026-11-03

### Features implemented

- Argon2 password hashing with automatic rehash after successful login.
- Case-insensitive email login.
- Dummy password verification for unknown emails to reduce account-enumeration timing differences.
- Generic invalid-credential responses that do not reveal whether an email exists.
- Signed JWT access tokens with:
  - Configurable HMAC algorithm.
  - Issuer and audience validation.
  - `sub`, `role`, `scope`, `school_id`, `type`, `jti`, `iat`, `nbf`, and `exp` claims.
  - Configurable 30-minute default lifetime.
- Opaque refresh tokens with:
  - Cryptographic random generation.
  - SHA-256 hashes stored at rest.
  - Configurable 7-day default lifetime.
  - Transactional rotation on refresh.
  - Revocation on rotation, logout, deactivation, or school suspension.
  - User-agent and IP metadata for auditing.
- Refresh-token cookie transport:
  - `HttpOnly`.
  - `SameSite=Lax`.
  - Path-scoped to `/api/v1/auth`.
  - `Secure` in production.
  - Cleared on logout.
- Login, refresh, logout, and current-user endpoints.
- Access-token validation against the current database state on every protected request.
- Inactive-user and suspended-school enforcement.
- `last_login_at` tracking.
- Login audit records.
- Current-user dependency and reusable `require_roles(...)` role dependency foundation.
- Authentication and schema tests expanded to 34 passing tests.
- API, database, testing, progress, README, and environment documentation updated.

### Key files created or updated

- `backend/app/auth/exceptions.py`
- `backend/app/auth/security.py`
- `backend/app/auth/service.py`
- `backend/app/auth/dependencies.py`
- `backend/app/auth/cookies.py`
- `backend/app/api/routes/auth.py`
- `backend/app/schemas/auth.py`
- `backend/app/models/identity.py`
- `backend/app/models/__init__.py`
- `backend/app/core/config.py`
- `backend/app/api/router.py`
- `backend/.env.example`
- `backend/alembic/versions/0c24dcdcd6ce_add_refresh_tokens.py`
- `backend/tests/test_auth.py`
- `backend/tests/test_schema.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/auth/login` | Verify credentials, issue tokens, set refresh cookie |
| `POST` | `/api/v1/auth/refresh` | Rotate refresh token and issue a new token pair |
| `POST` | `/api/v1/auth/logout` | Revoke refresh token and clear cookie |
| `GET` | `/api/v1/auth/me` | Return the authenticated user profile |

`GET /api/v1/health` and `GET /api/v1/health/database` remain public. `/auth/me` requires a Bearer access token.

### Database changes

- Added `refresh_tokens` as the 29th application table.
- Added migration `0c24dcdcd6ce_add_refresh_tokens.py`.
- Added unique `token_hash`, cascade foreign key to `users`, expiry-after-creation check, and user/expiry indexes.
- No existing table or column was dropped or destructively changed.
- Applied the migration to the local SQLite database.
- Verified SQLite upgrade, one-step downgrade, and re-upgrade.
- Verified `alembic check` reports no pending operations.
- Verified PostgreSQL offline DDL generation includes the refresh-token table, constraints, and indexes.

No user, school, role, or refresh-token records were seeded. A user must be provisioned outside the API before manual login testing.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest -q` | **34 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| SQLite refresh migration | `alembic upgrade head` | **Passed** |
| SQLite refresh rollback | `alembic downgrade -1` | **Passed** |
| SQLite re-upgrade | `alembic upgrade head` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |

Phase 3 tests cover successful and failed login, case-insensitive email, hashed token storage, login audit, inactive users, suspended schools, protected-route token validation, expired access tokens, refresh rotation and reuse, cookie-only refresh, unknown/expired refresh tokens, logout and cookie clearing, deactivation, access-token claims, role dependency enforcement, user-deletion token cascades, and production rejection of placeholder JWT secrets.

### Known issues and limitations

- No frontend login screen, auth context, token-refresh behavior, or protected routes yet.
- No self-registration, invitation, password-reset, email-verification, MFA, rate-limiting, or account-lockout flow.
- Failed login attempts are not persisted to audit logs.
- No user, school, role, or development credential seed data.
- Refresh-token reuse detection revokes the reused record but not the entire token family derived from the same login.
- No scheduled cleanup of expired or revoked refresh tokens.
- No CSRF-token mechanism; the refresh cookie is `HttpOnly` and `SameSite=Lax`, with explicit CORS origins.
- Access tokens remain valid until expiry after logout; protected requests still recheck current user and school availability.
- API-level tenant filtering was not implemented in Phase 3; it was completed in Phase 4.
- No live PostgreSQL instance is available for migration execution tests.
- Git repository remains initialized without commits.

### How to verify Phase 3

1. From `backend/`, run `.\.venv\Scripts\alembic.exe upgrade head`.
2. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
3. Run `.\.venv\Scripts\python -m pytest -q` and confirm 34 tests pass.
4. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
5. Open `http://localhost:8000/docs` and confirm the Authentication endpoints and Bearer security scheme appear.
6. Provision an active development user with an Argon2 hash, log in, call `/auth/me`, refresh, and logout.
7. Confirm refresh rotation, cookie clearing, and that a reused refresh token returns `401`.
8. Deactivate the user or suspend the school directly in the development database and confirm protected requests return `403`.
9. Review `backend/alembic/versions/0c24dcdcd6ce_add_refresh_tokens.py`.

## Phase 4 - Multi-tenancy

**Completed:** 2026-11-03

### Features implemented

- Request-level tenant context resolved from the authenticated user and optional `X-School-Id` header.
- `TenantContext` and `TenantAccessScope` abstractions for school and platform requests.
- School-scoped users are always locked to their assigned school.
- A matching `X-School-Id` header is accepted; a conflicting header returns `403`.
- School-scoped users without an assigned school are rejected during login and on protected requests.
- Platform-scoped users receive platform context with no implicit school.
- Platform users can explicitly select an existing school through `X-School-Id`.
- Platform selection of a nonexistent school returns `404`.
- Malformed or empty tenant headers return `400`.
- Denied cross-school attempts write `tenant.access_denied` audit records with request metadata.
- Tenant query helpers:
  - `scoped_select(...)` for school-filtered queries.
  - `get_tenant_record(...)` for ownership-aware lookup with cross-tenant `404` hiding.
  - `require_tenant_assignment(...)` for write ownership checks.
- Tenant endpoints:
  - `GET /api/v1/tenant/context`.
  - `GET /api/v1/tenant/school`.
- Shared `SchoolProfile` schema and tenant response schemas.
- CORS allows the `X-School-Id` request header.
- No database migration was required.
- Backend tests expanded to 47 passing tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/tenancy/context.py`
- `backend/app/tenancy/dependencies.py`
- `backend/app/tenancy/queries.py`
- `backend/app/api/routes/tenant.py`
- `backend/app/api/router.py`
- `backend/app/schemas/tenant.py`
- `backend/app/schemas/school.py`
- `backend/app/schemas/auth.py`
- `backend/app/auth/service.py`
- `backend/app/main.py`
- `backend/tests/test_tenancy.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/tenant/context` | Resolve the effective school or platform context |
| `GET` | `/api/v1/tenant/school` | Return the school required for school-scoped work |

Both endpoints require a Bearer access token. Platform users must supply `X-School-Id` for `/tenant/school`; school users may omit it.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- Existing composite tenant foreign keys and `(id, school_id)` unique constraints remain the database-level isolation layer.
- Tenant denial audit rows use the existing `audit_logs` table with action `tenant.access_denied`.
- No user, school, role, audit, or business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest -q` | **47 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | **Passed** |

Phase 4 tests cover school context locking, matching and conflicting tenant headers, denial auditing, platform context without a school, explicit platform school selection, nonexistent and malformed school IDs, school-role users without assignments, tenant-scoped query helpers, cross-tenant record hiding, ownership guards, endpoint authentication, and CORS support for `X-School-Id`.

### Known issues and limitations

- No frontend login, auth context, tenant selector, or protected routes yet.
- No business CRUD endpoints exist yet; future endpoints must adopt the tenant helpers consistently.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Platform users may resolve pending or suspended schools for administration; school users remain blocked by authentication status checks.
- Denial auditing covers tenant-context resolution, not hypothetical query bypasses that ignore the helpers.
- No self-registration, invitation, password-reset, email-verification, MFA, rate-limiting, or account-lockout flow.
- No user, school, role, or development credential seed data.
- No scheduled cleanup of expired or revoked refresh tokens.
- No live PostgreSQL instance is available for migration execution tests.
- Git repository remains initialized without commits.

### How to verify Phase 4

1. From `backend/`, run `.\.venv\Scripts\python -m pytest -q` and confirm 47 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `Tenant` tag and Bearer security scheme appear.
5. With a school-user token, call `/api/v1/tenant/context` and confirm the assigned school is returned.
6. Send another school's ID in `X-School-Id` and confirm `403` plus a `tenant.access_denied` audit row.
7. With a platform-user token, confirm `/tenant/context` returns platform scope with no school.
8. Select a valid school with `X-School-Id` and confirm `/tenant/context` and `/tenant/school` return it.
9. Confirm a nonexistent school returns `404` and a malformed header returns `400`.

### Recommended Phase 5 scope

Implement platform administration:

- Platform-only school listing and lookup.
- School creation and profile updates.
- School activation, suspension, and reactivation workflows.
- Initial school-administrator provisioning with secure password handling.
- Platform audit records for school and administrator changes.
- Tests for platform-only access, school status transitions, and school-scoped denial of platform operations.
- Documentation updates for platform endpoints and operational workflows.

Phase 5 was subsequently approved and completed; see below.

---

## Phase 5 - Platform administration

**Completed:** 2026-11-03

### Features implemented

- Platform-only school administration requiring platform role scope.
- School listing with optional status filtering.
- Single-school lookup with `400`, `403`, and `404` handling.
- School creation:
  - Always starts in `pending` status.
  - Normalizes names, codes, emails, and optional text fields.
  - Enforces unique uppercase school codes.
  - Rejects unknown fields, including client-supplied status.
- School profile updates for name, contact details, location, principal name, motto, and school type.
- Explicit school lifecycle state machine:
  - `pending` to `active`.
  - `active` to `suspended`.
  - `suspended` to `active`.
  - Invalid transitions return `409`.
- Suspension revokes all active refresh tokens for users assigned to the school.
- Reactivation restores login access without restoring revoked refresh tokens.
- Initial school-administrator provisioning:
  - Argon2 password hashing.
  - 12-128 character password requirement.
  - Case-insensitive email uniqueness.
  - Configured `school_admin` role assignment.
  - Initial-only conflict enforcement.
  - No password returned or written to audit details.
- Platform audit records for school creation, profile changes, lifecycle transitions, and initial administrator creation.
- No database migration was required.
- Backend tests expanded to 61 passing tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/api/routes/platform.py`
- `backend/app/api/router.py`
- `backend/app/schemas/platform.py`
- `backend/app/services/platform.py`
- `backend/tests/test_platform.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/platform/schools` | List schools with optional status filter |
| `POST` | `/api/v1/platform/schools` | Create a pending school |
| `GET` | `/api/v1/platform/schools/{school_id}` | Read one school |
| `PATCH` | `/api/v1/platform/schools/{school_id}` | Update school profile fields |
| `POST` | `/api/v1/platform/schools/{school_id}/activate` | Activate a pending school |
| `POST` | `/api/v1/platform/schools/{school_id}/suspend` | Suspend an active school and revoke refresh tokens |
| `POST` | `/api/v1/platform/schools/{school_id}/reactivate` | Reactivate a suspended school |
| `POST` | `/api/v1/platform/schools/{school_id}/initial-admin` | Create the school's first administrator |

All platform endpoints require a valid access token with platform role scope. School-scoped users receive `403`.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- Platform operations use the existing `schools`, `roles`, `users`, `refresh_tokens`, and `audit_logs` tables.
- School suspension bulk-revokes active refresh-token rows for school users.
- No user, school, role, audit, or business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest -q` | **61 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | **Passed** |

Phase 5 tests cover platform authorization, school listing and filtering, school creation and normalization, duplicate-code and validation failures, profile updates and no-op auditing, lifecycle transitions, suspension token revocation, access blocking, reactivation, initial administrator provisioning and login, administrator conflicts, password hashing and redaction, missing-role handling, and platform endpoints with a tenant selection header.

### Known issues and limitations

- No frontend login, tenant selector, platform-admin screen, or protected routes yet.
- No school business CRUD modules yet.
- Platform school listing is unpaginated.
- Only initial school-administrator provisioning is implemented; listing, reset, deactivation, and additional administrator creation are future work.
- Schools cannot be deleted, and logo upload is not implemented.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- The `school_admin` and platform roles must exist before the relevant API operations can succeed.
- No scheduled cleanup of expired or revoked refresh tokens.
- No live PostgreSQL instance is available for migration execution tests.
- Git repository remains initialized without commits.

### How to verify Phase 5

1. From `backend/`, run `.\.venv\Scripts\python -m pytest -q` and confirm 61 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `Platform administration` tag appears.
5. Use a platform-user token to create a school and confirm it starts `pending`.
6. Activate, suspend, and reactivate the school and confirm audit records and status transitions.
7. Confirm suspension revokes refresh tokens and blocks the school administrator's existing access token.
8. Create the initial school administrator and log in with the new account.
9. Confirm a school-scoped token receives `403` from every platform endpoint.

### Recommended Phase 6 scope

Implement school settings:

- Read and update school profile settings for the authenticated school.
- Manage result pass mark, report-card visibility options, and report footer notes.
- Enforce school-admin authorization and tenant scoping.
- Add setting defaults and validation.
- Add audit records for settings changes.
- Test cross-school isolation and authorization failures.
- Update API, database, testing, progress, and README documentation.

Phase 6 was subsequently approved and completed; see below.

---

## Phase 6 - School settings

**Completed:** 2026-11-10

### Features implemented

- School-scoped settings API:
  - `GET /api/v1/school/settings`.
  - `PATCH /api/v1/school/settings`.
- Authorization requiring the `school_admin` role plus a resolved school context.
- School administrators are locked to their own school; cross-school `X-School-Id` attempts return `403` and write `tenant.access_denied`.
- Teachers and platform users receive `403`, including platform users who select a school.
- Settings fields:
  - `result_pass_mark`.
  - `show_class_position`.
  - `show_subject_position`.
  - `show_attendance`.
  - `principal_signature_path` and `school_stamp_path` for future uploads.
  - `report_card_footer_note`.
- Defaults:
  - Pass mark `40.00`.
  - Class position shown.
  - Subject position hidden.
  - Attendance shown.
  - No signature, stamp, or footer note.
- Reads return transient defaults when no settings row exists and do not write a row.
- Updates create the settings row for legacy schools before applying changes.
- Platform school creation now inserts a default settings row in the same transaction.
- Pass-mark validation between 0 and 100 with at most two decimal places.
- Unknown fields, explicit nulls for required settings, and footer notes longer than 2,000 characters are rejected.
- Footer notes are trimmed, and empty strings normalize to `null`.
- No-op updates return `200 OK` without writing an audit record.
- Settings changes write `school.settings_updated` with sorted changed field names and request metadata.
- Shared audit helper added and platform services refactored to use it.
- No database migration was required.
- Backend tests expanded to 70 passing tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/api/routes/school_settings.py`
- `backend/app/api/router.py`
- `backend/app/schemas/school_settings.py`
- `backend/app/services/school_settings.py`
- `backend/app/services/audit.py`
- `backend/app/services/platform.py`
- `backend/tests/test_school_settings.py`
- `backend/tests/test_platform.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/school/settings` | Read the authenticated school's effective settings |
| `PATCH` | `/api/v1/school/settings` | Update pass mark, visibility flags, and footer note |

Both endpoints require a Bearer access token and the `school_admin` role. School users resolve their own school; platform users may select a school but remain unauthorized for these endpoints.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- Existing `school_settings` constraints continue to enforce one row per school, composite tenant references, and the 0-100 pass-mark range.
- Platform school creation inserts a default `school_settings` row.
- Existing schools without a settings row receive transient defaults on read; the first update creates the row.
- School settings updates use the existing `audit_logs` table with action `school.settings_updated`.
- No user, school, role, audit, or business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest -q` | **70 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | **Passed** |

Phase 6 tests cover authentication, school-admin-only authorization, teacher and platform denial, default reads without row creation, update persistence, legacy-school row creation, audit records, no-op auditing, validation failures, cross-school header denial, denial auditing, and inter-school settings isolation. Platform tests additionally verify default settings creation during school provisioning.

### Known issues and limitations

- No frontend login, tenant selector, platform-admin screen, school-settings screen, or protected routes yet.
- No academic sessions, classes, students, staff, or other business CRUD modules yet.
- Signature, stamp, and logo upload are not implemented; signature and stamp paths are read-only through the API.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Platform school listing is unpaginated.
- Platform administration supports only initial school-administrator provisioning.
- Schools cannot be deleted.
- The `school_admin` and platform roles must exist before the relevant API operations can succeed.
- No scheduled cleanup of expired or revoked refresh tokens.
- No live PostgreSQL instance is available for migration execution tests.
- Git repository remains initialized without commits.

### How to verify Phase 6

1. From `backend/`, run `.\.venv\Scripts\python -m pytest -q` and confirm 70 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `School settings` tag appears.
5. Log in as a school administrator and call `GET /api/v1/school/settings`.
6. Confirm the default pass mark and visibility values, and that no settings row was created by the read.
7. Update the pass mark, visibility flags, and footer note; confirm the response and a subsequent read.
8. Confirm a `school.settings_updated` audit row lists the changed fields.
9. Confirm a teacher or platform token receives `403`.
10. Send another school's `X-School-Id` and confirm `403` plus a `tenant.access_denied` audit row.

### Recommended Phase 7 scope

Implement academic sessions and terms:

- School-scoped academic session listing, creation, reading, and updates.
- Session date validation and unique session names per school.
- Activation workflow enforcing at most one active session per school.
- Term listing, creation, reading, and updates within a session.
- Term date validation, uniqueness per session, and at most one active term per school.
- School-admin authorization for writes, with authenticated school users permitted to read.
- Tenant guards, composite ownership checks, audit records, and cross-school isolation tests.
- API, database, testing, progress, and README documentation updates.

Phase 7 was subsequently approved and completed; see below.

---

## Phase 7 - Sessions and terms

**Completed:** 2026-11-10

### Features implemented

- School-scoped academic session endpoints:
  - `GET /api/v1/sessions`.
  - `POST /api/v1/sessions`.
  - `GET /api/v1/sessions/{session_id}`.
  - `PATCH /api/v1/sessions/{session_id}`.
  - `POST /api/v1/sessions/{session_id}/activate`.
- Nested term endpoints:
  - `GET` and `POST` `/api/v1/sessions/{session_id}/terms`.
  - `GET` and `PATCH` `/api/v1/sessions/{session_id}/terms/{term_id}`.
  - `POST /api/v1/sessions/{session_id}/terms/{term_id}/activate`.
- Authenticated school-scoped users can read sessions and terms.
- Session and term writes require the `school_admin` role.
- Platform users are denied even when they select a school.
- Session names are trimmed, unique per school, and limited to 20 characters.
- Session dates require `end_date > start_date`.
- New sessions always start inactive; `is_active` is not client-editable.
- Session updates validate the combined dates and reject null required fields.
- Session date reductions are rejected when they would exclude existing terms.
- Session activation deactivates the school's previously active session in the same transaction.
- At most one active session per school is enforced by the existing partial unique index and activation workflow.
- Terms use the `first`, `second`, and `third` system names.
- Terms are unique per session and always start inactive.
- Term dates must be after each other and inside the parent session's date range.
- Terms are always addressed through their parent session; a term from another session or school is hidden as `404`.
- Term activation deactivates the school's previously active term in the same transaction.
- At most one active term per school is enforced by the existing partial unique index and activation workflow.
- Session and term lists are tenant-filtered and ordered deterministically.
- Audit records:
  - `school.session_created`.
  - `school.session_updated`.
  - `school.session_activated`.
  - `school.term_created`.
  - `school.term_updated`.
  - `school.term_activated`.
- No-op updates write no audit record.
- No database migration was required.
- Backend tests expanded to 85 passing tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/api/routes/academic_calendar.py`
- `backend/app/api/router.py`
- `backend/app/schemas/academic_calendar.py`
- `backend/app/services/academic_calendar.py`
- `backend/app/tenancy/dependencies.py`
- `backend/tests/test_academic_calendar.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/sessions` | List the school's sessions |
| `POST` | `/api/v1/sessions` | Create an inactive session |
| `GET` | `/api/v1/sessions/{session_id}` | Read one session |
| `PATCH` | `/api/v1/sessions/{session_id}` | Update session name and dates |
| `POST` | `/api/v1/sessions/{session_id}/activate` | Activate a session |
| `GET` | `/api/v1/sessions/{session_id}/terms` | List the session's terms |
| `POST` | `/api/v1/sessions/{session_id}/terms` | Create an inactive term |
| `GET` | `/api/v1/sessions/{session_id}/terms/{term_id}` | Read one term |
| `PATCH` | `/api/v1/sessions/{session_id}/terms/{term_id}` | Update term name and dates |
| `POST` | `/api/v1/sessions/{session_id}/terms/{term_id}/activate` | Activate a term |

All endpoints require a Bearer access token. Reads allow any authenticated school-scoped user. Writes require `school_admin`.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- Existing `academic_sessions` and `academic_terms` tables, composite foreign keys, date checks, and partial unique active indexes are used.
- Activation workflows update status flags; they do not create new tables or columns.
- Session and term changes use the existing `audit_logs` table.
- No user, school, role, audit, or academic data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **85 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | **Passed** |

Phase 7 tests cover authentication, read/write role separation, platform denial, tenant filtering, session creation and validation, duplicate names, updates and no-op auditing, term-containment conflicts, activation and automatic deactivation, cross-school hiding and header denial, term creation and validation, nested ownership, same-name terms across sessions, term updates, and term activation.

### Known issues and limitations

- No frontend login, tenant selector, academic-calendar screen, or protected routes yet.
- No delete or deactivate endpoints for sessions and terms.
- Active sessions and active terms are managed independently; no rule yet requires the active term to belong to the active session.
- Session and term lists are unpaginated.
- No term-overlap validation beyond session date containment.
- No class, subject, teacher, student, enrollment, or result modules yet.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Platform administration supports only initial school-administrator provisioning.
- The `school_admin` and platform roles must exist before the relevant API operations can succeed.
- No scheduled cleanup of expired or revoked refresh tokens.
- No live PostgreSQL instance is available for migration execution tests.
- Git repository remains initialized without commits.

### How to verify Phase 7

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 85 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `Academic calendar` tag appears.
5. As a school administrator, create a session and confirm it starts inactive.
6. Create terms inside the session and confirm out-of-range term dates return `422`.
7. Activate the session and confirm any previous active session is deactivated.
8. Activate a term and confirm any previous active term is deactivated.
9. Confirm a teacher can read sessions and terms but receives `403` for writes.
10. Confirm a platform token receives `403`, even with `X-School-Id`.
11. Request another school's session or term and confirm `404`; send its `X-School-Id` and confirm `403`.

### Recommended Phase 8 scope

Implement classes and subjects:

- School-scoped class levels and class arms with ordering, sections, capacity, and active status.
- School-scoped subject catalogue with unique codes and names.
- School-admin authorization for writes, with authenticated school users permitted to read.
- Tenant guards, validation, audit records, and cross-school isolation tests.
- API, database, testing, progress, and README documentation updates.

Phase 8 was subsequently approved and completed; see below.

---

## Phase 8 - Classes and subjects

**Completed:** 2026-11-10

### Features implemented

- School-scoped class-level endpoints:
  - `GET /api/v1/class-levels`.
  - `POST /api/v1/class-levels`.
  - `GET /api/v1/class-levels/{class_level_id}`.
  - `PATCH /api/v1/class-levels/{class_level_id}`.
- Nested class-arm endpoints:
  - `GET` and `POST` `/api/v1/class-levels/{class_level_id}/arms`.
  - `GET` and `PATCH` `/api/v1/class-levels/{class_level_id}/arms/{class_arm_id}`.
- School-scoped subject endpoints:
  - `GET /api/v1/subjects`.
  - `POST /api/v1/subjects`.
  - `GET /api/v1/subjects/{subject_id}`.
  - `PATCH /api/v1/subjects/{subject_id}`.
- Authenticated school-scoped users can read class levels, arms, and subjects.
- All academic-structure writes require the `school_admin` role.
- Platform users are denied even when they select a school.
- Class levels include a name, optional code, junior/senior section, positive level order, and active flag.
- Class-level names are unique per school; codes and level orders are not unique.
- Class-level listings are ordered by `level_order`, then `name`.
- Class arms are nested under a class level and enforce unique names within the parent level.
- Class-arm capacity is optional and must be positive.
- Subjects include a name, unique code, optional description, and active flag.
- Subject codes are unique per school; names are unique per school case-insensitively through application validation.
- Codes are trimmed and uppercased; names and descriptions are trimmed; empty optional text becomes `null`.
- Reference records default to active and can be activated or deactivated through `PATCH`.
- Class arm reads, updates, and creation hide parents and records from another school or the wrong parent.
- Audit records:
  - `school.class_level_created`.
  - `school.class_level_updated`.
  - `school.class_arm_created`.
  - `school.class_arm_updated`.
  - `school.subject_created`.
  - `school.subject_updated`.
- No-op updates write no audit record.
- No database migration was required.
- Backend tests expanded to 97 passing tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/api/routes/academic_structure.py`
- `backend/app/api/router.py`
- `backend/app/schemas/academic_structure.py`
- `backend/app/services/academic_structure.py`
- `backend/tests/test_academic_structure.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/class-levels` | List the school's class levels |
| `POST` | `/api/v1/class-levels` | Create a class level |
| `GET` | `/api/v1/class-levels/{class_level_id}` | Read one class level |
| `PATCH` | `/api/v1/class-levels/{class_level_id}` | Update a class level |
| `GET` | `/api/v1/class-levels/{class_level_id}/arms` | List the level's class arms |
| `POST` | `/api/v1/class-levels/{class_level_id}/arms` | Create a class arm |
| `GET` | `/api/v1/class-levels/{class_level_id}/arms/{class_arm_id}` | Read one class arm |
| `PATCH` | `/api/v1/class-levels/{class_level_id}/arms/{class_arm_id}` | Update a class arm |
| `GET` | `/api/v1/subjects` | List the school's subjects |
| `POST` | `/api/v1/subjects` | Create a subject |
| `GET` | `/api/v1/subjects/{subject_id}` | Read one subject |
| `PATCH` | `/api/v1/subjects/{subject_id}` | Update a subject |

All endpoints require a Bearer access token. Reads allow any authenticated school-scoped user. Writes require `school_admin`.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- Existing `class_levels`, `class_arms`, and `subjects` tables, composite foreign keys, unique constraints, and positive-value checks are used.
- Class-arm parent ownership is enforced through the composite `(class_level_id, school_id)` foreign key and service checks.
- Subject-name uniqueness is application-enforced; no database constraint was added.
- Academic-structure changes use the existing `audit_logs` table.
- No user, school, role, audit, academic, or reference data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **97 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | **Passed** |

Phase 8 tests cover authentication, read/write role separation, platform denial, class-level filtering and ordering, creation and code normalization, duplicate names, update and no-op auditing, optional-code clearing, validation failures, nested class-arm ownership, duplicate arm names, capacity clearing, subject filtering and ordering, case-insensitive duplicate names, code normalization, description clearing, cross-school hiding, and conflicting tenant headers.

### Known issues and limitations

- No frontend class, subject, or academic-setup screen yet.
- No delete endpoints for class levels, class arms, or subjects.
- Class levels, class arms, and subjects are unpaginated.
- Class-level codes and level orders are not unique.
- Deactivating a class level does not cascade to its arms.
- There is no bulk reorder endpoint.
- Subject-name uniqueness is application-enforced, so concurrent requests could theoretically create duplicate names.
- No subject-assignment, class-teacher-assignment, enrollment, teacher, student, or result modules yet.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- The `school_admin` and platform roles must exist before the relevant API operations can succeed.
- Git repository remains initialized without commits.

### How to verify Phase 8

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 97 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `Classes and subjects` tag appears.
5. As a school administrator, create a class level and confirm the code is uppercased and the record starts active.
6. Create class arms and confirm duplicate names within the level return `409`.
7. Create a subject and confirm code normalization and duplicate-code/name rejection.
8. Update class levels, arms, and subjects, including `is_active`, and confirm changed-field audits and no-op behavior.
9. Confirm a teacher can read but receives `403` for writes.
10. Confirm a platform token receives `403`, cross-school records return `404`, and a conflicting tenant header returns `403`.

### Recommended Phase 9 scope

Implement teachers:

- School-scoped teacher profiles linked to the existing teacher model and user-account model where appropriate.
- Unique staff numbers and school-scoped email handling.
- School-admin authorization for writes, with authenticated school users permitted to read.
- Tenant guards, validation, audit records, and cross-school isolation tests.
- API, database, testing, progress, and README documentation updates.

Phase 9 was subsequently approved and completed; see below.

---

## Phase 9 - Teachers

**Completed:** 2026-11-10

### Features implemented

- School-scoped teacher endpoints:
  - `GET /api/v1/teachers`.
  - `POST /api/v1/teachers`.
  - `GET /api/v1/teachers/{teacher_id}`.
  - `PATCH /api/v1/teachers/{teacher_id}`.
- Teacher reads are limited to `school_admin`, `principal`, `teacher`, and `accountant` roles.
- Student and parent roles are denied teacher reads because profiles contain personal information.
- Teacher writes require the `school_admin` role.
- Platform users are denied even when they select a school.
- Teacher profiles include staff number, names, contact details, gender, optional dates, address, qualification, active flag, and optional linked user account.
- Staff numbers are trimmed and unique per school using exact comparison.
- Teacher emails are optional, trimmed, lowercased, and unique per school case-insensitively through application validation.
- Required names are trimmed; optional text is trimmed and empty values become `null`.
- Teacher listings are ordered by last name, first name, then staff number.
- New teachers default to active and can be deactivated through `PATCH`.
- Optional `user_id` links an existing same-school user with the `teacher` role.
- A user account can be linked to at most one teacher profile.
- User links can be cleared or reassigned; non-teacher, already-linked, and cross-school users are rejected.
- No teacher user accounts, passwords, invitations, resets, or account deactivations are created by this module.
- Audit records:
  - `school.teacher_created`.
  - `school.teacher_updated`.
- Teacher audit details omit contact information, date of birth, address, and qualification.
- No-op updates write no audit record.
- No database migration was required.
- Backend tests expanded to 105 passing tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/api/routes/teachers.py`
- `backend/app/api/router.py`
- `backend/app/schemas/teachers.py`
- `backend/app/services/teachers.py`
- `backend/tests/test_teachers.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/teachers` | List school teacher profiles |
| `POST` | `/api/v1/teachers` | Create a teacher profile |
| `GET` | `/api/v1/teachers/{teacher_id}` | Read one teacher profile |
| `PATCH` | `/api/v1/teachers/{teacher_id}` | Update a teacher profile |

All endpoints require a Bearer access token. Reads require a school staff role. Writes require `school_admin`.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- The existing `teachers` table, unique staff-number constraint, unique user link, name checks, and nullable profile fields are used.
- Teacher email uniqueness is application-enforced; no database constraint was added.
- Teacher user ownership and role checks are application-enforced because `user_id` is a single-column foreign key.
- Teacher changes use the existing `audit_logs` table.
- No user, school, role, audit, teacher, or business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **105 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | **Passed** |

Phase 9 tests cover authentication, staff-role read access, parent denial, write role separation, platform denial, tenant filtering and ordering, creation normalization, duplicate staff numbers and emails, invalid payloads, cross-school email reuse, user-account linking, non-teacher and cross-school link rejection, duplicate links, update normalization and clearing, no-op auditing, duplicate checks, null required fields, unknown fields, link clearing/reassignment, cross-school hiding, and conflicting tenant headers.

### Known issues and limitations

- No frontend teacher screen yet.
- Teacher user accounts cannot be created, invited, reset, or deactivated through the API.
- Deactivating a teacher profile does not deactivate the linked user or revoke sessions.
- Teacher reads expose full contact and personal details to all permitted staff roles; field-level redaction is not implemented.
- Teacher email uniqueness is application-enforced and subject to concurrent-request races.
- Staff-number uniqueness is exact and case-sensitive.
- Teachers have no delete endpoint, search, filtering, or pagination.
- Date-of-birth and employment-date values are not cross-validated.
- No student, guardian, enrollment, or result modules yet.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Git repository remains initialized without commits.

### How to verify Phase 9

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 105 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `Teachers` tag appears.
5. As a school administrator, create a teacher and confirm normalization and active-by-default behavior.
6. Confirm duplicate staff numbers and case-insensitive duplicate emails return `409`.
7. Link a same-school teacher user and confirm non-teacher, already-linked, and cross-school users are rejected.
8. Update and deactivate a teacher; confirm changed-field auditing and no-op behavior.
9. Confirm teacher, principal, and accountant reads succeed, parent reads return `403`, and non-admin writes return `403`.
10. Confirm platform users receive `403`, cross-school teacher IDs return `404`, and conflicting tenant headers return `403`.

### Recommended Phase 10 scope

Implement students and guardian records:

- School-scoped student profiles with unique admission numbers, names, gender, status, contact details, and admission dates.
- Guardian records and student-guardian links with one primary guardian per student.
- School-admin authorization for writes, with appropriate school staff roles permitted to read.
- Tenant guards, validation, audit records, and cross-school isolation tests.
- API, database, testing, progress, and README documentation updates.

Phase 10 was subsequently approved and completed; see below.

---

## Phase 10 - Students and Guardians

**Completed:** 2026-11-10

### Features implemented

- School-scoped student endpoints:
  - `GET /api/v1/students`.
  - `POST /api/v1/students`.
  - `GET /api/v1/students/{student_id}`.
  - `PATCH /api/v1/students/{student_id}`.
- School-scoped guardian endpoints:
  - `GET /api/v1/guardians`.
  - `POST /api/v1/guardians`.
  - `GET /api/v1/guardians/{guardian_id}`.
  - `PATCH /api/v1/guardians/{guardian_id}`.
- Student-guardian link endpoints:
  - `GET /api/v1/students/{student_id}/guardians`.
  - `POST /api/v1/students/{student_id}/guardians`.
  - `PATCH /api/v1/students/{student_id}/guardians/{link_id}`.
  - `DELETE /api/v1/students/{student_id}/guardians/{link_id}`.
- Student and guardian reads are limited to `school_admin`, `principal`, `teacher`, and `accountant` roles.
- Student and parent roles are denied student and guardian reads because profiles contain personal information.
- All student, guardian, and link writes require the `school_admin` role.
- Platform users are denied even when they select a school.
- Student profiles include admission number, names, contact details, gender, optional dates, status, and read-only `photo_path`.
- Admission numbers are trimmed and unique per school using exact comparison; cross-school reuse is allowed.
- Student emails are optional, trimmed, lowercased, and not unique.
- New students default to `active`; status can be changed through `PATCH` without transition restrictions.
- Student photo upload is not implemented, and clients cannot supply `photo_path`.
- Guardian records include names, relationship type, contact details, occupation, and active flag.
- Guardian emails and names are not unique.
- Guardians are ordered by last name, first name, then relationship type.
- Student-guardian links prevent duplicate pairs and allow at most one primary guardian per student.
- Linking or promoting a primary guardian automatically demotes the previous primary link.
- Setting the primary flag to false may leave a student without a primary guardian.
- Unlinking removes only the association and does not auto-promote another guardian.
- Cross-school students and guardians are hidden as `404`.
- Audit records:
  - `school.student_created`.
  - `school.student_updated`.
  - `school.guardian_created`.
  - `school.guardian_updated`.
  - `school.student_guardian_linked`.
  - `school.student_guardian_updated`.
  - `school.student_guardian_unlinked`.
- Student and guardian audit details omit contact information, dates of birth, and addresses.
- No-op updates write no audit record.
- No database migration was required.
- Backend tests expanded to 115 passing tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/api/routes/students.py`
- `backend/app/api/router.py`
- `backend/app/schemas/students.py`
- `backend/app/services/students.py`
- `backend/tests/test_students.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/students` | List school student profiles |
| `POST` | `/api/v1/students` | Create a student profile |
| `GET` | `/api/v1/students/{student_id}` | Read one student profile |
| `PATCH` | `/api/v1/students/{student_id}` | Update a student profile |
| `GET` | `/api/v1/guardians` | List school guardian profiles |
| `POST` | `/api/v1/guardians` | Create a guardian profile |
| `GET` | `/api/v1/guardians/{guardian_id}` | Read one guardian profile |
| `PATCH` | `/api/v1/guardians/{guardian_id}` | Update a guardian profile |
| `GET` | `/api/v1/students/{student_id}/guardians` | List student-guardian links |
| `POST` | `/api/v1/students/{student_id}/guardians` | Link a guardian to a student |
| `PATCH` | `/api/v1/students/{student_id}/guardians/{link_id}` | Change the primary flag |
| `DELETE` | `/api/v1/students/{student_id}/guardians/{link_id}` | Unlink a guardian from a student |

All endpoints require a Bearer access token. Reads require a school staff role. Student, guardian, and link writes require `school_admin`.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- The existing `students`, `guardians`, and `student_guardians` tables are used.
- Existing uniqueness rules cover school admission numbers, student-guardian pairs, and one primary guardian per student.
- Composite foreign keys enforce that linked students and guardians belong to the same school as the link.
- Student and guardian email uniqueness is not enforced because those addresses are intentionally non-unique.
- Student and guardian changes use the existing `audit_logs` table.
- No user, school, role, audit, student, guardian, or business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **115 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | **Passed** |

Phase 10 tests cover authentication, staff-role reads, parent denial, write role separation, platform denial, tenant filtering and ordering, student creation normalization, active-by-default status, duplicate admission numbers, cross-school admission reuse, non-unique student emails, invalid payloads, client-supplied `school_id` and `photo_path`, update normalization and clearing, status changes, no-op auditing, null required fields, guardian creation and update normalization, guardian audit redaction, guardian validation, link listing and nested guardian data, primary-link creation and demotion, primary promotion, primary clearing, duplicate links, cross-school link rejection, invalid link payloads, unlinking, and cross-school hiding.

### Known issues and limitations

- No frontend student or guardian screen yet.
- Parent and student roles cannot read student or guardian records; there is no parent-portal scoping to a guardian's own children.
- Student and guardian records cannot be deleted.
- Student and guardian lists have no pagination, search, or filtering.
- Student photo upload is not implemented; `photo_path` is read-only and always `null`.
- Student and guardian emails and names are not unique.
- Student status transitions are unrestricted.
- Admission dates and dates of birth are not cross-validated.
- Guardians are not linked to user accounts, and no guardian or student invitation flow exists.
- Guardian active status does not block new links or remove existing links.
- Unlinking a primary guardian does not auto-promote another guardian.
- No bulk student or guardian import exists.
- Student and guardian reads expose full contact and personal details to all permitted staff roles; field-level redaction is not implemented.
- Concurrent primary-guardian promotions rely on the partial unique index and may return a conflict under a race.
- No enrollment, result, attendance, or fee modules yet.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Git repository remains initialized without commits.

### How to verify Phase 10

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 115 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `Students` and `Guardians` tags appear.
5. As a school administrator, create a student and confirm normalization and active-by-default behavior.
6. Confirm duplicate admission numbers return `409`, while another school can reuse the same admission number.
7. Confirm client-supplied `school_id` or `photo_path`, invalid values, and unknown fields return `422`.
8. Update and clear student fields, change status, and confirm changed-field auditing and no-op behavior.
9. Create and update a guardian; confirm normalization, active-flag changes, and audits without contact details.
10. Link guardians and confirm primary-first ordering and nested guardian profiles.
11. Promote a primary guardian and confirm the previous primary link is demoted.
12. Confirm duplicate links return `409`, and cross-school or missing students and guardians return `404`.
13. Clear the primary flag and confirm the student may temporarily have no primary guardian.
14. Unlink a guardian and confirm `204`, association-only removal, and prior-primary auditing.
15. Confirm teacher, principal, and accountant reads succeed, parent reads return `403`, and non-admin writes return `403`.
16. Confirm platform users receive `403`, cross-school records return `404`, and conflicting tenant headers return `403`.

### Recommended Phase 11 scope

Implement enrollment:

- School-scoped enrollment records linking students to sessions, class levels, and class arms.
- Validation for active school, session, and class-arm ownership.
- One enrollment per student per academic session, with status, enrollment date, and completion date handling.
- School-admin authorization for writes, with appropriate school staff roles permitted to read.
- Tenant guards, validation, audit records, and cross-school isolation tests.
- API, database, testing, progress, and README documentation updates.

Do not begin Phase 11 until Phase 10 is explicitly approved.

Phase 11 was subsequently approved and completed; see below.

---

## Phase 11 - Enrollment

**Completed:** 2026-11-13

### Features implemented

- School-scoped enrollment endpoints:
  - `GET /api/v1/enrollments`.
  - `POST /api/v1/enrollments`.
  - `GET /api/v1/enrollments/{enrollment_id}`.
  - `PATCH /api/v1/enrollments/{enrollment_id}`.
- Enrollment reads are limited to `school_admin`, `principal`, `teacher`, and `accountant` roles.
- Student and parent roles are denied enrollment reads.
- Enrollment writes require the `school_admin` role.
- Platform users are denied even when they select a school.
- Enrollment creation requires `student_id`, `session_id`, and `class_arm_id`.
- New enrollments default to `active` status and today's date when omitted.
- Enrollment dates enforce `completed_on >= enrolled_on`.
- Enrollments require an active student, active academic session, active class arm, and active parent class level.
- Each student can have only one enrollment per academic session.
- Cross-school or missing students, sessions, class arms, and class levels are hidden as `404`.
- Duplicate or conflicting enrollments return `409`; invalid dates and payloads return `422`.
- Responses include nested student, session, class-arm, and class-level summaries without exposing `school_id`.
- `student_id` is immutable; updates can change the session, class arm, status, dates, and remarks.
- Changing the session or class arm revalidates active-target rules; changing the session rechecks uniqueness.
- Metadata-only edits remain allowed after a session becomes inactive.
- Enrollment listings order by session start date descending, then student last name, first name, and enrollment date.
- Audit records:
  - `school.enrollment_created`.
  - `school.enrollment_updated`.
- Enrollment audit details omit remarks.
- No-op updates write no audit record.
- No database migration was required.
- Backend tests expanded to 122 passing tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/api/routes/enrollments.py`
- `backend/app/api/router.py`
- `backend/app/schemas/enrollments.py`
- `backend/app/services/enrollments.py`
- `backend/tests/test_enrollments.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/enrollments` | List school enrollment records |
| `POST` | `/api/v1/enrollments` | Enroll a student |
| `GET` | `/api/v1/enrollments/{enrollment_id}` | Read one enrollment |
| `PATCH` | `/api/v1/enrollments/{enrollment_id}` | Update an enrollment |

All endpoints require a Bearer access token. Reads require a school staff role. Writes require `school_admin`.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- The existing `enrollments` table, unique student/session constraint, composite tenant foreign keys, indexes, and completion-date check are used.
- Enrollment changes use the existing `audit_logs` table.
- No user, school, role, audit, student, guardian, enrollment, or business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **122 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | **Passed** |

Phase 11 tests cover authentication, staff-role reads, parent denial, write role separation, platform denial, tenant filtering and ordering, nested profile data, creation defaults, remarks normalization, audit details, inactive student/session/class-arm/class-level rejection, duplicate student/session rejection, cross-school hiding, invalid payloads, date validation, update normalization, field clearing, no-op auditing, immutable student IDs, assignment revalidation, session-change uniqueness, metadata edits in inactive sessions, cross-school assignment rejection, and tenant-header conflicts.

### Known issues and limitations

- No frontend enrollment screen yet.
- Parent and student roles cannot read enrollment records; there is no parent-portal scoping.
- Enrollments cannot be deleted.
- Enrollment lists have no pagination, search, or filtering.
- Class-arm capacity is not enforced.
- Enrollment dates are not required to fall within the session's date range.
- Enrollment status transitions are unrestricted, and completion is not automated.
- Metadata can be edited after a session becomes inactive; changing the session or class arm still requires active targets.
- Enrollment creation requires an active session, so historical backfilling into inactive sessions is not supported without direct data changes.
- No bulk enrollment or promotion workflow exists.
- No subject-assignment or class-teacher-assignment workflow yet.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Git repository remains initialized without commits.

### How to verify Phase 11

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 122 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `Enrollments` tag appears.
5. As a school administrator, create an enrollment and confirm active-status and today's-date defaults.
6. Confirm inactive students, sessions, class arms, and class levels return `409`.
7. Confirm duplicate student/session enrollments return `409`, while cross-school or missing targets return `404`.
8. Confirm the listing is ordered by session start date descending, then student name, and includes nested summaries.
9. Update status, dates, and remarks; confirm normalization, changed-field auditing, and no-op behavior.
10. Change the class arm and confirm active-target validation; change the session and confirm uniqueness is rechecked.
11. Confirm metadata-only edits succeed after a session becomes inactive, while assignment changes to inactive or cross-school targets are rejected.
12. Confirm parent/student roles receive `403`, non-administrators receive `403` for writes, and platform users receive `403`.
13. Confirm null required fields, invalid statuses, completion dates before enrollment, `student_id` changes, unknown fields, malformed UUIDs, and client-supplied `school_id` return `422`.
14. Confirm audit records contain enrollment identifiers or changed field names but not remarks.

### Recommended Phase 12 scope

Implement result entry:

- Assessment components, grading scales, and grade bands.
- School-scoped results, component scores, and result status history.
- Enrollment, term, subject, and teacher authorization checks.
- Tenant guards, validation, audit records, and cross-school isolation tests.
- API, database, testing, progress, and README documentation updates.

Do not begin Phase 12 until Phase 11 is explicitly approved.

---

## Phase 12 - Result entry

**Completed:** 2026-11-13

Phase 12 was subsequently approved and completed with supporting subject assignments added to the recommended scope.

### Features implemented

- Assessment component management with school-scoped codes, types, maximums, ordering, and active flags.
- Lowercase-code normalization, duplicate-code rejection, and validated component updates.
- Grading scale management with case-insensitive names, optional descriptions, and a single default scale per school.
- Grade band management with normalized grades, score bounds, non-overlap validation, remarks, and ordering.
- Default-scale demotion when a new default is created or selected.
- Subject assignment management linking sessions, class arms, subjects, and teachers.
- Active-target validation for sessions, class arms, parent class levels, subjects, and teachers.
- Subject assignment teacher reassignment with no-op detection.
- Draft result entry with nested enrollment, student, session, class-arm, class-level, term, subject, score, and status-history data.
- Component score validation against active components, component maximums, and the global `0`–`100` range.
- Full score replacement on result updates, clearing with an empty list, and no-op detection.
- Teacher result-entry authorization through an active linked teacher profile and a matching subject assignment.
- Result reads for school administrators, principals, teachers, and accountants.
- Result writes for school administrators and authorized teachers.
- Initial result status history (`None -> draft`) with the note `Initial result entry.`
- Calculation and workflow fields remain `null`; submit/verify/approve/publish transitions are not implemented.
- Tenant-scoped assessment, assignment, and result queries with cross-school records hidden as `404`.
- Audit records:
  - `school.assessment_component_created`.
  - `school.assessment_component_updated`.
  - `school.grading_scale_created`.
  - `school.grading_scale_updated`.
  - `school.grade_band_created`.
  - `school.grade_band_updated`.
  - `school.subject_assignment_created`.
  - `school.subject_assignment_updated`.
  - `school.result_created`.
  - `school.result_updated`.
- Audit details omit component score values; result audits retain component IDs and score counts.
- No database migration was required.
- Backend tests expanded to 131 passing tests, including 9 Phase 12 integration tests.
- API, database, testing, progress, and README documentation updated.

### Key files created or updated

- `backend/app/api/routes/assessment_setup.py`
- `backend/app/api/routes/subject_assignments.py`
- `backend/app/api/routes/results.py`
- `backend/app/api/router.py`
- `backend/app/schemas/assessment_setup.py`
- `backend/app/schemas/subject_assignments.py`
- `backend/app/schemas/results.py`
- `backend/app/services/assessment_setup.py`
- `backend/app/services/subject_assignments.py`
- `backend/app/services/results.py`
- `backend/tests/test_results.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/assessment-components` | List assessment components |
| `POST` | `/api/v1/assessment-components` | Create an assessment component |
| `GET` | `/api/v1/assessment-components/{component_id}` | Read one component |
| `PATCH` | `/api/v1/assessment-components/{component_id}` | Update a component |
| `GET` | `/api/v1/grading-scales` | List grading scales with bands |
| `POST` | `/api/v1/grading-scales` | Create a grading scale |
| `GET` | `/api/v1/grading-scales/{grading_scale_id}` | Read one grading scale |
| `PATCH` | `/api/v1/grading-scales/{grading_scale_id}` | Update a grading scale |
| `GET` | `/api/v1/grading-scales/{grading_scale_id}/bands` | List grade bands |
| `POST` | `/api/v1/grading-scales/{grading_scale_id}/bands` | Create a grade band |
| `GET` | `/api/v1/grading-scales/{grading_scale_id}/bands/{grade_band_id}` | Read one grade band |
| `PATCH` | `/api/v1/grading-scales/{grading_scale_id}/bands/{grade_band_id}` | Update a grade band |
| `GET` | `/api/v1/subject-assignments` | List subject assignments |
| `POST` | `/api/v1/subject-assignments` | Create a subject assignment |
| `GET` | `/api/v1/subject-assignments/{assignment_id}` | Read one subject assignment |
| `PATCH` | `/api/v1/subject-assignments/{assignment_id}` | Reassign a subject teacher |
| `GET` | `/api/v1/results` | List results with nested data |
| `POST` | `/api/v1/results` | Create a draft result |
| `GET` | `/api/v1/results/{result_id}` | Read one result |
| `PATCH` | `/api/v1/results/{result_id}` | Replace draft result scores |

All endpoints require a Bearer access token and a school-scoped user. Assessment setup and subject-assignment writes require `school_admin`. Result writes require `school_admin` or a teacher with a matching subject assignment.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- The existing `assessment_components`, `grading_scales`, `grade_bands`, `subject_assignments`, `results`, `result_scores`, and `result_status_history` tables are used.
- Existing unique constraints, composite tenant foreign keys, partial default-scale index, check constraints, and indexes remain unchanged.
- Assessment, assignment, and result changes use the existing `audit_logs` table.
- No user, school, role, audit, or business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **131 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed (755 lines)** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations (29 tables)** |
| Frontend lint | `npm run lint` | **Not rerun; no frontend changes** |
| Frontend tests | `npm run test:run` | **Not rerun; no frontend changes** |
| Frontend build | `npm run build` | **Not rerun; no frontend changes** |

Phase 12 tests cover authentication, staff-role reads, parent/student denial, platform denial, assessment component normalization and conflicts, invalid component payloads, grading-scale default demotion, case-insensitive scale uniqueness, grade-band normalization, overlap and duplicate handling, no-op auditing, subject assignment active-target validation, teacher reassignment, nested assignment data, result creation and nested response data, initial status history, duplicate/mismatched result rejection, component validation, score replacement and clearing, non-draft edit rejection, teacher assignment authorization, tenant filtering and ordering, cross-school hiding, and conflicting tenant headers.

### Known issues and limitations

- No frontend assessment-setup or result-entry screen yet.
- Results remain draft-only; totals, grades, subject positions, approval, publishing, and PDF reporting are not implemented.
- Teachers can read all school results; reads are not scoped to their subject assignments.
- No bulk or class-wide result-entry workflow exists.
- Assessment components are not mapped to specific subjects; any active component can be used with any subject.
- Lowering a component maximum does not revalidate existing result scores.
- Grade bands do not need to cover the full `0`–`100` range.
- Assessment components, grading scales, grade bands, subject assignments, and results cannot be deleted.
- Assessment setup, subject-assignment, and result lists have no pagination, search, or filtering.
- Class-teacher assignments remain unimplemented.
- Result status transitions and workflow actions are not implemented.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Git repository remains initialized without commits.

### How to verify Phase 12

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 131 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Open `http://localhost:8000/docs` and confirm the `Assessment setup`, `Subject assignments`, and `Results` tags appear.
5. Create an assessment component with a lowercase code and confirm normalization, decimal storage, and the audit row.
6. Confirm duplicate component codes return `409` and invalid maximums or sort orders return `422`.
7. Create a default grading scale and confirm the previous default is demoted.
8. Create non-overlapping bands; confirm normalized grades, blank-remark clearing, duplicate/overlap conflicts, and inverted-range rejection.
9. Create a subject assignment and confirm nested summaries, active-target validation, duplicate rejection, and cross-school hiding.
10. Reassign the assignment to another active teacher and confirm no-op and audit behavior.
11. Create a result with component scores and confirm draft status, `entered_by_id`, `null` calculation fields, nested data, initial history, and audit.
12. Confirm duplicate results, terms outside the enrollment session, and inactive subjects return `409`.
13. Confirm inactive components, over-maximum scores, and duplicate component IDs return `422`; missing or cross-school components return `404`.
14. Confirm a teacher with a matching assignment can write results, while unlinked, inactive, or unassigned teachers receive `403`.
15. Update scores, clear them with `[]`, and confirm omitted scores are a no-op; confirm non-draft edits return `409`.
16. Confirm parent/student roles receive `403`, non-administrators cannot write setup or assignments, and platform users receive `403` even with `X-School-Id`.

## Phase 13 - Result calculations

**Completed:** 2026-11-19

Phase 13 was explicitly approved after the Phase 12 completion report. It adds school-admin-only calculation for a class-arm/term/subject result group without changing the database schema.

### Features implemented

- Added `POST /api/v1/results/calculate` with `term_id`, `class_arm_id`, and `subject_id`.
- Calculates every draft result in the selected group and returns the calculated profiles ordered by subject position and student name.
- Requires all active assessment components to be present exactly once for every result in the group.
- Rejects scores for inactive components and scores above a component's current maximum.
- Calculates `total_score` as `sum(scores) / sum(active component maxima) * 100`, rounded half-up to two decimal places.
- Applies the school's default grading scale, matching grade bands, and grade remarks.
- Calculates subject positions by descending total using competition ranking (`1, 2, 2, 4`).
- Persists `total_score`, `grade`, `grade_remark`, `subject_position`, and `computed_at`.
- Clears derived calculation fields when scores change, results are added to a group, active component maxima or active states change, the default grading scale changes, or default-scale bands change.
- Adds `school.results_calculated` audit records and records invalidation counts in result/setup audits.
- Enforces school-owner lookup for all calculation targets, hidden cross-school records as `404`, and role denial as `403`.

### Key files created or updated

- `backend/app/api/routes/results.py`
- `backend/app/schemas/results.py`
- `backend/app/services/results.py`
- `backend/app/services/assessment_setup.py`
- `backend/tests/test_results.py`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `docs/DEVELOPMENT_PROGRESS.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/results/calculate` | Calculate totals, grades, remarks, and subject positions for a class-arm/term/subject group |

All endpoints require a Bearer access token and a school-scoped user. Calculations require `school_admin`; result reads remain available to school staff, and result writes remain available to `school_admin` or assigned teachers.

### Calculation decisions

- Calculation is explicit and group-based rather than automatic on each score write.
- Active components are global to the school because there is no per-subject component mapping; every active component is therefore required for every calculated result.
- Totals are normalized to a `0`-`100` percentage, so component maxima do not need to add up to exactly `100`.
- Grade bands do not need to be complete; calculation fails when no band covers a total.
- Non-draft groups are not calculated in Phase 13; workflow transitions are reserved for Phase 14.
- Derived fields are snapshots and are cleared when any input that can affect them changes.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- Existing `assessment_components`, `grading_scales`, `grade_bands`, `results`, `result_scores`, and `audit_logs` tables are used.
- Existing check constraints continue to enforce `total_score` between `0` and `100` and `subject_position` of at least `1`.
- No user, school, role, audit, or business data was seeded.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **136 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `alembic upgrade head --sql` | **Passed (755 lines)** |
| SQLite foreign-key check | `PRAGMA foreign_key_check` | **No violations (29 tables)** |
| Frontend lint | `npm run lint` | **Not rerun; no frontend changes** |
| Frontend tests | `npm run test:run` | **Not rerun; no frontend changes** |
| Frontend build | `npm run build` | **Not rerun; no frontend changes** |

Phase 13 tests cover calculation role denial, platform and tenant denial, cross-school target hiding, empty groups, malformed and unknown payload fields, draft-only enforcement, complete-component validation, invalid or inactive scores, over-maximum scores, default-scale and grade-band setup failures, normalized totals, grade and remark persistence, competition-ranked positions, tie handling, calculation audits, and invalidation after score/setup changes.

### Known issues and limitations

- No frontend calculation screen yet.
- Calculations require `school_admin`; teachers cannot trigger calculation even for their assigned subject.
- Calculations run one class-arm/term/subject group at a time; there is no school-wide or scheduled recalculation job.
- Results must be complete and draft; partial groups return `422` and non-draft groups return `409`.
- Subject positions use competition ranking and are scoped to class arm, term, and subject only.
- Assessment components are not mapped to specific subjects; all active components are treated as required.
- Grade bands do not need to cover the full range; calculation fails when no band matches.
- Result status transitions, approval, publishing, and PDF reporting are not implemented.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Git repository remains initialized without commits.

### How to verify Phase 13

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 136 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Create complete draft results in one class arm, term, and subject.
5. Call `POST /api/v1/results/calculate` as a school administrator and confirm totals, grades, remarks, positions, timestamps, and audit output.
6. Confirm teachers, principals, accountants, parents, students, and platform users receive `403`.
7. Confirm cross-school and empty groups return `404`; incomplete, non-draft, and invalid setup groups return `422` or `409`.
8. Change scores or grading setup and confirm derived fields are cleared until recalculation.

### Recommended Phase 14 scope

Implement result approval and workflow:

- Add submit, verify, approve, and publish endpoints for draft/calculated results.
- Transition `status` through `draft`, `submitted`, `verified`, `approved`, and `published`.
- Persist workflow actors and timestamps, append status-history entries, and enforce allowed role transitions.
- Define edit restrictions after submission and whether recalculation is allowed for each status.
- Add tenant guards, audit records, conflict handling, and cross-school isolation tests.
- Update API, database, testing, progress, and README documentation.

Do not begin Phase 15 until Phase 14 is explicitly approved.

## Phase 14 - Result approval

**Completed:** 2026-11-19

Phase 14 was explicitly approved after the Phase 13 completion report. It adds forward-only result workflow transitions without changing the database schema.

### Features implemented

- Added `POST /api/v1/results/{result_id}/submit`, `/verify`, `/approve`, and `/publish`.
- Moves results through `draft -> submitted -> verified -> approved -> published`.
- Persists workflow actors and timestamps on each result.
- Appends `result_status_history` rows with from/to status, acting user, and notes.
- Enforces role permissions: school administrators and assigned teachers submit, school administrators verify and publish, and principals approve.
- Requires calculated draft results before submission.
- Rejects edits and recalculation after submission with `409`.
- Supports optional transition notes, trims whitespace, maps empty notes to `null`, and limits notes to 500 characters.
- Writes `school.result_submitted`, `school.result_verified`, `school.result_approved`, and `school.result_published` audit records.
- Applies tenant-scoped row lookup, cross-school hiding as `404`, conflicting tenant-header denial, and row locking for transition updates.

### Key files created or updated

- `backend/app/api/routes/results.py`
- `backend/app/schemas/results.py`
- `backend/app/services/results.py`
- `backend/tests/test_results.py`
- `frontend/src/utils/navigation.js`
- `frontend/src/App.test.jsx`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `docs/DEVELOPMENT_PROGRESS.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/results/{result_id}/submit` | Submit a calculated draft result for verification |
| `POST` | `/api/v1/results/{result_id}/verify` | Verify a submitted result |
| `POST` | `/api/v1/results/{result_id}/approve` | Approve a verified result |
| `POST` | `/api/v1/results/{result_id}/publish` | Publish an approved result |

All endpoints require a Bearer access token and a school-scoped user. Reads remain available to school staff, result writes remain available to `school_admin` or assigned teachers, and workflow permissions follow the role map above.

### Workflow decisions

- Transitions move forward one step at a time; there is no reject, revert, or bulk transition endpoint.
- Submission is allowed for school administrators and teachers with a matching subject assignment for the enrollment's session, class arm, and subject.
- Verification and publishing are school-admin actions; approval is principal-only.
- A result must have `computed_at` before it can be submitted.
- Results become read-only after submission; score updates and group calculation return `409`.
- Optional notes are trimmed, empty notes become `null`, and no supplied note uses a default workflow message.
- Status history and audit details record identifiers and status changes only; score values and remarks are not copied.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- Existing `results`, `result_status_history`, and `audit_logs` tables are used.
- Workflow actor and timestamp columns already present in the Phase 2 schema are now populated.
- No user, school, role, audit, or business data was seeded by the migration.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **139 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **Passed (5 tests)** |
| Frontend build | `npm run build` | **Passed** |

Phase 14 tests cover unauthenticated denial, role denial for every transition, teacher-assignment enforcement, platform and tenant denial, cross-school target hiding, calculated-draft submission, full workflow actor/timestamp persistence, status history, optional and default notes, four workflow audit records, uncalculated submission, skipped and repeated transitions, post-submit score-edit rejection, post-submit recalculation rejection, and invalid note payloads.

### Known issues and limitations

- No frontend result-approval screen yet; module routes still render the shell placeholder.
- No reject, revert, bulk transition, approval recall, or notification workflow.
- Results are read-only after submission; correcting a submitted result requires a future workflow decision.
- Teachers can read all school results; reads are not scoped to their subject assignments.
- Status history ordering relies on creation timestamp and ID because no sequence column exists.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Report centre, attendance, fees, dashboards, and deployment phases remain unimplemented.

### How to verify Phase 14

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 139 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Create and calculate a draft result.
5. Submit as a school administrator or assigned teacher, verify as a school administrator, approve as a principal, and publish as a school administrator.
6. Confirm each actor/timestamp, status-history row, and workflow audit record.
7. Confirm unauthorized roles receive `403`, conflicting tenant headers receive `403`, and cross-school result IDs receive `404`.
8. Confirm uncalculated submission, skipped/repeated transitions, score edits after submission, and recalculation after submission return `409`.

Do not begin Phase 16 until Phase 15 is explicitly approved.

## Phase 15 - PDF generation

**Completed:** 2026-11-19

Phase 15 was explicitly approved after the Phase 14 completion report. It adds on-demand student and class report cards using ReportLab, which was already declared in `backend/requirements.txt`.

### Features implemented

- Added `GET /api/v1/reports/student` for one student's term report card.
- Added `GET /api/v1/reports/class` for one PDF containing every enrolled student in a class arm and term.
- Generates PDFs in memory and returns `application/pdf` with attachment disposition and report metadata headers.
- Requires published results with calculated totals and grades.
- Applies effective school settings for pass mark, footer note, subject-position visibility, class-position visibility, and attendance messaging.
- Derives class positions from summed published totals with competition ranking because no class-position column exists.
- Renders school identity, student/admission/class/term details, component scores, totals, grades, remarks, pass mark, and principal name.
- Applies tenant-scoped lookups, school-staff role guards, cross-school hiding as `404`, and conflicting tenant-header denial.
- Writes `school.report_generated` and `school.reports_generated` audit records with identifiers and counts only.

### Key files created or updated

- `backend/app/api/router.py`
- `backend/app/api/routes/reports.py`
- `backend/app/services/reports.py`
- `backend/tests/test_results.py`
- `frontend/src/utils/navigation.js`
- `frontend/src/App.test.jsx`
- `frontend/src/pages/RoadmapPage.jsx`
- `frontend/src/pages/ComingSoonPage.jsx`
- `frontend/src/pages/OverviewPage.jsx`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `docs/DEVELOPMENT_PROGRESS.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/reports/student` | Generate one student's PDF report card for a term |
| `GET` | `/api/v1/reports/class` | Generate a combined PDF for one class arm and term |

Both endpoints require a Bearer access token and a school-scoped user with `school_admin`, `principal`, `teacher`, or `accountant` role.

### Report decisions

- Reports are generated on demand; no PDF or report history is persisted.
- Only published results are reportable; unpublished or incomplete result sets return `409`.
- Class reports require published results for every enrollment in the class arm and term session.
- Class position is derived at generation time from summed published totals with competition ranking.
- Subject position uses the persisted result `subject_position` when enabled.
- At the end of Phase 15, attendance printed an availability message because no attendance data API existed yet; Phase 17 replaced this with real statistics.
- Logo, signature image, and stamp image are not embedded because upload/static file serving is not implemented.
- Report audit details contain identifiers, counts, and timestamps only; no scores, names, or remarks are copied.

### Database changes

- No schema change or migration was required.
- SQLite remains at Alembic head `0c24dcdcd6ce`.
- Existing `schools`, `school_settings`, `results`, `result_scores`, `enrollments`, and `audit_logs` tables are used.
- Generated PDFs are not stored in any table.
- No user, school, role, audit, or business data was seeded by the migration.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **143 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **Passed (5 tests)** |
| Frontend build | `npm run build` | **Passed** |

Phase 15 tests cover unauthenticated denial, parent and platform denial, school-staff read roles, conflicting tenant headers, cross-school target hiding, `%PDF` output, PDF content type and disposition, student count and settings headers, footer/pass-mark rendering, class report student coverage, report audit records, unpublished results, missing results, incomplete class sets, mismatched enrollment sessions, and malformed UUIDs.

### Known issues and limitations

- No frontend report-generation screen or report centre yet; module routes still render the shell placeholder.
- PDFs are generated per request and are not saved, searchable, or downloadable from a history list.
- Logo, signature image, and stamp image are not embedded until upload/static file serving is implemented.
- At the end of Phase 15, attendance display was a placeholder message because attendance data had no API; Phase 17 replaced this with real statistics.
- Class positions are derived and not persisted.
- ReportLab Vera fonts are used for broad text coverage; no custom school fonts are supported.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.

### How to verify Phase 15

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 143 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Publish results for a student and call `GET /api/v1/reports/student` with `enrollment_id` and `term_id`.
5. Confirm PDF bytes, content type, disposition, settings headers, footer/pass mark, and the `school.report_generated` audit row.
6. Publish results for every student in a class arm and call `GET /api/v1/reports/class` with `term_id` and `class_arm_id`.
7. Confirm the PDF contains every student and the `school.reports_generated` audit row has the expected count.
8. Confirm unauthorized roles receive `403`, conflicting headers receive `403`, cross-school IDs receive `404`, and invalid result states return `409`.

Do not begin Phase 17 until Phase 16 is explicitly approved.

## Phase 16 - Report centre

**Completed:** 2026-11-19

Phase 16 was explicitly approved after the Phase 15 completion report. It adds saved report history, filtering, inline preview for printing, and repeatable downloads on top of Phase 15 PDF generation.

### Features implemented

- Added a tenant-owned `generated_reports` table that stores each generated PDF and the metadata needed to list and retrieve it.
- Generation endpoints now save one history row per student report and one history row per class report.
- Added `GET /api/v1/reports/history` with optional `report_type`, `term_id`, `class_arm_id`, and `enrollment_id` filters.
- Added `GET /api/v1/reports/{report_id}/preview` for inline PDF preview and browser printing.
- Added `GET /api/v1/reports/{report_id}/download` for repeatable attachment downloads.
- Student history rows retain both enrollment and class arm; class history rows retain the class arm and student count.
- History, preview, and download use the same school-staff roles and tenant isolation rules as generation.
- Cross-school report IDs are hidden as `404`; conflicting tenant headers and unauthorized roles receive `403`.
- Report generation audit behavior is unchanged and continues to store identifiers, counts, and timestamps only.

### Key files created or updated

- `backend/app/models/enums.py`
- `backend/app/models/reports.py`
- `backend/app/models/__init__.py`
- `backend/app/schemas/reports.py`
- `backend/app/services/reports.py`
- `backend/app/api/routes/reports.py`
- `backend/alembic/versions/f2e90acbce48_add_report_history.py`
- `backend/tests/test_results.py`
- `frontend/src/utils/navigation.js`
- `frontend/src/App.test.jsx`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `docs/DEVELOPMENT_PROGRESS.md`
- `README.md`

### API endpoints added

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/reports/history` | List generated reports with optional filters |
| `GET` | `/api/v1/reports/{report_id}/preview` | Serve a stored PDF inline for preview and printing |
| `GET` | `/api/v1/reports/{report_id}/download` | Serve a stored PDF as an attachment |

### Report-centre decisions

- PDFs are now persisted as BLOB/BYTEA bytes in `generated_reports`; no external file store or static mount was introduced.
- Report history is append-only: preview and download do not mutate rows.
- Effective report settings are copied into each history row so stored metadata reflects the generated report.
- No separate print endpoint was added; inline PDF preview supports browser print workflows.
- No pagination was added because list endpoints throughout the backend remain unpaginated.
- No frontend report-centre screen was added; this phase remains backend-only.
- No audit records were added for preview or download because generation audit already records creation.

### Database changes

- Added migration `f2e90acbce48_add_report_history.py`.
- Alembic head moved from `0c24dcdcd6ce` to `f2e90acbce48`.
- The application now has 30 tables.
- `generated_reports` uses a UUID primary key, tenant `school_id`, composite target foreign keys, report-type and student-count checks, and indexes for school/date/term/class/enrollment filtering.
- No users, schools, roles, or business data were seeded by the migration.
- SQLite upgrade and downgrade were exercised locally.

### Tests executed and outcomes

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python -m pytest` | **145 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **Passed (5 tests)** |
| Frontend build | `npm run build` | **Passed** |

Phase 16 tests cover authentication and role denial, tenant-header conflicts, cross-school hiding, generation history persistence, history filtering, invalid enum/UUID query values, inline preview headers, attachment download headers, stored byte equality, unknown report IDs, and empty filter results.

### Known issues and limitations

- No frontend report-centre screen for filtering, previewing, printing, or downloading.
- No ZIP/bulk download for multiple stored reports.
- No pagination, search, or date-range filtering on the history endpoint.
- No scheduled cleanup or retention policy for stored PDFs.
- No immutable storage or digital signature for generated PDFs.
- Logo, signature image, and stamp image remain unavailable until upload/static file serving is implemented.
- At the end of Phase 16, attendance display remained a placeholder message; Phase 17 replaced this with real statistics.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.

### How to verify Phase 16

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 145 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Generate a student report, then call `GET /api/v1/reports/history` and confirm one `student` row with target identifiers and settings metadata.
5. Generate a class report and confirm a second `class` row with the expected student count.
6. Filter history by report type, term, class arm, and enrollment; confirm malformed values return `422`.
7. Call preview and download for a stored report and confirm `%PDF` bytes, inline versus attachment disposition, and metadata headers.
8. Confirm unauthorized roles receive `403`, conflicting headers receive `403`, and cross-school report IDs receive `404`.

---

## Phase 17 - Attendance

**Completed:** 2026-11-19

Phase 17 was explicitly approved after the Phase 16 completion report. It adds school-scoped daily attendance entry, filtered listing, summary statistics, teacher/class authorization, audit records, and real attendance data on report cards.

### Delivered

- Added attendance request/response schemas in `backend/app/schemas/attendance.py` with strict payloads, trimmed notes, blank-note clearing, and explicit status validation.
- Added `backend/app/services/attendance.py` for tenant-scoped listing, detail lookup, summary aggregation, creation, updates, date/session/enrollment validation, class-teacher authorization, duplicate protection, and audit writes.
- Added `backend/app/api/routes/attendance.py` and registered it in `backend/app/api/router.py` with `GET /attendance`, `GET /attendance/summary`, `GET /attendance/{record_id}`, `POST /attendance`, and `PATCH /attendance/{record_id}`.
- Reads are available to school administrators, principals, teachers, and accountants; writes are limited to school administrators or teachers with an active linked teacher profile and a matching class-teacher assignment.
- Attendance creation is unique per enrollment per date and validates term/session alignment, active enrollment status, enrollment date containment, term boundaries, and non-future dates.
- `GET /attendance` supports class-arm, term, enrollment, exact-date, and date-range filters; `GET /attendance/summary` returns present, absent, late, excused, total, and a two-decimal attendance rate.
- Report cards now print real attendance counts and rate when `show_attendance` is enabled; the Phase 15/16 availability placeholders were removed.
- Creation and update audits store identifiers, dates, statuses, and changed field names only; notes and student personal details are not copied.
- No schema migration was required because `attendance_records` already existed in the initial schema; Alembic remains at `f2e90acbce48`.

### Files changed

- `backend/app/schemas/attendance.py`
- `backend/app/services/attendance.py`
- `backend/app/api/routes/attendance.py`
- `backend/app/api/router.py`
- `backend/app/services/reports.py`
- `backend/tests/test_attendance.py`
- `frontend/src/utils/navigation.js`
- `frontend/src/App.test.jsx`
- `frontend/src/pages/OverviewPage.jsx`
- `README.md`
- `docs/API.md`
- `docs/DATABASE.md`
- `docs/TESTING.md`
- `docs/DEVELOPMENT_PROGRESS.md`

### Verification

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest` | **154 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | **Passed** |
| Backend format | `.\.venv\Scripts\ruff.exe format --check .` | **Passed** |
| Alembic drift check | `alembic check` | **No new operations** |
| PostgreSQL offline DDL | `python -m alembic upgrade head --sql` | **Passed** |
| Frontend lint | `npm run lint` | **Passed** |
| Frontend tests | `npm run test:run` | **Passed (5 tests)** |
| Frontend build | `npm run build` | **Passed** |

Phase 17 tests cover authentication and role denial, class-teacher assignment checks, unlinked and unassigned teachers, tenant-header conflicts, cross-school hiding, duplicate records, term/session validation, date validation, list filters, summary aggregation, note normalization, no-op patches, audit privacy, and report-card attendance statistics.

### Known issues and limitations

- No frontend attendance-entry or attendance-summary screen.
- No bulk CSV import, class-roll workflow, absence notification, or per-period tracking.
- Attendance records are one per enrollment per day, not one per subject period.
- Attendance reads are not limited to a teacher's assigned classes.
- Attendance lists and summaries have no pagination or search beyond the supported filters.
- Class-teacher assignments have no management endpoints; attendance authorization relies on existing records.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.

### How to verify Phase 17

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 154 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. As a school administrator, create attendance for an active enrollment and confirm the nested student, term, and recorder summaries.
5. Repeat the same date and confirm `409`; use a mismatched term, out-of-term date, or future date and confirm `422`.
6. Call `GET /attendance` with class-arm, term, enrollment, date, and date-range filters; confirm ordering and reversed-range `422`.
7. Call `GET /attendance/summary` and confirm the four counts and two-decimal attendance rate.
8. Log in as an assigned class teacher, create and patch a record; confirm unassigned teachers, unlinked teachers, and accountants receive `403`.
9. Confirm cross-school record IDs return `404`, conflicting headers return `403`, and audit details omit notes.
10. Generate a student report with published results and confirm the PDF contains real attendance counts and rate.

Do not begin Phase 18 until Phase 17 is explicitly approved.

## Phase 18 - Fees

**Completed:** 2026-11-19

Phase 18 was explicitly approved after the Phase 17 completion report. It adds school-scoped fee categories, fee structures, student-fee allocation and maintenance, payment recording, balance derivation, printable PDF receipts, filtered summaries, and fee/payment audit records.

### Features implemented

- `backend/app/schemas/fees.py` with strict request validation, normalized text, nested response profiles, computed balances, allocation responses, and fee summaries.
- `backend/app/services/fees.py` with tenant-scoped category, structure, student-fee, summary, and payment services.
- `backend/app/services/receipts.py` with an in-memory ReportLab payment receipt.
- `backend/app/api/routes/fees.py` and `backend/app/api/routes/payments.py` registered in `backend/app/api/router.py`.
- Fee category list/create/read/update endpoints with uppercase school-unique codes.
- Fee structure list/create/read/update endpoints with active-target, term/session, and due-date validation.
- Fee allocation endpoint that creates fees for active enrollments matching the structure's session and class level, skipping existing fees.
- Student-fee list/create/read/update endpoints with session/class-level matching, duplicate protection, amount/paid validation, and `pending`, `partial`, `paid`, or `waived` status derivation.
- Fee summary endpoint with counts, total due, total paid, and total balance.
- Payment list/create/read/receipt endpoints with positive amounts, duplicate identifier checks, no future dates, no payments over balance, no payments against waived fees, and automatic fee-status updates.
- School-scoped PDF receipts with `Content-Disposition: attachment`, `X-Receipt-Number`, and `X-Payment-Id` headers.
- Fee and payment audit records containing identifiers, counts, amounts, methods, receipt numbers, or changed field names only.
- `backend/tests/test_fees.py` with end-to-end coverage for permissions, validation, tenant isolation, allocation, balances, summaries, payments, receipts, and audits.

### Authorization and tenant rules

- Reads are available to `school_admin`, `principal`, `teacher`, and `accountant`.
- Fee setup, allocation, and student-fee writes require `school_admin`.
- Payment writes require `school_admin` or `accountant`.
- Platform users receive `403` with a school tenant header, conflicting tenant headers receive `403`, and cross-school IDs are hidden as `404`.
- All fee and payment queries are school-scoped through the existing tenant context and query guards.

### Fee and payment rules

- Category codes are trimmed, uppercased, and unique per school.
- Fee structures require active session, term, class level, and category; the term must belong to the session and fit inside its dates.
- Due dates must fall inside the selected term.
- One fee structure is allowed per school, session, term, class level, and category.
- Student fees require an active enrollment matching the structure's session and class level.
- Allocation creates one fee per matching active enrollment and skips enrollments already allocated.
- Waived fees have zero balance and reject payments.
- Payments cannot be dated in the future, cannot exceed the outstanding balance, and must have unique reference and receipt number values per school.
- Recording a payment derives the fee's new `pending`, `partial`, or `paid` status.

### Files changed

- Added `backend/app/schemas/fees.py`.
- Added `backend/app/services/fees.py`.
- Added `backend/app/services/receipts.py`.
- Added `backend/app/api/routes/fees.py`.
- Added `backend/app/api/routes/payments.py`.
- Updated `backend/app/api/router.py`.
- Added `backend/tests/test_fees.py`.
- Updated `README.md`, `docs/API.md`, `docs/DATABASE.md`, `docs/TESTING.md`, and `docs/DEVELOPMENT_PROGRESS.md`.
- Updated frontend phase labels in `frontend/src/utils/navigation.js`, `frontend/src/App.test.jsx`, and `frontend/src/pages/OverviewPage.jsx`.

### Verification

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest` | **165 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | Clean |
| Backend formatting | `.\.venv\Scripts\ruff.exe format --check .` | Clean |
| Alembic | `.\.venv\Scripts\alembic.exe check` | No new upgrade operations |
| PostgreSQL DDL | `.\.venv\Scripts\python -m alembic upgrade head --sql` | All 30 application tables generated |
| Frontend lint | `npm run lint` | Clean |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | Successful |

### Known limitations

- Fee records and payments have no delete endpoints.
- Fee allocation and payment lists have no pagination, search, or bulk import.
- Payments are manual records only; there is no online gateway, bank reconciliation, refund, or reversal workflow.
- Receipts use school text settings only; logo, stamp, and signature images are not embedded.
- Fee summaries aggregate stored amounts and do not provide a general ledger or invoice-numbering workflow.
- Frontend fee and payment screens remain future work.

### How to verify Phase 18

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 165 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. As a school administrator, create a fee category and a fee structure for an active session, term, and class level.
5. Allocate the structure and confirm one pending student fee per matching active enrollment.
6. Record a partial payment and confirm the fee balance and `partial` status.
7. Download the receipt and confirm the PDF response headers and content.
8. Mark a fee as waived and confirm the balance is `0.00` and further payments return `409`.
9. Confirm duplicate codes, structures, fees, references, and receipt numbers return `409`.
10. Confirm accountant users can record payments but cannot create fee setup records, and cross-school IDs return `404`.

Do not begin Phase 19 until Phase 18 is explicitly approved.

## Phase 19 - Dashboard

**Completed:** 2026-11-19

Phase 19 was explicitly approved after the Phase 18 completion report. It adds a read-only school dashboard that aggregates existing attendance, fee, payment, result, report, and academic records into overview counts, monthly trends, finance summaries, and performance metrics.

### Features implemented

- `backend/app/schemas/dashboard.py` with typed overview, attendance, finance, result, report, and profile response models.
- `backend/app/services/dashboard.py` with tenant-scoped aggregation over existing tables and existing attendance, fee, and school-settings services.
- `backend/app/api/routes/dashboard.py` registered in `backend/app/api/router.py`.
- `GET /api/v1/dashboard` with a `months` query parameter from `1` through `12`, defaulting to `6`.
- Overview counts for students, active students, enrollments, active enrollments, teachers, active teachers, subjects, active subjects, class arms, active class arms, fee structures, student fees, payments, published results, and generated reports.
- Attendance totals, present/absent/late/excused counts, attendance rate, and monthly trend records.
- Finance totals, fee-status counts, collection rate, monthly payment trend, and payment-method breakdown.
- Result pass mark, published-result count, pass rate, status counts, grade distribution, and subject/class performance averages.
- Report totals by type and total students printed.
- Portable Python-based monthly grouping with `YYYY-MM` labels and empty months included in the trend window.
- Aggregate-only responses with no student names, admission numbers, notes, or other personal details.

### Authorization and tenant rules

- Reads are available to `school_admin`, `principal`, `teacher`, and `accountant`.
- Unauthenticated requests return `401`; platform users and conflicting tenant headers return `403`.
- All dashboard queries are school-scoped through the existing tenant context.

### Dashboard rules

- Attendance rate counts present and late records as attended and is stored as a two-decimal percentage.
- Collection rate is total paid divided by total due and is stored as a two-decimal percentage.
- Trend windows include empty months and accept only `1` through `12` months.
- Pass mark comes from school settings and falls back to `40.00`.
- Pass rates and performance averages use published results with numeric totals only.
- Dashboard reads are read-only and create no audit records.

### Files changed

- Added `backend/app/schemas/dashboard.py`.
- Added `backend/app/services/dashboard.py`.
- Added `backend/app/api/routes/dashboard.py`.
- Updated `backend/app/api/router.py`.
- Added `backend/tests/test_dashboard.py`.
- Updated `README.md`, `docs/API.md`, `docs/DATABASE.md`, `docs/TESTING.md`, and `docs/DEVELOPMENT_PROGRESS.md`.
- Updated frontend phase labels and roadmap state in `frontend/src/utils/navigation.js` and `frontend/src/App.test.jsx`.

### Verification

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest` | **169 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | Clean |
| Backend formatting | `.\.venv\Scripts\ruff.exe format --check .` | Clean |
| Alembic | `.\.venv\Scripts\alembic.exe check` | No new upgrade operations |
| PostgreSQL DDL | `.\.venv\Scripts\python -m alembic upgrade head --sql` | All 30 application tables generated |
| Frontend lint | `npm run lint` | Clean |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | Successful |

### Known limitations

- Dashboard trends are monthly aggregates only; there are no class, subject, term, or custom date-range filters.
- There are no frontend charts, dashboard widgets, exports, caching, or scheduled refreshes.
- Pass rates and averages exclude results without numeric totals and unpublished results.
- Finance totals aggregate stored fee and payment records; there is no general-ledger or invoice-numbering view.
- Dashboard reads create no audit records because they do not mutate data.
- Frontend dashboard screens remain future work.

### How to verify Phase 19

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 169 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Log in as a school administrator and call `GET /api/v1/dashboard` with `months=6`.
5. Confirm overview, attendance, finance, result, and report sections return school-scoped aggregates only.
6. Confirm principals, teachers, and accountants can read the dashboard, while platform users and conflicting tenant headers return `403`.
7. Confirm `months=0` and `months=13` return `422`.
8. Confirm no schema migration was added for the dashboard.

Do not begin Phase 20 until Phase 19 is explicitly approved.

## Phase 20 - Testing

**Completed:** 2026-11-19

Phase 20 was explicitly approved after the Phase 19 completion report. It adds consolidated functional, integration, tenant-isolation, and security coverage without changing the public API surface or database schema.

### Features implemented

- `backend/tests/test_phase20.py` with a shared integration fixture covering two schools, school staff roles, parent and platform users, academic setup, assessment configuration, and enrollment data.
- Authentication and role verification across representative protected read routes.
- Tenant-isolation verification for cross-school headers, hidden cross-school IDs, platform selection, invalid tenant headers, and `tenant.access_denied` audit records.
- End-to-end flow from attendance recording through result calculation, result workflow, report generation, report history, preview/download, fee allocation, payment recording, and dashboard aggregates.
- Security checks confirming tenants cannot override `school_id` through request bodies, payment notes are not copied into audit details, and aggregate dashboard responses omit student names and admission numbers.

### Authorization and tenant rules

- Unauthenticated requests to protected routes return `401`.
- Parents and platform users are denied school-scoped staff routes with `403`.
- School administrators, principals, teachers, and accountants can read the documented staff routes.
- Cross-school tenant headers return `403` and write `tenant.access_denied` audit records.
- Cross-school record IDs are hidden as `404`.

### Test integration rules

- Result calculation uses active assessment components and default grade bands.
- Result workflow follows `draft`, `submitted`, `verified`, `approved`, and `published` in order.
- Reports require published results and are persisted to history before preview or download.
- Fees and payments update dashboard finance aggregates.
- Dashboard responses expose aggregate values only.

### Files changed

- Added `backend/tests/test_phase20.py`.
- Updated `README.md`, `docs/API.md`, `docs/DATABASE.md`, `docs/TESTING.md`, and `docs/DEVELOPMENT_PROGRESS.md`.
- Updated frontend phase labels and roadmap state in `frontend/src/utils/navigation.js` and `frontend/src/App.test.jsx`.

### Verification

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest` | **172 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | Clean |
| Backend formatting | `.\.venv\Scripts\ruff.exe format --check .` | Clean |
| Alembic | `.\.venv\Scripts\alembic.exe check` | No new upgrade operations |
| PostgreSQL DDL | `.\.venv\Scripts\python -m alembic upgrade head --sql` | All 30 application tables generated |
| Frontend lint | `npm run lint` | Clean |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | Successful |

### Known limitations

- Phase 20 adds test coverage only; no new backend endpoints, schemas, models, or migrations were introduced.
- Integration coverage uses isolated in-memory SQLite with foreign keys enabled; live PostgreSQL migration execution is not tested.
- No browser end-to-end, load, concurrency, rate-limit, MFA, password-reset, or scheduled-cleanup tests were added.
- Frontend module screens (Schools, Academics, Students, Results, Reports, Attendance, Fees) were subsequently implemented on the authenticated shell in approved frontend phases 1–8 and aligned in Frontend Phase 9; browser end-to-end tests remain future work.

### How to verify Phase 20

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 172 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Confirm `backend/tests/test_phase20.py` covers protected reads, tenant isolation, platform selection, and the end-to-end workflow.
5. Confirm audit details omit sensitive notes and dashboard responses omit student personal details.
6. Confirm no schema migration was added for Phase 20.

Do not begin Phase 21 until Phase 20 is explicitly approved.

## Phase 21 - Deployment

**Completed:** 2026-11-19

Phase 21 was explicitly approved after the Phase 20 completion report. It adds production configuration, environment templates, a safe platform bootstrap path, and deployment/release runbooks without changing the API surface, database schema, or Alembic head.

### Features implemented

- Production settings now validate `DEBUG`, `LOG_LEVEL`, `DOCS_ENABLED`, and `TRUSTED_HOSTS` in addition to PostgreSQL, JWT, and CORS requirements.
- The backend configures root logging from `LOG_LEVEL`, applies explicit trusted-host middleware outside development, and disables `/docs`, `/redoc`, and `/openapi.json` when `DOCS_ENABLED=false`.
- Added `backend/.env.production.example` and `frontend/.env.production.example` with hosted-environment placeholders.
- Added `backend/bootstrap_platform_admin.py` to create system roles and the first platform administrator from environment variables without printing or committing credentials.
- Added a production guard to `backend/seed_local.py` so known local credentials cannot be used in a deployed environment.
- Frontend production builds now require `VITE_API_URL` at runtime instead of falling back to localhost.
- Added `docs/DEPLOYMENT.md` with production configuration, migration, bootstrap, release-checklist, and rollback guidance.

### Authorization and tenant rules

- No authorization rules changed in Phase 21.
- Existing tenant scoping, role enforcement, audit redaction, and platform/school boundaries remain in force.
- Production startup fails closed on unsafe debug, database, JWT, CORS, or trusted-host configuration.

### Test integration rules

- Production configuration is validated through `Settings` rather than by mutating live deployment state.
- Docs visibility and logging level are plain configuration fields consumed during application startup.
- Alembic head remains `f2e90acbce48` and no new migration is added.
- Database health remains the deployment readiness signal for PostgreSQL connectivity.

### Files changed

- Updated `backend/app/core/config.py`, `backend/app/main.py`, `backend/tests/test_config.py`, `backend/seed_local.py`, and `backend/.env.example`.
- Added `backend/.env.production.example` and `backend/bootstrap_platform_admin.py`.
- Updated `frontend/src/services/apiClient.js` and added `frontend/.env.production.example`.
- Added `docs/DEPLOYMENT.md`.
- Updated `README.md`, `docs/API.md`, `docs/DATABASE.md`, `docs/TESTING.md`, `docs/DEVELOPMENT_PROGRESS.md`, `frontend/src/utils/navigation.js`, and `frontend/src/App.test.jsx`.

### Verification

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest` | **176 passed** |
| Backend lint | `.\.venv\Scripts\ruff.exe check .` | Clean |
| Backend formatting | `.\.venv\Scripts\ruff.exe format --check .` | Clean |
| Alembic | `.\.venv\Scripts\alembic.exe check` | No new upgrade operations |
| PostgreSQL DDL | `.\.venv\Scripts\python -m alembic upgrade head --sql` | All 30 application tables generated |
| Frontend lint | `npm run lint` | Clean |
| Frontend tests | `npm run test:run` | **5 passed** |
| Frontend build | `npm run build` | Successful |

### Known limitations

- No new migration, API endpoint, schema change, container image, reverse-proxy configuration, CI/CD workflow, or zero-downtime migration strategy was added.
- Live PostgreSQL migration execution, production bootstrap execution, and docs-disabled runtime behavior are documented but not exercised against a deployed environment.
- No Git release commit or tag was created.
- Frontend module screens and browser end-to-end tests remain future work outside the original 21-phase backend roadmap.

### How to verify Phase 21

1. From `backend/`, run `.\.venv\Scripts\python -m pytest` and confirm 176 tests pass.
2. Run `.\.venv\Scripts\ruff.exe check .` and `.\.venv\Scripts\ruff.exe format --check .`.
3. Run `.\.venv\Scripts\alembic.exe check` and confirm no new upgrade operations.
4. Confirm `backend/.env.production.example` includes explicit `TRUSTED_HOSTS`, `DOCS_ENABLED=false`, and a PostgreSQL URL.
5. Confirm `frontend/.env.production.example` sets `VITE_API_URL` and `apiClient.js` fails without it in production.
6. Confirm `docs/DEPLOYMENT.md` documents backup, migration, bootstrap, health, rollback, and release checks.
7. Confirm no schema migration was added for Phase 21.

All 21 planned phases are complete. Further work requires a new explicit phase request and approval.

---

## Post-Phase 21 addition - School logo on report sheets

School administrators can upload, preview, and replace their own school's logo from the School settings screen. The logo is stored as a school report asset and rendered in the header of individual report PDFs, each student sheet in class PDFs, and student portal downloads. Reports keep the existing text header when no usable logo exists.

- Backend: `app/api/routes/school_settings.py`, `app/schemas/school_settings.py`, `app/services/school_settings.py`, `app/services/reports.py`; no migration or schema change was needed because `schools.logo_path` already existed.
- Frontend: `src/pages/SchoolSettingsPage.jsx`, `src/services/schoolSettingsService.js`, and the settings page test.
- Validation: PNG/JPEG by extension, declared content type, and magic bytes; 2 MB maximum; school-admin role and tenant context enforced server-side; replacements audited and previous files removed.
- Tests: `backend/tests/test_school_settings.py` covers upload, preview, replacement, invalid uploads, tenant isolation, and authorization; `backend/tests/test_results.py` covers individual, class, and student-portal PDFs with two schools' logos plus the no-logo fallback.
