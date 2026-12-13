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

## 10. Health endpoints (unchanged)

| Method | Path | Auth | Returns |
|---|---|---|---|
| GET | `/api/health/` | Public | `{ "status": "ok" }` |
| GET | `/api/health/ready/` | Public | `{ "status": "ready" }` or `503 { "status": "unavailable" }` |

---

## 11. Resolved decisions (2026-12-13) and remaining open questions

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

## 12. Change log

| Date | Change | Author |
|---|---|---|
| 2026-12-12 | Initial Phase 2 draft for review. | Developer 1 (backend) |
| 2026-12-13 | Aligned with the implementation: `PATCH /api/accounts/users/{id}/` accepts `email`/`role_code` only (no `person` editing); documented POST/PATCH response shape; login throttle marked enabled; CORS/CSRF section marked verified. | Developer 1 (backend) |
| 2026-12-13 | Recorded project-owner decisions: applicant self-registration + Registration-Officer approval workflow, documented as planned (section 5.5); OpenAPI deferred to a later phase; `Person` reuse and staff-account association documented (sections 7.1, 8, 11). | Developer 1 (backend) |
| 2026-12-13 | Implemented existing-Person association: `POST /api/accounts/users/` now requires `person_id` referencing an existing `Person` (created via `POST /api/people/`); documented request format, validation rules and error responses (section 7.1); updated reuse notes (section 8) and decision 4 (section 11). | Developer 1 (backend) |
