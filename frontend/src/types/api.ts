/**
 * Shared API request/response types.
 *
 * Phase 1 deliberately defines only transport-level shapes. Business
 * resources (applications, appointments, parcels, certificates, survey tasks)
 * will be typed here once docs/API/API_CONTRACT.md is agreed with the
 * backend developer. Do not invent endpoint payloads in the frontend.
 */

/** Machine-readable failure classification used across the UI. */
export type ApiErrorCode =
  | "not_configured"
  | "network"
  | "unauthorized"
  | "forbidden"
  | "not_found"
  | "validation"
  | "server"
  | "unknown";

/** Consistent error shape surfaced by the API client and UI components. */
export interface ApiErrorShape {
  code: ApiErrorCode;
  /** Human-readable, display-safe message. */
  message: string;
  /** HTTP status when a response was received, otherwise null. */
  status: number | null;
  /** Optional structured details (e.g. per-field validation errors). */
  details?: unknown;
}

/** Successful JSON response envelope is intentionally left to the contract. */
export type ApiResponseBody = unknown;
