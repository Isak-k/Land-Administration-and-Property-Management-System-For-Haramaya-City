# API Contract — Haramaya City Land Administration and Property Management System

Status: **DRAFT for review — implemented on the `backend/phase-2-auth-core` branch; pending project-owner approval.**
Owner: Developer 1 (backend). Consumers: Developer 2 (React + TypeScript + Vite frontend).
Branch: `backend/phase-2-auth-core`. This document is the agreed integration contract for Phase 2
(authentication, roles/permissions, personnel, and the first stable core APIs).

> Do not build frontend code against this document until the project owner approves it. Any change
> to a path, field name, role code, or status code must be re-coordinated before merge.

---

## 1. Scope

Phase 2 delivers:

- Session-cookie authentication (Django auth + DRF `SessionAuthentication`).
- Server-enforced role-based authorization for the five approved roles.
- Applicant object-level data isolation.
- Personnel/account, Person, Role, Category and ApplicationType APIs.
- Consistent pagination, filtering, ordering and error shapes.

Out of scope (unchanged from the proposal): Firebase, JWT, payment, public certificate verification,
AI, ads, and any third-party authentication service. The Central Land Administration Server
integration remains an isolated boundary (Phase later).

---

## 2. Canonical role codes

The backend is the source of truth. These codes are seeded as system `Role` rows
(`Role.code`, `Role.is_system = True`) and **match** the frontend's provisional vocabulary in
`frontend/src/types/roles.ts`.

| Role code | Display name |
|---|---|
| `ADMINISTRATOR` | Administrator |
| `MANAGER` | Manager |
| `REGISTRATION_OFFICER` | Registration Officer |
| `CADASTRAL_SURVEYOR` | Cadastral Surveyor |
| `APPLICANT` | Applicant |

Notes:
- Codes are immutable identifiers; display names are data and may be localised later.
- There is no role inheritance hierarchy. `UserAccount` has a single `role` FK.
- `is_superuser` is reserved for Django administration only and does **not** grant legal
  application approval powers.
- **Developer note (role-protected endpoints).** `is_superuser` also does **not** bypass RBAC:
  the API authorizes from `UserAccount.role` alone. A superuser must *additionally* hold the
  `ADMINISTRATOR` role to reach role-protected application endpoints (and any other role-gated
  endpoint), or the server fail-closes with `403`. `createsuperuser` leaves `role` null, so assign
  the role explicitly (for example, in the Django shell) before expecting access. This is
  intentional: there is no implicit superuser permission bypass.

---

## 3. Transport, cookies and CSRF (read this before wiring the client)

### 3.1 Authentication model

- Session cookie authentication. On successful login the server sets the `sessionid` cookie
  (`HttpOnly`, `SameSite=Lax`, `Secure` in production).
- There is **no** token in the response body and **no** token in `localStorage`.
- Every protected request must carry the `sessionid` cookie.

### 3.2 Mandatory frontend requirements

1. **Send credentials on every request.**
   `fetch`: `credentials: "include"`. Axios: `withCredentials: true`.
   The current `frontend/src/lib/api/client.ts` does **not** set this yet — it must be updated, or
   session cookies will not be sent cross-origin and every protected call returns `401`.

2. **Bootstrap and send CSRF on unsafe methods.**
   - Before the first `POST/PUT/PATCH/DELETE`, call `GET /api/auth/csrf/` to ensure the `csrftoken`
     cookie is present.
   - Send the token on unsafe requests as header `X-CSRFToken: <csrftoken value>`
     (Django default header name).
   - The `csrf` cookie must be readable by JavaScript: the backend sets
     `CSRF_COOKIE_HTTPONLY = False` explicitly in `config/settings/base.py` (the session cookie
     stays `HttpOnly`).

3. **Use a consistent host.** `localhost` and `127.0.0.1` are different sites for cookie purposes.
   Pick one and use it for both the Vite dev server and the API base URL, otherwise the
   `SameSite=Lax` session cookie will not be sent.

4. **Handle `401` globally.** On `401`, clear the session state and route to `/login`.

5. **Do not trust the frontend for authorization.** Frontend route guards are UX only; the backend
   enforces every permission.

### 3.3 Backend CORS / CSRF configuration (present and verified)

- `CORS_ALLOW_CREDENTIALS = True`.
- `CORS_ALLOWED_ORIGINS` must include the frontend origin (defaults: `http://localhost:5173`,
  `http://127.0.0.1:5173`).
- `CSRF_TRUSTED_ORIGINS` must include the frontend origin (same defaults).
- If Playwright preview (`127.0.0.1:4173`) is ever used against the backend, add that origin too.

---

## 4. Conventions

- Base path: `/api/`.
- JSON request/response bodies; trailing slash required on all paths.
- Dates/times: ISO 8601 UTC.
- IDs: integers (BigAutoField).
- Standard error bodies:
  - General error: `{ "detail": "Human-readable message." }`
  - Validation error: `{ "field_name": ["message", ...], ... }` (HTTP `400`).
  - The frontend already tolerates `detail | message | error`; the backend will emit `detail`.
- Pagination envelope (page-number):
  ```json
  { "count": 123, "next": "…?page=2", "previous": null, "results": [ … ] }
  ```
  Query params: `page` (default 1), `page_size` (optional, capped at 100; default 25).
- Filtering/ordering: `?search=<text>` (searchable fields per resource) and
  `?ordering=<field>|-<field>`.

### 4.1 Status codes

| Code | Meaning |
|---|---|
| 200 | OK |
| 201 | Created |
| 204 | No content (logout, deactivate) |
| 400 | Validation error |
| 401 | Not authenticated / invalid credentials |
| 403 | Authenticated but not permitted |
| 404 | Not found (or hidden from the caller) |
| 405 | Method not allowed |
| 429 | Throttled (login rate limit — enabled on `/api/auth/login/`, default 30/min) |

---

## 5. Authentication endpoints

| Method | Path | Auth | Allowed roles | Purpose |
|---|---|---|---|---|
| GET | `/api/auth/csrf/` | Public | any | Ensure the `csrftoken` cookie is set. Returns `204`. |
| POST | `/api/auth/login/` | Public | any | Authenticate and start a session. |
| POST | `/api/auth/logout/` | Required | any | End the session. Returns `204`. |
| GET | `/api/auth/me/` | Required | any | Return the current user profile. |
| POST | `/api/auth/password/change/` | Required | any | Change own password. |

### 5.1 `POST /api/auth/login/`

Request:
```json
{ "email": "manager@haramaya.gov.et", "password": "……" }
```
Responses:
- `200` → the **UserProfile** object (section 6).
- `400` → validation error (missing/invalid fields).
- `401` → `{ "detail": "Invalid credentials." }` — returned for wrong password, unknown email, **and
  inactive accounts** (no account enumeration).

### 5.2 `POST /api/auth/logout/`

- `204` on success. Idempotent for an authenticated caller.

### 5.3 `POST /api/auth/password/change/`

Request:
```json
{ "current_password": "……", "new_password": "……" }
```
Responses:
- `200` → `{ "detail": "Password updated." }` (session is preserved).
- `400` → wrong `current_password`, or `new_password` fails validators.

### 5.4 Password reset

Self-service email reset is intentionally out of Phase 2 scope (no mail infrastructure assumed).
Administrators can set a temporary password for a staff account (section 7.2). Decide separately
whether applicants need a reset flow.

### 5.5 Applicant registration & approval — PLANNED (not implemented in Phase 2)

> **Status: agreed in principle (decision 2026-12-13); the endpoint below is not built yet.**
> Phase 2 exposes **no** public registration endpoint. The frontend must treat applicant
> self-registration as unavailable until this ships in a later phase. It is documented here so
> the integration contract is unambiguous ahead of time; it is intentionally **not** a
> reflection of shipped behaviour.

The system will support **two** ways for an applicant account to be created:

1. **Self-registration (public).**
   `POST /api/auth/register/` — public, no authentication, throttled like login.
   Request: `{ "email", "password", "first_name", "last_name", "phone"? }`.
   Effect: creates a `Person` and a **non-active** `UserAccount` with role `APPLICANT`
   (`is_active = false`). The response is a generic `201` acknowledgement; it does **not**
   start a session, and the account cannot log in yet.
2. **Registration Officer-assisted registration.**
   An authenticated `REGISTRATION_OFFICER` records the applicant on their behalf; the account
   enters the **same** approval queue described below. (Today, staff-account creation is
   `ADMINISTRATOR`-only; the Registration-Officer applicant path is part of the planned change.)

**Review / approval workflow — required before any access.** A self-registered applicant has
**no** access to protected endpoints until it has been reviewed and approved:

- **Pending** — `is_active = false` → login is rejected with `401` (no account enumeration;
  identical to the wrong-password / unknown-email response in section 5.1).
- **Approved** — the reviewer activates the account (`is_active = true`); only then can the
  applicant log in and reach applicant-scoped endpoints (section 8).
- **Rejected / withdrawn** — the record is left inactive (or deactivated); history is retained.

**Approval authority: `REGISTRATION_OFFICER`** (decision 2026-12-13). The approval action will be
server-enforced (never a frontend guard) and written to `ActivityLog`. Contact details captured
during registration reuse the **existing** `Person` model — no new person/entity type is created
(section 8).

---

## 6. Current-user profile shape (`/api/auth/me/`)

```json
{
  "id": 3,
  "email": "manager@haramaya.gov.et",
  "full_name": "Abebe Kebede",
  "is_active": true,
  "is_staff": false,
  "is_superuser": false,
  "role": { "code": "MANAGER", "name": "Manager" },
  "person": {
    "id": 7,
    "full_name": "Abebe Kebede",
    "first_name": "Abebe",
    "last_name": "Kebede",
    "national_id": null,
    "phone": "+251900000000",
    "email": "manager@haramaya.gov.et"
  }
}
```
- `role` is `null` only for superusers without a business role.
- The frontend maps `role.code` to its `RoleCode` union; an unrecognised value must be treated as
  `UNKNOWN` and denied (the frontend already does this).
- Never returned: password hash, session key, internal flags beyond the above.

---

## 7. Account / personnel APIs

All account-management endpoints require the **`ADMINISTRATOR`** role. Administrators manage
accounts but do **not** gain legal application-approval powers.

### 7.1 Staff account list / create / retrieve / update

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/accounts/users/` | ADMINISTRATOR | List; `?search=`, `?ordering=`, paginated. |
| POST | `/api/accounts/users/` | ADMINISTRATOR | Create a staff account. |
| GET | `/api/accounts/users/{id}/` | ADMINISTRATOR | Retrieve one. |
| PATCH | `/api/accounts/users/{id}/` | ADMINISTRATOR | Update safe fields (`email`, `role_code`). |

Create request:
```json
{
  "email": "officer@haramaya.gov.et",
  "password": "……",
  "person_id": 42,
  "role_code": "REGISTRATION_OFFICER"
}
```
- `person_id` is **required** and must reference an **existing** `Person`. Person records are created
  separately via `POST /api/people/` (section 8); account creation **links** that Person and never
  creates a new one. Creating a Person is the caller's earlier step.
- `role_code` must be one of the five canonical codes.
- `password` is write-only and validated by Django password validators.
- `is_staff`, `is_superuser`, `is_active` are **not** client-settable here.
- `POST` and `PATCH` both return the full account object:
  `{ "id", "email", "full_name", "is_active", "is_staff", "role", "person", "date_joined" }`
  (`role` is `{ "code", "name" }`, `person` is the profile subset from section 6).
- `PATCH` accepts only `email` and `role_code`. The linked `Person` is **not** editable through this
  endpoint and there is no `person` field in the update payload; `person` editing is out of Phase 2
  scope (add only if later approved).

Validation rules (`POST`):
- **`person_id` (required)** — the `Person` must exist; otherwise `400` with
  `{ "person_id": ["No person exists with the given person_id."] }`.
- **`person_id` not already linked** — `UserAccount.person` is a `OneToOneField`, so a `Person` may
  back at most one account. If it is already linked, `400` with
  `{ "person_id": ["This person is already linked to an account."] }`.
- **`email` unique** — a case-insensitive duplicate yields `400`
  `{ "email": ["An account with this email already exists."] }`.
- **`role_code`** — must be one of the five canonical codes; otherwise `400` with `role_code`.
- **Authorization** — the endpoint is **`ADMINISTRATOR`-only**. Any other authenticated role (or an
  unauthenticated caller) receives `403` **before** any field validation runs.

Error responses (`POST`):
| Status | Body | When |
|---|---|---|
| `400` | `{ "person_id": ["person_id is required."] }` | Field omitted. |
| `400` | `{ "person_id": ["No person exists with the given person_id."] }` | Unknown `person_id`. |
| `400` | `{ "person_id": ["This person is already linked to an account."] }` | Person already backs an account. |
| `400` | `{ "email": ["An account with this email already exists."] }` | Duplicate email. |
| `400` | `{ "role_code": ["…"] }` | Unknown / missing role code. |
| `403` | `{ "detail": "…" }` | Caller is not an `ADMINISTRATOR`. |

- **Person association (staff).** `UserAccount.person` is a `OneToOneField` to the **existing**
  `Person` model — one master record per natural person (section 8); no separate staff/person model
  is introduced. Account creation **links an already-existing `Person`** supplied as `person_id`;
  it never creates a duplicate Person (decision 2026-12-13, implemented).

### 7.2 Account actions

| Method | Path | Roles | Effect |
|---|---|---|---|
| POST | `/api/accounts/users/{id}/activate/` | ADMINISTRATOR | Set `is_active=True`. `200`. |
| POST | `/api/accounts/users/{id}/deactivate/` | ADMINISTRATOR | Set `is_active=False`. `204`. |
| POST | `/api/accounts/users/{id}/set-password/` | ADMINISTRATOR | Set a temporary password. `200`. |

Guards:
- An administrator **cannot** deactivate their own account (`400`).
- The **last active administrator** cannot be deactivated (`400`) — prevents lockout.
- Deactivating an account immediately blocks login (Django rejects inactive users) without deleting
  the record (audit/history preserved).

### 7.3 Own profile

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/accounts/me/` | any auth | Alias of `/api/auth/me/`. |
| PATCH | `/api/accounts/me/` | any auth | Update **own** `Person` contact fields only (`phone`, `email`, `address`). `role`/`is_*` are read-only. |

---

## 8. Person APIs

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/people/` | REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | List/search persons. |
| POST | `/api/people/` | REGISTRATION_OFFICER, ADMINISTRATOR | Create a person (e.g. walk-in). |
| GET | `/api/people/{id}/` | staff as above **or** the person themself | Applicants can read only their own record. |
| PATCH | `/api/people/{id}/` | REGISTRATION_OFFICER, ADMINISTRATOR **or** self (contact fields) | Object-level check enforced. |

- `national_id` is unique when present.
- Applicant access is limited to the `Person` linked to their own `UserAccount`.
- A `Person` is the **single master record** for a natural person and is shared across roles; staff
  and applicants are never split into separate person tables. `UserAccount.person` is a
  `OneToOneField` to this model.
- **`POST /api/people/` is the only endpoint that creates `Person` records.** It is the required
  first step before creating a staff account: create the `Person`, then supply its `id` as
  `person_id` to `POST /api/accounts/users/` (section 7.1).
- **Reuse (implemented):** a staff account is linked to an **already-existing** `Person` via
  `person_id`; it never creates a duplicate. Because `UserAccount.person` is a `OneToOneField`, the
  same `Person` cannot back two accounts.

---

## 9. Reference-data APIs

### 9.1 Categories (`Category`)

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/categories/` | any auth | `?category_type=`, `?search=`, `?ordering=`. |
| POST | `/api/categories/` | ADMINISTRATOR | Create. |
| PATCH | `/api/categories/{id}/` | ADMINISTRATOR | Update (deactivate via `is_active=false` rather than delete). |

### 9.2 Application types (`ApplicationType`)

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/application-types/` | any auth | List. |
| POST | `/api/application-types/` | ADMINISTRATOR | Create. |
| PATCH | `/api/application-types/{id}/` | ADMINISTRATOR | Update. |

### 9.3 Roles (read-only)

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/roles/` | ADMINISTRATOR | List the seeded roles. |

---

## 10. Document management APIs (Phase 3 — P1)

Mounted under `/api/`. Built on the **existing** `DocumentRequirement`,
`SupportingDocument` and `ApplicationDocument` models — no schema change. Files
are written through the private storage backend (`apps.common.storage`,
`PRIVATE_MEDIA_ROOT`) and are **never** exposed as a public URL; clients stream
bytes only through the authorization-checked `download` action.

### 10.1 Document requirements (`DocumentRequirement`)

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/documents/requirements/` | any auth | List; `?application_type=`, `?is_active=`, `?search=`, `?ordering=`, paginated. |
| GET | `/api/documents/requirements/{id}/` | any auth | Retrieve one. |
| POST | `/api/documents/requirements/` | ADMINISTRATOR | Create. `201`. |
| PATCH | `/api/documents/requirements/{id}/` | ADMINISTRATOR | Update; deactivate with `is_active=false`. |

There is no `DELETE` route (`http_method_names` excludes it): deactivate
requirements with `is_active=false`, matching the reference-data convention.

Fields: `id`, `name`, `code` (unique), `application_type` (nullable FK — `null`
means the requirement applies to **every** application type),
`application_type_name` (read-only), `is_mandatory`,
`requires_original_verification`, `description`, `is_active`, `created_at`,
`updated_at`.

### 10.2 Application documents (`ApplicationDocument` + `SupportingDocument`)

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/documents/` | any auth (role-scoped) | List. Office staff see all; an applicant sees only documents of applications on which they are an APPLICANT/JOINT_APPLICANT. Filters: `?application=`, `?verification_status=`, `?document_requirement=`, `?search=`, `?ordering=`. |
| POST | `/api/documents/` | APPLICANT (own), REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | Upload a file (`multipart/form-data`) and link it to an application. `201`. A **nonexistent** application id and one that **belongs to another applicant** both answer `404` (existence is never disclosed). |
| GET | `/api/documents/{id}/` | any auth (role-scoped) | Retrieve one. |
| PATCH | `/api/documents/{id}/` | REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | Edit metadata only (`remarks`, `original_seen`) while the document is **PENDING**. `200`. |
| DELETE | `/api/documents/{id}/` | owning applicant (PENDING) / REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR (PENDING) | Remove the document while it is **PENDING**; the private file is deleted after the transaction commits. `204`. |
| GET | `/api/documents/{id}/download/` | parent-application visibility | Stream the private file as an attachment (`Content-Disposition`). |
| GET | `/api/documents/mine/` | any auth | The caller's own applicant documents, paginated. |
| POST | `/api/documents/{id}/verify/` | REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | Transition **PENDING → VERIFIED**, stamp `verified_by`/`verified_at` server-side; optional `{ "original_seen": <boolean> }`. `200`. |
| POST | `/api/documents/{id}/reject/` | REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | Transition **PENDING → REJECTED**; `reason` is **required**. `200`. |

Editing, deletion, verification and rejection are permitted **only while the
document is PENDING**. `VERIFIED` and `REJECTED` documents are immutable (a
future explicit resubmission workflow would lift the `REJECTED` freeze);
re-verifying, re-rejecting or re-classifying a non-PENDING document returns
`400` and never overwrites the original verifier or verification timestamp.
The verification `original_seen` value is parsed as a real boolean: JSON
`false` and form-encoded `"false"` (also `"0"`/`"off"`/`"no"`) are stored as
`False`, and any other value is a `400`. `verified_by` and `verified_at` are
always derived server-side and client-supplied values are ignored.

Upload request (`multipart/form-data`): `application` (required PK), `file`
(required), `document_requirement` (optional PK), `title` (optional; defaults to
the original filename).

Read representation: `id`, `application`, `application_reference`,
`supporting_document`, `document_requirement`, `requirement_name`, `title`,
`original_filename`, `content_type`, `size_bytes`, `checksum_sha256`,
`verification_status`, `verification_status_display`, `original_seen`,
`verified_by`, `verified_by_name`, `verified_at`, `remarks`, `download_url`,
`created_at`, `updated_at`. The file's public URL is never serialized;
`download_url` is the API download route.

### 10.3 File security and validation

- Storage: files are written under `PRIVATE_MEDIA_ROOT` through the `private`
  storage backend. No media URL pattern serves `MEDIA_ROOT`, and responses carry
  only `download_url` (a server route that re-checks authorization on every call).
- Extension allow-list: `.pdf .jpg .jpeg .png .tif .tiff .doc .docx` → otherwise
  `400 { "file": [...] }`.
- Empty file → `400 { "file": ["The uploaded file is empty."] }`.
- Size limit 10 MiB (`MAX_DOCUMENT_SIZE_BYTES`) → `400 { "file": [...] }`.
- A requirement bound to a specific `application_type` may only be used on a
  matching application → `400 { "document_requirement": [...] }`.
- A **deactivated** requirement (`is_active=false`) cannot receive new uploads →
  `400 { "document_requirement": [...] }`.
- Re-uploading a byte-identical file (same SHA-256) for the same application and
  requirement → `400 { "file": ["This file has already been provided for this requirement."] }`.
  The duplicate check runs while holding a `select_for_update()` lock on the
  parent application, so concurrent identical uploads are serialized and only
  one can be stored.
- Uploading to a **terminal** application (REJECTED/COMPLETED/WITHDRAWN) → `400`.
- Uploading against an application the caller may not reach (an applicant's
  foreign or nonexistent id) → `404` (uniform, see 10.2).
- `verified_by`/`verified_at`/`original_seen`/checksum/size/original filename are
  all derived server-side; client-supplied values are ignored.
- File lifecycle is transaction-aware: the physical file written during an
  upload is removed if the transaction rolls back (including when audit logging
  fails), and a deleted document's file is removed via `transaction.on_commit()`
  so a rolled-back delete leaves the private file intact.

### 10.4 Permission matrix

| Action | APPLICANT | REGISTRATION_OFFICER | MANAGER | ADMINISTRATOR | CADASTRAL_SURVEYOR |
|---|---|---|---|---|---|
| Read requirement catalogue | ✔ | ✔ | ✔ | ✔ | ✔ |
| Create/update requirement | — | — | — | ✔ | — |
| List/retrieve documents | own only | all | all | all | all |
| Upload document | own only | ✔ | ✔ | ✔ | — |
| Edit metadata (`remarks`, `original_seen`) | — | pending only | pending only | pending only | — |
| Delete document | own pending | pending only | pending only | pending only | — |
| Verify / reject | — | pending only | pending only | pending only | — |
| Download file | own only | ✔ | ✔ | ✔ | ✔ |

Notes:
- Edit/delete/review are allowed **only while a document is PENDING**. A document
  that has moved to `VERIFIED` or `REJECTED` is immutable for **every** role
  (including `ADMINISTRATOR`) until a future explicit resubmission workflow.
- No document may be modified or deleted on a **terminal** application, by any
  role (including `ADMINISTRATOR`).
- `CADASTRAL_SURVEYOR` is read-only for documents.

### 10.5 Audit logging

Written atomically with the change (inside the same `transaction.atomic()`):
`document_requirement_created`, `document_requirement_updated`,
`document_uploaded`, `document_updated`, `document_verified`,
`document_rejected`, `document_deleted`. Each `ActivityLog` row records the
acting `actor` and, where applicable, the parent `application`.

---

## 11. Survey management APIs (Phase 3 — P1b & P1c)

Mounted under `/api/`. Built on the **existing** `SurveyTask` model — no schema
change. Lifecycle **transitions** (start/submit/return/approve/cancel) and the
per-task audit **history** are exposed as dedicated actions (section 11.6 /
11.7), each driven by the P1a workflow service (`apps.surveying.workflow`). An
ordinary `PATCH` never changes a task's `status`, `submitted_at`, `reviewed_by`
or `reviewed_at`.

### 11.1 Endpoints

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/surveys/` | any auth (role-scoped) | List. Managers/admins/officers see all; a surveyor sees only tasks assigned to them; an applicant sees only surveys for applications they participate in. Filters: `?application=`, `?status=`, `?assigned_surveyor=`, `?search=`, `?ordering=`, paginated. |
| POST | `/api/surveys/` | MANAGER, ADMINISTRATOR | Create/assign a survey task. `201`. |
| GET | `/api/surveys/{id}/` | any auth (role-scoped) | Retrieve one. |
| PATCH | `/api/surveys/{id}/` | MANAGER, ADMINISTRATOR | Update `scheduled_date`, `instructions` and/or `assigned_surveyor`, only **before submission** and on a non-terminal application. `200`. |
| POST | `/api/surveys/{id}/start/` | assigned CADASTRAL_SURVEYOR | `ASSIGNED`→`IN_PROGRESS`, or `RETURNED_FOR_CORRECTION`→`IN_PROGRESS`. `200`. |
| POST | `/api/surveys/{id}/submit/` | assigned CADASTRAL_SURVEYOR | `IN_PROGRESS`→`SUBMITTED`; advances the application to `SURVEY_SUBMITTED`. `200`. |
| POST | `/api/surveys/{id}/return/` | MANAGER, ADMINISTRATOR | `SUBMITTED`→`RETURNED_FOR_CORRECTION`; `reason` **required**. `200`. |
| POST | `/api/surveys/{id}/approve/` | MANAGER, ADMINISTRATOR | `SUBMITTED`→`APPROVED`; optional `reason` stored as review remarks. `200`. |
| POST | `/api/surveys/{id}/cancel/` | MANAGER, ADMINISTRATOR | `ASSIGNED`/`IN_PROGRESS`→`CANCELLED`; `reason` **required**. `200`. |
| GET | `/api/surveys/{id}/history/` | office roles + assigned surveyor | Task-scoped `ActivityLog` rows. Applicants are denied (`403`). |
| GET | `/api/surveys/mine/` | APPLICANT, CADASTRAL_SURVEYOR | The caller's own personal tasks, paginated. Office roles get `403` (see 11.6). |

Survey tasks expose no `DELETE` route and no `PUT` (`http_method_names`
excludes them); a task is closed through the lifecycle (`cancel`), never deleted.
The nested GIS files **do** have a `DELETE` endpoint — see section 11.8.

### 11.2 Read representations

Internal (office) representation: `id`, `application`, `application_reference`,
`assigned_surveyor`, `assigned_surveyor_name`, `scheduled_date`, `status`,
`status_display`, `instructions`, `submitted_at`, `reviewed_by`,
`reviewed_by_name`, `reviewed_at`, `review_remarks`, `created_at`, `updated_at`.

Applicant representation (used for an applicant's `list`/`retrieve` and for
everyone's `mine`): `id`, `application_reference`, `status`, `status_display`,
`scheduled_date`. Internal `instructions`, `review_remarks`, the reviewer
identity and the submit/review timestamps are **not** disclosed.

### 11.3 Creation and update rules

- **Roles.** Only `MANAGER`/`ADMINISTRATOR` may create or update. Any other role
  gets `403` before field validation runs.
- **Application validity** (create). The application's type must have
  `requires_survey = true` and the application must not be terminal; otherwise
  `400 { "application": [...] }`.
- **Assignee role.** `assigned_surveyor` (optional) must hold
  `CADASTRAL_SURVEYOR`; otherwise `400 { "assigned_surveyor": [...] }`.
- **Single active task.** A new task is rejected with `400` while the
  application already has a non-terminal task (`ASSIGNED`, `IN_PROGRESS`,
  `SUBMITTED` or `RETURNED_FOR_CORRECTION`). The check runs while holding a
  `select_for_update()` lock on the application row, so concurrent creates are
  serialized and only one survives. A new task may be created after the previous
  one reaches a terminal state (`APPROVED`/`CANCELLED`).
- **Update window.** `scheduled_date`, `instructions` and reassignment may only
  change **before submission** (`reassignment_allowed`, i.e. `ASSIGNED` /
  `IN_PROGRESS`) and never on a terminal application; otherwise `400`.
- **Protected fields.** `application`, `status`, `submitted_at`, `reviewed_by`
  and `reviewed_at` are never client-writable; any supplied value is ignored.

### 11.4 Permission matrix

| Action | APPLICANT | REGISTRATION_OFFICER | MANAGER | ADMINISTRATOR | CADASTRAL_SURVEYOR |
|---|---|---|---|---|---|
| List/retrieve surveys | own applications only | all | all | all | assigned only |
| Create/assign survey task | — | — | ✔ | ✔ | — |
| Update (schedule / instructions / reassign) | — | — | pre-submission | pre-submission | — |
| `start` / `submit` | — | — | — | — | assigned only, defined moves |
| `return` / `approve` | — | — | submitted only | submitted only | — |
| `cancel` | — | — | assigned/in-progress | assigned/in-progress | — |
| `history` | — (403) | read | read | read | assigned only |
| `mine` | own (restricted shape) | 403 | 403 | 403 | assigned (internal shape) |

Notes:
- A surveyor may read only tasks assigned to them; another surveyor's task is
  answered `404` (existence is not disclosed).
- `REGISTRATION_OFFICER` is read-only (and may not use `mine`).
- Surveyors cannot reassign tasks or change application relationships.
- A surveyor may not approve their own survey even when their role would
  otherwise permit review.

### 11.5 Audit logging

Written atomically with the change (inside the same `transaction.atomic()`):
`survey_task_created`, `survey_task_updated` from these endpoints, and
`survey_status_changed` from the P1a workflow service on every lifecycle move.
Each `ActivityLog` row records the acting `actor`, the parent `application` and
the move/assignment details.

### 11.6 Lifecycle actions (P1c)

Every mutation locks the `SurveyTask` row with `select_for_update()`, rechecks
permission and current state against the locked row, and then calls
`apps.surveying.workflow.transition(...)` — the views never assign `status`
directly. The move, the coupled application transition and the audit row are one
atomic unit; a rejected move rolls everything back and leaves the records
unchanged.

- **Moves.** `ASSIGNED`→`IN_PROGRESS` and `RETURNED_FOR_CORRECTION`→`IN_PROGRESS`
  (assigned surveyor); `IN_PROGRESS`→`SUBMITTED` (assigned surveyor);
  `SUBMITTED`→`RETURNED_FOR_CORRECTION` / `APPROVED` (manager/admin);
  `ASSIGNED`/`IN_PROGRESS`→`CANCELLED` (manager/admin). Terminal states
  (`APPROVED`, `CANCELLED`) have no outgoing moves.
- **Reasons.** `return` and `cancel` require a non-blank `reason`; a blank or
  whitespace-only value is rejected with `400 { "status": [...] }`.
- **Submission coupling.** On `submit` the application is advanced through
  `apps.applications.workflow` to `SURVEY_SUBMITTED`. If the application's state
  forbids the move (e.g. a `DRAFT` application), the whole request fails with
  `400 { "application": [...] }` and nothing is persisted.
- **Review remarks.** Returning stores the reason in `review_remarks`; approving
  stores the optional `reason` (an empty value leaves the field empty). Both are
  preserved in `ActivityLog`. A fresh resubmission clears the previous return
  remarks and re-stamps `submitted_at` from the server.
- **Error normalisation.** Undefined/forbidden survey moves surface as
  `400`/`403`; a coupled application-workflow failure surfaces as
  `400 { "application": [...] }` — the underlying error is not hidden.

`/mine/` is personal: an applicant gets tasks for applications they own (the
restricted shape), a surveyor gets tasks assigned to them (the internal shape),
and `MANAGER`/`ADMINISTRATOR`/`REGISTRATION_OFFICER` receive `403` because the
endpoint is not an office-wide listing.

### 11.7 Audit history (`GET /api/surveys/{id}/history/`)

Follows the application history endpoint's conventions. It returns only
`ActivityLog` rows whose `entity_type` is `SurveyTask` **and** whose `entity_id`
equals the requested task id, ordered by `occurred_at, id`, serialised with the
existing `ActivityLogSerializer`. Visibility is role-scoped: managers,
administrators and registration officers may read any task's history; a surveyor
may read only their own assigned task's history; **applicants are denied
(`403`)** — internal survey history is never exposed to them. Unrelated
`ActivityLog` rows are never returned.

The association relies on the existing `ActivityLog.entity_type` /
`entity_id` pair (the schema already indexes `(entity_type, entity_id)`); no new
database field was added.

### 11.8 Survey GIS File Management APIs (Phase 3 — P1d)

Nested under a survey task and built on the existing `GISFile` model — no schema
change. GIS deliverables are **internal** to the survey workflow: applicants have
no access whatsoever. Uploads are validated and stored privately; downloads are
authorization-checked and streamed; every read/upload/delete is role-scoped. All
mutation endpoints lock the affected rows and write their audit record inside the
same `transaction.atomic()`.

#### Endpoints

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/surveys/{id}/files/` | MANAGER, ADMINISTRATOR, REGISTRATION_OFFICER, assigned CADASTRAL_SURVEYOR | List the task's GIS files, paginated. |
| POST | `/api/surveys/{id}/files/` | MANAGER, ADMINISTRATOR, assigned CADASTRAL_SURVEYOR | Upload a file (`multipart/form-data`). `201`. |
| GET | `/api/surveys/{id}/files/{file_id}/download/` | MANAGER, ADMINISTRATOR, REGISTRATION_OFFICER, assigned CADASTRAL_SURVEYOR | Stream the file as an attachment (`200`). |
| DELETE | `/api/surveys/{id}/files/{file_id}/` | MANAGER, ADMINISTRATOR, assigned CADASTRAL_SURVEYOR | Delete the file record and, after commit, its private bytes. `204`. |

There is no `PUT`/`PATCH` route for GIS files, and the survey-task detail route
still rejects `DELETE` (`405`) — `DELETE` exists only on the nested file route.

#### Permission matrix

| Action | APPLICANT | REGISTRATION_OFFICER | MANAGER | ADMINISTRATOR | CADASTRAL_SURVEYOR |
|---|---|---|---|---|---|
| List GIS files | — (403) | read | read | read | assigned task only |
| Upload GIS file | — (403) | — (403) | ✔ | ✔ | assigned task only |
| Download GIS file | — (403) | read | read | read | assigned task only |
| Delete GIS file | — (403) | — (403) | ✔ | ✔ | assigned task only |

- Applicants are refused every GIS action.
- A surveyor may reach only their **own assigned** task: any other task returns
  `403`, and a `file_id` that does not belong to the reached task returns `404`.
- `REGISTRATION_OFFICER` is read-only (list and download only).
- A surveyor's upload/delete remain subject to the task-state guards below.

#### Upload payload and validation

`POST .../files/` accepts `multipart/form-data`:

- `file` (**required**) — the deliverable.
- `file_type` (optional) — one of the `GISFileType` choices; defaults to `OTHER`.
- `land_parcel` (optional) — must be **part of the same application**; otherwise
  `400 { "land_parcel": [...] }`.
- `notes` (optional) — free text.

Validation, all at the API boundary:

- **Extension allow-list.** The filename extension must be in the allowed set —
  vector/exchange: `.shp .shx .dbf .prj .cpg .sbn .sbx .qix .geojson .json .kml
  .kmz .gpx .gpkg .gml .fgb .tab .mif .mid`; raster: `.tif .tiff .gtiff .img
  .jp2 .png .jpg .jpeg`; CAD: `.dwg .dxf`; reports/tabular: `.pdf .csv .txt .xlsx
  .xls`; archives: `.zip`. Anything else is rejected with `400 { "file": [...] }`.
  Because it is an allow-list, executables and arbitrary extensions are excluded
  by construction.
- **Size.** Maximum **25 MiB** per file; larger files are rejected with
  `400 { "file": [...] }`. An oversized multipart body is also refused *before*
  the multipart parser runs with `413` based on the declared `Content-Length`
  (best-effort only — the header is client-supplied and may be absent or spoofed
  with chunked encoding). Deployments **must** additionally cap the request body
  at the reverse proxy: the application-level guard is not a substitute for an
  infrastructure request-body limit.
- **Empty files** are rejected with `400 { "file": [...] }`.

Server-derived metadata (never trusted from the client):

- The **uploader** is the authenticated user.
- The **SHA-256 checksum** is computed from the file bytes.
- The **storage path**, the owning survey task (taken from the URL) and
  `original_filename` are all set server-side. A client-supplied `uploaded_by` or
  `checksum_sha256` is ignored.

#### Duplicate detection and concurrency

- **Per-task duplicate.** Content (by SHA-256) already stored against the task is
  rejected with `400 { "file": [...] }`. The same content is allowed against a
  **different** task.
- **Concurrency.** Upload locks the `SurveyTask` row with `select_for_update()`;
  the duplicate check and the insert share that lock, so two simultaneous
  identical uploads are serialized — exactly one returns `201` and the other
  `400`.

#### State guards

- Upload is rejected with `400` when the survey task is `APPROVED`, or when the
  parent application is in a **terminal** status (`REJECTED`, `COMPLETED`,
  `WITHDRAWN`).
- Delete is likewise refused with `400` for an `APPROVED` task or a terminal
  application.

#### Read representation

`id`, `survey_task`, `land_parcel`, `file_type`, `file_type_display`,
`original_filename`, `checksum_sha256`, `size_bytes`, `notes`, `uploaded_by`,
`uploaded_by_name`, `download_url`, `created_at`, `updated_at`. Every field is
read-only. The stored file's own URL is **never** serialised — the payload
exposes only `download_url`, a relative path to the authorization-checked
streaming endpoint.

#### Private storage

Uploads land under the private media root (`PRIVATE_MEDIA_ROOT`), never under the
public media root; there is no public URL for a GIS deliverable. `size_bytes` is
derived from storage and is best-effort (`null` if unavailable).

#### Download

`GET .../files/{file_id}/download/` re-checks authorization on every request
against the task, then looks the file up **within** that task. A guessed
`file_id` belonging to another task answers `404` (existence is not disclosed).
The response is a **streamed attachment** (`Content-Disposition: attachment`)
served as `application/octet-stream` under the `original_filename`.

#### Audit logging and cleanup

Each upload and delete writes one `ActivityLog` row — `survey_gis_file_uploaded`
/ `survey_gis_file_deleted` (`entity_type = "SurveyTask"`, `entity_id` = the task
id, with the file id, original filename and checksum and, for uploads, the file
type and parcel) — **inside the same transaction** as the change.

File cleanup is transaction-aware:

- On upload, if anything after the file write fails (e.g. the audit insert), the
  transaction rolls back and the just-written private file is removed, so no
  orphan remains.
- On delete, the private bytes are removed only via `transaction.on_commit()`;
  if the transaction rolls back the file is preserved. A file is physically
  removed only when no other `GISFile` row still references the same stored name.

---

## 12. Health endpoints (unchanged)

| Method | Path | Auth | Returns |
|---|---|---|---|
| GET | `/api/health/` | Public | `{ "status": "ok" }` |
| GET | `/api/health/ready/` | Public | `{ "status": "ready" }` or `503 { "status": "unavailable" }` |

---

## 12. Resolved decisions (2026-12-13) and remaining open questions

**Resolved by the project owner:**

1. **Applicant registration — RESOLVED.** Support **both** applicant self-registration and
   Registration Officer-assisted registration. Self-registered applicants pass through a
   review/approval step **before any access**; the approving authority is the
   **`REGISTRATION_OFFICER`**. The planned endpoint and workflow are specified in section 5.5
   (**not implemented in Phase 2**).
2. **Login rate limiting — IMPLEMENTED.** `ScopedRateThrottle` with scope `login` on
   `/api/auth/login/`, default `30/min` (override via `LOGIN_THROTTLE_RATE`). No new dependency.
3. **OpenAPI schema — RESOLVED: deferred to a later phase.** Do **not** add `drf-spectacular`; keep
   this Markdown contract as the source of truth for now. Automatic OpenAPI generation is
   reconsidered later.
4. **Person / account association — RESOLVED and IMPLEMENTED.** Reuse the existing `Person` model;
   `UserAccount.person` is a `OneToOneField` to it (section 7.1, section 8). No duplicate `Person`
   records and no extra models. `POST /api/accounts/users/` now takes a **required `person_id`**
   that must reference an existing `Person` (created beforehand via `POST /api/people/`); the
   account links that Person and never creates a new one. A Person already linked to an account is
   rejected with `400`.

**Still open (non-blocking):**

5. **Field filtering:** `?search=`/`?ordering=` use DRF built-ins (no new dependency). Field-level
   filters (e.g. `?status=`) can be hand-written per resource, or `django-filter` added (new
   dependency). Recommendation: hand-written filters, no new dependency.

---

## 13. Appointment management APIs (Phase 2 — P2)

Mounted under `/api/`. Built on the **existing** `AppointmentSchedule` /
`AppointmentSlot` / `OfficeAppointment` models — **no schema change**. Every
status change, capacity change and schedule change is delegated to the
centralised workflow service (`apps.appointments.workflow`), which enforces the
role/ownership rules, the slot-capacity invariant (`0 <= booked_count <=
capacity`), the single-active-booking rule and the append-only audit trail.
Views never write `status`, the slot reference, slot capacity or schedule fields
directly. Office time is evaluated in the configured `Africa/Addis_Ababa`
timezone. Visibility is always derived server-side from the authenticated account
and its role — never from a client-supplied identity.

### 13.1 Endpoints

| Method | Path | Roles | Notes |
|---|---|---|---|
| GET | `/api/appointments/` | REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | List bookings (paginated). Filters: `?status=`, `?application=`, `?date=` (slot date), `?booked_by=`, `?ordering=` (`created_at`, `status`). |
| GET | `/api/appointments/{id}/` | office roles (any); APPLICANT (own only) | Retrieve one. An applicant's other-booking id resolves to `404`. |
| POST | `/api/appointments/` | APPLICANT (own application), REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | Atomically book an eligible application into a bookable slot. `201`. |
| PATCH | `/api/appointments/{id}/` | APPLICANT (own), REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | **Reschedule** to another slot. Accepts `slot` (+ optional `reason`). `200`. |
| POST | `/api/appointments/{id}/cancel/` | APPLICANT (own), REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | `BOOKED`→`CANCELLED`; releases the slot's reserved capacity. Optional `reason`. `200`. |
| POST | `/api/appointments/{id}/complete/` | REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | `BOOKED`→`COMPLETED`. `200`. |
| POST | `/api/appointments/{id}/no-show/` | REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | `BOOKED`→`NO_SHOW`. `200`. |
| GET | `/api/appointments/mine/` | APPLICANT | The caller's own bookings (restricted shape, paginated). Office roles get `403`. |
| GET | `/api/appointments/slots/?date=YYYY-MM-DD` | APPLICANT, REGISTRATION_OFFICER, MANAGER, ADMINISTRATOR | Bookable slots for a date (plain list). `date` is **required**. |
| GET | `/api/appointments/schedule/` | MANAGER, ADMINISTRATOR | The active, effective schedule, or explicit JSON `null`. |
| POST | `/api/appointments/schedule/` | MANAGER, ADMINISTRATOR | Create a schedule (and generate its slots). `201`. |
| PATCH | `/api/appointments/schedule/{schedule_id}/` | MANAGER, ADMINISTRATOR | Update a schedule (partial). `200`. |

No `PUT` and no `DELETE` are exposed (`http_method_names` excludes them): an
appointment is closed through the lifecycle, never deleted; a schedule is
deactivated, never deleted.

### 13.2 Read representations

**Schedule** (`AppointmentSchedule`): `id`, `name`, `office_location`,
`working_days` (list of weekday numbers, `0`=Monday … `6`=Sunday), `start_time`,
`end_time`, `slot_duration_minutes`, `default_capacity`, `effective_from`,
`effective_to` (nullable), `is_active`, `created_at`. `created_by` and the
internal audit timestamps are not exposed.

**Slot** (`AppointmentSlot`): `id`, `schedule_id`, `schedule_name`, `date`,
`start_time`, `end_time`, `capacity`, `booked_count`, `remaining_capacity`.

**Office appointment** (office roles): `id`, `slot` (nested slot object),
`application_id`, `application_reference`, `primary_applicant_name`,
`booked_by_name`, `purpose`, `status`, `notes`, `created_at`.

**Applicant appointment** (an applicant's own `list`/`retrieve`/`mine` and the
`create`/lifecycle responses): `id`, `slot`, `application_id`,
`application_reference`, `primary_applicant_name`, `purpose`, `status`,
`created_at`. The internal `notes` field and the booking officer's identity
(`booked_by_name`) are **not** disclosed.

### 13.3 Booking rules (`POST /api/appointments/`)

Accepts only `slot`, `application`, `purpose` (required) and optional `notes`.
Everything else is server-derived and any extra keys a client sends
(`booked_by`, `status`, `booked_count`, audit fields) are ignored:

- `booked_by` is the authenticated account; `status` always starts `BOOKED`.
- The slot must belong to an **active**, **effective** schedule and start in the
  **future** (office time).
- The slot must have remaining capacity (`booked_count < capacity`).
- The application must be **submitted and non-terminal** (a `DRAFT` or terminal
  application is rejected with `400`).
- An applicant may book only applications they own; another owner's application
  is refused (`403`).
- **At most one active `BOOKED` appointment per application** (`400` otherwise).

Everything — the booking row, the slot capacity increment and the
`appointment.booked` audit entry — happens in **one transaction**. The lock order
is **`AppointmentSlot` → `Application`**, so competing bookings for the same slot
(or the same application) serialise and never deadlock with the workflow,
survey or booking paths.

### 13.4 Lifecycle

```
BOOKED ──▶ CANCELLED | COMPLETED | NO_SHOW
```

`CANCELLED`, `COMPLETED` and `NO_SHOW` are **terminal**: an appointment cannot be
reopened and cannot move between terminal states (a repeated action is rejected
with `400`). Only a **cancellation** releases the slot's reserved capacity
(exactly once, floored at zero); completion and no-show leave capacity untouched
because the appointment consumed its reservation. An appointment **never**
changes its application's workflow status. Lock order is
**`AppointmentSlot` → `OfficeAppointment`**.

### 13.5 Rescheduling (`PATCH /api/appointments/{id}/`)

Accepts only `slot` (required) and an optional free-text `reason`; the request
can never set `application`, `booked_by`, `status`, the slot's `booked_count` or
timestamps.

- Only a `BOOKED` appointment may move; a terminal appointment is rejected
  (`400`) **before** any capacity changes.
- An applicant may reschedule only their own appointment (`403`); office roles
  may reschedule any.
- The target slot is validated exactly as at booking time (active schedule,
  within its effective range, in the future) and must have free capacity.
- If the target equals the current slot this is a safe no-op (no capacity moves,
  no audit row). Otherwise the old slot is decremented and the target slot
  incremented **exactly once** each, the appointment's slot reference is updated
  and one `appointment.rescheduled` audit row is written — all in one
  transaction, so a failure rolls back both counts and the reference together.
- Lock order: the current and target slot rows are locked in **ascending primary
  key order** first, then the appointment; the appointment is re-checked after
  locking, so an intervening concurrent reschedule aborts cleanly.

### 13.6 Schedule configuration (`POST` / `PATCH /api/appointments/schedule/…`)

Writable fields: `name`, `office_location`, `working_days`, `start_time`,
`end_time`, `slot_duration_minutes`, `default_capacity`, `effective_from`,
`effective_to`, `is_active`. `created_by`, the primary key and timestamps are
server-controlled and ignored if sent. Validation:

- Field-level: `end_time > start_time`, `slot_duration_minutes >= 1`,
  `default_capacity >= 1`, `working_days` a non-empty list of integers `0–6`
  (`400` otherwise).
- Cross-field: `effective_to` may not precede `effective_from`.
- Conflict: an **active** schedule may not overlap another active schedule's
  effective range (`400`); inactive schedules may freely overlap.
- Preservation: an update is rejected (`400`) if it would newly exclude a
  **future** slot that already has bookings from the schedule's working days or
  office hours. Existing slots are never modified, so `capacity` and
  `booked_count` are preserved.

**Slot generation.** Creating or updating a schedule regenerates a **bounded**
window (default **60 days** from `max(effective_from, today)`, capped by
`effective_to`) so a single call never writes an unbounded range and past slots
are never produced. Generation is **idempotent**: an existing slot
(`schedule`+`date`+`start_time`) is left untouched — `capacity` and
`booked_count` are never overwritten — so repeated (or concurrent, serialised by
the schedule row lock) runs create no duplicates.

Turning a schedule off is done by setting `is_active` to `false` (also audited),
not by deleting it; deletion of historical schedules is not supported.

### 13.7 Slot lookup (`GET /api/appointments/slots/`)

`?date=YYYY-MM-DD` is **required** (`400` if missing or malformed). The response
is a plain list of slots whose schedule is active and whose date is within its
effective range, that still have free capacity, and whose start time is in the
future (for today, only strictly later slots remain). A wholly past date returns
`[]`.

### 13.8 Permission matrix

| Action | APPLICANT | REGISTRATION_OFFICER | MANAGER | ADMINISTRATOR | CADASTRAL_SURVEYOR |
|---|---|---|---|---|---|
| List bookings | — | ✔ | ✔ | ✔ | — |
| Retrieve booking | own only | ✔ | ✔ | ✔ | — |
| Create booking | own application | ✔ | ✔ | ✔ | — |
| Reschedule | own only | ✔ | ✔ | ✔ | — |
| Cancel | own only | ✔ | ✔ | ✔ | — |
| Complete / No-show | — | ✔ | ✔ | ✔ | — |
| `mine` | ✔ | — | — | — | — |
| Slot lookup | ✔ | ✔ | ✔ | ✔ | — |
| Read schedule | — | — | ✔ | ✔ | — |
| Create / Update schedule | — | — | ✔ | ✔ | — |

Surveyors (`CADASTRAL_SURVEYOR`) and any other role have no appointment access.

### 13.9 Concurrency, atomicity and audit

- **Booking / reschedule / lifecycle** each run in a single transaction with
  their audit row: a validation failure or an audit error rolls the whole change
  back, so no partial capacity move is ever visible.
- **Lock order is uniform** across the module (`AppointmentSlot(s)` →
  `OfficeAppointment` / `Application`), with multiple slots locked in ascending
  primary-key order; no reverse acquisition exists, so booking, lifecycle and
  opposing reschedule operations cannot deadlock.
- **Time zone**: office hours, "in the past" checks and slot generation all use
  `Africa/Addis_Ababa`.

Audit events written by the API (`ActivityLog`, `entity_type` =
`OfficeAppointment` or `AppointmentSchedule`):

| Action | Written by |
|---|---|
| `appointment.booked` | booking creation |
| `appointment.cancelled` | cancellation (with reason) |
| `appointment.completed` | completion |
| `appointment.no_show` | no-show |
| `appointment.rescheduled` | reschedule (old/new slot ids and counts) |
| `appointment.schedule.created` | schedule creation |
| `appointment.schedule.updated` | schedule update (changed fields) |
| `appointment.schedule.activated` | `is_active` flipped on |
| `appointment.schedule.deactivated` | `is_active` flipped off |
| `appointment.schedule.slots_generated` | a generation run that created slots |

### 13.10 Django Admin governance

The admin is an **inspection-only** view of appointment data, never an
alternative write path:

- `AppointmentSchedule`, `AppointmentSlot` and `OfficeAppointment` are
  **read-only** (every field), and create/change/delete are denied; the slot
  inline on a schedule cannot add or remove rows. Deleting a schedule
  (cascade-deleting its slots/bookings) and deleting an appointment are blocked.
- Access requires the account to be **staff _and_ hold the `MANAGER` or
  `ADMINISTRATOR` role**, not merely `is_staff`.
- The **only** admin mutation is deactivating a schedule. It is offered as the
  "Deactivate selected schedules" action, requires an explicit **POST
  confirmation** step, and delegates to
  `apps.appointments.workflow.update_schedule`, so the state change and its
  `appointment.schedule.deactivated` audit row are written exactly as the API
  path would write them. Already-inactive schedules are skipped.

---

## 14. Land / parcel read API (Stage 1)

### 14.1 Scope and status

Stage 1 is **read-only**. It exposes the existing `LandParcel` and `Building`
records owned by the `land` app. The six land entities already exist
(`LandParcel`, `ApplicationParcel`, `ParcelOwnership`, `Building`,
`ParcelRelationship`, `ParcelBoundaryReference`); **no schema change** is
introduced and no endpoint in this section writes data.

Explicitly out of scope for Stage 1: any write operation, geometry/GeoJSON
output, spatial analysis, parcel confirmation, official-identifier assignment
and frontend map rendering.

### 14.2 Authentication and roles

All four endpoints require an authenticated session. Access is by business role:

| Action | `MANAGER` | `ADMINISTRATOR` | `REGISTRATION_OFFICER` | `CADASTRAL_SURVEYOR` | `APPLICANT` |
|---|---|---|---|---|---|
| Parcel list / detail | ✅ | ✅ | ✅ | ✅ | ❌ `403` |
| Building list / detail | ✅ | ✅ | ✅ | ✅ | ❌ `403` |

- **`APPLICANT` is refused with `403`** on every endpoint in this section,
  before any object lookup.
- Ownership data carries an **additional** role rule (section 14.7).

### 14.3 Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/parcels/` | Paginated parcel list (lean representation) |
| `GET` | `/api/parcels/{id}/` | Parcel detail (full representation + nested read-only sub-resources) |
| `GET` | `/api/buildings/` | Paginated building list |
| `GET` | `/api/buildings/{id}/` | Building detail |

`POST`, `PUT`, `PATCH` and `DELETE` are **not** implemented on any of these
paths (see section 14.11).

### 14.4 Parcel list representation (lean)

`id`, `local_reference`, `official_land_id`, `status`, `status_display`,
`recorded_area_sqm`, `created_at`.

- `official_land_id` is `null` until the central authority assigns one.
- `recorded_area_sqm` is `null` when not yet recorded.
- Geometry is **not** included (section 14.12).

### 14.5 Parcel detail representation (full)

The list fields plus `confirmed_at`, `notes`, `updated_at`, and the nested
read-only sub-resources below. Every nested collection is an array (possibly
empty).

**Internal notes and remarks (role rule).** The free-text fields `notes`
(parcel and building), `remarks` (relationships and application links) and
`reference_description` (boundary references) are internal and are returned
**only** to `MANAGER`, `ADMINISTRATOR` and `REGISTRATION_OFFICER`. For
`CADASTRAL_SURVEYOR` every such field is **omitted** from the parcel detail and
from each nested representation (buildings, relationships, boundary references
and application links). Applied consistently below.

- `notes`: present only for `MANAGER` / `ADMINISTRATOR` /
  `REGISTRATION_OFFICER`; **omitted** for `CADASTRAL_SURVEYOR`.
- `buildings`: array of building objects (shape in section 14.6).
- `ownerships`: array of ownership objects — present **only** for `MANAGER`,
  `ADMINISTRATOR` and `REGISTRATION_OFFICER`; **omitted entirely** for
  `CADASTRAL_SURVEYOR` (section 14.7).
- `outgoing_relationships`: array of relationship objects in which this parcel
  is the `source_parcel`.
- `incoming_relationships`: array of relationship objects in which this parcel
  is the `result_parcel`.
- `boundary_references`: array of boundary-reference objects.
- `application_parcels`: array of `{id, application, application_reference, remarks}`
  reusing the existing `ApplicationParcel` bridge (`remarks` follows the
  internal-notes rule above).

`status` ∈ `DRAFT`, `PENDING_CENTRAL`, `CONFIRMED`, `SUPERSEDED`; these are
operational states of the local record, not official legal statuses.

### 14.6 Building representations

**List:** `id`, `land_parcel_id`, `land_parcel_local_reference`,
`local_reference`, `name`, `number_of_floors`, `created_at`.

**Detail:** `id`, `land_parcel_id`, `land_parcel_local_reference`,
`local_reference`, `name`, `description`, `number_of_floors`, `notes`,
`created_at`, `updated_at`.

- `land_parcel_id` is the owning `LandParcel` id; `land_parcel_local_reference`
  is that parcel's `local_reference`, or `null` when unavailable. Clients may
  still resolve full parcel context via `GET /api/parcels/{id}/`.
- `notes` follows the internal-notes rule (section 14.5): **omitted** for
  `CADASTRAL_SURVEYOR`. `description` is descriptive content, not an internal
  note, and remains visible to all read roles.
- `footprint_geometry` is **never** returned (section 14.12). Buildings never
  expose ownership data.

### 14.7 Ownership visibility restrictions

`ParcelOwnership` links a parcel to a `Person` and stores an
`ownership_share_percent`.

- Visible **only** to `MANAGER`, `ADMINISTRATOR` and `REGISTRATION_OFFICER`.
- **Not visible** to `CADASTRAL_SURVEYOR` or `APPLICANT`. For the surveyor the
  `ownerships` key is **omitted** from the parcel detail (not returned empty).
- Ownership object shape: `id`, `person`, `ownership_share_percent`, `remarks`,
  where `person` is a nested profile object containing **`id` and `full_name`
  only**. Other Person fields (`first_name`, `last_name`, `national_id`,
  `phone`, `email`) are **excluded** from Stage 1 responses.
- The ownership object (including `person` and `remarks`) is returned only to
  `MANAGER`, `ADMINISTRATOR` and `REGISTRATION_OFFICER`.
- Shares are returned **as stored**; Stage 1 performs no sum-to-100 validation
  (deferred to Stage 2).
- Ownership is exposed **only** here. It is **not** reachable through any other
  nested or related path (buildings, relationships, boundary references or
  application links), and no standalone ownership endpoint exists.

### 14.8 Nested relationship shapes

**Relationship object** (`ParcelRelationship`), used by
`outgoing_relationships` / `incoming_relationships`:
`id`, `source_parcel`, `result_parcel`, `relationship_type`,
`relationship_type_display`, `application`, `application_reference`, `remarks`,
`created_at`.

- `relationship_type` ∈ `TRANSFER`, `SUBDIVISION`, `MERGER`.
- `application` may be `null`; `application_reference` is `null` in that case.
- `remarks` follows the internal-notes rule (section 14.5): **omitted** for
  `CADASTRAL_SURVEYOR`.

**Boundary-reference object** (`ParcelBoundaryReference`):
`id`, `land_parcel`, `neighboring_parcel`, `neighboring_parcel_reference`,
`direction_or_side`, `reference_description`, `created_at`.

- `neighboring_parcel` may be `null`; `neighboring_parcel_reference` is the
  neighbour's `local_reference`, or `null` when only a textual reference exists.
- `reference_description` follows the internal-notes rule (section 14.5):
  **omitted** for `CADASTRAL_SURVEYOR`.

No relationship or boundary-reference data exposes ownership.

### 14.9 Pagination, search, filtering and ordering

Follows the project conventions (section 4):

- **Pagination:** `?page` (default `1`) and `?page_size` (default `25`, max
  `100`); response envelope `{count, next, previous, results}`.
- **Parcel search:** `?search=` matches `local_reference` and
  `official_land_id` (case-insensitive contains).
- **Parcel ordering:** `?ordering=` accepts `created_at`, `local_reference`,
  `official_land_id`, `status`, `recorded_area_sqm` (prefix `-` for descending);
  default `-created_at`.
- **Parcel filter:** `?status=` accepts a `ParcelRecordStatus` value
  (`DRAFT`, `PENDING_CENTRAL`, `CONFIRMED`, `SUPERSEDED`).
- **Building search:** `?search=` matches `name` and `local_reference`.
- **Building ordering:** `?ordering=` accepts `created_at`, `name`,
  `number_of_floors`; default `land_parcel, name`.
- **Building filter:** `?land_parcel=<id>` restricts the list to one parcel.

### 14.10 HTTP status behaviour

- `403` — no authenticated session, an authenticated `APPLICANT`, or any role
  not listed in section 14.2. (Session-only authentication is configured
  project-wide, so an anonymous request is refused with `403` rather than `401`,
  matching every other protected endpoint.)
- `404` — unknown parcel or building `{id}`.
- `200` — otherwise.

### 14.11 Prohibited operations (Stage 1)

- No `POST` / `PUT` / `PATCH` / `DELETE` on `/api/parcels/` or
  `/api/buildings/`.
- No parcel registration, ownership edit, boundary edit, transfer, subdivision
  or merger.
- No confirmation action and no assignment of `official_land_id`.
- No dedicated endpoints for ownership, relationships or boundary references;
  these appear only nested inside the parcel detail.
- No geometry or GeoJSON endpoints.

### 14.12 Geometry and CRS exclusions

- `LandParcel.geometry` and `Building.footprint_geometry` are **never**
  returned in Stage 1, and no GeoJSON representation is introduced.
- The storage SRID remains the configured `PARCEL_GEOMETRY_SRID`. **EPSG:4326
  is not described as the official local CRS**; confirming the authoritative
  CRS remains a future decision. Any future geometry output must be labeled with
  its stored SRID and must not imply it is the official CRS.

### 14.13 Integration boundaries

- **Application management.** Parcel↔application links are read from the
  existing `ApplicationParcel` bridge only; no duplicate relationship is created
  and no application status is changed.
- **Surveying.** The `GISFile.land_parcel` link is **not** surfaced here; GIS
  files remain under the survey endpoints (`/api/surveys/{id}/files/`). This API
  does not alter survey status.
- **Certificates.** The `Certificate.land_parcel` link exists but is **not**
  surfaced; certificate numbers and outcomes remain with the certificates
  module. This API never generates an official land or certificate identifier.
- **Central integration.** No `CentralSubmission` data is read or written and
  the central-exchange boundary is not bypassed.

---

## 15. Change log

| Date | Change | Author |
|---|---|---|
| 2026-12-12 | Initial Phase 2 draft for review. | Developer 1 (backend) |
| 2026-12-13 | Aligned with the implementation: `PATCH /api/accounts/users/{id}/` accepts `email`/`role_code` only (no `person` editing); documented POST/PATCH response shape; login throttle marked enabled; CORS/CSRF section marked verified. | Developer 1 (backend) |
| 2026-12-13 | Recorded project-owner decisions: applicant self-registration + Registration-Officer approval workflow, documented as planned (section 5.5); OpenAPI deferred to a later phase; `Person` reuse and staff-account association documented (sections 7.1, 8, 11). | Developer 1 (backend) |
| 2026-12-13 | Implemented existing-Person association: `POST /api/accounts/users/` now requires `person_id` referencing an existing `Person` (created via `POST /api/people/`); documented request format, validation rules and error responses (section 7.1); updated reuse notes (section 8) and decision 4 (section 11). | Developer 1 (backend) |
| 2026-12-17 | Phase 3 — P1 Document management: added section 10 (requirement catalogue, application-document upload/review/download, file security and validation, permission matrix, audit events); renumbered the following sections. Reuses the existing `DocumentRequirement`/`SupportingDocument`/`ApplicationDocument` models with no schema change. | Developer 1 (backend) |
| 2026-12-17 | Phase 3 — P1b Survey management: added section 11 (survey-task list/create/retrieve/update/`mine`, role-scoped visibility, applicant field restrictions, single-active-task locking, pre-submission edit window, permission matrix, audit events); renumbered the following sections. Reuses the existing `SurveyTask` model and the P1a workflow service (`apps.surveying.workflow`) with no schema change. | Developer 1 (backend) |
| 2026-12-20 | Phase 3 — P1d Survey GIS file management: added section 11.8 (nested GIS-file list/upload/download/delete, role-scoped permission matrix, extension allow-list and 25 MiB cap, server-derived SHA-256 checksum and uploader, per-task duplicate + concurrency protection, private storage with no public URLs, authorization-checked streamed download, atomic audit and rollback-safe cleanup). Reuses the existing `GISFile` model with no schema change. | Developer 1 (backend) |
| 2026-12-22 | Phase 2 — P2 Appointment management: added section 13 (endpoints, read representations, booking rules, lifecycle, rescheduling, schedule configuration/slot generation, slot lookup, permission matrix, concurrency/timezone and audit events) and section 13.10 Django Admin governance (inspection-only models, staff + MANAGER/ADMINISTRATOR role gate, workflow-backed audited schedule deactivation action with POST confirmation). Reuses the existing appointment models with no schema change. | Developer 1 (backend) |
| 2026-12-22 | Phase 2 — P2 Land/GIS Stage 1 (documentation only): added section 14 (land/parcel read API — four read-only `GET` endpoints for parcels and buildings, role permissions with `APPLICANT` refused `403`, role-gated ownership visibility limited to MANAGER/ADMINISTRATOR/REGISTRATION_OFFICER, lean list and full detail representations, nested relationship/boundary/application-link shapes, pagination/search/filtering/ordering, HTTP status behaviour, prohibited write operations, geometry/GeoJSON and official-CRS exclusions, and integration boundaries with application, surveying, certificates and central integration). Documentation only — no schema change and no endpoints implemented. | Developer 1 (backend) |
| 2026-12-22 | Phase 2 — P2 Land/GIS Stage 1 contract revision (section 14): applied the final privacy and field decisions — internal `notes`/`remarks`/`reference_description` returned only to MANAGER/ADMINISTRATOR/REGISTRATION_OFFICER and omitted for CADASTRAL_SURVEYOR across parcel detail, buildings, relationships, boundary references and application links; building responses now expose `land_parcel_id` and `land_parcel_local_reference` (no geometry); ownership nested `person` reduced to `id` and `full_name` (`national_id`/`phone`/`email` excluded). Documentation only. | Developer 1 (backend) |
