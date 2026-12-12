# services/

Transport-layer modules that call the backend through the shared API client
(`src/lib/api`). Each module owns one bounded area of the agreed API and
returns typed, normalized data — no React, no hooks.

Conventions:

- Import `apiClient` from `@/lib/api`; never hardcode hosts or URLs.
- Only implement endpoints that exist in `docs/API/API_CONTRACT.md` (repo
  root) or that the backend developer has confirmed in writing. Phase 1
  references only `GET /api/health/`.
- Normalize backend payloads here so UI code never depends on raw response
  shapes.
- While a business endpoint is still being built, you may add a development
  mock **adapter** in `src/services/dev/` that is clearly named `*.mock.ts`,
  exported behind an explicit opt-in flag, and labeled as a development mock
  in its doc block and in the UI. Never mix mock data into production paths,
  and never present mock payloads as live backend data.
