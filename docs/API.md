# API Reference

**Base URL:** `http://localhost:8000/api/v1`

**OpenAPI documentation:** `http://localhost:8000/docs` (available when `DOCS_ENABLED=true`)

**Application version:** `0.1.0`

Phase 21 adds no new public API endpoints; it adds production configuration and release-readiness controls on top of the existing backend APIs. Health checks remain public; authentication, tenant, platform, school-settings, academic-calendar, academic-structure, teacher, student, guardian, enrollment, assessment-setup, subject-assignment, result, report, attendance, fee, payment, and dashboard endpoints require a valid access token. Session, term, class-level, class-arm, subject, teacher, student, guardian, guardian-link, enrollment, assessment-setup, subject-assignment, fee, and student-fee writes require the `school_admin` role. Payment writes require `school_admin` or `accountant`. Result writes require `school_admin` or an assigned `teacher`; calculations and verification/publishing require `school_admin`, approval requires `principal`, reports are readable by school staff, attendance writes require `school_admin` or an assigned class teacher, and the dashboard is readable by school staff.

## Response conventions

- Successful responses return JSON unless the endpoint documents a `204` response or an `application/pdf` response.
- Validation and HTTP errors use FastAPI's standard `{"detail": ...}` structure.
- Timestamps are ISO 8601 UTC values.
- Secrets, password hashes, refresh-token hashes, connection strings, and raw exception details are never returned.
- Failed logins return the same message for an unknown email and a wrong password.

## Authentication

### Token model

- Access tokens are signed JWTs using `JWT_ALGORITHM` (HMAC SHA-256 by default).
- Access tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (30 minutes by default).
- Refresh tokens are opaque random values, not JWTs.
- Only SHA-256 hashes of refresh tokens are stored in the database.
- Refresh tokens expire after `REFRESH_TOKEN_EXPIRE_DAYS` (7 days by default).
- Every successful refresh rotates the refresh token and revokes the previous token.
- Logout revokes the supplied refresh token.
- Passwords are hashed with Argon2. Successful logins upgrade outdated password hashes.

Access tokens contain `sub`, `role`, `scope`, `school_id`, `type`, `jti`, `iat`, `nbf`, `exp`, `iss`, and `aud` claims. Authorization always reloads the user, role, and school from the database; token claims do not bypass activation or school-status checks.

### Refresh-token transport

`POST /auth/login` and `POST /auth/refresh` return the refresh token in the response body and also set an `HttpOnly` cookie:

```text
edusphere_refresh=<opaque-token>; Path=/api/v1/auth; HttpOnly; SameSite=Lax
```

- `Secure` is added when `ENVIRONMENT=production`.
- `/auth/refresh` and `/auth/logout` accept the token from the cookie or from a JSON body.
- A JSON body token takes precedence over the cookie.
- The body option supports non-browser clients; browser clients should use the cookie flow.
- Logout clears the cookie and revokes the token.

### `POST /auth/login`

Authenticates an active user with a password.

```json
{
  "email": "admin@alpha.example.com",
  "password": "correct-horse-battery-staple"
}
```

Successful response (`200 OK`):

```json
{
  "access_token": "<jwt>",
  "refresh_token": "<opaque-token>",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": {
    "id": "00000000-0000-0000-0000-000000000000",
    "email": "admin@alpha.example.com",
    "first_name": "Ada",
    "last_name": "Admin",
    "full_name": "Ada Admin",
    "is_active": true,
    "last_login_at": "2026-11-03T08:00:00Z",
    "role": {
      "id": "00000000-0000-0000-0000-000000000001",
      "code": "school_admin",
      "name": "School Administrator",
      "scope": "school"
    },
    "school": {
      "id": "00000000-0000-0000-0000-000000000002",
      "name": "Alpha Secondary School",
      "code": "ALPHA",
      "status": "active"
    }
  }
}
```

**Status codes:**

- `200 OK` - credentials are valid and the account is available.
- `401 Unauthorized` - invalid email or password.
- `403 Forbidden` - the user is inactive, the school is suspended, or a school-scoped role has no assigned school.
- `422 Unprocessable Entity` - request validation failed.

A successful login updates `users.last_login_at` and writes an `auth.login` audit record. Email matching is case-insensitive.

School users may authenticate while their school status is `pending` or `active`. Users belonging to a `suspended` school are rejected.

### `POST /auth/refresh`

Rotates the refresh token and returns a new token pair plus the current user profile.

Cookie-only request:

```http
POST /api/v1/auth/refresh
Cookie: edusphere_refresh=<opaque-token>
```

Explicit body request:

```json
{
  "refresh_token": "<opaque-token>"
}
```

**Status codes:**

- `200 OK` - the refresh token was valid and has been rotated.
- `401 Unauthorized` - the token is unknown, expired, revoked, or malformed.
- `403 Forbidden` - the user or school is no longer allowed to authenticate.
- `422 Unprocessable Entity` - an optional body was supplied but is invalid.

Reusing a rotated token is rejected. The current implementation revokes the reused token record; it does not yet revoke every token previously derived from the same login session.

### `POST /auth/logout`

Revokes the supplied refresh token and clears the cookie. The endpoint is idempotent.

```json
{
  "refresh_token": "<opaque-token>"
}
```

The JSON body is optional; the cookie is used when no body token is provided.

**Status codes:**

- `204 No Content` - the cookie was cleared. The token was revoked if it existed and was still active.
- `422 Unprocessable Entity` - an optional body was supplied but is invalid.

Logout does not invalidate already-issued access tokens; clients must discard them. Access tokens remain short-lived and are rechecked against the database on every protected request.

### `GET /auth/me`

Returns the authenticated user's profile.

```http
GET /api/v1/auth/me
Authorization: Bearer <access-token>
```

**Status codes:**

- `200 OK` - the access token is valid and the account is available.
- `401 Unauthorized` - the token is missing, invalid, or expired.
- `403 Forbidden` - the user is inactive or the school is suspended.

Protected requests use the `BearerAuth` OpenAPI security scheme. Invalid or missing tokens return `WWW-Authenticate: Bearer`.

### Role foundation

`require_roles(...)` protects role-specific endpoints. Platform administration requires platform role scope, school settings require the `school_admin` role, and academic-calendar, academic-structure, teacher, student, guardian, and enrollment writes require the `school_admin` role. Authenticated school-scoped users may read the academic calendar, class levels, class arms, and subjects. Teacher, student, guardian, and enrollment reads are limited to staff roles: `school_admin`, `principal`, `teacher`, and `accountant`; student and parent accounts are denied. Role and permission expansion belongs to later phases.

## Tenant context

### Tenant resolution rules

Tenant endpoints require `Authorization: Bearer <access-token>`.

- A school-scoped user is always locked to the school assigned to the user account.
- A school-scoped user may send `X-School-Id` only when it matches the user's own school.
- Sending another school's ID returns `403` and writes a `tenant.access_denied` audit record.
- A platform-scoped user has no implicit cross-school access.
- Platform users may select a school explicitly with `X-School-Id`; without it they receive platform context with no school.
- The platform-selected school must exist and the header must be a valid UUID.
- A school-scoped role with no assigned school is rejected during login and on every protected request.
- Tenant business endpoints must use the server-resolved context; they must never trust a client-supplied `school_id` in the request body or query string.

The audit record stores the denial reason, requested school ID, active school ID, user ID, IP address, and user agent. Passwords and tokens are never stored in audit details.

### `GET /tenant/context`

Resolves the effective tenant context.

```http
GET /api/v1/tenant/context
Authorization: Bearer <access-token>
```

School user response (`200 OK`):

```json
{
  "scope": "school",
  "school": {
    "id": "00000000-0000-0000-0000-000000000002",
    "name": "Alpha Secondary School",
    "code": "ALPHA",
    "status": "active"
  },
  "user": {
    "id": "00000000-0000-0000-0000-000000000000",
    "email": "admin@alpha.example.com",
    "full_name": "Ada Admin",
    "role_code": "school_admin",
    "role_scope": "school"
  },
  "selected_by_platform": false
}
```

Platform user without `X-School-Id` receives `"scope": "platform"`, `"school": null`, and `"selected_by_platform": false`.

Platform user with a valid `X-School-Id` receives `"scope": "platform"`, the selected school, and `"selected_by_platform": true`.

**Status codes:**

- `200 OK` - context resolved.
- `400 Bad Request` - `X-School-Id` is empty or not a valid UUID.
- `401 Unauthorized` - missing, invalid, or expired access token.
- `403 Forbidden` - inactive user, suspended school, missing school assignment, or cross-school header attempt.
- `404 Not Found` - a platform user selected a school that does not exist.

### `GET /tenant/school`

Returns the school resolved for the current request. This is the generic pattern future school-scoped endpoints should follow.

```http
GET /api/v1/tenant/school
Authorization: Bearer <access-token>
X-School-Id: <school-uuid>
```

**Status codes:**

- `200 OK` - a school context was resolved.
- `400 Bad Request` - a platform user did not provide `X-School-Id`.
- `401 Unauthorized` - missing, invalid, or expired access token.
- `403 Forbidden` - inactive user, suspended school, missing school assignment, or cross-school header attempt.
- `404 Not Found` - a platform user selected a school that does not exist.

### Query guards

The backend provides `scoped_select(...)`, `get_tenant_record(...)`, and `require_tenant_assignment(...)` helpers. They require a resolved school context and enforce `school_id` filtering for reads and school ownership for writes. Cross-school record lookup returns `404` rather than exposing another school's record.

## Platform administration

All `/platform` endpoints require an authenticated user whose role scope is `platform`. School-scoped users receive `403`. Platform operations are cross-school by design; they do not require `X-School-Id`.

### School lifecycle

Allowed status transitions:

| Current status | Action | Endpoint | Result |
| --- | --- | --- | --- |
| `pending` | Activate | `POST /platform/schools/{id}/activate` | `active` |
| `active` | Suspend | `POST /platform/schools/{id}/suspend` | `suspended` |
| `suspended` | Reactivate | `POST /platform/schools/{id}/reactivate` | `active` |

Other transitions return `409 Conflict`. School status is not editable through the profile update endpoint.

Suspending a school revokes every currently active refresh token for users assigned to that school. Existing access tokens are rejected immediately because every protected request reloads the school status. Reactivation permits new logins, but previously revoked refresh tokens remain invalid.

### `GET /platform/schools`

Lists schools ordered by name and code. Supports an optional `status` filter.

```http
GET /api/v1/platform/schools?status=pending
Authorization: Bearer <platform-access-token>
```

Returns `200 OK` with an array of school profiles. Each profile includes identity, contact, type, status, and timestamps.

### `POST /platform/schools`

Creates a school in `pending` status.

```json
{
  "name": "Delta Secondary School",
  "code": "DELTA",
  "motto": "Knowledge and Service",
  "address": "12 School Road",
  "state": "Lagos",
  "lga": "Ikeja",
  "email": "info@delta.example.com",
  "phone": "08012345678",
  "principal_name": "Ada Principal",
  "school_type": "combined_secondary"
}
```

- `code` is trimmed, converted to uppercase, and must match `^[A-Z0-9][A-Z0-9_-]*$`.
- `school_type` defaults to `combined_secondary`.
- Status is always `pending`; attempting to submit `status` returns `422`.
- New schools receive a default school-settings row but no default admin or academic session.

**Status codes:**

- `201 Created` - the school was created.
- `401 Unauthorized` - missing, invalid, or expired access token.
- `403 Forbidden` - the authenticated user is not platform-scoped.
- `409 Conflict` - the school code is already in use.
- `422 Unprocessable Entity` - request validation failed.

### `GET /platform/schools/{school_id}`

Returns one school in any status.

**Status codes:** `200 OK`, `400 Bad Request` for a malformed UUID, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`.

### `PATCH /platform/schools/{school_id}`

Updates school profile fields:

`name`, `motto`, `address`, `state`, `lga`, `email`, `phone`, `principal_name`, and `school_type`.

- Omitted fields are unchanged.
- An empty optional string clears the field.
- `name` and `school_type` cannot be set to `null`.
- `code` and `status` are immutable here; submitting them returns `422`.
- A request that changes nothing returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `POST /platform/schools/{school_id}/initial-admin`

Creates the first school administrator account for a school.

```json
{
  "email": "admin@delta.example.com",
  "password": "InitialAdminPassword1!",
  "first_name": "Ngozi",
  "last_name": "Admin",
  "phone": "08012345678"
}
```

- The password must be 12 to 128 characters.
- The password is hashed with Argon2 and is never returned, logged, or written to audit details.
- The account is created as active and assigned the configured `school_admin` role.
- The endpoint is initial-only: it returns `409` when the school already has any school administrator.
- The email must not already belong to another user.
- The endpoint returns `503` when the `school_admin` role has not been provisioned.
- Administrator creation is allowed while a school is `pending` or `suspended`, but login remains blocked while the school is suspended.

**Status codes:** `201 Created`, `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`, `503 Service Unavailable`.

### Platform audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `platform.school_created` | school | School provisioning |
| `platform.school_updated` | school | Profile changes; includes changed field names |
| `platform.school_activated` | school | Pending-to-active transition |
| `platform.school_suspended` | school | Suspension and refresh-token revocation count |
| `platform.school_reactivated` | school | Suspended-to-active transition |
| `platform.school_admin_created` | user | Initial administrator provisioning |

Audit records store the acting platform user, target school, optional target user, client IP, and user agent. Passwords and tokens are never included.

## School settings

All `/school/settings` and `/school/logo` endpoints require a valid access token with the `school_admin` role and a resolved school context. School-scoped administrators may omit `X-School-Id`; platform users may select a school but still receive `403` because they are not school administrators. A school administrator who sends another school's `X-School-Id` receives `403` and a `tenant.access_denied` audit record.

Defaults for schools without a settings row:

| Field | Default |
| --- | --- |
| `result_pass_mark` | `"40.00"` |
| `show_class_position` | `true` |
| `show_subject_position` | `false` |
| `show_attendance` | `true` |
| `report_card_footer_note` | `null` |
| `principal_signature_path` | `null` |
| `school_stamp_path` | `null` |
| `logo_path` | `null` |
| `logo_url` | `null` |

`GET` returns these defaults without writing a row. `PATCH` creates the row for a legacy school before applying changes. New schools created through the platform endpoint receive a default settings row immediately.

### `GET /school/settings`

Returns the effective settings for the authenticated school.

```http
GET /api/v1/school/settings
Authorization: Bearer <school-admin-access-token>
```

Response (`200 OK`):

```json
{
  "result_pass_mark": "40.00",
  "show_class_position": true,
  "show_subject_position": false,
  "show_attendance": true,
  "principal_signature_path": null,
  "school_stamp_path": null,
  "logo_path": null,
  "logo_url": null,
  "report_card_footer_note": null
}
```

`result_pass_mark` is serialized as a decimal string.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `PATCH /school/settings`

Updates one or more settings. Omitted fields are unchanged.

```json
{
  "result_pass_mark": "50.00",
  "show_subject_position": true,
  "show_attendance": false,
  "report_card_footer_note": "Aim for excellence."
}
```

- `result_pass_mark` must be between `0` and `100` with at most two decimal places.
- `report_card_footer_note` is trimmed; an empty string becomes `null`; the maximum length is 2,000 characters.
- `result_pass_mark` and the visibility booleans cannot be set to `null`.
- `principal_signature_path` and `school_stamp_path` are returned but cannot be changed through this endpoint; signature and stamp uploads are not implemented.
- Unknown fields are rejected with `422`.
- A request that changes nothing returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `422 Unprocessable Entity`.

Changes write a `school.settings_updated` audit record with the acting school administrator, school, changed field names, client IP, and user agent. Passwords, tokens, and client-supplied file paths are not stored.

### School logo

```http
GET /api/v1/school/logo
POST /api/v1/school/logo
Content-Type: multipart/form-data

file: <png-or-jpeg-image>
```

`GET` streams the authenticated school's saved logo as `image/png` or `image/jpeg` with `Cache-Control: no-store, private`, or returns `404` when no logo is saved. `POST` saves the image against the school resolved from the administrator's tenant context and returns the updated settings profile with `logo_path` and `logo_url`. Uploads must be PNG or JPEG with matching file extension, declared content type, and magic bytes, and may be at most 2 MB. Invalid uploads return `422` (or `413` for oversized files) without replacing the saved logo. Replacing a logo removes the previous file. Changes write a `school.logo_updated` audit record; failed or cross-school attempts do not change the saved logo.

The saved logo is rendered in the header of individual student report cards, each student sheet in class report PDFs, and student portal report downloads. Reports fall back to the existing text header when no usable logo file exists.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `413 Content Too Large`, `422 Unprocessable Entity`.

## Academic calendar

All `/sessions` endpoints require a valid access token and a school-scoped user. Platform users are denied with `403`, even when they select a school with `X-School-Id`. School-scoped users may read sessions and terms; writes require the `school_admin` role.

Dates use ISO `YYYY-MM-DD` format. Every date range requires `end_date > start_date`.

Malformed session or term UUIDs return `422`. IDs belonging to another school, or a term requested through the wrong parent session, return `404`. Sending another school's `X-School-Id` returns `403` and writes a `tenant.access_denied` audit record.

### Session lifecycle

- New sessions always start `is_active: false`; `is_active` is not accepted in create or update requests.
- Unique session names are enforced per school.
- Updating a session's dates is rejected with `409` when an existing term would fall outside the new range.
- Activating a session deactivates the school's previously active session in the same transaction.
- At most one session per school can be active.
- There is no deactivate or delete endpoint. Activate another session to change the active session.

### `GET /sessions`

Lists the school's sessions, newest `start_date` first.

```http
GET /api/v1/sessions
Authorization: Bearer <school-user-access-token>
```

Response (`200 OK`):

```json
[
  {
    "id": "00000000-0000-0000-0000-000000000000",
    "name": "2025/2026",
    "start_date": "2025-09-01",
    "end_date": "2026-07-31",
    "is_active": true,
    "created_at": "2026-11-10T08:00:00Z",
    "updated_at": "2026-11-10T08:00:00Z"
  }
]
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /sessions`

Creates an inactive session.

```json
{
  "name": "2026/2027",
  "start_date": "2026-09-01",
  "end_date": "2027-07-31"
}
```

- `name` is trimmed and limited to 20 characters.
- Names must be unique within the school.
- New sessions are always inactive.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /sessions/{session_id}`

Returns one school-owned session.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /sessions/{session_id}`

Updates `name`, `start_date`, and/or `end_date`. Omitted fields are unchanged.

- Combined dates must still satisfy `end_date > start_date`.
- Required fields cannot be set to `null`.
- Duplicate names return `409`.
- Date changes that would exclude existing terms return `409`.
- A request that changes nothing returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `POST /sessions/{session_id}/activate`

Activates the session and deactivates the school's previous active session.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict` when the session is already active.

### `GET /sessions/{session_id}/terms`

Lists the session's terms ordered by `start_date`, then name. The parent session must be school-owned.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `POST /sessions/{session_id}/terms`

Creates an inactive term inside the parent session.

```json
{
  "name": "first",
  "start_date": "2026-09-01",
  "end_date": "2026-12-18"
}
```

- `name` must be `first`, `second`, or `third`.
- Term names are unique within the session.
- Term dates must be after each other and within the parent session's date range.
- New terms are always inactive.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /sessions/{session_id}/terms/{term_id}`

Returns one term. A term that belongs to another session or school returns `404`.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /sessions/{session_id}/terms/{term_id}`

Updates `name`, `start_date`, and/or `end_date`.

- Combined dates must satisfy `end_date > start_date` and remain within the parent session.
- Required fields cannot be set to `null`.
- Duplicate term names within the session return `409`.
- A request that changes nothing returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `POST /sessions/{session_id}/terms/{term_id}/activate`

Activates the term and deactivates the school's previous active term, including a term in another session.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict` when the term is already active.

### Academic calendar audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.session_created` | academic_session | Session creation |
| `school.session_updated` | academic_session | Session changes; includes changed field names |
| `school.session_activated` | academic_session | Activation and deactivated session IDs |
| `school.term_created` | academic_term | Term creation |
| `school.term_updated` | academic_term | Term changes; includes changed field names |
| `school.term_activated` | academic_term | Activation and deactivated term IDs |

Audit records store the acting school administrator, school, changed fields or activation details, client IP, and user agent.

## Classes and subjects

All `/class-levels` and `/subjects` endpoints require a valid access token and a school-scoped user. Platform users are denied with `403`, even when they select a school with `X-School-Id`. School-scoped users may read; writes require the `school_admin` role.

Class levels and subjects are reference data. New records default to `is_active: true`, and either value can be changed through `PATCH`; there are separate activation endpoints for this reference data.

Codes are trimmed, uppercased, and limited to 20 characters matching `^[A-Z0-9][A-Z0-9_-]*$`. Names are trimmed. Optional text that becomes empty is stored as `null`.

Malformed UUIDs return `422`. Records owned by another school return `404`. A class arm requested through the wrong parent class level returns `404`. Sending another school's `X-School-Id` returns `403` and writes a `tenant.access_denied` audit record.

### Class levels

- `name` is required and limited to 50 characters; names are unique within the school.
- `code` is optional, normalized, and not unique.
- `section` is `junior_secondary` or `senior_secondary`.
- `level_order` must be at least 1. Ordering is not required to be unique; listings sort by `level_order`, then `name`.
- Creating or updating a duplicate name returns `409`.

### Class arms

Class arms are nested under their parent class level.

- `name` is required and limited to 50 characters; names are unique within the parent class level, but may repeat across levels.
- `capacity` is optional and must be greater than 0. Sending `null` on update clears it.
- Deactivating a class level does not automatically deactivate its arms.
- Creating or updating a duplicate name within the same level returns `409`.

### Subjects

- `name` is required and limited to 100 characters. Subject names are unique per school, case-insensitively; this is enforced by application validation.
- `code` is required, normalized, and unique per school.
- `description` is optional and limited to 500 characters.
- Listings sort by `name`, then `code`.
- Duplicate codes or names return `409`.

### `GET /class-levels`

Lists the school's class levels ordered by `level_order`, then `name`.

```http
GET /api/v1/class-levels
Authorization: Bearer <school-user-access-token>
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /class-levels`

```json
{
  "name": "JSS 1",
  "code": "jss1",
  "section": "junior_secondary",
  "level_order": 1
}
```

`is_active` may be supplied and defaults to `true`.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /class-levels/{class_level_id}`

Returns one school-owned class level.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /class-levels/{class_level_id}`

Updates `name`, `code`, `section`, `level_order`, and/or `is_active`. Omitted fields are unchanged. Required fields cannot be `null`; `code` can be cleared with `null` or an empty string. A no-op update writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /class-levels/{class_level_id}/arms`

Lists the parent level's class arms ordered by `name`. The parent class level must be school-owned.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `POST /class-levels/{class_level_id}/arms`

```json
{
  "name": "A",
  "capacity": 40
}
```

`capacity` and `is_active` are optional. `is_active` defaults to `true`.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /class-levels/{class_level_id}/arms/{class_arm_id}`

Returns one class arm. A class arm requested through a different parent level returns `404`.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /class-levels/{class_level_id}/arms/{class_arm_id}`

Updates `name`, `capacity`, and/or `is_active`. `capacity` can be cleared with `null`. Required fields cannot be set to `null`. A no-op update writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /subjects`

Lists the school's subjects ordered by `name`, then `code`.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /subjects`

```json
{
  "name": "Mathematics",
  "code": "mth",
  "description": "Core mathematics"
}
```

`description` and `is_active` are optional. `is_active` defaults to `true`.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /subjects/{subject_id}`

Returns one school-owned subject.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /subjects/{subject_id}`

Updates `name`, `code`, `description`, and/or `is_active`. `description` can be cleared with `null` or an empty string. Required fields cannot be set to `null`. A no-op update writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### Academic structure audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.class_level_created` | class_level | Class-level creation |
| `school.class_level_updated` | class_level | Class-level changes; includes changed field names |
| `school.class_arm_created` | class_arm | Class-arm creation |
| `school.class_arm_updated` | class_arm | Class-arm changes; includes changed field names |
| `school.subject_created` | subject | Subject creation |
| `school.subject_updated` | subject | Subject changes; includes changed field names |

Audit records store the acting school administrator, school, changed fields or created identifiers, client IP, and user agent.

## Teachers

All `/teachers` endpoints require a valid access token and a school-scoped user. Reads are limited to the `school_admin`, `principal`, `teacher`, and `accountant` roles. Student and parent roles receive `403`. Writes additionally require the `school_admin` role. Platform users are denied with `403`, even when they select a school with `X-School-Id`.

Teacher profiles contain personal information. The current API returns the full profile to every permitted staff role; there is no field-level redaction yet.

Malformed UUIDs return `422`. Teachers owned by another school return `404`. A linked user account from another school returns `404`. Sending another school's `X-School-Id` returns `403` and writes a `tenant.access_denied` audit record.

### Teacher rules

- `staff_number` is required, trimmed, and limited to 50 characters. It is unique per school using an exact, case-sensitive comparison.
- `first_name` and `last_name` are required, trimmed, and limited to 100 characters.
- `email` is optional, trimmed, lowercased, and limited to 255 characters. Non-null emails are unique per school case-insensitively through application validation.
- `phone` is optional and limited to 30 characters.
- `gender` is required and must be `male`, `female`, or `other`.
- `date_of_birth` and `employment_date` are optional ISO dates.
- `address` is optional and limited to 500 characters; `qualification` is optional and limited to 200 characters.
- New teachers default to `is_active: true`.
- Optional nullable fields can be cleared with `null` or an empty string on update; required fields cannot be set to `null`.
- `user_id` optionally links an existing same-school user account. The user must have the `teacher` role and must not already be linked to another teacher profile.
- There is no endpoint that creates a teacher user account or password. Linked accounts must already exist.
- Deactivating a teacher profile does not deactivate or revoke the linked user account.
- Listings sort by `last_name`, then `first_name`, then `staff_number`.

### `GET /teachers`

```http
GET /api/v1/teachers
Authorization: Bearer <school-staff-access-token>
```

Response (`200 OK`):

```json
[
  {
    "id": "00000000-0000-0000-0000-000000000000",
    "user_id": null,
    "staff_number": "TCH-001",
    "first_name": "Ada",
    "last_name": "Okafor",
    "email": "ada.okafor@example.com",
    "phone": "08010000001",
    "gender": "female",
    "date_of_birth": "1990-01-15",
    "address": "1 School Road",
    "qualification": "B.Sc Education",
    "employment_date": "2020-09-01",
    "is_active": true,
    "created_at": "2026-11-10T08:00:00Z",
    "updated_at": "2026-11-10T08:00:00Z"
  }
]
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /teachers`

```json
{
  "staff_number": "TCH-002",
  "first_name": "Bola",
  "last_name": "Adeyemi",
  "email": "bola.adeyemi@example.com",
  "phone": "08010000002",
  "gender": "male",
  "date_of_birth": "1988-06-20",
  "address": "2 School Road",
  "qualification": "M.Ed",
  "employment_date": "2019-09-01",
  "user_id": null,
  "is_active": true
}
```

Required fields are `staff_number`, `first_name`, `last_name`, and `gender`. `is_active` defaults to `true`. Duplicate staff numbers or school emails return `409`. A linked user from another school returns `404`; a non-teacher or already-linked user returns `409`.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /teachers/{teacher_id}`

Returns one school-owned teacher profile.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /teachers/{teacher_id}`

Updates any subset of teacher fields. Omitted fields are unchanged. Nullable fields can be cleared with `null` or an empty string. Required fields cannot be set to `null`.

- Duplicate staff numbers or school emails return `409`.
- Replacing or clearing `user_id` follows the same linking rules as creation.
- A request that changes nothing returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### Teacher audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.teacher_created` | teacher | Teacher creation; includes staff number, name, and linked user ID |
| `school.teacher_updated` | teacher | Teacher changes; includes changed field names |

Audit records store the acting school administrator, school, changed fields or created identifiers, client IP, and user agent. Teacher contact details, date of birth, address, and qualification are not copied into audit details.

## Students and guardians

All `/students` and `/guardians` endpoints require a valid access token and a school-scoped user. Reads are limited to the `school_admin`, `principal`, `teacher`, and `accountant` roles. Student and parent roles receive `403`. Writes require the `school_admin` role. Platform users are denied with `403`, even when they select a school with `X-School-Id`.

Student and guardian profiles contain personal information. The current API returns full profiles to every permitted staff role; field-level redaction is not implemented.

Malformed UUIDs return `422`. Students and guardians owned by another school return `404`. Sending another school's `X-School-Id` returns `403` and writes a `tenant.access_denied` audit record.

### Student rules

- `admission_number` is required, trimmed, and limited to 50 characters. It is unique per school using an exact, case-sensitive comparison.
- `first_name` and `last_name` are required, trimmed, and limited to 100 characters. `middle_name` is optional and limited to 100 characters.
- `gender` is required and must be `male`, `female`, or `other`.
- `date_of_birth` and `admission_date` are optional ISO dates. They are not cross-validated.
- `email` is optional, trimmed, lowercased, and limited to 255 characters. Student emails are not unique.
- `phone` is optional and limited to 30 characters; `address` is optional and limited to 500 characters.
- `status` is required on update and defaults to `active` on creation. Allowed values are `active`, `graduated`, `transferred`, `withdrawn`, and `suspended`. Status transitions are not restricted.
- `photo_path` is read-only, returned as `null`, and cannot be supplied by clients. Photo upload is not implemented.
- Optional nullable fields can be cleared with `null` or an empty string on update; required fields cannot be set to `null`.
- Listings sort by `last_name`, then `first_name`, then `admission_number`.
- Students have no user-account link.

### Guardian rules

- `first_name` and `last_name` are required, trimmed, and limited to 100 characters.
- `relationship_type` is required, trimmed, and limited to 50 characters. It is free text, not an enum.
- `email` is optional, trimmed, lowercased, and limited to 255 characters. Guardian emails are not unique.
- `phone`, `address`, and `occupation` are optional, limited to 30, 500, and 150 characters respectively.
- New guardians default to `is_active: true`.
- Optional nullable fields can be cleared with `null` or an empty string on update; required fields cannot be set to `null`.
- Listings sort by `last_name`, then `first_name`, then `relationship_type`.
- Deactivating a guardian does not remove existing student links or block new links.
- Guardians have no user-account link.

### `GET /students`

```http
GET /api/v1/students
Authorization: Bearer <school-staff-access-token>
```

Response (`200 OK`):

```json
[
  {
    "id": "00000000-0000-0000-0000-000000000000",
    "admission_number": "ADM-001",
    "first_name": "Zara",
    "middle_name": "Nneka",
    "last_name": "Bello",
    "gender": "female",
    "date_of_birth": "2010-04-12",
    "email": "zara.bello@example.com",
    "phone": "08020000001",
    "address": "10 School Avenue",
    "photo_path": null,
    "admission_date": "2024-09-01",
    "status": "active",
    "created_at": "2026-11-10T08:00:00Z",
    "updated_at": "2026-11-10T08:00:00Z"
  }
]
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /students`

```json
{
  "admission_number": "ADM-002",
  "first_name": "Chidi",
  "middle_name": null,
  "last_name": "Nwosu",
  "gender": "male",
  "date_of_birth": "2011-03-10",
  "email": "chidi.nwosu@example.com",
  "phone": null,
  "address": "11 School Avenue",
  "admission_date": "2025-09-01",
  "status": "active"
}
```

Required fields are `admission_number`, `first_name`, `last_name`, and `gender`. `status` defaults to `active`. Duplicate admission numbers in the same school return `409`. The same admission number may be used in another school.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /students/{student_id}`

Returns one school-owned student profile.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /students/{student_id}`

Updates any subset of student fields. Omitted fields are unchanged. Nullable fields can be cleared with `null` or an empty string. Required fields cannot be set to `null`. Changing `admission_number` rechecks school-scoped uniqueness. A request that changes nothing returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /guardians`

Returns school-owned guardians ordered by last name, first name, and relationship type. The response shape matches `POST /guardians` plus `id`, `created_at`, and `updated_at`.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /guardians`

```json
{
  "first_name": "Grace",
  "last_name": "Okafor",
  "relationship_type": "mother",
  "phone": "08030000001",
  "email": "grace.okafor@example.com",
  "address": "10 School Avenue",
  "occupation": "Trader",
  "is_active": true
}
```

Required fields are `first_name`, `last_name`, and `relationship_type`. `is_active` defaults to `true`.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `422 Unprocessable Entity`.

### `GET /guardians/{guardian_id}`

Returns one school-owned guardian profile.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /guardians/{guardian_id}`

Updates any subset of guardian fields. Omitted fields are unchanged. Nullable fields can be cleared with `null` or an empty string. Required fields cannot be set to `null`. A request that changes nothing returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### Student-guardian links

- A guardian may be linked to multiple students, and a student may have multiple guardians.
- The same guardian cannot be linked twice to the same student.
- At most one link per student may be primary. Linking or promoting a primary guardian automatically demotes the previous primary link in the same transaction.
- Setting the primary flag to `false` is allowed and may leave a student with no primary guardian.
- A guardian from another school or a missing guardian returns `404`; a duplicate link returns `409`.
- Links are listed primary first, then by guardian last name and first name.
- Unlinking deletes only the association row; it does not delete the student or guardian. Removing a primary link does not auto-promote another guardian.

### `GET /students/{student_id}/guardians`

Response (`200 OK`):

```json
[
  {
    "id": "00000000-0000-0000-0000-000000000000",
    "student_id": "00000000-0000-0000-0000-000000000001",
    "guardian_id": "00000000-0000-0000-0000-000000000002",
    "is_primary": true,
    "guardian": {
      "id": "00000000-0000-0000-0000-000000000002",
      "first_name": "Grace",
      "last_name": "Okafor",
      "relationship_type": "mother",
      "phone": "08030000001",
      "email": "grace.okafor@example.com",
      "address": "10 School Avenue",
      "occupation": "Trader",
      "is_active": true,
      "created_at": "2026-11-10T08:00:00Z",
      "updated_at": "2026-11-10T08:00:00Z"
    },
    "created_at": "2026-11-10T08:00:00Z",
    "updated_at": "2026-11-10T08:00:00Z"
  }
]
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `POST /students/{student_id}/guardians`

```json
{
  "guardian_id": "00000000-0000-0000-0000-000000000002",
  "is_primary": true
}
```

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `PATCH /students/{student_id}/guardians/{link_id}`

The only updateable field is `is_primary`. Promoting a link demotes the previous primary link. A no-op returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `DELETE /students/{student_id}/guardians/{link_id}`

Removes the student-guardian association and returns `204 No Content`. The student and guardian records remain.

**Status codes:** `204 No Content`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### Student and guardian audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.student_created` | student | Student creation; includes admission number, name, and status |
| `school.student_updated` | student | Student changes; includes changed field names |
| `school.guardian_created` | guardian | Guardian creation; includes name, relationship, and active flag |
| `school.guardian_updated` | guardian | Guardian changes; includes changed field names |
| `school.student_guardian_linked` | student_guardian | Link creation; includes IDs, primary flag, and demoted link IDs |
| `school.student_guardian_updated` | student_guardian | Primary-guardian changes; includes IDs and demoted link IDs |
| `school.student_guardian_unlinked` | student_guardian | Link removal; includes IDs and whether the link was primary |

Audit records store the acting school administrator, school, changed fields or created identifiers, client IP, and user agent. Student and guardian contact details, dates of birth, and addresses are not copied into audit details.

## Enrollments

All `/enrollments` endpoints require a valid access token and a school-scoped user. Reads are limited to the `school_admin`, `principal`, `teacher`, and `accountant` roles. Student and parent roles receive `403`. Writes require the `school_admin` role. Platform users are denied with `403`, even when they select a school with `X-School-Id`.

Malformed UUIDs return `422`. Enrollments, students, sessions, class arms, and class levels owned by another school return `404`. Sending another school's `X-School-Id` returns `403` and writes a `tenant.access_denied` audit record.

### Enrollment rules

- `student_id`, `session_id`, and `class_arm_id` are required on creation.
- `status` defaults to `active` on creation. Allowed values are `active`, `promoted`, `graduated`, `transferred`, `withdrawn`, and `completed`; status transitions are not restricted.
- `enrolled_on` defaults to the current date. `completed_on` is optional and cannot be before `enrolled_on`.
- `remarks` is optional and limited to 500 characters. Empty remarks become `null`.
- Enrollments require an active student, active academic session, active class arm, and active parent class level. An inactive target returns `409`.
- A student can have only one enrollment per academic session. A duplicate or concurrent conflict returns `409`.
- `student_id` is immutable. Updates can change `session_id`, `class_arm_id`, `status`, `enrolled_on`, `completed_on`, and `remarks`.
- Changing the session or class arm revalidates the active assignment rules. Changing the session also rechecks student/session uniqueness.
- Metadata updates are allowed even after the enrollment's session becomes inactive, provided the session and class arm are not changed.
- Required fields cannot be set to `null`. `completed_on` and `remarks` can be cleared with `null` or an empty string.
- A request that changes nothing returns `200 OK` and writes no audit record.
- Enrollments cannot be deleted.
- Listings sort by session start date descending, then student last name, first name, and enrollment date.
- Capacity limits and enrollment-date containment within the session date range are not enforced.

### `GET /enrollments`

```http
GET /api/v1/enrollments
Authorization: Bearer <school-staff-access-token>
```

Response (`200 OK`):

```json
[
  {
    "id": "00000000-0000-0000-0000-000000000010",
    "student_id": "00000000-0000-0000-0000-000000000001",
    "session_id": "00000000-0000-0000-0000-000000000002",
    "class_arm_id": "00000000-0000-0000-0000-000000000003",
    "status": "active",
    "enrolled_on": "2026-09-01",
    "completed_on": null,
    "remarks": null,
    "student": {
      "id": "00000000-0000-0000-0000-000000000001",
      "admission_number": "ADM-001",
      "first_name": "Zara",
      "last_name": "Bello",
      "status": "active"
    },
    "session": {
      "id": "00000000-0000-0000-0000-000000000002",
      "name": "2026/2027",
      "start_date": "2026-09-01",
      "end_date": "2027-07-31",
      "is_active": true
    },
    "class_arm": {
      "id": "00000000-0000-0000-0000-000000000003",
      "class_level_id": "00000000-0000-0000-0000-000000000004",
      "name": "A",
      "capacity": 30,
      "is_active": true,
      "class_level": {
        "id": "00000000-0000-0000-0000-000000000004",
        "name": "JSS 1",
        "section": "junior_secondary",
        "level_order": 1,
        "is_active": true
      }
    },
    "created_at": "2026-11-13T08:00:00Z",
    "updated_at": "2026-11-13T08:00:00Z"
  }
]
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /enrollments`

```json
{
  "student_id": "00000000-0000-0000-0000-000000000001",
  "session_id": "00000000-0000-0000-0000-000000000002",
  "class_arm_id": "00000000-0000-0000-0000-000000000003",
  "status": "active",
  "enrolled_on": "2026-09-01",
  "completed_on": null,
  "remarks": "New intake"
}
```

Required fields are `student_id`, `session_id`, and `class_arm_id`. `status` defaults to `active`, and `enrolled_on` defaults to the current date. The student, session, and class arm must belong to the school, and the student, session, class arm, and class level must be active. Duplicate student/session enrollments return `409`.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /enrollments/{enrollment_id}`

Returns one school-owned enrollment with nested student, session, class-arm, and class-level summaries.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /enrollments/{enrollment_id}`

Updates any subset of `session_id`, `class_arm_id`, `status`, `enrolled_on`, `completed_on`, and `remarks`. Omitted fields are unchanged. `student_id` is immutable and unknown fields are rejected. Changing the session or class arm revalidates active assignment rules; changing the session rechecks uniqueness. Required fields cannot be set to `null`. A request that changes nothing returns `200 OK` and writes no audit record.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### Enrollment audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.enrollment_created` | enrollment | Enrollment creation; includes student, session, class arm, class level, status, and enrollment date |
| `school.enrollment_updated` | enrollment | Enrollment changes; includes changed field names |

Audit records store the acting school administrator, school, changed fields or created identifiers, client IP, and user agent. Enrollment remarks are not copied into audit details.

## Assessment setup

All `/assessment-components` and `/grading-scales` endpoints require a valid access token and a school-scoped user. Reads are limited to the `school_admin`, `principal`, `teacher`, and `accountant` roles. Writes require the `school_admin` role. Student and parent roles receive `403`. Platform users are denied with `403`, even when they select a school with `X-School-Id`.

Malformed UUIDs return `422`. Components, scales, and bands owned by another school return `404`. Sending another school's `X-School-Id` returns `403` and writes a `tenant.access_denied` audit record. Records cannot be deleted.

### Assessment component rules

- `name` is required, trimmed, and limited to 100 characters.
- `code` is required, trimmed, uppercased, limited to 30 characters, and must match `^[A-Z0-9][A-Z0-9_-]*$`.
- `component_type` is one of `continuous_assessment` or `examination`.
- `max_score` must be greater than `0` and at most `100`, with at most two decimal places.
- `sort_order` defaults to `1` and must be at least `1`.
- `is_active` defaults to `true`.
- Component codes are unique within a school; duplicate or concurrent conflicts return `409`.
- A partial update cannot set a required field to `null`. A no-op update returns `200 OK` and writes no audit record.
- Listings sort by `sort_order`, then `code`, then `name`.

### `GET /assessment-components`

```http
GET /api/v1/assessment-components
Authorization: Bearer <school-staff-access-token>
```

Response (`200 OK`):

```json
[
  {
    "id": "00000000-0000-0000-0000-000000000020",
    "name": "Continuous Assessment",
    "code": "CA",
    "component_type": "continuous_assessment",
    "max_score": "20.00",
    "sort_order": 1,
    "is_active": true,
    "created_at": "2026-11-13T08:00:00Z",
    "updated_at": "2026-11-13T08:00:00Z"
  }
]
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /assessment-components`

```json
{
  "name": "Examination",
  "code": "exam",
  "component_type": "examination",
  "max_score": "80.00",
  "sort_order": 2,
  "is_active": true
}
```

The response is the created component with `code` normalized to `EXAM`.

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /assessment-components/{component_id}`

Returns one school-owned assessment component.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /assessment-components/{component_id}`

Updates any subset of `name`, `code`, `component_type`, `max_score`, `sort_order`, and `is_active`. Omitted fields are unchanged, unknown fields are rejected, and `code` is rechecked for uniqueness when changed.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### Grading scale rules

- `name` is required, trimmed, and limited to 100 characters.
- Scale names are unique within a school using case-insensitive application validation; duplicates return `409`.
- `description` is optional, trimmed, limited to 500 characters, and an empty value becomes `null`.
- `is_default` defaults to `false`. Creating or updating a scale as the default demotes any previous default scale in the same school.
- Setting `is_default` to `false` may leave the school without a default scale.
- A partial update cannot set `name` or `is_default` to `null`. `description` can be cleared with `null`.
- A no-op update returns `200 OK` and writes no audit record.
- Scale responses include nested bands and sort scales by name.

### `GET /grading-scales`

Returns all school grading scales with nested grade bands.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /grading-scales`

```json
{
  "name": "Standard Scale",
  "description": "Default senior-secondary grading scale",
  "is_default": true
}
```

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /grading-scales/{grading_scale_id}`

Returns one school-owned grading scale with its bands.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /grading-scales/{grading_scale_id}`

Updates any subset of `name`, `description`, and `is_default`.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### Grade band rules

- `grade` is required, trimmed, uppercased, and limited to 10 characters.
- `min_score` and `max_score` are required, between `0` and `100`, with at most two decimal places, and `max_score` cannot be less than `min_score`.
- Grade names are unique within their grading scale; duplicates return `409`.
- Score ranges cannot overlap within a scale; touching boundaries also conflict. Overlaps return `409`.
- Bands do not need to cover the full `0`–`100` range.
- `remark` is optional, trimmed, limited to 100 characters, and an empty value becomes `null`.
- `sort_order` defaults to `1` and must be at least `1`.
- Band responses sort by `sort_order`, then descending `min_score`, then `grade`.
- A partial update cannot set `grade`, `min_score`, `max_score`, or `sort_order` to `null`. `remark` can be cleared with `null`.

### `GET /grading-scales/{grading_scale_id}/bands`

Returns the bands for one school-owned grading scale.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `POST /grading-scales/{grading_scale_id}/bands`

```json
{
  "grade": "A",
  "min_score": "70.00",
  "max_score": "100.00",
  "remark": "Excellent",
  "sort_order": 1
}
```

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /grading-scales/{grading_scale_id}/bands/{grade_band_id}`

Returns one band belonging to the selected school-owned grading scale. A missing scale or a band under a different scale returns `404`.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /grading-scales/{grading_scale_id}/bands/{grade_band_id}`

Updates any subset of `grade`, `min_score`, `max_score`, `remark`, and `sort_order`. Grade uniqueness and score-range overlap are rechecked using the effective values.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### Assessment setup audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.assessment_component_created` | assessment_component | Component creation; includes name, code, type, maximum, and order |
| `school.assessment_component_updated` | assessment_component | Component changes; includes changed field names |
| `school.grading_scale_created` | grading_scale | Scale creation; includes name and default flag |
| `school.grading_scale_updated` | grading_scale | Scale changes; includes changed field names |
| `school.grade_band_created` | grade_band | Band creation; includes scale ID, grade, range, and order |
| `school.grade_band_updated` | grade_band | Band changes; includes changed field names |

Audit records store the acting school administrator, school, changed fields or created identifiers, client IP, and user agent. Result score values are not stored in audit details.

## Subject assignments

All `/subject-assignments` endpoints require a valid access token and a school-scoped user. Reads are limited to the `school_admin`, `principal`, `teacher`, and `accountant` roles. Writes require the `school_admin` role. Student and parent roles receive `403`. Platform users are denied with `403`, even when they select a school with `X-School-Id`.

Subject assignments identify the teacher responsible for a subject in a session, class arm, and class level. They are used for teacher result-entry authorization. Class-teacher assignments are not implemented.

### Subject assignment rules

- `session_id`, `class_arm_id`, `subject_id`, and `teacher_id` are required on creation.
- The session, class arm, parent class level, subject, and teacher must belong to the school and be active. Inactive targets return `409`; cross-school or missing targets return `404`.
- The combination of session, class arm, and subject is unique per school. Duplicate or concurrent conflicts return `409`.
- Updates can change only `teacher_id`; the new teacher must belong to the school and be active.
- A request that selects the current teacher returns `200 OK` and writes no audit record.
- School administrators can remove an assignment. Removing it deletes only the assignment row; teacher profiles, classes, subjects, enrolments, recorded scores, and published results remain.
- Listings sort by session start date descending, then class-level order, class-arm name, and subject name.
- Responses include nested session, class-arm, class-level, subject, and teacher summaries.

### `GET /subject-assignments`

```http
GET /api/v1/subject-assignments
Authorization: Bearer <school-staff-access-token>
```

Response (`200 OK`):

```json
[
  {
    "id": "00000000-0000-0000-0000-000000000030",
    "session_id": "00000000-0000-0000-0000-000000000002",
    "class_arm_id": "00000000-0000-0000-0000-000000000003",
    "subject_id": "00000000-0000-0000-0000-000000000005",
    "teacher_id": "00000000-0000-0000-0000-000000000006",
    "session": {
      "id": "00000000-0000-0000-0000-000000000002",
      "name": "2026/2027",
      "start_date": "2026-09-01",
      "end_date": "2027-07-31",
      "is_active": true
    },
    "class_arm": {
      "id": "00000000-0000-0000-0000-000000000003",
      "class_level_id": "00000000-0000-0000-0000-000000000004",
      "name": "A",
      "capacity": 40,
      "is_active": true,
      "class_level": {
        "id": "00000000-0000-0000-0000-000000000004",
        "name": "JSS 1",
        "code": "JSS1",
        "section": "junior_secondary",
        "level_order": 1,
        "is_active": true
      }
    },
    "subject": {
      "id": "00000000-0000-0000-0000-000000000005",
      "name": "Mathematics",
      "code": "MTH",
      "is_active": true
    },
    "teacher": {
      "id": "00000000-0000-0000-0000-000000000006",
      "staff_number": "STF-001",
      "first_name": "Tunde",
      "last_name": "Teacher",
      "email": "tunde@example.com",
      "is_active": true
    },
    "created_at": "2026-11-13T08:00:00Z",
    "updated_at": "2026-11-13T08:00:00Z"
  }
]
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /subject-assignments`

```json
{
  "session_id": "00000000-0000-0000-0000-000000000002",
  "class_arm_id": "00000000-0000-0000-0000-000000000003",
  "subject_id": "00000000-0000-0000-0000-000000000005",
  "teacher_id": "00000000-0000-0000-0000-000000000006"
}
```

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /subject-assignments/{assignment_id}`

Returns one school-owned subject assignment with nested summaries.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /subject-assignments/{assignment_id}`

```json
{
  "teacher_id": "00000000-0000-0000-0000-000000000007"
}
```

`teacher_id` is required and cannot be `null`. Other fields and unknown fields are rejected.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `DELETE /subject-assignments/{assignment_id}`

Removes the selected school-owned assignment. The teacher loses result-entry access for that session, class arm, and subject. Recorded scores and published results remain available to authorized staff.

**Status codes:** `204 No Content`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`.

### Subject assignment audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.subject_assignment_created` | subject_assignment | Assignment creation; includes session, class arm, class level, subject, and teacher IDs |
| `school.subject_assignment_updated` | subject_assignment | Teacher change; includes changed field and new teacher ID |
| `school.subject_assignment_deleted` | subject_assignment | Assignment removal; includes session, class arm, class level, subject, and teacher IDs |

Audit records store the acting school administrator, school, identifiers, client IP, and user agent.

## Results

All `/results` endpoints require a valid access token and a school-scoped user. Reads are limited to the `school_admin`, `principal`, `teacher`, and `accountant` roles. Result writes require `school_admin` or `teacher`; calculation and verification/publishing require `school_admin`; approval requires `principal`. Submission requires `school_admin` or a teacher assigned to the enrollment's session, class arm, and subject. Student and parent roles receive `403`. Platform users are denied with `403`, even when they select a school with `X-School-Id`.

Phase 14 adds explicit result workflow transitions after draft-result calculation. Calculation persists `total_score`, `grade`, `grade_remark`, `subject_position`, and `computed_at`; transitions persist workflow actors and timestamps and append status-history entries.

### Result rules

- `enrollment_id`, `term_id`, and `subject_id` are required on creation.
- The enrollment, term, and subject must belong to the school; cross-school or missing records return `404`.
- The term must belong to the enrollment's academic session; a mismatch returns `409`.
- The subject must be active; an inactive subject returns `409`. Enrollment status and term active state are not checked.
- The combination of enrollment, term, and subject is unique. Duplicate or concurrent conflicts return `409`.
- `scores` is optional on creation and limited to 100 entries. Each entry requires `component_id` and `score`.
- A component can appear only once per request; duplicates return `422`.
- Components must belong to the school; missing or cross-school components return `404`.
- Components must be active, and each score must be between `0` and `100` and cannot exceed the component's `max_score`; invalid component scores return `422`.
- New results start in `draft` status. `entered_by_id` is set to the acting user.
- Initial status history is `None -> draft` with the note `Initial result entry.`
- Teacher writers require an active teacher profile linked to their user account and a matching subject assignment for the enrollment's session, class arm, and subject. Otherwise the request returns `403`.
- School administrators can write results without a subject assignment.
- Updates can change only `scores`; identity fields are immutable and unknown fields are rejected.
- Providing `scores` replaces the full score set: omitted components are deleted, new components are added, and unchanged values remain. An omitted `scores` field is a no-op. `scores: []` clears all scores.
- Only `draft` results can be edited; other statuses return `409`.
- A score update that changes nothing returns `200 OK` and writes no audit record.
- `POST /results/calculate` calculates every result in one class-arm/term/subject group; the term, class arm, and subject must be school-owned, and an empty group returns `404`.
- All results in the calculation group must be `draft`; otherwise the request returns `409`.
- Every draft result in the group must contain exactly one score for every active assessment component. Missing active components return `422`; scores for inactive or unavailable components return `409`.
- A result score above the component's current `max_score` makes calculation return `409`.
- Each total is calculated as `sum(scores) / sum(active component maxima) * 100`, rounded to two decimal places with half-up rounding.
- The school must have a default grading scale with at least one matching grade band; missing setup or unmatched totals return `409`.
- Subject positions use descending `total_score` with competition ranking. Tied totals share a position, and the next distinct total skips ahead (`1, 2, 2, 4`). Name and result ID provide deterministic response ordering for ties.
- Calculated fields are derived snapshots. Creating a result in the same group, changing result scores, changing an active component's `max_score` or active state, changing the default grading scale assignment, or changing bands on the default scale clears the derived fields for affected results.
- Results cannot be deleted.
- Workflow status moves forward only: `draft -> submitted -> verified -> approved -> published`.
- Submission requires a calculated `draft` result; a result without `computed_at` returns `409`.
- Verification requires `submitted`, approval requires `verified`, and publishing requires `approved`; other current statuses return `409`.
- Unauthorized roles receive `403`; a non-assigned teacher cannot submit, and only `principal` can approve.
- Results cannot be edited or recalculated after submission; score updates and group calculation return `409`.
- Transition endpoints accept no body or an optional `{"note": "..."}` object; notes are trimmed, empty notes become `null`, and notes longer than 500 characters return `422`.
- Each transition stores its actor and timestamp, appends `from_status -> to_status` history, and writes an audit record; default notes are used when no note is supplied.
- Listings sort by term start date descending, then subject name, student last name, and first name.
- Result responses include nested enrollment/student/session/class-arm/class-level, term, subject, scores with components, and status history.
- Scores sort by component `sort_order`, `code`, and `name`; status history sorts by creation time and ID.

### `GET /results`

```http
GET /api/v1/results
Authorization: Bearer <school-staff-access-token>
```

Response (`200 OK`):

```json
[
  {
    "id": "00000000-0000-0000-0000-000000000040",
    "enrollment_id": "00000000-0000-0000-0000-000000000010",
    "term_id": "00000000-0000-0000-0000-000000000011",
    "subject_id": "00000000-0000-0000-0000-000000000005",
    "status": "draft",
    "total_score": null,
    "grade": null,
    "grade_remark": null,
    "subject_position": null,
    "computed_at": null,
    "entered_by_id": "00000000-0000-0000-0000-000000000000",
    "submitted_by_id": null,
    "verified_by_id": null,
    "approved_by_id": null,
    "published_by_id": null,
    "submitted_at": null,
    "verified_at": null,
    "approved_at": null,
    "published_at": null,
    "enrollment": {
      "id": "00000000-0000-0000-0000-000000000010",
      "student_id": "00000000-0000-0000-0000-000000000001",
      "session_id": "00000000-0000-0000-0000-000000000002",
      "class_arm_id": "00000000-0000-0000-0000-000000000003",
      "status": "active",
      "enrolled_on": "2026-09-01",
      "student": {
        "id": "00000000-0000-0000-0000-000000000001",
        "admission_number": "ADM-001",
        "first_name": "Zara",
        "last_name": "Bello"
      },
      "session": {
        "id": "00000000-0000-0000-0000-000000000002",
        "name": "2026/2027",
        "start_date": "2026-09-01",
        "end_date": "2027-07-31",
        "is_active": true
      },
      "class_arm": {
        "id": "00000000-0000-0000-0000-000000000003",
        "class_level_id": "00000000-0000-0000-0000-000000000004",
        "name": "A",
        "class_level": {
          "id": "00000000-0000-0000-0000-000000000004",
          "name": "JSS 1",
          "section": "junior_secondary",
          "level_order": 1
        }
      }
    },
    "term": {
      "id": "00000000-0000-0000-0000-000000000011",
      "session_id": "00000000-0000-0000-0000-000000000002",
      "name": "first",
      "start_date": "2026-09-01",
      "end_date": "2026-12-15",
      "is_active": true
    },
    "subject": {
      "id": "00000000-0000-0000-0000-000000000005",
      "name": "Mathematics",
      "code": "MTH",
      "is_active": true
    },
    "scores": [
      {
        "id": "00000000-0000-0000-0000-000000000041",
        "component_id": "00000000-0000-0000-0000-000000000020",
        "score": "12.50",
        "component": {
          "id": "00000000-0000-0000-0000-000000000020",
          "name": "Continuous Assessment",
          "code": "CA",
          "component_type": "continuous_assessment",
          "max_score": "20.00",
          "sort_order": 1,
          "is_active": true
        },
        "created_at": "2026-11-13T08:00:00Z",
        "updated_at": "2026-11-13T08:00:00Z"
      }
    ],
    "status_history": [
      {
        "id": "00000000-0000-0000-0000-000000000042",
        "from_status": null,
        "to_status": "draft",
        "changed_by_id": "00000000-0000-0000-0000-000000000000",
        "note": "Initial result entry.",
        "created_at": "2026-11-13T08:00:00Z"
      }
    ],
    "created_at": "2026-11-13T08:00:00Z",
    "updated_at": "2026-11-13T08:00:00Z"
  }
]
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`.

### `POST /results`

```json
{
  "enrollment_id": "00000000-0000-0000-0000-000000000010",
  "term_id": "00000000-0000-0000-0000-000000000011",
  "subject_id": "00000000-0000-0000-0000-000000000005",
  "scores": [
    {
      "component_id": "00000000-0000-0000-0000-000000000020",
      "score": "12.50"
    },
    {
      "component_id": "00000000-0000-0000-0000-000000000021",
      "score": "50.00"
    }
  ]
}
```

**Status codes:** `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `GET /results/{result_id}`

Returns one school-owned result with nested enrollment, term, subject, scores, and status history.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `422 Unprocessable Entity`.

### `PATCH /results/{result_id}`

```json
{
  "scores": [
    {
      "component_id": "00000000-0000-0000-0000-000000000020",
      "score": "15.00"
    }
  ]
}
```

Providing `scores` replaces the full score set. Omitting `scores` is a no-op; `scores: []` clears scores. Only draft results can be edited.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### `POST /results/calculate`

```json
{
  "term_id": "00000000-0000-0000-0000-000000000011",
  "class_arm_id": "00000000-0000-0000-0000-000000000003",
  "subject_id": "00000000-0000-0000-0000-000000000005"
}
```

Calculates all draft results in the selected class-arm/term/subject group, applies the default grading scale, ranks subject positions, and returns the calculated result profiles ordered by position and student name.

Response (`200 OK`): array of result profiles with populated `total_score`, `grade`, `grade_remark`, `subject_position`, and `computed_at`.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### Result workflow endpoints

| Endpoint | Required current status | Allowed roles | New status |
| --- | --- | --- | --- |
| `POST /results/{result_id}/submit` | `draft` and calculated | `school_admin`, assigned `teacher` | `submitted` |
| `POST /results/{result_id}/verify` | `submitted` | `school_admin` | `verified` |
| `POST /results/{result_id}/approve` | `verified` | `principal` | `approved` |
| `POST /results/{result_id}/publish` | `approved` | `school_admin` | `published` |

Each endpoint returns the updated result profile and accepts either no body or the optional transition note:

```json
{
  "note": "Reviewed and ready for approval."
}
```

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

### Result audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.result_created` | result | Result creation; includes enrollment, student, session, term, subject, class arm, status, component IDs, score count, and derived-field invalidation count |
| `school.result_updated` | result | Score replacement; includes changed field, component IDs, score count, and derived-field invalidation count |
| `school.results_calculated` | result_group | Group calculation; includes term, class arm, subject, grading scale, component IDs, result IDs, calculated count, and computation timestamp |
| `school.result_submitted` | result | Submission; includes from/to status, result/enrollment/term/subject IDs, acting timestamp, and optional note |
| `school.result_verified` | result | Verification; includes from/to status, result/enrollment/term/subject IDs, acting timestamp, and optional note |
| `school.result_approved` | result | Approval; includes from/to status, result/enrollment/term/subject IDs, acting timestamp, and optional note |
| `school.result_published` | result | Publication; includes from/to status, result/enrollment/term/subject IDs, acting timestamp, and optional note |

Audit records store the acting user, school, identifiers or changed field names, client IP, and user agent. Component score values and remarks are not copied into audit details.

## Attendance

All `/attendance` endpoints require a valid access token and a school-scoped user with the `school_admin`, `principal`, `teacher`, or `accountant` role. Reads are available to all four school roles. Writes are limited to `school_admin` or a `teacher` with an active linked teacher profile and a class-teacher assignment matching the enrollment's session and class arm. Platform users receive `403` even with `X-School-Id`, conflicting tenant headers receive `403`, and cross-school record IDs are hidden as `404`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/attendance` | List attendance records with optional filters |
| `GET` | `/attendance/summary` | Aggregate counts and attendance rate for the matching records |
| `GET` | `/attendance/{record_id}` | Read one attendance record |
| `POST` | `/attendance` | Create one enrollment/date attendance record |
| `PATCH` | `/attendance/{record_id}` | Update status and/or notes |

`GET /attendance` and `GET /attendance/summary` accept optional `class_arm_id`, `term_id`, `enrollment_id`, `attendance_date`, `from_date`, and `to_date` query parameters. Records are ordered by date descending, then student last name, first name, and admission number. An invalid date range returns `422`.

Create payload:

```json
{
  "enrollment_id": "9a7f0e5e-6c9b-4d75-a9d0-7cb0b6d0e2a1",
  "term_id": "3d8f2c10-3e15-4a32-8f6a-6b5f4c55d0a9",
  "attendance_date": "2026-09-02",
  "status": "present",
  "notes": "Arrived on time"
}
```

Update payload:

```json
{
  "status": "absent",
  "notes": ""
}
```

Notes are trimmed to 500 characters; blank notes clear the value, and omitted fields stay unchanged. `status` accepts `present`, `absent`, `late`, or `excused`.

Summary response:

```json
{
  "total_records": 4,
  "present": 1,
  "absent": 1,
  "late": 1,
  "excused": 1,
  "attendance_rate": "50.00"
}
```

The attendance rate is the percentage of `present` plus `late` records, rounded to two decimal places.

### Attendance rules

- One record is allowed per enrollment per date; duplicates return `409`.
- The term must belong to the enrollment's academic session; mismatches return `422`.
- The date must be inside the term, not in the future, and inside the enrollment's active date range; otherwise the request returns `422`.
- Only active enrollments can receive new records.
- Unassigned or unlinked teachers and non-writer roles receive `403`.
- Cross-school targets are hidden as `404`.
- `show_attendance` on school settings prints real totals and attendance rate on report cards.

### Attendance audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.attendance_record_created` | attendance_record | Creation; includes enrollment, term, date, and status identifiers |
| `school.attendance_record_updated` | attendance_record | Update; includes enrollment, date, and changed field names only |

Audit details omit notes and student personal details.

**Status codes:** `200 OK`, `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Content`.

## Reports

All `/reports` endpoints require a valid access token and a school-scoped user with the `school_admin`, `principal`, `teacher`, or `accountant` role. Platform users receive `403` even with `X-School-Id`, conflicting tenant headers receive `403`, and cross-school targets are hidden as `404`.

PDFs are rendered in memory, returned as `application/pdf`, and persisted as school-scoped report-history records. Generation responses use `Content-Disposition: attachment` and include `X-Report-Student-Count`, `X-Report-Pass-Mark`, and the effective visibility flags. Stored copies can be listed, previewed inline for printing, or downloaded again through the report-centre endpoints.

### `GET /reports/student`

| Query parameter | Required | Purpose |
| --- | --- | --- |
| `enrollment_id` | yes | Enrollment whose student report card is generated. |
| `term_id` | yes | Term in the enrollment's academic session. |

Returns one school-branded report card with the student's subject rows, component scores, total, grade, remark, configured pass mark, and footer note.

`POST` is not used; generation is a read operation.

### `GET /reports/class`

| Query parameter | Required | Purpose |
| --- | --- | --- |
| `term_id` | yes | Term shared by the class report. |
| `class_arm_id` | yes | Class arm whose enrolled students are included. |

Returns one PDF containing a report card for every enrollment in the class arm and term session, ordered by student last name, first name, and admission number.

### Report centre

Every generated report is saved as a `generated_reports` record in the acting user's school. The history record stores the PDF bytes, report type, target identifiers, filename, student count, effective pass mark, visibility flags, footer note, generator, and timestamp.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/reports/history` | List generated reports with optional filters |
| `GET` | `/reports/{report_id}/preview` | Serve the stored PDF inline for preview and browser printing |
| `GET` | `/reports/{report_id}/download` | Serve the stored PDF as an attachment |

`GET /reports/history` accepts optional `report_type` (`student` or `class`), `term_id`, `class_arm_id`, and `enrollment_id` query parameters. Student reports also store their class arm so both report types can be filtered by class. Results are ordered by `created_at` descending. Malformed enum values or UUIDs return `422`.

Preview and download responses include `X-Report-Id`, `X-Report-Student-Count`, `X-Report-Generated-At`, and the effective visibility flags. Cross-school report IDs are hidden as `404`.

### Report rules

- Every result included in a report must be `published` and have calculated `total_score` and `grade`; otherwise the request returns `409`.
- A student with no results for the selected term returns `409`.
- A class report requires published results for every enrollment in the class arm and term session.
- The term must belong to the enrollment's academic session; mismatches return `409`.
- `result_pass_mark` and `report_card_footer_note` come from effective school settings.
- `show_subject_position` controls the subject position column.
- `show_class_position` controls a derived class position based on the sum of published totals in the class arm and term, using competition ranking.
- `show_attendance` prints real attendance counts and rate from `attendance_records`.
- The issuing school's uploaded logo is embedded in each student sheet; signature and stamp images are not embedded in the PDF.
- Report audit details contain identifiers, counts, and timestamps only; no scores, names, or remarks are copied.

### Report audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.report_generated` | report | Single-student report generation; includes term, enrollment IDs, student count, and timestamp |
| `school.reports_generated` | report_batch | Class report generation; includes term, class arm, enrollment IDs, student count, and timestamp |

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`.

## Fees and payments

All `/fees` and `/payments` endpoints require a valid access token and a school-scoped user with the `school_admin`, `principal`, `teacher`, or `accountant` role. Reads are available to all four school roles. Fee setup, allocation, and student-fee writes require `school_admin`. Payment writes require `school_admin` or `accountant`. Platform users receive `403` even with `X-School-Id`, conflicting tenant headers receive `403`, and cross-school record IDs are hidden as `404`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/fees/categories` | List school fee categories |
| `POST` | `/fees/categories` | Create a fee category |
| `GET` | `/fees/categories/{category_id}` | Read one fee category |
| `PATCH` | `/fees/categories/{category_id}` | Update a fee category |
| `GET` | `/fees/structures` | List fee structures with optional filters |
| `POST` | `/fees/structures` | Create a fee structure |
| `GET` | `/fees/structures/{structure_id}` | Read one fee structure |
| `PATCH` | `/fees/structures/{structure_id}` | Update a fee structure |
| `POST` | `/fees/structures/{structure_id}/allocate` | Create student fees for matching active enrollments |
| `GET` | `/fees/student` | List student fees with optional filters |
| `GET` | `/fees/student/{student_fee_id}` | Read one student fee |
| `POST` | `/fees/student` | Create one student fee |
| `PATCH` | `/fees/student/{student_fee_id}` | Update amount due or status |
| `GET` | `/fees/summary` | Aggregate student-fee counts and totals |
| `GET` | `/payments` | List payments with optional filters |
| `POST` | `/payments` | Record a payment |
| `GET` | `/payments/{payment_id}` | Read one payment |
| `GET` | `/payments/{payment_id}/receipt` | Download the payment receipt as a PDF |

`GET /fees/structures` accepts `session_id`, `term_id`, `class_level_id`, and `category_id` filters. `GET /fees/student` and `GET /fees/summary` accept `enrollment_id`, `fee_structure_id`, `status`, `class_arm_id`, `term_id`, and `session_id` filters. `GET /payments` accepts `student_fee_id`, `enrollment_id`, `method`, `from_date`, and `to_date`; a reversed date range returns `422`.

Category create payload:

```json
{
  "name": "Tuition",
  "code": "tuition",
  "description": "  Main tuition fee  "
}
```

Codes are trimmed and uppercased, names and descriptions are trimmed, and duplicate codes within a school return `409`.

Fee structure create payload:

```json
{
  "session_id": "9a7f0e5e-6c9b-4d75-a9d0-7cb0b6d0e2a1",
  "term_id": "3d8f2c10-3e15-4a32-8f6a-6b5f4c55d0a9",
  "class_level_id": "b2b2c2d4-1234-4a2f-9a2e-4f6f2c7b9f10",
  "category_id": "2f2a5c41-9e2b-4f12-8b73-2f7d0e7a6b10",
  "amount": "250.50",
  "is_mandatory": true,
  "due_date": "2026-10-01",
  "description": "First term tuition"
}
```

Student fee create payload:

```json
{
  "enrollment_id": "0f7c7be2-2e8f-4e3a-9f64-5d7b7a9a2d33",
  "fee_structure_id": "51b1e41c-5a2c-4b6f-8ef4-6e4f0d1537b9",
  "amount_due": "250.50"
}
```

Payment create payload:

```json
{
  "student_fee_id": "7a0a3c4a-3ebf-4f8e-9a76-8b2e99a3ba6d",
  "amount": "100.00",
  "method": "bank_transfer",
  "reference": "TXN-1001",
  "receipt_number": "RCP-1001",
  "paid_on": "2026-10-03",
  "notes": "  Bank transfer  "
}
```

`method` accepts `cash`, `bank_transfer`, `card`, `mobile_money`, `cheque`, and `other`. `status` accepts `pending`, `partial`, `paid`, and `waived`. Balance is computed as `amount_due - amount_paid`, except waived fees always report `0.00`.

Summary response:

```json
{
  "student_fee_count": 2,
  "total_due": "500.00",
  "total_paid": "100.00",
  "total_balance": "400.00",
  "pending": 1,
  "partial": 1,
  "paid": 0,
  "waived": 0
}
```

Receipt responses use `application/pdf`, include `Content-Disposition: attachment`, and expose `X-Receipt-Number` and `X-Payment-Id` headers.

### Fee and payment rules

- Categories are unique by school and uppercase code; duplicates return `409`.
- Fee structures require active session, term, class level, and category; the term must belong to the session and fit inside its dates; the due date must fit inside the term.
- One fee structure is allowed per school, session, term, class level, and category; duplicates return `409`.
- Student fees require an active enrollment whose session and class level match the structure; duplicates return `409`.
- Allocation creates fees for every active enrollment in the structure's class level and session, skipping enrollments that already have that fee.
- Only `pending` and `waived` can be set manually; amount due cannot be lowered below amount paid.
- Payments are positive, cannot use a future date, cannot exceed the outstanding balance, and cannot be recorded against waived fees.
- Payment references and receipt numbers are unique within a school; duplicates return `409`.
- Recording a payment updates `amount_paid` and derives `pending`, `partial`, or `paid` status.

### Fee and payment audit records

| Action | Entity | Purpose |
| --- | --- | --- |
| `school.fee_category_created` | fee_category | Creation; includes category code |
| `school.fee_category_updated` | fee_category | Update; includes changed field names |
| `school.fee_structure_created` | fee_structure | Creation; includes session, term, class-level, and category IDs |
| `school.fee_structure_updated` | fee_structure | Update; includes changed field names |
| `school.fees_allocated` | fee_structure | Allocation; includes created and skipped counts |
| `school.student_fee_created` | student_fee | Creation; includes enrollment and structure IDs |
| `school.student_fee_updated` | student_fee | Update; includes changed field names |
| `school.payment_recorded` | payment | Payment; includes student-fee ID, amount, method, and receipt number |

Audit details omit notes and student personal details.

**Status codes:** `200 OK`, `201 Created`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Content`.

## Dashboard

### `GET /dashboard`

Returns a school-scoped aggregate profile for dashboards and reports. Read access is available to `school_admin`, `principal`, `teacher`, and `accountant`. The `months` query parameter controls the trend window and accepts `1` through `12`; the default is `6`.

Response sections:

- `overview`: student, enrollment, teacher, subject, class-arm, fee, payment, result, and report counts.
- `attendance`: present, absent, late, excused, attendance rate, and monthly trend counts.
- `finance`: fee totals and status counts, collection rate, monthly payment totals, and payment-method totals.
- `results`: pass mark, published-result count, pass rate, result-status counts, grade distribution, and subject/class performance averages.
- `reports`: generated-report totals by type and total students printed.

Dashboard rules:

- Every query is school-scoped through the request tenant context; conflicting tenant headers return `403`.
- No student names, admission numbers, notes, or other personal details are returned.
- Attendance rate and collection rate are two-decimal percentages.
- Trend periods use `YYYY-MM` labels and include empty months in the selected window.
- Pass rates and performance averages use published results with numeric totals only.
- The pass mark comes from school settings and falls back to `40.00`.
- The dashboard is read-only and creates no audit records.

**Status codes:** `200 OK`, `401 Unauthorized`, `403 Forbidden`, `422 Unprocessable Content`.

## Health endpoints

### `GET /health`

Returns application metadata and a current UTC timestamp.

```json
{
  "status": "ok",
  "service": "EduSphere API",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-11-03T08:00:00Z"
}
```

**Status codes:** `200 OK`

### `GET /health/database`

Executes `SELECT 1` through SQLAlchemy to verify database connectivity.

```json
{
  "status": "ok",
  "database": "connected",
  "checked_at": "2026-11-03T08:00:00Z"
}
```

**Status codes:**

- `200 OK` - the database responded.
- `503 Service Unavailable` - the database is unavailable. The response body is `{"detail": "Database is unavailable."}` and does not expose connection details.

## CORS

Approved origins are configured through `CORS_ORIGINS` as a comma-separated list. The default development origins are:

- `http://localhost:5173`
- `http://127.0.0.1:5173`

Credentials are enabled for approved origins. `Authorization`, `Content-Type`, `Accept`, and `X-School-Id` are allowed request headers. Production startup fails when the environment is `production` and a wildcard origin is configured. Production also requires explicit `TRUSTED_HOSTS`, `DEBUG=false`, and PostgreSQL; `DOCS_ENABLED=false` removes `/docs`, `/redoc`, and `/openapi.json` and the root endpoint reports `documentation: "disabled"`.

## Endpoints planned for later phases

No public API endpoints are currently planned for later phases.

## Known Phase 21 limitations

- No frontend login, tenant selector, token refresh, route guard, auth context, platform-admin screen, school-settings screen, academic-calendar screen, class/subject screen, teacher screen, student screen, guardian screen, enrollment screen, assessment-setup screen, result-entry screen, result-approval screen, or report-generation screen is implemented yet.
- No self-registration, invitation, password-reset, email-verification, MFA, rate-limiting, or account-lockout flow exists.
- Failed login attempts are not persisted to audit logs.
- Refresh-token reuse detection does not revoke the entire descendant token family.
- No scheduled job removes expired or revoked refresh-token rows.
- No CSRF-token mechanism exists. The refresh cookie is `HttpOnly` and `SameSite=Lax`, and CORS is restricted to explicit origins.
- Report-centre history is backend-only; there is no frontend filter, preview, print, or download screen yet, and no bulk ZIP download.
- Calculations are school-admin-only and cover one class-arm/term/subject group per request; there is no school-wide or scheduled recalculation job.
- Calculation requires every active component for every result in the group and only accepts draft results.
- Results are read-only after submission; score edits and group recalculation return `409`.
- Teachers can read all school results; result reads are not scoped to their subject assignments.
- Assessment components, grading scales, grade bands, subject assignments, and results cannot be deleted.
- Assessment setup, subject assignment, and result lists have no pagination, search, or filtering.
- No bulk or class-wide result-entry workflow exists; calculation is the only group operation.
- Result workflow has no reject, revert, bulk transition, or notification action; transitions only move forward one step at a time.
- Reports require published results; unpublished results return `409`.
- The issuing school's uploaded logo is embedded in report headers; principal signature and school stamp images are not embedded.
- Attendance has no bulk import, class-roll workflow, absence notification, or per-period tracking; it is one record per enrollment per day.
- Attendance reads are not scoped to a teacher's assigned classes.
- Attendance lists and summaries have no pagination or search beyond the supported filters.
- Fee categories, fee structures, student fees, and payments have no delete endpoints.
- Fee allocation and payment lists have no pagination, search, or bulk import.
- Payments are manual records only; there is no online gateway, bank reconciliation, refund, or reversal workflow.
- Receipts use school text settings only; logo, stamp, and signature images are not embedded.
- Fee summaries aggregate stored amounts and do not provide a general ledger or invoice-numbering workflow.
- Dashboard trends are monthly aggregates without class, subject, term, or custom date-range filters, and the response is not cached.
- Phase 21 introduces no new endpoints; it adds production validation controls and deployment documentation for the existing API surface.
- Waived fees reject payments, and only school administrators can set a fee to `waived` or `pending`.
- Class positions are derived at generation time and are not persisted.
- Result scores are not mapped to specific subjects; any active component can be used with any subject, so calculation treats all active components as required.
- Lowering a component's `max_score` does not rewrite scores; recalculation rejects a group with a score above the current maximum.
- Grade bands do not need to cover the full `0`–`100` range; overlap detection uses inclusive boundaries, and calculation fails when no band covers a total.
- Class-teacher assignments have no management endpoints; attendance authorization uses existing assignments only.
- Student and guardian profiles are returned in full to all permitted staff roles; there is no field-level redaction for contact details, date of birth, or address.
- Parent and student roles cannot read student, guardian, enrollment, assessment, assignment, or result records yet. There is no parent-portal scoping to a guardian's own children.
- Student, guardian, and enrollment records cannot be deleted.
- Student, guardian, and enrollment lists have no pagination, search, or filtering.
- Student photo upload is not implemented; `photo_path` is read-only and returned as `null`.
- Student email addresses, guardian email addresses, and names are not unique.
- Student status transitions are unrestricted; admission dates and dates of birth are not cross-validated.
- Guardians are not linked to user accounts, and no guardian or student invitation flow exists.
- Unlinking a primary guardian does not auto-promote another guardian.
- A guardian's active flag does not remove links or block new links.
- No bulk student or guardian import exists.
- Teacher user accounts cannot be created, invited, reset, or deactivated through the API. The `user_id` field only links an existing same-school teacher account.
- Deactivating a teacher profile does not deactivate the linked user or revoke sessions.
- Teacher email uniqueness is application-enforced; staff-number uniqueness is exact and case-sensitive.
- Sessions, terms, class levels, class arms, subjects, teachers, students, guardians, enrollments, assessment components, grading scales, grade bands, subject assignments, and results have no delete endpoints.
- Sessions, terms, class levels, class arms, subjects, teachers, students, guardians, enrollments, assessment components, grading scales, subject assignments, and results are unpaginated.
- Class-level codes and `level_order` values are not unique. Class-arm names are unique only within their parent level.
- Subject-name uniqueness is enforced by application validation, not a database constraint.
- Deactivating a class level does not cascade to its arms, and class arms can still be created under an inactive level.
- There is no bulk reordering endpoint; class-level and component order are changed one record at a time.
- Enrollment capacity is not enforced, and enrollment dates are not required to fall within the session's date range.
- Enrollment status transitions and completion are not automated.
- Active sessions and active terms are managed independently; the active term is not required to belong to the active session.
- No validation prevents overlapping terms beyond containment within the parent session.
- School settings cover the pass mark, report-card visibility, footer note, and school logo upload. Signature and stamp upload are not implemented.
- Tenant isolation is enforced in application code; PostgreSQL row-level security is not configured.
- Platform users may resolve pending or suspended schools for administration, while school users remain blocked by authentication status checks.
- Platform school listing is unpaginated.
- Platform administration cannot yet edit, deactivate, list, or reset school administrators beyond initial provisioning.
- Schools cannot be deleted.
- Cross-tenant denial auditing covers tenant-context resolution, not query-level bypasses that do not use the guards.
