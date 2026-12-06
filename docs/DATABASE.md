# Database Notes

## Current state (Phase 21 complete)

Phases 13 through 21 add draft-result calculation, result workflow transitions, PDF report generation, report-centre persistence, daily attendance, fee/payment management, school-scoped dashboard aggregation, consolidated integration/security test coverage, and production migration runbooks:

- 30 application tables.
- Initial schema migration `b85174069395_initial_schema.py`.
- Refresh-token migration `0c24dcdcd6ce_add_refresh_tokens.py`.
- Report-history migration `f2e90acbce48_add_report_history.py`.
- No new migration for Phases 17 through 21; `attendance_records`, `fee_categories`, `fee_structures`, `student_fees`, and `payments` are part of the initial schema, the dashboard is a read-only aggregate over existing tables, and Phases 20 and 21 add no schema changes.
- Argon2 password hashes in `users.password_hash`.
- Opaque refresh tokens stored only as SHA-256 hashes.
- Login, tenant-denial, platform-administration, school-settings, academic-calendar, academic-structure, teacher, student, guardian, student-guardian, enrollment, assessment-setup, subject-assignment, result, result-calculation, result-workflow, report-generation, attendance, fee, and payment audit records in `audit_logs`.
- Dashboard reads are aggregate-only and create no audit records.
- Server-resolved tenant context and school-scoped query guards.
- Platform APIs for school provisioning, profile updates, lifecycle transitions, and initial school-administrator creation.
- School settings APIs for reading and updating the pass mark, report-card visibility options, and footer note.
- Academic session and term APIs with date validation, activation workflows, and tenant ownership checks.
- Class-level, class-arm, and subject APIs with reference-data validation and tenant ownership checks.
- Teacher-profile APIs with optional same-school user-account linking, validation, and tenant ownership checks.
- Student, guardian, and student-guardian-link APIs with validation, primary-guardian handling, and tenant ownership checks.
- Enrollment APIs with active-target validation, student/session uniqueness, date handling, and tenant ownership checks.
- Assessment-component, grading-scale, and grade-band APIs with uniqueness, range, overlap, and default-scale handling.
- Subject-assignment APIs with active-target validation and teacher reassignment.
- Draft result APIs with component-score validation, teacher-assignment authorization, and full score replacement.
- Group result-calculation APIs with normalized totals, default-scale grading, and competition-ranked subject positions.
- Result workflow APIs for submission, verification, approval, and publishing with actor/timestamp persistence, status history, and audit records.
- Report APIs that generate student and class PDFs from published results and effective school settings, then save the bytes in tenant-scoped history for list, preview, print, and download workflows.
- Attendance APIs with enrollment/date uniqueness, session/term validation, summaries, and report-card statistics.
- Fee APIs with category/structure validation, enrollment-based allocation, balance derivation, payment validation, and PDF receipts.
- Platform school creation inserts a default `school_settings` row.
- School suspension bulk-revokes active refresh tokens for the school's users.
- SQLite foreign-key enforcement enabled for development and automated tests.
- SQLite migration upgrade/downgrade and PostgreSQL offline DDL generation verified.

No users, roles, schools, or other business records are seeded by the migrations. The `school_admin` and platform roles must be provisioned by the deployment process or test setup. Once a platform user exists, the API can create schools and each school's initial administrator. Schools provisioned outside the platform API may lack a settings row; reads return transient defaults, and the first settings update creates the row. Generated PDFs are stored as BLOB/BYTEA bytes in the tenant-owned `generated_reports` table.

## Supported databases

| Environment | Database | Driver |
| --- | --- | --- |
| Local development / tests | SQLite | Python standard library |
| Staging and production | PostgreSQL | `psycopg` 3 |

The connection is selected with `DATABASE_URL` in `backend/.env`:

```dotenv
# Local
DATABASE_URL=sqlite:///./dev.db

# PostgreSQL
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/edusphere
```

Production startup validation rejects a SQLite URL.

## SQLAlchemy configuration

- Engine and session are defined in `backend/app/database/session.py`.
- `pool_pre_ping=True` detects stale connections.
- SQLite uses `check_same_thread=False` for FastAPI request handling.
- SQLite connections execute `PRAGMA foreign_keys=ON` so foreign keys are actually enforced.
- Sessions are created per request through the `get_db` dependency and always closed.
- `expire_on_commit=False` keeps returned objects usable after commit.
- The declarative base lives in `backend/app/database/base.py`.
- Model registration happens in `backend/app/models/__init__.py`.

## Schema layout

| Domain | Tables |
| --- | --- |
| Platform and identity | `schools`, `school_settings`, `roles`, `users`, `refresh_tokens`, `audit_logs` |
| Academic structure | `academic_sessions`, `academic_terms`, `class_levels`, `class_arms`, `subjects` |
| People | `teachers`, `students`, `guardians`, `student_guardians` |
| Enrollment and assignments | `enrollments`, `subject_assignments`, `class_teacher_assignments` |
| Assessment | `assessment_components`, `grading_scales`, `grade_bands`, `results`, `result_scores`, `result_status_history` |
| Reports | `generated_reports` |
| Attendance | `attendance_records` |
| Finance | `fee_categories`, `fee_structures`, `student_fees`, `payments` |

All primary keys are UUIDs. Mutable domain records include timezone-aware `created_at` and `updated_at` timestamps; append-only audit and status-history records include `created_at`.

## Authentication storage

### `users`

Relevant authentication columns:

- `email` - unique, case-insensitive lookup through `lower(email)`.
- `password_hash` - Argon2 hash; plaintext passwords are never stored.
- `is_active` - inactive users cannot authenticate through login, refresh, or access-token validation.
- `last_login_at` - updated after each successful login.
- `role_id` - required role reference.
- `school_id` - nullable for platform-level users, required for school-scoped users in practice.

Successful logins write an `audit_logs` record with action `auth.login`, the user and school identifiers, the client IP, and the user agent. Denied tenant selection writes action `tenant.access_denied` with the denial reason, requested school, active school, user, client IP, and user agent. Platform school and administrator changes write `platform.*` actions with the acting platform user, target identifiers, changed fields or status values, client IP, and user agent. School settings changes write `school.settings_updated` with the acting school administrator, school, changed field names, client IP, and user agent. Academic-calendar changes write `school.session_*` and `school.term_*` actions with the acting administrator, school, changed fields or deactivated record IDs, client IP, and user agent. Passwords and tokens are never written to audit details.

### `refresh_tokens`

| Column | Purpose |
| --- | --- |
| `id` | UUID primary key. |
| `user_id` | Owner; foreign key to `users.id` with `ON DELETE CASCADE`. |
| `token_hash` | Unique SHA-256 hash of the opaque token. |
| `expires_at` | Absolute expiry timestamp. |
| `revoked_at` | Set when rotated, logged out, or invalidated. |
| `ip_address` | Optional issue address, truncated to 45 characters. |
| `user_agent` | Optional issue user agent, truncated to 500 characters. |
| `created_at`, `updated_at` | Standard timestamps. |

Suspending a school sets `revoked_at` on every active refresh token owned by users assigned to that school. The suspension audit record includes the number of revoked tokens.

Constraints and indexes:

- Unique `token_hash`.
- Check constraint ensuring `expires_at > created_at`.
- Index on `user_id`.
- Composite index on `(user_id, expires_at)`.

Refresh tokens are user-scoped and intentionally do not carry `school_id`; the user's current school and role are loaded when the token is refreshed.

### Token lifecycle

- Login issues one access JWT and one opaque refresh token.
- Refresh rotates the token: the previous row receives `revoked_at`, and a new hashed token row is inserted in the same transaction.
- Logout marks the presented token as revoked.
- Inactive users and suspended-school users are rejected, and their refresh token is revoked where applicable.
- Access JWTs remain stateless. Revoking a refresh token does not invalidate an unexpired access token; protected requests still recheck user and school availability in the database.
- No cleanup job currently deletes expired or revoked tokens.

## School settings

`school_settings` stores one row per school:

| Column | Purpose |
| --- | --- |
| `school_id` | Unique school reference; non-null. |
| `result_pass_mark` | `NUMERIC(5, 2)` between 0 and 100; defaults to `40.00`. |
| `show_class_position` | Boolean; defaults to `true`. |
| `show_subject_position` | Boolean; defaults to `false`. |
| `show_attendance` | Boolean; defaults to `true`. |
| `principal_signature_path` | Optional signature asset path; not client-editable yet. |
| `school_stamp_path` | Optional stamp asset path; not client-editable yet. |
| `report_card_footer_note` | Optional report-card footer text. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints:

- Unique `school_id`, so each school has at most one settings row.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint enforcing `result_pass_mark` between 0 and 100.
- The school foreign key uses `ON DELETE RESTRICT`.

Platform school creation inserts defaults in the same transaction as the school. For schools without a row, settings reads return the model defaults without writing. The first update creates the row. Settings updates are school-admin-only and tenant-scoped; a no-op update writes no audit record.

## Academic calendar

`academic_sessions` and `academic_terms` already exist in the Phase 2 schema and are now managed through the API.

### `academic_sessions`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `name` | Session label, limited to 20 characters and unique per school. |
| `start_date`, `end_date` | Date range with `end_date > start_date`. |
| `is_active` | Activation flag. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, name)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint requiring `end_date > start_date`.
- Partial unique index allowing at most one active session per school.

### `academic_terms`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `session_id` | Parent session. |
| `name` | `first`, `second`, or `third`; unique per session. |
| `start_date`, `end_date` | Date range with `end_date > start_date`. |
| `is_active` | Activation flag. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Composite foreign key `(session_id, school_id)` to `academic_sessions (id, school_id)`.
- Unique `(school_id, session_id, name)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint requiring `end_date > start_date`.
- Partial unique index allowing at most one active term per school.

### Application rules

- Reads are limited to the resolved school.
- Writes require the `school_admin` role.
- New sessions and terms are always inactive.
- Term dates must fall inside the parent session's date range.
- Session date reductions that would exclude an existing term return `409`.
- Activating a session deactivates the school's previous active session before activating the target.
- Activating a term deactivates the school's previous active term before activating the target.
- Session and term rows are never hard-deleted by the API.
- Active-session and active-term selection are independent; the active term is not required to belong to the active session.

## Academic structure

`class_levels`, `class_arms`, and `subjects` already exist in the Phase 2 schema and are now managed through the API.

### `class_levels`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `name` | Class-level name, limited to 50 characters and unique per school. |
| `code` | Optional API-normalized code, limited to 20 characters; not unique. |
| `section` | `junior_secondary` or `senior_secondary`. |
| `level_order` | Positive ordering value; not unique. |
| `is_active` | Reference-data flag; defaults to `true`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, name)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint requiring `level_order >= 1`.

### `class_arms`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `class_level_id` | Parent class level. |
| `name` | Arm name, limited to 50 characters and unique within the parent level. |
| `capacity` | Optional positive capacity. |
| `is_active` | Reference-data flag; defaults to `true`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Composite foreign key `(class_level_id, school_id)` to `class_levels (id, school_id)`.
- Unique `(school_id, class_level_id, name)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint requiring `capacity IS NULL OR capacity > 0`.

### `subjects`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `name` | Subject name, limited to 100 characters. |
| `code` | API-normalized subject code, limited to 20 characters and unique per school. |
| `description` | Optional description, limited to 500 characters. |
| `is_active` | Reference-data flag; defaults to `true`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, code)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint requiring a non-blank trimmed name.

### Application rules

- Reads are limited to the resolved school.
- Writes require the `school_admin` role.
- Codes are trimmed and uppercased by request schemas.
- Subject names are unique per school case-insensitively through application validation; the database does not enforce this rule.
- Class-arm names may repeat across different class levels.
- Class-level deletion, class-arm deletion, and subject deletion are not implemented.
- Deactivating a class level does not cascade to its arms.
- No records in these tables are hard-deleted by the API.
- Subject-assignment and class-teacher-assignment APIs do not exist yet.

## Teachers

`teachers` already exists in the Phase 2 schema and is now managed through the API.

### `teachers`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `user_id` | Optional link to an existing same-school user with the teacher role. |
| `staff_number` | Staff identifier, limited to 50 characters and unique per school. |
| `first_name`, `last_name` | Required names, each limited to 100 characters. |
| `email` | Optional school contact email, limited to 255 characters. |
| `phone` | Optional phone number, limited to 30 characters. |
| `gender` | `male`, `female`, or `other`. |
| `date_of_birth`, `employment_date` | Optional dates. |
| `address` | Optional address, limited to 500 characters. |
| `qualification` | Optional qualification text, limited to 200 characters. |
| `is_active` | Teacher-profile flag; defaults to `true`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, staff_number)`.
- Unique `user_id`; a user account can be linked to at most one teacher profile.
- Unique `(id, school_id)` for composite tenant references.
- Check constraints requiring non-blank trimmed first and last names.
- `user_id` references `users.id` with `ON DELETE SET NULL`.
- Indexes on `school_id` and `user_id`.

### Application rules

- Reads are limited to school staff roles; writes require the `school_admin` role.
- Teacher records are resolved through tenant-scoped queries.
- A linked user must belong to the same school and have the `teacher` role.
- A linked user must not already be linked to another teacher profile.
- Non-null teacher emails are unique per school case-insensitively through application validation; the database does not enforce this rule.
- Staff-number uniqueness is exact and case-sensitive.
- Teacher user accounts are not created, invited, reset, or deactivated by the teacher API.
- Deactivating a teacher profile does not change the linked user's `is_active` state or revoke sessions.
- Teacher deletion is not implemented.
- Teacher contact details, date of birth, address, and qualification are not copied into audit records.

## Students and guardians

`students`, `guardians`, and `student_guardians` already exist in the Phase 2 schema and are now managed through the API.

### `students`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `admission_number` | Student identifier, limited to 50 characters and unique per school. |
| `first_name`, `last_name` | Required names, each limited to 100 characters. |
| `middle_name` | Optional middle name, limited to 100 characters. |
| `gender` | `male`, `female`, or `other`. |
| `date_of_birth` | Optional date. |
| `email` | Optional contact email, limited to 255 characters and not unique. |
| `phone` | Optional phone number, limited to 30 characters. |
| `address` | Optional address, limited to 500 characters. |
| `photo_path` | Reserved for future photo upload; not writable through the API. |
| `admission_date` | Optional date. |
| `status` | `active`, `graduated`, `transferred`, `withdrawn`, or `suspended`; defaults to `active`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, admission_number)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraints requiring non-blank trimmed first and last names.
- Index on `school_id`.

### `guardians`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `first_name`, `last_name` | Required names, each limited to 100 characters. |
| `relationship_type` | Required free-text relationship, limited to 50 characters. |
| `phone` | Optional phone number, limited to 30 characters. |
| `email` | Optional contact email, limited to 255 characters and not unique. |
| `address` | Optional address, limited to 500 characters. |
| `occupation` | Optional occupation, limited to 150 characters. |
| `is_active` | Guardian-profile flag; defaults to `true`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(id, school_id)` for composite tenant references.
- Check constraints requiring non-blank trimmed first and last names.
- Index on `school_id`.

### `student_guardians`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner shared by the student and guardian. |
| `student_id` | Linked student. |
| `guardian_id` | Linked guardian. |
| `is_primary` | Marks the student's primary guardian; defaults to `false`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, student_id, guardian_id)`, preventing duplicate links.
- Partial unique index on `student_id` where `is_primary` is true, allowing at most one primary guardian per student.
- Composite foreign keys to `students (id, school_id)` and `guardians (id, school_id)`.
- Unique `(id, school_id)` for composite tenant references.
- Indexes on `school_id`, `student_id`, and `guardian_id`.

### Application rules

- Reads are limited to school staff roles; writes require the `school_admin` role.
- Student, guardian, and link records are resolved through tenant-scoped queries.
- Admission numbers are unique per school using exact, case-sensitive comparison; the same admission number may exist in another school.
- Student and guardian names and emails are not unique.
- A student admission number is required, trimmed, and limited to 50 characters.
- Optional student and guardian text is trimmed and empty values become `null`.
- Student status defaults to `active`; transitions between statuses are not restricted.
- Student `photo_path` is not client-writable because photo upload is not implemented.
- A student may have multiple guardian links, and a guardian may be linked to multiple students.
- A duplicate student-guardian pair is rejected.
- Promoting a primary guardian demotes the previous primary link before the new primary link is saved.
- Setting `is_primary` to false may leave a student with no primary guardian.
- Unlinking deletes only the association row; it does not delete the student or guardian and does not auto-promote another guardian.
- Guardian active status does not remove or block links.
- Student and guardian contact details, dates of birth, and addresses are not copied into audit records.

## Enrollments

`enrollments` already exists in the Phase 2 schema and is now managed through the API.

### `enrollments`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner shared by the student, session, and class arm. |
| `student_id` | Enrolled student. |
| `session_id` | Academic session. |
| `class_arm_id` | Class arm placement. |
| `status` | `active`, `promoted`, `graduated`, `transferred`, `withdrawn`, or `completed`; defaults to `active`. |
| `enrolled_on` | Required enrollment date; defaults to the current date. |
| `completed_on` | Optional completion date. |
| `remarks` | Optional notes, limited to 500 characters. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, student_id, session_id)`, allowing one enrollment per student per academic session.
- Composite foreign keys to `students (id, school_id)`, `academic_sessions (id, school_id)`, and `class_arms (id, school_id)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint ensuring `completed_on` is null or not before `enrolled_on`.
- Composite index on `(school_id, session_id, class_arm_id)`.
- Indexes on `school_id`, `student_id`, `session_id`, and `class_arm_id`.

### Application rules

- Reads are limited to school staff roles; writes require the `school_admin` role.
- Enrollment records are resolved through tenant-scoped queries.
- The student, session, class arm, and parent class level must belong to the same school and be active when an assignment is created or changed.
- Inactive assignment targets return `409`; cross-school targets return `404`.
- Duplicate student/session enrollments return `409`, and session changes recheck uniqueness.
- `student_id` is immutable after creation.
- `enrolled_on` defaults to the current date. `completed_on` cannot precede the effective `enrolled_on`.
- Status transitions are not restricted, and completion is not automatic.
- Metadata can be changed after the session becomes inactive, but changing the session or class arm requires active targets.
- Enrollment deletion is not implemented.
- Class-arm capacity and enrollment-date containment within the session period are not enforced.
- Enrollment remarks are not copied into audit records.

## Assessment setup and results

The assessment, subject-assignment, and result tables already exist in the Phase 2 schema and are now managed through the API. Phases 12, 13, 14, and 15 do not add or alter columns, constraints, indexes, or migrations.

### `assessment_components`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `name` | Component name, limited to 100 characters. |
| `code` | School-scoped component code, limited to 30 characters. |
| `component_type` | `continuous_assessment` or `examination`. |
| `max_score` | Maximum component score, stored as `NUMERIC(6, 2)`. |
| `sort_order` | Display and score ordering; defaults to `1`. |
| `is_active` | Whether new result scores may use the component; defaults to `true`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, code)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint ensuring `max_score > 0`.
- Check constraint ensuring `sort_order >= 1`.
- The application additionally rejects `max_score > 100`.

### `grading_scales`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `name` | Scale name, limited to 100 characters. |
| `description` | Optional description, limited to 500 characters. |
| `is_default` | Whether this is the school's default scale; defaults to `false`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Unique `(school_id, name)` in the database plus case-insensitive application-level uniqueness.
- Unique `(id, school_id)` for composite tenant references.
- Partial unique index on `school_id` where `is_default` is true, enforcing at most one default scale per school.

### `grade_bands`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `grading_scale_id` | Parent grading scale. |
| `grade` | Grade label, limited to 10 characters. |
| `min_score` | Inclusive lower bound, stored as `NUMERIC(5, 2)`. |
| `max_score` | Inclusive upper bound, stored as `NUMERIC(5, 2)`. |
| `remark` | Optional remark, limited to 100 characters. |
| `sort_order` | Display ordering; defaults to `1`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Composite foreign key to `grading_scales (id, school_id)` with `RESTRICT` deletion.
- Unique `(school_id, grading_scale_id, grade)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint ensuring `min_score >= 0`, `max_score <= 100`, and `min_score <= max_score`.
- Check constraint ensuring `sort_order >= 1`.
- Index on `grading_scale_id`.
- Application validation rejects overlapping ranges, including ranges that only touch at one boundary.

### `subject_assignments`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `session_id` | Academic session. |
| `class_arm_id` | Class arm. |
| `subject_id` | Subject. |
| `teacher_id` | Assigned teacher profile. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Composite foreign keys to sessions, class arms, subjects, and teachers, all including `school_id`.
- Unique `(school_id, session_id, class_arm_id, subject_id)`.
- Unique `(id, school_id)` for composite tenant references.
- Composite index on `(school_id, teacher_id)`.
- Indexes on the session, class arm, subject, and teacher IDs.

### `results`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `enrollment_id` | Student enrollment. |
| `term_id` | Academic term within the enrollment's session. |
| `subject_id` | Subject. |
| `status` | `draft`, `submitted`, `verified`, `approved`, or `published`; created and calculated as `draft`, then moved forward by workflow endpoints. |
| `total_score`, `grade`, `grade_remark`, `subject_position`, `computed_at` | Calculation outputs; set by `POST /results/calculate` and cleared when inputs change on draft results. |
| `entered_by_id` | User who created the result. |
| `submitted_by_id`, `verified_by_id`, `approved_by_id`, `published_by_id` | Workflow actors set by the corresponding Phase 14 transition; remain `null` until each step. |
| `submitted_at`, `verified_at`, `approved_at`, `published_at` | Workflow timestamps set by the corresponding Phase 14 transition; remain `null` until each step. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Composite foreign keys to `enrollments`, `academic_terms`, and `subjects`, all including `school_id`.
- Unique `(school_id, enrollment_id, term_id, subject_id)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint ensuring `total_score` is null or between `0` and `100`.
- Check constraint ensuring `subject_position` is null or at least `1`.
- Composite indexes on `(school_id, term_id, subject_id)` and `(school_id, enrollment_id)`.
- Workflow actor foreign keys to `users.id` use `SET NULL` deletion behavior.

### `result_scores`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `result_id` | Parent result. |
| `component_id` | Assessment component. |
| `score` | Awarded score, stored as `NUMERIC(5, 2)`. |
| `created_at`, `updated_at` | Standard timestamps. |

Constraints and indexes:

- Composite foreign keys to `results (id, school_id)` and `assessment_components (id, school_id)`.
- Unique `(school_id, result_id, component_id)`.
- Unique `(id, school_id)` for composite tenant references.
- Check constraint ensuring `score >= 0` and `score <= 100`.
- Composite index on `(school_id, component_id)`.
- The application additionally enforces `score <= assessment_components.max_score`.

### `result_status_history`

| Column | Purpose |
| --- | --- |
| `school_id` | Tenant owner. |
| `result_id` | Parent result. |
| `from_status` | Previous status; `null` for the initial entry. |
| `to_status` | New status. |
| `changed_by_id` | Acting user; optional. |
| `note` | Optional note, limited to 500 characters. |
| `created_at` | Creation timestamp. |

Constraints and indexes:

- Composite foreign key to `results (id, school_id)`.
- Unique `(id, school_id)` for composite tenant references.
- Composite index on `(school_id, result_id, created_at)`.

### Application rules

- Assessment setup and subject-assignment reads are limited to school staff roles; writes require `school_admin`.
- Result reads are limited to school staff roles; writes require `school_admin` or `teacher`; calculations and verification/publishing require `school_admin`; approval requires `principal`; submission requires `school_admin` or an assigned teacher.
- Teacher result writes require an active linked teacher profile and a matching subject assignment for the enrollment's session, class arm, and subject.
- All assessment, assignment, and result records are resolved through tenant-scoped queries.
- Component codes are normalized to uppercase and unique per school.
- Grading scale names are unique per school using case-insensitive application validation.
- Creating or updating a default grading scale demotes any previous default scale.
- Grade names are unique per scale; score ranges cannot overlap.
- Subject assignments require an active session, class arm, parent class level, subject, and teacher.
- A teacher can be replaced on a subject assignment; a no-op update writes no audit record.
- Results require a term in the enrollment's session and an active subject.
- Enrollment status and term active state are not checked for result entry.
- Result creation sets `status` to `draft`, records `entered_by_id`, and appends an initial status-history row.
- Component scores require an active school-owned component and must not exceed the component's `max_score`.
- Result updates replace the full score set and only apply to draft results.
- Calculation covers one class-arm/term/subject group and only accepts draft results.
- Calculation requires exactly one score per active component on every result in the group.
- Calculation stores `sum(scores) / sum(active component maxima) * 100` as `total_score`, rounded half-up to two decimal places.
- Calculation uses the school's default grading scale, copies the matching band's grade and remark, and ranks subject positions by descending total with competition ranking.
- Workflow transitions move only from `draft` to `submitted` to `verified` to `approved` to `published`; invalid transitions return `409`.
- Submission requires `computed_at` and school-admin or assigned-teacher authorization; verification and publishing require `school_admin`, and approval requires `principal`.
- Each transition writes its actor ID and timestamp, appends a `result_status_history` row, and writes an audit record with from/to status and identifiers.
- Results are read-only after submission; score edits and group recalculation return `409`.
- Creating or changing scores, adding an active component, changing a component's `max_score` or active state, changing the default scale assignment, or changing bands on the default scale clears derived calculation fields on affected draft results.
- Lowering a component's `max_score` does not rewrite existing scores; calculation rejects scores above the current maximum.
- Assessment, assignment, and result deletion is not implemented.
- Score values and grade remarks are not copied into audit records.
- Reports read published results only and require calculated totals and grades.
- Report generation uses effective school settings for pass mark, footer note, and visibility flags.
- Class positions in reports are derived from summed published totals with competition ranking and are not persisted.
- Attendance records are unique per school, enrollment, and date, with composite tenant foreign keys to enrollments and terms.
- Attendance audits store identifiers, dates, statuses, and changed field names only; notes are not copied.
- Generated PDFs are returned in memory and saved as bytes in `generated_reports`.
- Report-history rows are tenant-owned and store target IDs, filename, student count, effective settings values, generator ID, and timestamps.
- Report audit records contain identifiers, counts, and timestamps only.

### Generated report history

`generated_reports` is append-only: generation creates a row, and preview/download reads it without updating it. The table keeps the rendered PDF bytes and metadata needed for filtering and retrieval. Student rows carry both `enrollment_id` and `class_arm_id`; class rows carry only `class_arm_id`. Composite foreign keys bind target IDs to the owning school, and indexes cover the common `(school_id, created_at)`, `(school_id, term_id)`, `(school_id, class_arm_id)`, and `(school_id, enrollment_id)` filters.

### Attendance records

`attendance_records` stores one daily status per enrollment, with `school_id`, `enrollment_id`, `term_id`, `attendance_date`, `status`, `notes`, and `recorded_by_id`. A composite unique key prevents duplicate records for the same school, enrollment, and date. Composite foreign keys bind enrollments and terms to the owning school, and the `(school_id, term_id, attendance_date)` index supports term/date summaries. Application validation additionally enforces term/session alignment, non-future dates, active enrollment status, and enrollment date containment.

## Multi-tenancy

The platform uses a shared database with school-scoped rows:

- Tenant-owned tables include a non-null `school_id`.
- School-owned references use composite foreign keys such as `(student_id, school_id)` to `students (id, school_id)`.
- Referenced tenant tables declare matching `(id, school_id)` unique constraints.
- This prevents a row in School A from referencing a record owned by School B, even if application validation is bypassed.
- Platform-level `users` may have a nullable `school_id`.
- School-scoped roles must have a school assignment; authentication rejects school-role users without one.
- `refresh_tokens` and `audit_logs` are user-linked; they are not business entities and do not participate in composite tenant keys.
- API requests resolve a tenant context from the authenticated user and an optional `X-School-Id` header.
- School users are locked to their own school. Platform users must explicitly select a school for school-scoped work.
- API-level queries must use `scoped_select(...)`, `get_tenant_record(...)`, and `require_tenant_assignment(...)` to enforce tenant ownership.
- PostgreSQL row-level security is not configured; request-level isolation is enforced by application guards plus composite database foreign keys.

## Important constraints and invariants

- One active academic session per school.
- One active academic term per school.
- Unique class-level names per school.
- Unique class-arm names within a class level.
- Unique subject codes per school; subject names are additionally unique per school through application validation.
- Unique staff numbers per school.
- One teacher profile per linked user account.
- Unique non-null teacher emails per school through application validation.
- Unique admission numbers per school.
- Unique assessment component codes per school.
- Grading scale names are unique per school through case-insensitive application validation.
- One default grading scale per school.
- Grade names are unique per grading scale; score bands cannot overlap.
- At most one primary guardian per student.
- Unique student-guardian pair per school.
- One enrollment per student per academic session.
- One subject assignment per session, class arm, and subject.
- One class teacher assignment per session and class arm.
- One result per enrollment, term, and subject.
- One result score per result and assessment component.
- Results can only use terms in the enrollment's academic session, enforced by application validation.
- One attendance record per enrollment per date.
- One student fee record per enrollment and fee structure.
- Unique school-scoped payment references and receipt numbers.
- Unique refresh-token hashes.
- Date checks: session/term end dates must be after start dates; enrollment completion cannot precede enrollment; refresh expiry must follow creation.
- Numeric checks: component maximums and scores are greater than or equal to 0 and at most 100; component maximums are greater than 0; result scores cannot exceed their component maximum; fee amounts are non-negative; payments are positive; paid fees cannot exceed the amount due.
- Portability: enums use value-backed `VARCHAR` plus check constraints rather than PostgreSQL-native enum types.

## Relationship coverage

Relationships are bidirectional where the domain benefits from traversal, including:

- School settings and users.
- Users and refresh tokens.
- Sessions and terms.
- Class levels, arms, subjects, assignments, and enrollments.
- Students, guardians, and guardian links.
- Teachers and their class/subject assignments.
- Enrollment results, attendance, and fees.
- Results, component scores, and status history.
- Fee structures, student fees, and payments.

All relationships use explicit foreign keys to avoid ambiguity in models with multiple school-scoped references.

## Alembic

Alembic is initialized in `backend/alembic/`.

- `alembic/env.py` imports `app.models` so all tables register with `Base.metadata`.
- The database URL is read from application settings at runtime.
- Type comparison is enabled for autogeneration.
- Batch mode is enabled for SQLite migrations.
- The current head is `f2e90acbce48` (`add report history`), which follows `0c24dcdcd6ce` (`add refresh tokens`).

Standard workflow:

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe current
.\.venv\Scripts\alembic.exe check
```

For a schema change:

```powershell
.\.venv\Scripts\alembic.exe revision --autogenerate -m "describe change"
# Review the generated file before applying it.
.\.venv\Scripts\alembic.exe upgrade head
```

Verified across phases, latest in Phase 21:

- No schema migration was required for academic sessions, terms, attendance endpoints, fee endpoints, payment endpoints, dashboard endpoints, Phase 20 test coverage, or Phase 21 deployment configuration.
- SQLite remains at head `f2e90acbce48`.
- `alembic check` reports no pending schema operations.
- PostgreSQL offline DDL generation still succeeds with all 30 application tables, composite foreign keys, partial indexes, the refresh-token table constraints, the school-settings constraints, the academic-calendar constraints, the report-history constraints, and the finance constraints.
- SQLite `PRAGMA foreign_key_check` reports no violations on the migrated development database.

Migration files must be reviewed manually. Schema changes must never be made silently.

## Backup and data safety

- Destructive schema operations require explicit approval and review.
- Production migrations are applied through the deployment process, not during application startup; see `docs/DEPLOYMENT.md` for the backup, upgrade, verification, and rollback runbook.
- Local SQLite files (`*.db`), environment files, and generated SQL artifacts are excluded from version control.
- Schema and authentication tests use isolated in-memory SQLite databases.
- Refresh tokens are credentials: production backups and logs must be protected accordingly. Only hashes are stored in the database.
