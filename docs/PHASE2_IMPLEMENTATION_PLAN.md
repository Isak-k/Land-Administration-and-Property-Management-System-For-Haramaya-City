# Phase 2 Implementation Plan — Authentication, Roles/Permissions, Personnel & Core APIs

Status: **Implemented on `backend/phase-2-auth-core` — 71/71 tests passing; pending project-owner
approval before commit.**
Owner: Developer 1 (backend). Branch: `backend/phase-2-auth-core` (created from Phase 1 backend tip
`a1d4dee`). Paired document: [`docs/API/API_CONTRACT.md`](API/API_CONTRACT.md).

> The Phase 2 code, tests and both docs are complete on the branch. Nothing is committed, pushed,
> merged or turned into a PR without approval.

---

## 1. Decisions already made

| Decision | Choice |
|---|---|
| Authentication | Django auth + DRF `SessionAuthentication` (session cookie). |
| Base commit | `a1d4dee` (Phase 1 backend tip — includes the 4 finalization files not yet in `develop`). |
| New dependencies | **None** (no JWT, no Firebase, no third-party auth, no `django-filter`). |
| Roles | The five canonical codes listed in the contract, seeded as system roles. |
| Data model | The existing 27-entity design is preserved; existing `Person`, `UserAccount`, `Role` are reused — no duplicate models. |
| Applicant registration | Self-registration **and** Registration Officer-assisted; self-registered applicants require Registration Officer review/approval before access (planned — section 8). |
| OpenAPI | Deferred to a later phase — no `drf-spectacular`; the Markdown contract is the source of truth. |
| Person reuse | Reuse the existing `Person` model; `UserAccount.person` is a one-to-one link; no duplicate `Person` records or extra models. Staff-account creation **requires an existing `person_id`** (created beforehand via `POST /api/people/`) and links it (contract sections 7.1, 8). |

---

## 2. Guardrails we will respect

- Preserve the 27-entity model; do not rename/remove entities or relationships.
- Reuse existing `Person`, `UserAccount`, `Role`; no Applicant/Employee subclass trees.
- Do not modify existing migrations unnecessarily — only **add** a new seed migration.
- Authorize on the server for every sensitive endpoint; frontend guards are UX only.
- Never expose password hashes, secrets, session keys, or private documents/URLs.
- Keep the PostGIS test-database limitation documented (see section 7).
- Do not touch frontend source; do not modify shared files (`docker-compose.yml`, `.env.example`,
  root `README.md`) without coordination.

---

## 3. Work breakdown

### Step 0 — Branch
- `backend/phase-2-auth-core` created from `a1d4dee`. ✅ (done)

### Step 1 — Settings / configuration (`config/settings/`)
Files: `base.py`, `development.py`, `production.py`, `test.py`.

- Confirm `REST_FRAMEWORK` uses `SessionAuthentication` and default `IsAuthenticated` (already set).
- Set `CSRF_COOKIE_HTTPONLY = False` **explicitly** (documented as required for the SPA to read the
  CSRF token).
- Keep `CORS_ALLOW_CREDENTIALS = True`; keep `SESSION_COOKIE_HTTPONLY = True`.
- Optionally add a scoped throttle for login (`AnonRateThrottle` on the login view) — pending Q2.
- No new `INSTALLED_APPS` beyond what already exists.

### Step 2 — Canonical role seed (new migration only)
File: `apps/accounts/migrations/0002_seed_system_roles.py`.

- Idempotent `get_or_create` for the five roles with `is_system=True` and the canonical codes.
- Reverse migration is a no-op (do not delete roles that may be referenced).
- No change to existing `0001_initial` migrations.

### Step 3 — Auth layer (`apps/accounts/`)
Files: `permissions.py`, `serializers.py`, `views.py`, `urls.py` (new).

- `permissions.py`
  - `user_role_code(user) -> str | None`.
  - `HasRole(*codes)`, `IsAdministrator`, `IsStaffMember`, `IsOwnerOrStaff`.
- `serializers.py`
  - `RoleSerializer`, `PersonSerializer`, `PersonSelfUpdateSerializer` (contact fields only).
  - `UserProfileSerializer` (the `/me` shape from the contract).
  - `UserAccountListSerializer`, `UserCreateSerializer`, `UserUpdateSerializer`,
    `SetPasswordSerializer`, `PasswordChangeSerializer`, `LoginSerializer`.
  - `UserCreateSerializer` links a new staff account to an **existing** `Person` via a required
    `person_id` (`PrimaryKeyRelatedField`, `source="person"`). It never creates a `Person`. It
    rejects an unknown `person_id` and a `person_id` already linked to another account (`400`),
    in addition to the email/role/password checks. Person creation stays on `POST /api/people/`.
  - `password` is write-only and never serialized out; `role`/`is_staff`/`is_superuser`/`is_active`
    are read-only except through Administrator-only flows.
- `views.py`
  - `CsrfView` (`@ensure_csrf_cookie`, returns `204`).
  - `LoginView` (`authenticate()` → `login()`), `LogoutView`, `MeView`, `PasswordChangeView`.
  - `UserAccountViewSet` (Administrator) with `activate` / `deactivate` / `set-password` actions and
    lockout guards (no self-deactivation, no last-admin deactivation).
  - `PersonViewSet` (staff list/create; self read/update + object-level isolation for applicants).
  - `RoleViewSet` (Administrator, read-only list).
- `urls.py` — router + explicit auth paths; included from `config/urls.py` under `/api/`.
- `admin.py` — register/adjust admin as needed (no new business powers; Administrator still has no
  legal approval rights).

### Step 4 — Reference-data APIs
Files: `apps/common/serializers.py` + `routes`, `apps/applications/serializers.py` + `routes`.
- `Category` and `ApplicationType`: read for any authenticated user; manage for Administrator.
- Hand-written field filters (e.g. `?category_type=`) to avoid a new dependency (pending Q4).

### Step 5 — Cross-cutting concerns
- `apps/common/pagination.py` — `PageNumberPagination` subclass enabling `page_size` (cap 100).
- `apps/common/exceptions.py` — custom DRF exception handler **only if** needed to normalise shapes;
  default DRF `detail` is already compatible with the frontend.
- Filtering/ordering via DRF `SearchFilter` / `OrderingFilter` (no new dependency).
- `apps/audit/services.py` — `log_activity(actor, action, entity, details)` writing `ActivityLog`
  rows (creates only; the model stays add/view-only and immutable).
  - Log: login, logout, failed login (actor null), account create/update/activate/deactivate/role
    change, password change, reference-data create/update.

### Step 6 — Tests (`backend/tests/`)
- `test_auth_api.py` — login success/wrong password/unknown email/inactive account; logout; CSRF
  bootstrap; `/me` anonymous → `401` and authenticated → exact shape; password change + session
  preserved.
- `test_permissions_api.py` — each role vs each endpoint → expected `200`/`403`; unauthenticated →
  `401`.
- `test_object_level_access.py` — applicant A cannot read applicant B's `Person`; staff-only list
  endpoints rejected for applicants.
- `test_account_management_api.py` — create/list/update; cannot deactivate self; cannot deactivate
  last administrator; deactivated user cannot log in.
- `test_validation_api.py` — bad payloads → `400`; attempt to mass-assign `role`/`is_staff`/`is_active`
  rejected.
- `test_api_shapes.py` — pagination envelope and error envelope.
- Extend `tests/helpers.py` with `authenticated_client(user)` and role fixtures.

### Step 7 — Documentation
- `docs/API/API_CONTRACT.md` (this phase's companion; already drafted).
- Post the CSRF/CORS/cookie checklist to Developer 2 (contract section 3).
- `backend/README.md`/root `README.md` changes: **proposed only**, applied after coordination.

### Step 8 — Validation before any commit
- `python manage.py migrate`
- `python manage.py check`
- `python manage.py makemigrations --check --dry-run` (must report no missing migrations)
- `pytest` (report exact passed/failed/skipped/errors)

---

## 4. Files likely added / changed (summary)

| Area | Files | New/Changed |
|---|---|---|
| Settings | `config/settings/base.py` | changed |
| Roles seed | `apps/accounts/migrations/0002_seed_system_roles.py` | new |
| Auth | `apps/accounts/permissions.py`, `serializers.py`, `views.py`, `urls.py` | new |
| URLs | `config/urls.py` | changed (include app routes) |
| Reference data | `apps/common/{serializers,views,urls}.py`, `apps/applications/{serializers,views,urls}.py` | new |
| Cross-cutting | `apps/common/pagination.py`, `apps/common/exceptions.py` (if needed), `apps/audit/services.py` | new |
| Tests | `backend/tests/test_*_api.py`, `backend/tests/helpers.py` | new/changed |
| Docs | `docs/API/API_CONTRACT.md`, this plan | new |

No frontend files are touched. No shared files are modified without coordination.

---

## 5. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Frontend does not send cookies → all calls `401`. | Contract section 3 mandates `credentials: "include"`; flagged as the known Phase-1 gap. |
| CSRF blocks unsafe requests. | Explicit `GET /api/auth/csrf/` bootstrap + `X-CSRFToken` header. |
| Role-code drift vs frontend provisional list. | Backend seeds the exact codes; contract is the source of truth; frontend updates `roles.ts`. |
| Administrator lockout. | Guards: cannot deactivate self or the last active administrator. |
| Over-privileged mass assignment. | Write-only/read-only serializer fields; role changes only via Administrator endpoints. |
| Deviating from the 27-entity model. | No new business entities; only Permission/serializer/URL code and one seed migration. |

---

## 6. Suggested incremental commits (only after approval; not pushed until asked)

1. `Add Phase 2 auth settings and canonical role seed`
2. `Add session authentication and current-user endpoints`
3. `Add account/personnel management APIs with role permissions`
4. `Add category and application-type reference APIs`
5. `Add Phase 2 auth/permission tests and API contract docs`

---

## 7. Known environment limitation (unchanged — precise cause)

The PostGIS test-database prerequisite remains outstanding. This is an **environment** issue, not a
code defect:

- `haramaya_user` has `CREATEDB` but is **not** a superuser, so it cannot run
  `CREATE EXTENSION postgis` on a test database created from `template1`.
- The `postgis` extension is installed in `haramaya_land_db` but **not** in `template1`, so Django's
  test runner cannot create a geospatial test database
  (`django.db.utils.ProgrammingError: permission denied to create extension "postgis"`).
- `haramaya_land_db` cannot be used as a `TEST['TEMPLATE']` source either, because pgAdmin 4 holds
  sessions on it (including two as the `postgres` superuser) and only a superuser may terminate
  those sessions.
- Result: Django cannot create a geospatial test database from `template1`. A
  per-database check of `pg_extension` confirms `postgis` is **absent from
  `template1`** but present in `postgres` and `haramaya_land_db`.

Remediation (needs the `postgres` superuser — one-time DBA action):

1. As `postgres`, run `CREATE EXTENSION IF NOT EXISTS postgis;` **inside the `template1` database**
   (pgAdmin is convenient — it is already connected as `postgres`). New test databases then inherit
   PostGIS and `haramaya_user` never needs superuser rights.
2. Drop the stale database so Django recreates it fresh:
   `DROP DATABASE IF EXISTS test_haramaya_land_db;`.

Interim workaround used for the current validation run (no superuser, no change to `haramaya_land_db`):

- With all sessions on `haramaya_land_db` closed, clone it into the test database
  (`CREATE DATABASE test_haramaya_land_db TEMPLATE haramaya_land_db`); the clone inherits PostGIS.
  `--reuse-db` (already in `pytest.ini`) then reuses it.
- Last full run with this workaround: **71 passed, 0 failed, 0 errors, 0 skipped**.
- This is a stopgap only; fix step 1 above so a fresh test database can be created from `template1`.

Validation that does **not** need the test database already passes:
`manage.py check`, `manage.py makemigrations --check --dry-run` ("No changes detected"), and
`manage.py migrate` (applied `accounts.0002_seed_system_roles`).

---

## 8. Product-owner decisions (2026-12-13)

These resolve the open questions in the API contract (section 11) and are recorded here so the plan
and contract stay in step. Items 1, 2 and 4 change **documentation only**. Item 3 was subsequently
**implemented**: `POST /api/accounts/users/` now requires an existing `person_id` (see below); the
authentication, permissions and five-role behaviour are unchanged, and no models or migrations were
added.

1. **Applicant registration (planned — not in Phase 2).** Support both applicant **self-registration**
   and **Registration Officer-assisted** registration. A self-registered applicant is created
   **inactive** (`is_active = false`, role `APPLICANT`) and receives **no access** until reviewed and
   approved; the **approving authority is the `REGISTRATION_OFFICER`**. Approval is server-enforced
   and written to `ActivityLog`. The intended endpoint and workflow are specified in the API
   contract, section 5.5, and deferred to a later phase.
2. **OpenAPI deferred.** Do not add `drf-spectacular`; keep the Markdown contract (contract
   section 11, item 3). Revisit in a later phase.
3. **Person / account association (implemented).** Reuse the existing `Person` model;
   `UserAccount.person` is a `OneToOneField`. No duplicate `Person` records and no extra models.
   Staff-account creation now takes a **required `person_id`** referencing an existing `Person`
   (created beforehand via `POST /api/people/`) and links it; it never creates a `Person`. An
   unknown `person_id` or one already linked to another account is rejected with `400`. No new
   models or migrations were introduced (contract sections 7.1 and 8).
4. **Documentation in the change set.** Both `docs/API/API_CONTRACT.md` and this plan are part of the
   Phase 2 change set.
