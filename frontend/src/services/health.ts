import { apiClient } from "@/lib/api";

/**
 * Backend health check.
 *
 * This is the only backend endpoint referenced by the frontend foundation,
 * because it is the sole endpoint documented by the backend README for
 * phase 1: `GET /api/health/` (relative to VITE_API_BASE_URL). Business
 * endpoints will be added only after docs/API/API_CONTRACT.md is agreed.
 */
export interface SystemHealth {
  /** Normalized availability indicator; never trusts arbitrary body fields. */
  available: boolean;
}

export async function fetchSystemHealth(signal?: AbortSignal): Promise<SystemHealth> {
  const body = await apiClient.request<{ status?: unknown }>({
    path: "/health/",
    signal,
  });
  return {
    available:
      typeof body?.status === "string" &&
      body.status.toLowerCase() === "ok",
  };
}
