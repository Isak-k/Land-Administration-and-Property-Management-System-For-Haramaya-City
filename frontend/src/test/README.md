# test/

Shared test infrastructure.

- `setup.ts` — Vitest setup file: jest-dom matchers, automatic cleanup, and
  jsdom polyfills (e.g. `window.matchMedia`).
- `test-utils.tsx` — `renderWithProviders`, which wraps renders in an
  isolated TanStack Query provider.

Colocated component/route tests live next to the source files as
`*.test.tsx` / `*.test.ts`; browser end-to-end specs live in `frontend/e2e/`.
