# EduSphere — Multi-School Secondary School Management System

EduSphere is a multi-tenant web platform that allows multiple secondary schools to manage their academic and administrative operations within isolated workspaces.

> **Current status: Phase 21 of 21 complete (backend).** The project foundation, application shell, health checks, complete database model layer, migrations, integrity tests, backend authentication, request-level tenant isolation, platform-level school administration, school settings management, school logo upload and report-card branding, academic sessions and terms, school-scoped classes and subjects, teacher profiles, student/guardian records, enrollment records, draft result entry, result calculations, result approval workflows, PDF report generation, report-centre history, daily attendance, fee categories, fee structures, student-fee allocation, payments, printable receipts, school dashboard aggregates, consolidated integration/security test coverage, and production deployment configuration are in place. The frontend provides authenticated login/session/tenant selection and implemented school module screens (Schools, Academics, Teachers, Students, Results, Reports, Attendance, Fees, Dashboard, Payments, School settings); further frontend work requires explicit approval.

## Architecture

```text
React + Vite + Tailwind CSS
            |
            v
    FastAPI REST API (/api/v1)
            |
            v
   SQLAlchemy 2.x + Alembic
            |
            v
 PostgreSQL (production) / SQLite (local development)
```

The frontend never accesses the database directly. The API owns authentication, authorization, tenant resolution, business logic, calculations, and document generation.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 19, Vite 8, JavaScript/JSX, Tailwind CSS 4, React Router 7, Axios, React Hook Form, Zod, Recharts, Lucide React, TanStack Table |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.x, Pydantic v2, Alembic, Uvicorn, Argon2, PyJWT, ReportLab |
| Database | PostgreSQL (production), SQLite (local development) |
| Tooling | Pytest, Ruff, Vitest, React Testing Library, ESLint, Git |

## Project structure

```text
multi_school_man/
├── frontend/
│   ├── src/
│   │   ├── components/       # Shared UI and shell components
│   │   ├── context/          # Application-wide providers
│   │   ├── hooks/            # Reusable React hooks
│   │   ├── layouts/          # Page layouts
│   │   ├── pages/            # Route-level pages
│   │   ├── routes/           # Route definitions
│   │   ├── services/         # API clients
│   │   ├── test/             # Test setup
│   │   └── utils/            # Shared helpers and navigation data
│   ├── .env.example
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/              # Versioned routers and route handlers
│   │   ├── auth/             # Argon2, JWT, refresh-token, and role helpers
│   │   ├── core/             # Settings and cross-cutting concerns
│   │   ├── database/         # Engine, session, and declarative base
│   │   ├── models/           # SQLAlchemy models and relationships
│   │   ├── schemas/          # Pydantic schemas
│   │   ├── services/         # Business logic
│   │   ├── tenancy/          # Tenant context and school-scoped query guards
│   │   └── utils/            # Backend helpers
│   ├── alembic/              # Migration environment
│   ├── tests/
│   ├── .env.example
│   ├── requirements.txt
│   └── requirements-dev.txt
├── docs/
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.12+
- Node.js 20.19+ or 22.12+ (Node 24 is supported)
- npm 10+
- Git
- PostgreSQL 15+ for PostgreSQL-backed development (optional for local development)

## Backend setup

### Windows PowerShell

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload --port 8000
```

### macOS / Linux

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

The default `backend/.env.example` uses SQLite at `backend/dev.db`, so no external database is required for local development.

To use PostgreSQL, create the database and set the URL in `backend/.env`:

```dotenv
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/edusphere
```

Alembic is configured to read `DATABASE_URL` at runtime. Apply the initial schema with:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

The migrations create 30 application tables with composite tenant foreign keys, check constraints, partial unique indexes, hashed refresh-token storage, and report-history records. See [docs/DATABASE.md](docs/DATABASE.md) for the schema and workflow.

### Verify the backend

- API root: <http://localhost:8000/>
- Health: <http://localhost:8000/api/v1/health>
- Database health: <http://localhost:8000/api/v1/health/database>
- Login: `POST http://localhost:8000/api/v1/auth/login`
- Current user: `GET http://localhost:8000/api/v1/auth/me`
- Tenant context: `GET http://localhost:8000/api/v1/tenant/context`
- Required school: `GET http://localhost:8000/api/v1/tenant/school`
- Platform schools: `GET/POST http://localhost:8000/api/v1/platform/schools`
- Initial school admin: `POST http://localhost:8000/api/v1/platform/schools/{school_id}/initial-admin`
- School settings: `GET/PATCH http://localhost:8000/api/v1/school/settings`
- School logo: `GET/POST http://localhost:8000/api/v1/school/logo`
- Academic sessions: `GET/POST http://localhost:8000/api/v1/sessions`
- Session terms: `GET/POST http://localhost:8000/api/v1/sessions/{session_id}/terms`
- Class levels: `GET/POST http://localhost:8000/api/v1/class-levels`
- Class arms: `GET/POST http://localhost:8000/api/v1/class-levels/{class_level_id}/arms`
- Subjects: `GET/POST http://localhost:8000/api/v1/subjects`
- Teachers: `GET/POST http://localhost:8000/api/v1/teachers`
- Students: `GET/POST http://localhost:8000/api/v1/students`
- Guardians: `GET/POST http://localhost:8000/api/v1/guardians`
- Student guardians: `GET/POST http://localhost:8000/api/v1/students/{student_id}/guardians`
- Enrollments: `GET/POST http://localhost:8000/api/v1/enrollments`
- Assessment components: `GET/POST http://localhost:8000/api/v1/assessment-components`
- Grading scales: `GET/POST http://localhost:8000/api/v1/grading-scales`
- Grade bands: `GET/POST http://localhost:8000/api/v1/grading-scales/{grading_scale_id}/bands`
- Subject assignments: `GET/POST http://localhost:8000/api/v1/subject-assignments`
- Results: `GET/POST http://localhost:8000/api/v1/results`
- Result calculations: `POST http://localhost:8000/api/v1/results/calculate`
- Result workflow: `POST http://localhost:8000/api/v1/results/{result_id}/submit`, `/verify`, `/approve`, `/publish`
- Report cards: `GET http://localhost:8000/api/v1/reports/student`, `GET http://localhost:8000/api/v1/reports/class`
- Report centre: `GET http://localhost:8000/api/v1/reports/history`, `/reports/{report_id}/preview`, `/reports/{report_id}/download`
- Swagger UI: <http://localhost:8000/docs>

## Frontend setup

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open <http://localhost:5173>. The development API URL defaults to `http://localhost:8000/api/v1`; adjust `VITE_API_URL` in `.env.local` if needed.

### Frontend scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the Vite development server |
| `npm run build` | Create a production build |
| `npm run preview` | Preview the production build |
| `npm run lint` | Run ESLint |
| `npm run test:run` | Run the Vitest suite once |

## Deployment

Production deployments use `backend/.env.production.example` and `frontend/.env.production.example` as templates. The backend validates PostgreSQL, JWT, CORS, debug, trusted-host, logging, and docs settings at startup. Migrations are applied explicitly with Alembic, and `bootstrap_platform_admin.py` provisions the first platform administrator without committing credentials.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the full release checklist, migration runbook, and rollback steps.

## Testing

### Backend

```powershell
cd backend
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\ruff check .
.\.venv\Scripts\ruff format --check .
```

### Frontend

```powershell
cd frontend
npm run lint
npm run test:run
npm run build
```

See [docs/TESTING.md](docs/TESTING.md) for expected results and test scope.

## Documentation

- [Development progress](docs/DEVELOPMENT_PROGRESS.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- [API reference](docs/API.md)
- [Database notes](docs/DATABASE.md)
- [Testing guide](docs/TESTING.md)

## Security foundation

- Settings are loaded from validated environment variables.
- Production validation rejects SQLite, weak/default/placeholder JWT secrets, wildcard CORS origins, debug mode, and wildcard trusted hosts.
- Passwords are hashed with Argon2; plaintext passwords are never stored.
- Access tokens are signed JWTs that validate issuer, audience, expiry, and required claims.
- Refresh tokens are opaque, hashed at rest, rotated on use, revocable, and stored in an `HttpOnly` cookie.
- Inactive users and users in suspended schools are blocked from login, refresh, and protected requests.
- Role-dependency enforcement and current-user validation are available for future endpoints.
- School-scoped users are locked to their assigned school; conflicting `X-School-Id` headers are denied and audited.
- Platform users have no implicit school access and must explicitly select a school for school-scoped work.
- School-owned queries use centralized tenant guards; cross-tenant records are hidden as `404`.
- Platform administration endpoints require platform role scope and reject school-scoped users.
- Schools are created in `pending` status and follow explicit activation, suspension, and reactivation transitions.
- Suspending a school revokes its users' active refresh tokens and immediately blocks existing access tokens.
- Initial school-administrator passwords are Argon2-hashed, length-checked, and never returned or audited.
- Platform changes write audit records with the acting user, target identifiers, client IP, and user agent.
- School settings are school-admin-only, tenant-scoped, validated, and audited when changed.
- School logo uploads are school-admin-only, tenant-scoped, limited to PNG/JPEG images of at most 2 MB, stored as school report assets, and audited; rejected uploads keep the saved logo.
- New schools receive a default settings row; legacy schools resolve defaults and create the row on first update.
- Academic sessions and terms are tenant-scoped; school users can read them, while writes require `school_admin`.
- Session and term date rules, uniqueness, and activation workflows are enforced, with one active session and one active term per school.
- Academic-calendar changes and activations are audited with the acting administrator and changed identifiers.
- Class levels, class arms, and subjects are tenant-scoped; school users can read them, while writes require `school_admin`.
- Class-level names, class-arm names within a level, and subject codes are unique per their scope; subject names are additionally validated case-insensitively per school.
- Academic-structure changes are audited with the acting administrator and changed fields.
- Teacher reads are limited to school administrators, principals, teachers, and accountants; student and parent roles are denied.
- Teacher writes require `school_admin`; linked user accounts must belong to the same school, have the teacher role, and not already be linked.
- Teacher audit records omit contact details, date of birth, address, and qualification.
- Deactivating a teacher profile does not deactivate the linked user account or revoke sessions.
- Student and guardian reads are limited to school administrators, principals, teachers, and accountants; student and parent roles are denied.
- Student, guardian, and guardian-link writes require `school_admin`, and admission numbers are unique per school.
- Student-guardian links prevent duplicates and demote the previous primary guardian when a new primary is set.
- Student and guardian audit records omit contact details, dates of birth, and addresses.
- Enrollment reads are limited to school administrators, principals, teachers, and accountants; student and parent roles are denied.
- Enrollment writes require `school_admin`, and each student can be enrolled only once per academic session.
- Enrollment changes require an active student, academic session, class arm, and class level; cross-school targets are hidden as `404`.
- Enrollment audits omit remarks and keep only changed field names or created identifiers.
- Assessment setup and subject-assignment writes require `school_admin`; result writes allow `school_admin` and assigned teachers; result calculations require `school_admin`.
- Result workflow roles: `school_admin` or an assigned teacher submits, `school_admin` verifies and publishes, and `principal` approves.
- Teacher result writes require an active linked teacher profile and a matching subject assignment for the enrollment's session, class arm, and subject.
- Assessment components, grading scales, grade bands, subject assignments, and results are tenant-scoped; cross-school records are hidden as `404`.
- Result creation requires a term in the enrollment's academic session, an active subject, and component scores within each component's maximum.
- Results start in `draft`; calculation and workflow fields stay `null` until a school administrator runs a calculation and the result moves through the approval workflow.
- Result calculations require every active assessment component to be present for every draft result in the selected class-arm/term/subject group.
- Calculated totals are normalized to a `0`-`100` percentage using all active component maxima, then matched against the default grading scale; subject positions use competition ranking.
- Score changes, new results, component maximum or active-state changes, and default grading scale/band changes clear derived calculation fields for affected draft results.
- Result updates replace scores atomically and are rejected after submission.
- Result status moves forward only: `draft -> submitted -> verified -> approved -> published`; invalid transitions return `409`.
- Each transition stores its actor and timestamp, appends status history, and writes an audit record; optional notes are trimmed and limited to 500 characters.
- Result and assessment audits omit score values and retain only identifiers, counts, or changed field names.
- Report cards are generated on demand as PDFs from published results and saved as school-scoped history records for preview, printing, and download.
- Student and class report endpoints accept school staff roles, hide cross-school targets as `404`, and reject unpublished or incomplete result sets with `409`.
- Report-centre history supports filtering by type, term, class arm, and enrollment; generated PDFs are served inline for preview/printing or as attachments for download.
- Report settings control pass-mark display, subject/class positions, attendance statistics, and the footer note; class positions are derived from published totals because no class-position column exists.
- Report audit records include identifiers and counts only, never scores or student personal details.
- Attendance records are school-scoped, unique per enrollment per date, and validated against the enrollment's session, active dates, and term dates.
- School staff can read attendance; writes are limited to school administrators or teachers with a matching active class-teacher assignment.
- Attendance summaries aggregate present, absent, late, and excused counts and compute a two-decimal attendance rate; report cards print the same statistics when enabled.
- Photo upload and guardian or student user accounts are not implemented.
- CORS is restricted to explicitly configured frontend origins and allows the `X-School-Id` header.
- Database constraint naming conventions are defined for predictable migrations.
- No secrets are committed; `.env` files and local databases are ignored.
- Health responses never expose credentials or database connection strings.

Phase 21 provides backend authentication, tenant-context enforcement, platform school administration, school settings management, academic sessions and terms, class/subject management, teacher profiles, student/guardian records, enrollment records, assessment setup, subject assignments, draft result entry, result calculations, result approval workflows, PDF report generation, report-centre history, daily attendance, fee/payment management, school-scoped dashboard aggregates, consolidated functional/integration/tenant-isolation/security test coverage, and production deployment configuration with migration runbooks. Frontend login, token refresh, route guards, tenant selection, and module screens remain future work.

## Development workflow

Development is phase-gated:

1. Implement only the approved phase.
2. Test backend, frontend, database behavior, and security checks.
3. Provide a Phase Completion Report.
4. Wait for explicit approval before starting the next phase.

## Known limitations in Phase 21

- No frontend login, token refresh, auth context, tenant selector, protected-route behavior, school-settings screen, academic-calendar screen, class/subject screen, teacher screen, student screen, guardian screen, enrollment screen, assessment-setup screen, result-entry screen, result-approval screen, or report-generation screen yet.
- No self-registration, invitation, password-reset, email-verification, MFA, rate-limiting, or account-lockout flow yet.
- Failed login attempts are not persisted to audit logs yet.
- Report-centre history exists only as backend JSON/PDF endpoints; frontend filtering, preview, printing, and download screens are not implemented.
- Result calculations are school-admin-only and run for one class-arm/term/subject group at a time; there is no bulk school-wide calculation job.
- Calculations require every active component for every result in the group and only accept draft results; incomplete groups return `422` and non-draft groups return `409`.
- Subject positions use competition ranking, so tied totals share a position and the next distinct total skips ahead.
- Teachers can read all school results; reads are not limited to their assigned classes or subjects.
- Assessment components, grading scales, grade bands, subject assignments, and results have no delete endpoints.
- Assessment setup, subject-assignment, and result lists have no pagination, search, or filtering.
- Lowering a component's `max_score` does not rewrite existing scores; recalculation rejects a group containing a score above the current maximum.
- Grade bands do not need to cover the full `0`-`100` range, and grade-band uniqueness is exact-grade based; calculation fails if no band covers a total.
- Result scores can be entered for any active component regardless of subject-specific component configuration; there is no per-subject component mapping.
- Result input is one result at a time; calculation is the only group-level result operation, and results become read-only after submission.
- Result workflow has no reject, revert, bulk transition, or notification endpoints; transitions only move forward one step at a time.
- Reports require published results; draft, submitted, verified, and approved results cannot be reported.
- The issuing school's uploaded logo is embedded in report headers; principal signature and school stamp images are not embedded, and the principal name is printed as text.
- Attendance has no bulk CSV import, class-roll screen, absence notification, or per-period timetable tracking; records are one per student per day.
- Attendance reads are not limited to a teacher's assigned classes; teachers can read school-wide attendance records.
- Attendance lists and summaries have no pagination or search beyond supported filters.
- Fee categories, fee structures, student fees, and payments have no delete endpoints.
- Fee allocation and payment lists have no pagination, search, or bulk import.
- Dashboard trends are monthly aggregates over a fixed `months` window; there are no class, subject, term, or date-range filters.
- Dashboard performance averages and pass rates use published results with numeric totals only, and pass rates use the school's stored pass mark or the `40.00` default.
- Dashboard responses are read-only aggregates without charts, exports, caching, or frontend widgets.
- Phase 20 adds test coverage only; no new backend endpoints, schemas, models, or migrations were introduced.
- Payments are manual records only; there is no online payment gateway, bank reconciliation, refund, or reversal workflow.
- Receipts use school settings text only; logo, stamp, and signature images are not embedded.
- Fee summaries aggregate current balances from stored amounts; there is no general ledger or invoice-numbering workflow.
- Waived fees cannot receive payments, and only school administrators can set a fee to `waived` or `pending`.
- Class positions are derived at report time from published totals and are not persisted.
- Class-teacher assignments have no management endpoints; attendance authorization relies on existing records.
- Sessions and terms have no delete or deactivate endpoints and are unpaginated.
- Active sessions and active terms are managed independently; the active term is not required to belong to the active session.
- No term-overlap validation beyond containment within the parent session.
- Class levels, class arms, and subjects have no delete endpoints and are unpaginated.
- Class-level codes and level orders are not unique; there is no bulk reorder endpoint.
- Deactivating a class level does not cascade to its arms, and subject-name uniqueness is application-enforced.
- Teacher user accounts cannot be created, invited, reset, or deactivated through the API; teacher profiles can only link to existing same-school teacher accounts.
- Deactivating a teacher profile does not deactivate the linked user or revoke sessions.
- Teacher reads expose full contact and personal details to all permitted staff roles; field-level redaction is not implemented.
- Teacher email uniqueness is application-enforced; staff-number uniqueness is exact and case-sensitive.
- Teachers have no delete, search, filtering, or pagination endpoints.
- Student, guardian, and enrollment records have no delete, search, filtering, or pagination endpoints.
- Parent and student roles cannot read student, guardian, enrollment, assessment, assignment, or result records; there is no parent-portal scoping yet.
- Student photo upload is not implemented; `photo_path` is read-only and returned as `null`.
- Student and guardian emails and names are not unique.
- Student status transitions are unrestricted; admission and birth dates are not cross-validated.
- Guardians and students have no linked user accounts or invitation flow.
- Student and guardian reads expose full personal details to all permitted staff roles; field-level redaction is not implemented.
- Unlinking a primary guardian does not auto-promote another guardian, and a guardian's active flag does not block or remove links.
- Enrollments have no delete endpoint; status transitions are unrestricted, and completions are not automatic.
- Enrollment capacity and enrollment-date containment within the session period are not enforced.
- Enrollment metadata can be edited after its session becomes inactive, but changing its session or class arm still requires active targets.
- School settings cover the pass mark, report-card visibility options, and footer note only; signature, stamp, and logo upload are not implemented.
- No user, school, or role seed data exists; the platform account and system roles must be provisioned outside the API.
- Platform school listing is unpaginated.
- Platform administration supports only initial school-administrator provisioning; administrator listing, reset, deactivation, and additional admin creation are not implemented.
- Schools cannot be deleted, and logo upload is not implemented.
- Tenant isolation is application-enforced; PostgreSQL row-level security is not configured.
- Future school-owned endpoints must consistently use the tenant context and query guards.
- Platform users may resolve pending or suspended schools for administration; school users remain blocked by authentication status checks.
- Refresh-token reuse revokes the reused token, not every token derived from the same original login.
- No cleanup job removes expired or revoked refresh-token rows.
- PostgreSQL migration DDL compiles successfully, but the live PostgreSQL environment has not yet been provisioned for migration execution tests.
- Phase 21 adds deployment templates and runbooks, not container images, reverse-proxy configuration, CI/CD workflows, or zero-downtime migration automation.
- Production docs are disabled through `DOCS_ENABLED=false`; the application does not infer docs visibility from the environment automatically.
- Module navigation links intentionally lead to "planned" notices.
- The shell and local database use SQLite by default for local development.
- Frontend dev dependencies report moderate `minimatch` advisories from ESLint's transitive tooling; no production dependency is affected.
