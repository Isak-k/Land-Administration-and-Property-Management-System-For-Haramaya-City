# features/

Feature slices grouped by business area (e.g. `system/`). Each slice owns:

- `use-*.ts` — TanStack Query hooks and query keys.
- Components, schemas (Zod), and forms (React Hook Form) for that feature,
  composed from shared primitives in `src/components`.

Feature slices must stay aligned with the agreed API contract and the
approved role/status model. Do not invent business rules here; when a
workflow question is open, surface it to the project owner and the backend
developer instead of guessing in code.
