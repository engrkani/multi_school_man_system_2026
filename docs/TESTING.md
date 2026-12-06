# Testing Guide

## Backend tests

Run from `backend/`:

```powershell
.\.venv\Scripts\python -m pytest
```

Current result: **176 passed** (Phase 21).

### Phase 1 and 2 coverage

- `GET /api/v1/health` returns `200` with application metadata.
- `GET /api/v1/health/database` verifies a live SQLAlchemy connection.
- Configured CORS origins receive the `access-control-allow-origin` header.
- Unknown origins do not receive CORS approval.
- Unknown API routes return `404`.
- Production settings reject SQLite, weak/default/placeholder JWT secrets, wildcard CORS origins, debug mode, and wildcard trusted hosts.
- All 29 model tables can be created and populated through the mapped relationships.
- Cross-school enrollment combinations are rejected by composite foreign keys.
- Duplicate student enrollment in one session is rejected.
- Session date ordering, score ranges, and fee paid/due checks are enforced.
- Partial unique indexes enforce one active session, one primary guardian, and one default grading scale.
- SQLite schema tests enable `PRAGMA foreign_keys=ON` and use isolated in-memory databases.

### Phase 3 authentication coverage

- Successful login returns an access token, refresh token, expiry, user profile, and secure refresh cookie.
- Email lookup is case-insensitive.
- Password hashes and raw refresh tokens are not exposed in the response.
- Refresh tokens are stored as SHA-256 hashes, never as plaintext.
- Successful login updates `last_login_at` and writes an `auth.login` audit record.
- Wrong passwords and unknown emails both return the same `401` response.
- Inactive users cannot log in.
- Suspended schools block login, existing access tokens, and refresh.
- `/auth/me` rejects missing, invalid, and expired access tokens with `WWW-Authenticate: Bearer`.
- `/auth/me` returns the authenticated user and current role/school.
- Access-token claims contain the expected user, role, scope, school, and token identifier.
- Refresh rotates and revokes the previous token.
- Reusing a rotated refresh token is rejected.
- Cookie-only refresh works and rotates the browser cookie.
- Unknown and expired refresh tokens are rejected.
- Logout revokes the refresh token, clears the cookie, and is idempotent.
- Deactivated users lose access immediately and cannot refresh.
- Deleting a user cascades refresh-token deletion and invalidates existing access tokens.
- `require_roles(...)` allows an authorized role and rejects another role.

### Phase 4 multi-tenancy coverage

- School users resolve their own school context without a tenant header.
- A matching `X-School-Id` header is accepted for school users.
- A conflicting `X-School-Id` header returns `403` and writes a `tenant.access_denied` audit record.
- Cross-school denial audit rows contain the reason, requested school, active school, user, IP address, and user agent.
- Platform users resolve platform context with no implicit school.
- Platform users can explicitly select an existing school.
- Platform selection of a nonexistent school returns `404` and writes an audit record.
- Malformed and empty `X-School-Id` values return `400`.
- School-scoped users with no assigned school are rejected at login and when using an existing access token.
- `scoped_select(...)` returns only the active school's rows.
- `get_tenant_record(...)` hides cross-tenant records as `404`.
- `require_tenant_assignment(...)` rejects records owned by another school.
- Tenant query helpers refuse platform context without an explicit school selection.
- `/tenant/context` and `/tenant/school` require authentication.
- CORS preflight allows `X-School-Id`.

### Phase 5 platform administration coverage

- Platform endpoints reject unauthenticated requests.
- School-scoped users cannot list, create, read, update, suspend, or provision administrators.
- Platform users can list all schools and filter by status.
- Platform users can read one school and receive `404` for a missing school.
- Malformed school IDs return `400`.
- School creation starts in `pending`, normalizes names, codes, emails, and optional text.
- Created schools write a `platform.school_created` audit record with the acting platform user.
- Duplicate school codes and unknown request fields are rejected.
- School profile updates report changed fields and write `platform.school_updated`.
- No-op profile updates do not write audit records.
- `code` and `status` cannot be changed through the profile update endpoint.
- Pending schools can be activated; invalid repeat transitions return `409`.
- Active schools can be suspended; invalid transitions return `409`.
- Suspension revokes active refresh tokens, blocks existing access tokens, and rejects refresh attempts.
- Reactivation restores login access but does not restore revoked refresh tokens.
- Initial school-administrator creation hashes passwords, assigns the school-admin role, returns no secret, and writes a redacted audit record.
- The newly provisioned administrator can log in and resolve the correct tenant context.
- Initial administrator creation rejects existing administrators, duplicate emails, weak passwords, and missing schools.
- A missing `school_admin` role returns `503` without creating a user.
- School creation inserts a default settings row with a `40.00` pass mark and the expected visibility defaults.

### Phase 6 school settings coverage

- Settings endpoints reject unauthenticated requests.
- Teachers and platform users receive `403` even when a platform user selects a school.
- School administrators can read their own settings.
- A school without a settings row receives transient defaults, and the read does not create a row.
- Default pass mark, class-position, subject-position, attendance, signature, stamp, and footer values are correct.
- School administrators can update the pass mark, visibility flags, and footer note.
- Footer notes are trimmed, and the updated values persist across reads.
- Updates create the settings row for a legacy school.
- Settings changes write a `school.settings_updated` audit record with sorted changed field names.
- A no-op update writes no additional audit record.
- Invalid pass marks, excessive decimal places, explicit nulls, oversized footer notes, and unknown fields return `422`.
- A school administrator cannot read or update another school by sending its `X-School-Id`; both attempts return `403`, are audited, and leave the other school's settings unchanged.
- Settings rows and values remain isolated between schools.

### Phase 7 academic calendar coverage

- Session and term endpoints reject unauthenticated requests.
- Authenticated school-scoped teachers can read sessions and terms.
- Teachers and other non-administrators cannot create, update, or activate sessions and terms.
- Platform users are denied even when they select a school with `X-School-Id`.
- Session listing returns only the active school's sessions in deterministic order.
- Session creation starts inactive, normalizes names, writes an audit record, and rejects client-supplied activation flags.
- Duplicate session names and invalid or equal dates are rejected.
- Session updates validate combined dates, reject nulls, and write changed-field audits.
- No-op session updates write no audit record.
- Session date reductions that would exclude existing terms return `409` without modifying data.
- Session activation deactivates the previous active session and writes the deactivated ID.
- Re-activating an already active session returns `409`.
- Sessions and terms from another school are hidden as `404`; a conflicting tenant header returns `403`.
- Term creation starts inactive, writes an audit record, and allows the same term name in a different session.
- Duplicate terms, dates outside the parent session, invalid ordering, invalid enum names, and activation flags are rejected.
- Term reads require the correct parent session and hide term IDs from other sessions or schools.
- Empty term lists are returned for valid sessions with no terms.
- Term updates enforce session bounds, duplicate names, null rejection, and no-op audit behavior.
- Term activation deactivates the previous active term and writes the deactivated ID.
- Re-activating an already active term returns `409`.

### Phase 8 classes and subjects coverage

- Class-level, class-arm, and subject endpoints reject unauthenticated requests.
- Authenticated school-scoped teachers can read class levels, arms, and subjects.
- Teachers cannot create or update class levels, arms, or subjects.
- Platform users are denied even when they select a school with `X-School-Id`.
- Class-level listings are tenant-filtered and ordered by `level_order`, then name.
- Class-level creation trims names, normalizes codes to uppercase, defaults to active, and writes an audit record.
- Duplicate class-level names return `409`; invalid ordering, sections, and unknown fields return `422`.
- Class-level updates support clearing the optional code, changing the section, and no-op requests without extra audits.
- Class-level null required fields and invalid codes return `422`; duplicate names return `409`.
- Class arms are listed and created within the correct parent level, with trimmed names and positive capacities.
- Duplicate arm names within a level return `409`; the same arm name under another level is allowed.
- Class-arm reads and updates hide arms requested through the wrong parent or another school.
- Class-arm updates can clear capacity, toggle active status, and write changed-field audits.
- No-op arm updates write no audit; duplicate names, null names, and non-positive capacities are rejected.
- Subject listings are tenant-filtered and ordered by `name`, then code; the same code can exist in different schools.
- Subject creation trims names and descriptions, normalizes codes, defaults to active, and writes an audit record.
- Duplicate subject codes and case-insensitive duplicate names return `409`.
- Invalid subject codes, blank names, and unknown fields return `422`.
- Subject updates normalize codes, clear descriptions with an empty string, toggle active status, and write changed-field audits.
- No-op subject updates write no audit; duplicate codes/names, null required fields, and invalid codes are rejected.
- Cross-school class levels, arms, and subjects are hidden as `404`; conflicting tenant headers return `403`.

### Phase 9 teachers coverage

- Teacher endpoints reject unauthenticated requests.
- School administrators, principals, teachers, and accountants can read teacher profiles.
- Student/parent roles are excluded from teacher reads; the parent role receives `403`.
- Teachers and other non-administrators cannot create or update teacher profiles.
- Platform users are denied even when they select a school with `X-School-Id`.
- Teacher listings are tenant-filtered and ordered by last name, first name, then staff number.
- Teacher creation trims names and staff numbers, lowercases emails, clears empty optional text, defaults to active, and writes an audit record without contact details.
- Duplicate staff numbers and case-insensitive duplicate school emails return `409`.
- Blank required fields, invalid gender/email/date values, and unknown fields return `422`.
- The same teacher email may be reused in a different school.
- Teacher creation supports linking an existing same-school user with the teacher role.
- Already-linked users, non-teacher users, and users from another school are rejected.
- Teacher updates normalize values, clear optional fields, toggle active status, and write changed-field audits.
- No-op teacher updates write no audit; duplicate staff/emails, null required fields, and unknown fields are rejected.
- Teacher user links can be cleared and reassigned, with duplicate-link, non-teacher, and cross-school checks reapplied.
- Cross-school teacher records are hidden as `404`; conflicting tenant headers return `403`.

### Phase 10 students and guardians coverage

- Student and guardian endpoints reject unauthenticated requests.
- School administrators, principals, teachers, and accountants can read student, guardian, and link records.
- Student/parent roles are denied student and guardian reads; the parent role receives `403`.
- Non-administrators cannot create, update, link, or unlink student and guardian records.
- Platform users are denied even when they select a school with `X-School-Id`.
- Student and guardian listings are tenant-filtered and deterministically ordered.
- Student creation trims admission numbers and names, lowercases emails, clears empty optional text, defaults status to active, and writes an audit record without contact or date-of-birth details.
- Duplicate admission numbers in one school return `409`; the same admission number is allowed in another school.
- Student emails are not unique; a different student can reuse an existing email.
- Blank required fields, invalid gender/email/date values, client-supplied `school_id` or `photo_path`, and unknown fields return `422`.
- Student updates normalize values, clear optional fields, change status, and write changed-field audits.
- No-op student updates write no audit; duplicate admission numbers, null required fields, and client-supplied `photo_path` are rejected.
- Guardian creation and updates trim names and relationship text, lowercase emails, clear optional text, toggle active status, and write audits without contact details.
- Invalid guardian payloads, null required fields, and unknown fields return `422`.
- Student-guardian links list primary first and include nested guardian profiles.
- Linking a primary guardian demotes the previous primary link and records the replaced link IDs.
- Promoting another link demotes the current primary; no-op primary updates write no audit; clearing the primary flag is allowed.
- Duplicate links return `409`; cross-school or missing students and guardians return `404`.
- Invalid link payloads and malformed UUIDs return `422`.
- Unlinking returns `204`, removes only the association, writes an audit record with the previous primary flag, and leaves the student and guardian intact.
- Cross-school student, guardian, and link records are hidden as `404`; conflicting tenant headers return `403`.

### Phase 11 enrollment coverage

- Enrollment endpoints reject unauthenticated requests.
- School administrators, principals, teachers, and accountants can read enrollments.
- Parent and student roles receive `403`; non-administrators cannot create or update enrollments.
- Platform users are denied even when they select a school with `X-School-Id`.
- Enrollment listings are tenant-filtered and ordered by session start date descending, then student name and enrollment date.
- Enrollment responses include nested student, session, class-arm, and class-level summaries without exposing `school_id`.
- Creation defaults status to active, trims empty remarks, validates assignment targets, and writes an audit record with student, session, class arm, class level, status, and enrollment date but no remarks.
- Inactive students, inactive sessions, inactive class arms, and class arms under inactive class levels return `409`.
- Duplicate student/session enrollments return `409`; cross-school or missing target records return `404`.
- Invalid statuses, missing required fields, malformed UUIDs, client-supplied `school_id`, unknown fields, and completion dates before enrollment return `422`.
- Updates normalize remarks, clear `completed_on` and remarks, and write changed-field audits.
- No-op updates write no audit; required fields cannot be set to `null`; `student_id` is immutable.
- Changing a session or class arm revalidates active assignment rules; changing the session rechecks uniqueness.
- Metadata-only edits remain allowed after a session becomes inactive, while assignment changes to inactive or cross-school targets are rejected.
- Cross-school enrollments are hidden as `404`; conflicting tenant headers return `403`.

### Phase 12 assessment setup and result entry coverage

- Assessment setup, subject-assignment, and result endpoints reject unauthenticated requests.
- School administrators, principals, teachers, and accountants can read assessment components, grading scales, subject assignments, and results.
- Parent and student roles receive `403`; platform users are denied even with `X-School-Id`.
- Non-administrators cannot create or update assessment components, grading scales, or subject assignments.
- Teachers can create and update results only when they have an active linked teacher profile and a matching subject assignment; otherwise writes return `403`.
- Assessment component creation trims names, uppercases codes, stores decimal maximums, and writes an audit record.
- Duplicate component codes return `409`; invalid codes, zero or over-100 maximums, zero sort order, client-supplied `school_id`, and null required fields on update return `422`.
- Component updates support partial changes and no-op detection; cross-school components are hidden as `404`.
- Component listings order by sort order, code, and name.
- Grading scale creation trims names, normalizes blank descriptions to `null`, and demotes the previous default scale.
- Case-insensitive duplicate scale names return `409`; setting `is_default` to false is allowed.
- Grade band creation uppercases grades and validates score ranges; duplicate grades and overlapping ranges return `409`, and inverted ranges return `422`.
- Band updates recheck effective range and overlap rules, support remark clearing, and skip audits for no-op writes.
- Missing bands under a selected scale return `404`; cross-school scales and bands are hidden.
- Subject assignment creation returns nested session, class-arm, class-level, subject, and teacher summaries and writes an audit record.
- Duplicate session/class-arm/subject assignments return `409`.
- Inactive sessions, class arms, class levels, subjects, and teachers return `409`; cross-school or missing targets return `404`.
- Subject assignment updates change only the teacher, reject inactive teachers, and write no audit for a no-op.
- Subject assignment listings are tenant-filtered and ordered by session start date, class-level order, class-arm name, and subject name.
- Subject assignment removal requires school admin and school ownership, deletes only the selected assignment, writes an audit record, revokes score-entry access for that class/subject, preserves other assignments and recorded marks, and is denied for non-admins and cross-school requests.
- Result creation returns nested enrollment/student/session/class-arm/class-level, term, subject, score, and status-history data.
- New results are `draft`, record `entered_by_id`, leave calculation outputs `null`, and append the initial status-history entry and audit record.
- Result creation accepts omitted or empty scores.
- Duplicate enrollment/term/subject results return `409`; terms outside the enrollment's session and inactive subjects return `409`.
- Inactive, missing, cross-school, over-maximum, and duplicate component scores are rejected with `422` or `404` as appropriate.
- Result updates replace the full score set, clear scores with `[]`, treat omitted scores as a no-op, and write audits only when values change.
- Non-draft results cannot be edited and return `409`; `scores: null`, unknown fields, client-supplied `school_id`, and malformed UUIDs return `422`.
- Result listings are tenant-filtered and ordered by term start date descending, subject name, and student name.
- Result reads are available to principals and accountants; parent and student roles receive `403`.
- Conflicting tenant headers return `403`.

### Phase 13 result calculation coverage

- Calculation endpoints reject unauthenticated requests and non-admin school roles with `401` or `403`.
- Platform users receive `403` even with `X-School-Id`; school-admin users receive `403` for conflicting tenant headers.
- Missing or unknown fields, cross-school term/class-arm/subject IDs, and empty calculation groups return `422` or `404` as appropriate.
- School administrators can calculate a class-arm/term/subject group; the response contains all calculated result profiles in subject-position order.
- Calculation persists normalized two-decimal totals, default-scale grades and remarks, competition-ranked subject positions, and computation timestamps.
- A `school.results_calculated` audit row records the group identifiers, scale, components, result IDs, count, and computation timestamp.
- Tied totals receive the same subject position; the next distinct total skips ahead.
- Score changes clear derived fields for the whole group and record the invalidation count in the result audit.
- Default-scale band changes and active-component maximum changes clear derived fields and force recalculation.
- Incomplete groups, non-draft groups, missing active components, missing default scales, unmatched grade bands, and scores above current component maxima return `422` or `409` as appropriate.

### Phase 14 result workflow coverage

- Submission, verification, approval, and publishing endpoints reject unauthenticated requests with `401`.
- Teachers can submit only when they have a matching subject assignment; unassigned teachers, principals, accountants, parents, students, and platform users are denied.
- Verification and publishing are limited to `school_admin`; approval is limited to `principal`.
- Conflicting tenant headers return `403`; cross-school result IDs are hidden as `404`.
- A calculated result moves through `draft -> submitted -> verified -> approved -> published`, storing each actor, timestamp, and status-history entry.
- Optional transition notes are trimmed, stored in history and audit details, and omitted notes use default text; overlong notes and unknown fields return `422`.
- Four workflow audit records are written with from/to status, result identifiers, acting timestamp, and optional note.
- Uncalculated submission, skipped or repeated transitions, score edits after submission, and recalculation after submission return `409`.

### Phase 15 report generation coverage

- Report endpoints reject unauthenticated requests with `401` and parent/platform users with `403`.
- School administrators, principals, teachers, and accountants can generate student reports; conflicting tenant headers return `403`, and cross-school enrollment, term, or class-arm IDs return `404`.
- Student and class reports return `%PDF` bytes with `application/pdf`, attachment disposition, student count, pass mark, and visibility headers.
- Effective school settings control pass mark, footer, subject position, class position, and attendance messaging.
- Class reports include every enrollment in the class arm and term session and write a batch audit record.
- Report generation writes identifier/count-only audit records and does not copy scores or student details.
- Unpublished results, missing results, incomplete class sets, mismatched enrollment sessions, and malformed UUIDs return `409` or `422` as appropriate.

### Phase 16 report centre coverage

- Report-centre history, preview, and download endpoints reject unauthenticated requests with `401` and parent/platform users with `403`.
- Conflicting tenant headers return `403`, and school users cannot preview or download cross-school report IDs.
- Student and class generation persist school-scoped history rows with PDF bytes, target identifiers, student counts, effective settings values, generator ID, and timestamps.
- History listing supports filtering by report type, term, class arm, and enrollment; malformed enums and UUIDs return `422`.
- Preview serves the stored PDF inline for browser printing, and download serves the same bytes as an attachment with report metadata headers.
- Unknown report IDs return `404`; empty filter results return `200` with an empty list.

### Phase 17 attendance coverage

- Attendance list, summary, detail, create, and update endpoints reject unauthenticated requests and unsupported roles.
- School administrators, principals, teachers, and accountants can read attendance; writes are limited to school administrators and teachers.
- Assigned class teachers can create and update attendance; unassigned teachers, unlinked teachers, and accountants receive `403`.
- Duplicate enrollment/date records return `409`, and cross-school record IDs are hidden as `404`.
- Conflicting tenant headers return `403`.
- Dates outside the term, future dates, and terms from another academic session return `422`.
- List filters by class arm, term, enrollment, exact date, and date range; reversed date ranges return `422`.
- Summary returns all four status counts and a two-decimal `present + late` attendance rate.
- Notes are trimmed, blank notes clear the stored value, omitted fields stay unchanged, and no-op patches do not add extra changes.
- Creation and update audits store identifiers, dates, statuses, or changed field names only; notes are not copied.
- Student report cards print real attendance counts and rate when `show_attendance` is enabled.

### Phase 18 fee and payment coverage

- Fee setup, student-fee, payment, and receipt endpoints enforce role-based write access across school staff roles.
- School administrators, principals, teachers, and accountants can read fees and payments; fee writes require school administrators, while payment writes also allow accountants.
- Duplicate category codes, duplicate structures, duplicate student fees, and duplicate payment references or receipt numbers return `409`.
- Fee structures reject inactive targets, mismatched terms, terms outside sessions, and due dates outside terms with `422`.
- Allocation creates student fees for active enrollments in the matching class level and session, then skips existing fees on repeat calls.
- Student fees derive `pending`, `partial`, `paid`, and `waived` status; waived fees report zero balance and reject payments.
- Payments reject future dates and amounts above the outstanding balance, update paid amounts, and produce PDF receipts with metadata headers.
- Fee summaries and list filters aggregate and return the expected school-scoped records.
- Cross-school fee IDs are hidden as `404`, and conflicting tenant headers return `403`.
- Fee, structure, allocation, student-fee, and payment audits store identifiers, counts, amounts, methods, receipt numbers, or changed field names only; notes and student personal details are not copied.

### Phase 19 dashboard coverage

- The dashboard is readable by school administrators, principals, teachers, and accountants, and rejects unauthenticated and platform-role requests.
- Overview counts cover students, enrollments, teachers, subjects, class arms, fees, payments, published results, and generated reports, including active-status filtering.
- Attendance totals, rates, and monthly trends include present, absent, late, and excused records without exposing student details.
- Finance summaries include fee totals, status counts, collection rate, monthly payment trends, and payment-method breakdowns.
- Result summaries use school pass-mark settings, include published results only in pass rates and averages, and report status, grade, subject, and class aggregates.
- Report aggregates count student and class reports and total printed students.
- Trend windows accept `1` through `12` months and reject invalid values with `422`.
- School scoping hides other-school records and conflicting tenant headers return `403`.

### Phase 20 integration and security coverage

- A consolidated suite verifies authentication, role checks, tenant isolation, and validation across representative protected read routes.
- School staff read roles can access the documented academic, result, attendance, fee, report, and dashboard routes; parents and platform users are denied school-scoped staff routes.
- Cross-school tenant headers return `403`, write a `tenant.access_denied` audit record, and hide cross-school record IDs as `404`.
- Platform context selection is verified without a school header, with a valid header, and with an invalid header.
- An end-to-end flow records attendance, creates and calculates a result, completes the submit/verify/approve/publish workflow, generates and retrieves student and class reports, records fees and a payment, and verifies dashboard aggregates.
- Generated reports are persisted to history and retrievable through preview and download responses.
- Payment notes and login credentials are not copied into audit details or exposed through aggregate dashboard responses.
- Extra `school_id` fields in request bodies are rejected with `422` so clients cannot override tenant scope.

### Phase 21 deployment configuration coverage

- Comma-separated `TRUSTED_HOSTS` values parse into an explicit allowlist.
- Production startup rejects wildcard trusted hosts, debug mode, SQLite URLs, wildcard CORS origins, and weak JWT secrets.
- Valid production settings require an explicit host allowlist and can disable API docs.
- Log level and docs visibility are configurable without changing application behavior.
- Production bootstrap refuses local seed credentials and requires an explicit platform administrator password.

The authentication, tenancy, platform, school-settings, academic-calendar, academic-structure, teacher, student, guardian, enrollment, assessment-setup, subject-assignment, result, result-calculation, result-workflow, report-generation, report-centre, attendance, fee, payment, dashboard, Phase 20 integration/security, and Phase 21 deployment configuration tests use an isolated in-memory SQLite database with `PRAGMA foreign_keys=ON`. The older health tests still use `sqlite:///./test.db`, which is git-ignored and does not touch development data.

## Alembic verification

Run from `backend/`:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe check
.\.venv\Scripts\alembic.exe downgrade -1
.\.venv\Scripts\alembic.exe upgrade head
```

`alembic check` must report `No new upgrade operations detected` after the database is at head. Downgrade is destructive, so only run it against local or disposable databases.

PostgreSQL offline DDL verification:

```powershell
$env:DATABASE_URL='postgresql+psycopg://postgres:postgres@localhost:5432/edusphere'
.\.venv\Scripts\python -m alembic upgrade head --sql
```

The generated SQL must contain all 30 application tables, the refresh-token check constraint and cascade foreign key, the report-history check constraints and indexes, the finance constraints and indexes, composite tenant foreign keys, and partial indexes.

## Backend lint and formatting

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
```

## Frontend tests

Run from `frontend/`:

```powershell
npm run test:run
```

Current coverage remains the Phase 1 shell:

- Health-state derivation handles checking, operational, degraded, and offline states.
- The application shell renders the overview.
- The shell displays live foundation status after mocked health responses resolve.

Phase 21 remains backend-only. No login screen, auth provider, protected route, token-refresh behavior, tenant selector, platform-admin screen, school-settings screen, academic-calendar screen, class/subject screen, teacher screen, student screen, guardian screen, enrollment screen, assessment-setup screen, result-entry screen, result-calculation screen, result-approval screen, report-generation screen, report-centre screen, attendance screen, fee screen, payment screen, or dashboard screen exists in the frontend yet.

## Frontend lint and production build

```powershell
npm run lint
npm run build
```

## Manual verification

1. From `backend/`, run `.\.venv\Scripts\alembic.exe upgrade head`.
2. Start the backend on port `8000`.
3. Open `http://localhost:8000/docs`.
4. Confirm the `Authentication`, `Tenant`, `Platform administration`, `School settings`, `Academic calendar`, `Classes and subjects`, `Teachers`, `Students`, `Guardians`, `Enrollments`, `Assessment setup`, `Subject assignments`, `Results`, `Reports`, `Attendance`, and `Health` tags expose their operations.
5. Provision an active platform user with the `platform_super_admin` role and an Argon2 password hash. No registration or seed-user endpoint exists yet.
6. Provision the `school_admin` role before testing initial administrator creation.
7. Log in through Swagger and confirm the response includes the user profile and sets an `edusphere_refresh` cookie scoped to `/api/v1/auth`.
8. Authorize Swagger with the returned access token and call `GET /api/v1/auth/me`.
9. Call refresh and confirm a new access token and rotated refresh token are returned.
10. Deactivate the user or suspend the school directly in the development database, then confirm `/auth/me` and refresh return `403`.
11. Call logout, confirm `204`, the cookie is cleared, and the old refresh token can no longer be used.
12. With a school-user token, call `GET /api/v1/tenant/context` and confirm the assigned school is returned.
13. Send a different school ID in `X-School-Id` and confirm `403` plus a `tenant.access_denied` audit row.
14. With a platform-user token and no `X-School-Id`, confirm platform context with `school: null`.
15. With the same platform token, send a valid `X-School-Id` and confirm the selected school is returned; a nonexistent ID returns `404`.
16. As the platform user, create a school and confirm it starts `pending` with a `platform.school_created` audit row.
17. Activate the school, suspend it, and reactivate it; confirm status transitions and audit rows.
18. Create the initial school administrator, log in as that administrator, and confirm the assigned school context.
19. Confirm school-scoped users receive `403` from every `/platform` operation.
20. As a school administrator, call `GET /api/v1/school/settings` and confirm the default pass mark and visibility settings.
21. Update the pass mark, visibility flags, and footer note; confirm the response, a subsequent read, and the `school.settings_updated` audit row.
22. Confirm a teacher or platform token receives `403`, and that a school administrator using another school's `X-School-Id` receives `403`.
23. As a school administrator, create a session and confirm it starts inactive.
24. Create terms inside the session; confirm an out-of-range date returns `422`.
25. Activate the session and confirm the previous active session becomes inactive.
26. Activate a term and confirm the previous active term becomes inactive.
27. Confirm a teacher can read sessions and terms but cannot write them.
28. Confirm a platform token receives `403`, even with `X-School-Id`.
29. Request another school's session or term and confirm `404`; send its `X-School-Id` and confirm `403`.
30. As a school administrator, create a class level and confirm the code is uppercased and the record starts active.
31. Create class arms under that level, including one with capacity; confirm duplicate arm names within the level return `409`.
32. Update the class level to clear its optional code and deactivate it; confirm the audit record lists changed fields.
33. Create a subject with a lowercase code and description; confirm normalization and the `school.subject_created` audit row.
34. Update the subject to clear the description and deactivate it; confirm changed-field auditing and no-op behavior.
35. Confirm duplicate subject codes and case-insensitive duplicate names return `409`.
36. Confirm a teacher can read class levels, arms, and subjects but cannot write them.
37. Confirm a platform token receives `403` with or without `X-School-Id`, cross-school records return `404`, and a conflicting tenant header returns `403`.
38. As a school administrator, create a teacher and confirm staff-number/name trimming, email lowercasing, optional-text clearing, and active-by-default behavior.
39. Confirm duplicate staff numbers and duplicate school emails return `409`.
40. Link a teacher profile to an existing same-school teacher user; confirm non-teacher, already-linked, and cross-school user IDs are rejected.
41. Update a teacher, clear optional fields, and deactivate the profile; confirm changed-field auditing and no-op behavior.
42. Confirm a teacher, principal, and accountant can read teacher profiles, while a parent receives `403` and non-administrators receive `403` for writes.
43. Confirm a platform token receives `403`, cross-school teacher IDs return `404`, and a conflicting tenant header returns `403`.
44. Confirm deactivating a teacher profile does not deactivate the linked user account or revoke its sessions.
45. As a school administrator, create a student and confirm admission-number/name trimming, email lowercasing, optional-text clearing, and active-by-default status.
46. Confirm duplicate admission numbers return `409`, while the same admission number can be used in another school.
47. Confirm client-supplied `school_id` or `photo_path`, invalid values, and unknown fields return `422`.
48. Update a student, clear optional fields, change status, and confirm changed-field auditing and no-op behavior.
49. Create and update a guardian; confirm normalization, active-flag changes, and audits that omit contact details.
50. Link guardians to a student and confirm the guardian, primary-first ordering, and nested guardian profile.
51. Link or promote a primary guardian and confirm the previous primary link is demoted.
52. Confirm duplicate links return `409`; cross-school or missing students and guardians return `404`.
53. Clear the primary flag and confirm a student may temporarily have no primary guardian.
54. Unlink a guardian and confirm `204`, removal of only the association, and an audit record with the previous primary flag.
55. Confirm a teacher, principal, and accountant can read student and guardian records, while a parent receives `403` and non-administrators receive `403` for writes.
56. Confirm a platform token receives `403`, cross-school student/guardian IDs return `404`, and a conflicting tenant header returns `403`.
57. As a school administrator, create an enrollment and confirm `status` defaults to `active` and `enrolled_on` defaults to today.
58. Confirm inactive students, sessions, class arms, and class levels return `409` for new or reassigned enrollments.
59. Confirm duplicate student/session enrollments return `409`; cross-school or missing targets return `404`.
60. Confirm the enrollment listing is ordered by session start date descending, then student name, and includes nested student, session, class-arm, and class-level summaries.
61. Update an enrollment's status, dates, and remarks; confirm trimming, changed-field auditing, and no-op behavior.
62. Change the class arm and confirm active-target validation; change the session and confirm student/session uniqueness is rechecked.
63. Confirm metadata-only edits are allowed after a session becomes inactive, while changing to an inactive or cross-school target is rejected.
64. Confirm parent and student roles receive `403`, non-administrators receive `403` for writes, and platform users receive `403` even with `X-School-Id`.
65. Confirm null required fields, invalid statuses, completion dates before enrollment, `student_id` changes, unknown fields, malformed UUIDs, and client-supplied `school_id` return `422`.
66. As a school administrator, create an assessment component with a lowercase code; confirm the code is uppercased, the maximum is stored with two decimals, and the audit record is written.
67. Confirm duplicate component codes return `409`, and invalid codes, maximums of `0` or above `100`, and zero sort order return `422`.
68. Create a grading scale as the default and confirm the previous default scale is demoted.
69. Create non-overlapping grade bands with lowercase grades; confirm grades are uppercased and blank remarks become `null`.
70. Confirm duplicate scale names, duplicate grades, and overlapping or touching bands return `409`; confirm inverted ranges return `422`.
71. Update a band to clear its remark and confirm no-op updates write no additional audit row.
72. As a school administrator, create a subject assignment for an active session, class arm, subject, and teacher; confirm nested summaries and the audit record.
73. Confirm inactive sessions, class arms, class levels, subjects, and teachers return `409`; cross-school or missing targets return `404`, and duplicates return `409`.
74. Reassign the subject to another active teacher and confirm the no-op and audit behavior.
75. As a school administrator, create a result with component scores; confirm `draft` status, `entered_by_id`, `null` calculation fields, nested data, initial status history, and the `school.result_created` audit row.
76. Confirm duplicate enrollment/term/subject results and terms outside the enrollment's session return `409`; inactive subjects return `409`.
77. Confirm inactive components, scores above a component maximum, duplicate component IDs, and scores above `100` return `422`; missing or cross-school components return `404`.
78. Log in as a teacher with a matching subject assignment and create or update a result; confirm success. Confirm an unlinked teacher, an inactive teacher profile, or a teacher without a matching assignment receives `403`.
79. Update a result with the full score set and confirm omitted components are removed; confirm `scores: []` clears scores and an omitted `scores` field is a no-op.
80. Confirm non-draft results cannot be edited and return `409`; confirm parent/student roles receive `403`, non-administrators cannot write assessment setup or assignments, and platform users receive `403` even with `X-School-Id`.
81. Confirm unknown fields, client-supplied `school_id`, malformed UUIDs, null required fields, and invalid decimal values return `422`; confirm cross-school records are hidden as `404` and conflicting tenant headers return `403`.
82. As a school administrator, create draft results with every active component score in one class arm, term, and subject, then call `POST /api/v1/results/calculate`; confirm totals, grades, remarks, subject positions, computation timestamps, and the `school.results_calculated` audit row.
83. Confirm calculation is denied to teachers, principals, accountants, parents, students, and platform users, and that cross-school or empty groups return `404`.
84. Confirm incomplete groups, non-draft results, missing default scales, missing grade coverage, and scores above current component maxima return the documented `409` or `422` response.
85. Change a score, add another result to the same group, change a default-scale band, or change an active component maximum; confirm derived calculation fields are cleared until the group is calculated again.
86. Confirm tied totals share a subject position and the next distinct total skips ahead.
87. Submit a calculated draft result as a school administrator or assigned teacher; confirm `submitted` status, actor/timestamp, status history, and `school.result_submitted` audit.
88. Verify as a school administrator, approve as a principal, and publish as a school administrator; confirm each actor/timestamp, status-history entry, and audit record.
89. Confirm unauthorized roles receive `403`, conflicting tenant headers receive `403`, and cross-school result IDs receive `404`.
90. Confirm uncalculated submission, skipped/repeated transitions, score edits after submission, and recalculation after submission return `409`; confirm optional notes are trimmed and overlong notes return `422`.
91. Publish results, configure report-card settings, and call `GET /api/v1/reports/student`; confirm PDF bytes, headers, pass mark, footer, and the `school.report_generated` audit row.
92. Call `GET /api/v1/reports/class`; confirm every class enrollment is included and the `school.reports_generated` audit row has the expected count.
93. Confirm parent/platform roles receive `403`, conflicting headers receive `403`, and cross-school IDs receive `404`.
94. Confirm unpublished, missing, incomplete, mismatched-session, and malformed report requests return `409` or `422`.
95. As a school administrator, create attendance for an active enrollment inside the term; confirm the nested student, term, and recorder summaries and the `school.attendance_record_created` audit row.
96. Confirm duplicate dates, out-of-term dates, future dates, and mismatched-session terms return `409` or `422`; confirm cross-school record IDs return `404` and conflicting tenant headers return `403`.
97. Log in as an assigned class teacher, create and patch a record, then confirm an unassigned teacher, unlinked teacher, and accountant receive `403`; call the summary endpoint and regenerate a student report to confirm real attendance statistics.

The health UI can still be verified independently by starting both servers and watching the operational/degraded/offline states.

## Security checks so far

- Argon2 password hashing with automatic rehash on successful login.
- Unknown-email login performs a dummy password verification to reduce timing differences.
- Unknown emails and wrong passwords return the same error.
- Access JWTs validate signature, algorithm, issuer, audience, expiry, not-before time, subject, token type, and required claims.
- Access tokens are reloaded against the database, so role claims cannot bypass deactivation or suspension.
- Refresh tokens are opaque, random, hashed at rest, rotated, and revocable.
- Refresh cookie is `HttpOnly`, `SameSite=Lax`, path-scoped, and `Secure` in production.
- CORS allows credentials only for explicit origins.
- Role dependency foundation rejects unauthorized roles.
- Login audit records contain no passwords, raw tokens, or token hashes.
- Health responses contain no connection strings or credentials.
- Production settings validation rejects SQLite, weak/default JWT secrets, and wildcard CORS.
- Composite tenant foreign keys reject cross-school database references.
- School users are locked to their assigned school; conflicting tenant headers are denied and audited.
- Platform users receive no implicit school access and must explicitly select a school.
- Cross-tenant record lookups are hidden behind `404` responses.
- Tenant denial audit records contain no passwords, raw tokens, or token hashes.
- Platform endpoints require platform role scope and reject school-scoped users.
- Platform school creation normalizes codes and email addresses and enforces uniqueness.
- School suspension revokes active refresh tokens and immediately blocks existing access tokens.
- Initial administrator passwords are Argon2-hashed, length-checked, and excluded from responses and audits.
- Platform audit records capture the acting user, target school, changed fields or status transition, client IP, and user agent.
- School settings are readable and writable only by school administrators within the resolved school context.
- Settings payloads reject unknown fields, out-of-range pass marks, explicit nulls, and oversized footer notes.
- Settings changes are audited with changed field names but no secrets or file paths supplied by clients.
- Platform school provisioning creates settings defaults transactionally with the school.
- Academic-calendar reads require a school-scoped user; platform selection does not grant access.
- Session and term writes require the `school_admin` role.
- Session and term IDs are resolved through tenant-scoped queries; cross-school and wrong-parent lookups are hidden.
- Date invariants are enforced in Pydantic and service logic, including term containment within the parent session.
- Activation workflows deactivate previous active records before activating the target and rely on partial unique indexes.
- Academic-calendar audit records include the acting administrator, school, changed fields or deactivated IDs, client IP, and user agent.
- Academic-structure reads require a school-scoped user; platform selection does not grant access.
- Class-level, class-arm, and subject writes require the `school_admin` role.
- Class levels, arms, and subjects are resolved through tenant-scoped queries; cross-school and wrong-parent lookups are hidden.
- Class-arm parent ownership is rechecked, and subject duplicate names use case-insensitive school-scoped validation.
- Academic-structure payloads reject unknown fields, null required fields, invalid codes, and out-of-range ordering/capacity values.
- Academic-structure audit records include the acting administrator, school, changed fields or created identifiers, client IP, and user agent.
- Teacher reads are limited to school administrator, principal, teacher, and accountant roles; student and parent roles are denied.
- Teacher writes require the `school_admin` role, and tenant-scoped reads hide other schools' records.
- Teacher user links are restricted to existing users in the same school with the teacher role and one teacher profile per user.
- Teacher payloads reject unknown fields, null required fields, invalid gender/email/date values, and duplicate staff numbers/emails.
- Teacher audit records omit contact details, date of birth, address, and qualification.
- Deactivating a teacher profile intentionally does not deactivate the linked user account.
- Student and guardian reads are limited to school administrator, principal, teacher, and accountant roles; student and parent roles are denied.
- Student and guardian writes require the `school_admin` role, and tenant-scoped reads hide other schools' records.
- Student admission numbers are unique per school using exact comparison; cross-school reuse is allowed.
- Student and guardian payloads reject unknown fields, client-supplied `school_id`, client-supplied `photo_path`, null required fields, and invalid gender/email/date values.
- Student and guardian audit records omit contact details, dates of birth, and addresses.
- Guardian links use composite tenant foreign keys and reject cross-school student or guardian IDs.
- Duplicate student-guardian links are prevented by a database constraint.
- A partial unique index and service-level demotion enforce at most one primary guardian per student.
- Unlinking removes only the association and writes an audit record without deleting either person record.
- Assessment setup and subject-assignment reads are limited to school staff; writes require `school_admin`, and tenant-scoped reads hide other schools' records.
- Assessment component codes are normalized, validated, and unique per school; maximum scores, sort orders, and null-update rules are enforced.
- Grading-scale names use case-insensitive application uniqueness, and a partial unique index plus service demotion enforce one default scale per school.
- Grade bands enforce score bounds and non-overlap within their scale, including touching boundaries.
- Subject assignments require active same-school targets and enforce one assignment per session, class arm, and subject.
- Result reads are limited to school staff; teacher result writes require an active linked teacher profile and a matching subject assignment.
- Result creation enforces term/session consistency, active subjects, unique result keys, active components, and component maximums.
- Result updates replace scores atomically, reject non-draft edits, and avoid audit writes for no-op changes.
- Result calculations are school-admin-only, tenant-scoped, validated against active components and the default grading scale, and audited without copying score values.
- Derived calculation fields are cleared whenever dependent scores, components, or default grading setup change.
- Result and assessment audit records omit score values and retain only identifiers, counts, or changed field names.
- Parent and student roles are denied assessment, assignment, and result access.
- Report history is school-scoped, append-only, filterable, and serves stored PDF bytes inline or as attachments without changing the saved report.
- Attendance reads are limited to school staff; writes require a school administrator or an active linked teacher with a matching class-teacher assignment.
- Attendance creation enforces one record per enrollment per date, term/session alignment, active enrollment status, and non-future in-term dates.
- Attendance updates are audited by changed field names only, and notes are never copied into audits.
- Attendance summaries and report cards use the same present, absent, late, excused, and rate calculations.

## Known test gaps

- No frontend authentication tests because the frontend auth flow is not implemented.
- No rate-limit, brute-force lockout, MFA, password-reset, email-verification, or failed-login audit tests.
- No refresh-token-family/descendant revocation test beyond single-token reuse rejection.
- No scheduled refresh-token cleanup test.
- No live PostgreSQL migration execution test; offline DDL generation is tested.
- No browser end-to-end authentication or tenant-selection test.
- Fee, payment, and dashboard cross-tenant coverage focuses on the main read/write paths and response aggregates rather than every possible filter combination.
- No class/subject/teacher/student/guardian/enrollment/assessment/result delete, pagination, search, bulk reorder, or concurrent-write tests because those features are not implemented; subject assignment removal is covered.
- No enrollment capacity, enrollment-date containment, filtered listing, or concurrent duplicate-enrollment tests because those rules are not implemented beyond the unique constraint.
- Subject-name, teacher-email, and grading-scale-name uniqueness are application-enforced and are not covered by database-constraint tests.
- No reject, revert, bulk transition, workflow notification, bulk result-entry, or component-to-subject mapping tests because those features are not implemented.
- No bulk report ZIP download or frontend report-centre filter/preview/print/download tests because those features are not implemented.
- Logo embedding is covered for individual, class, and student-portal report PDFs, including issuing-school resolution and the no-logo fallback; signature and stamp images have no embedding tests.
- No bulk attendance import, class-roll, absence-notification, per-period, or concurrent duplicate-attendance tests because those features are not implemented.
- Calculation rejects existing scores above a lowered component maximum, but no separate test verifies score rewriting because scores are not automatically changed.
- No assignment-scoped teacher read test exists; teachers can read all school results.
- Grade-band coverage is not required to span `0`–`100`; calculation-failure coverage is tested instead of setup-time completeness validation.
- No teacher account provisioning, invitation, password reset, or profile-to-user deactivation test because those features are not implemented.
- No field-level teacher, student, or guardian PII redaction test because all permitted staff roles receive the full profile.
- No student photo-upload test because upload is not implemented.
- No student/guardian email uniqueness, status-transition, admission-date, or date-of-birth validation tests because those rules are not implemented.
- No parent-portal test for restricting guardians to their own children because parent access is not implemented.
- No guardian-link concurrency test for simultaneous primary-guardian promotion beyond the partial unique index.
- No PostgreSQL row-level security test; tenant isolation remains application-enforced.
- No concurrent-request or load test for tenant context resolution or simultaneous activation.
- No platform school-admin management tests beyond initial provisioning.
- Logo upload, validation, replacement, preview, audit, and cross-school isolation are covered; signature upload, stamp upload, school deletion, and pagination are not implemented and have no tests.
- No dashboard export, caching, custom date-range, class/subject filter, or frontend chart tests because those features are not implemented.
- No live PostgreSQL, browser end-to-end, load, concurrency, rate-limit, or MFA tests; Phase 21 verifies representative backend flows in isolated SQLite only.
- Production bootstrap and docs-disable behavior are documented and configuration-tested, but are not executed against a live deployment.
- No frontend school-settings, platform-administration, academic-calendar, class/subject, teacher, student, guardian, enrollment, assessment-setup, result-entry, result-calculation, result-approval, report-generation, attendance, fee, payment, or dashboard tests because those screens are not implemented.
- No session/term deletion, deactivation, overlap, or active-session/active-term consistency tests because those features are not implemented.
