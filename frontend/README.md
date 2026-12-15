# Haramaya Land Administration — frontend

React + TypeScript frontend foundation for the Haramaya City Land
Administration and Property Management System. This directory is owned by the
frontend developer; the Django backend under `backend/` is owned by another
developer and is never edited from here.

## Stack

| Concern | Choice |
| --- | --- |
| Build tool | Vite 7 |
| Language | TypeScript 5.9 (strict) |
| UI | React 19, Tailwind CSS 4, shadcn/ui-style primitives (Radix) |
| Routing | React Router 8 (library mode) |
| Data | TanStack Query 5 |
| Forms | React Hook Form + Zod (available for later phases) |
| Tests | Vitest + React Testing Library; Playwright for browser smoke tests |

Leaflet/React Leaflet is deliberately **not installed yet**; it will be added
only for authorized internal map views in a later phase. Applicants must not
receive internal GIS map access.

## Prerequisites

- Node.js `>= 22.12` (a current LTS is recommended)
- npm (a lockfile, `package-lock.json`, is committed — install with it)

## Setup

From the repository root (or from `frontend/`, both work):

```bash
npm ci
cp .env.example .env   # run from frontend/
```

`frontend/.env` is git-ignored. `VITE_API_BASE_URL` should point at the
locally running Django backend, for example `http://127.0.0.1:8000/api`
(backend health endpoint: `GET /api/health/`). Only `VITE_`-prefixed
variables are exposed to the client bundle, so they must never contain
secrets or credentials — the `.env.example` file documents the safe values.

## Commands

Run from `frontend/`:

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the Vite development server |
| `npm run build` | Type-check, then produce the production bundle in `dist/` |
| `npm run preview` | Serve the production bundle locally |
| `npm run typecheck` | `tsc -b` project-referenced type checking |
| `npm run lint` | ESLint over `src/` and config files |
| `npm run test` | Vitest unit/component tests (single run) |
| `npm run test:watch` | Vitest in watch mode |
| `npm run e2e` | Playwright browser smoke tests (see notes below) |

### Playwright notes

Browser binaries are not installed by `npm ci`. Once per machine:

```bash
npx playwright install chromium
```

The Playwright web server configures itself (`playwright.config.ts`) to build
and preview the app on `http://127.0.0.1:4173`, so `npm run e2e` needs no
manual server. CI installs the browser before running the suite.

## Project structure

```
frontend/src/
  app/          application root: App component and global providers
  components/
    ui/         shadcn/ui-style primitives (button, card, dialog, input, …)
    layout/     application shell, header, sidebar, page container
    common/     loading, empty, error, and confirmation states
  features/     feature slices (e.g. system/) with query hooks and keys
  hooks/        reusable hooks (e.g. use-mobile)
  lib/          env config, API client, query client, utilities
  pages/        route page components
  routes/       route table built on React Router
  services/     transport modules over the shared API client (see its README)
  types/        shared API/domain types
  test/         Vitest setup and render helpers
frontend/e2e/   Playwright browser specs
```

## Working with the backend API

The frontend must not invent endpoints, fields, statuses, or roles. Phase 1
references exactly one backend endpoint, `GET /api/health/`, which the
backend README documents; the overview page renders its loading, error, and
success states. Business integrations wait for the agreed contract at
`docs/API/API_CONTRACT.md` (repository root) — update that file only
together with the backend developer.

Until an endpoint exists, keep development fixtures in clearly named mock
adapters under `src/services/dev/` (`*.mock.ts`, opt-in, labeled as
development mocks both in code and in the UI). Never present mock payloads as
live backend data.

## Conventions

- Import aliases use `@/` mapped to `src/`.
- Shared UI states (loading, empty, error, confirmation) come from
  `src/components/common/`; reuse them instead of hand-rolled variants.
- All API calls go through the centralized client in `src/lib/api`, which
  normalizes failures into the shared `ApiError` shape (`src/types/api.ts`).
- Accessibility: semantic landmarks, labeled controls, visible focus rings,
  status/alert roles, and a skip-to-content link are part of the shell.
- The UI is desktop-first and responsive to tablet/phone widths; the sidebar
  collapses into a header drawer below `768px`.

## Phase 2A — role structure without authentication

Phase 2A adds the role-based frontend structure while authentication waits
for the API contract:

- `src/types/roles.ts` — the five approved roles as **provisional frontend
  codes** (`APPLICANT`, `REGISTRATION_OFFICER`, `MANAGER`,
  `CADASTRAL_SURVEYOR`, `ADMINISTRATOR`), their labels, and per-role
  dashboard routes. These codes are renamed to match the backend contract
  exactly once it is agreed; they are presentation vocabulary, never
  permissions.
- `src/auth/auth-context.tsx` — an in-memory **placeholder** session holding
  at most a preview role. It performs no authentication, holds no
  credentials or tokens, and persists nothing. The development-only role
  chooser lives on `/login` and is hidden in production builds.
- `src/routes/guards.tsx` — `RequireAuth` (redirects unauthenticated visits
  to `/login`) and `RequireRoles` (renders the access-denied page for other
  or unrecognized roles). Guards shape UX only; the backend remains the
  authorization boundary.
- `src/pages/access-denied-page.tsx` — explicit 403-style feedback for
  authenticated sessions outside their role.
- `src/pages/dashboard/` — five role dashboards plus a role-aware index at
  `/dashboard`. Every dashboard shows entry points for that role's approved
  workflow and renders a persistent notice that no live records are shown;
  live data replaces it only after contract-backed endpoints exist.
- `src/components/layout/nav-items.ts` — navigation entries carry the
  provisional roles they are visible to; `navItemsForRole` filters the
  sidebar per session. Without a recognized role the sidebar explains that
  navigation is unavailable rather than showing links.
- New guarded placeholder sections: `/surveys` (manager + surveyor),
  `/central-submissions` (manager), `/administration` (administrator), and
  `/profile`.

No backend endpoints are called beyond `GET /api/health/`; no mock records
are presented as real data; applicant navigation never links to internal
GIS, parcel, or staff workflows.
