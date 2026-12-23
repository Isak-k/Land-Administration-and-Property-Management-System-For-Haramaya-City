/**
 * Authentication service — the single place that talks to the backend auth API.
 *
 * Endpoints (docs/API/API_CONTRACT.md §5):
 *   GET  /api/auth/csrf/            -> 204, sets the csrftoken cookie
 *   POST /api/auth/login/           -> 200 UserProfile
 *   POST /api/auth/logout/          -> 204
 *   GET  /api/auth/me/              -> 200 UserProfile
 *   POST /api/auth/password/change/ -> 200 { detail }
 *
 * The backend authenticates with a session cookie (never a token in the body),
 * so the client always sends ``credentials: "include"``. CSRF is bootstrapped
 * with GET /api/auth/csrf/ before the first unsafe request; afterwards the
 * token is read from the cookie and echoed in the X-CSRFToken header by the
 * API client. No credentials or tokens are ever written to storage.
 */

import { apiClient } from "@/lib/api";
import type { UserProfile } from "@/types/auth";

/** Bootstraps the CSRF cookie. Required before the first POST/PUT/PATCH/DELETE. */
export async function getCsrf(): Promise<void> {
  await apiClient.request<void>({ path: "/auth/csrf/" });
}

/** Signs in and returns the authenticated user's profile. */
export async function login(email: string, password: string): Promise<UserProfile> {
  await getCsrf();
  return apiClient.request<UserProfile>({
    method: "POST",
    path: "/auth/login/",
    body: { email, password },
  });
}

/** Ends the server session. Resolves on 204. */
export async function logout(): Promise<void> {
  await apiClient.request<void>({ method: "POST", path: "/auth/logout/" });
}

/** Fetches the current user profile; rejects with a 401 ApiError when signed out. */
export async function getMe(signal?: AbortSignal): Promise<UserProfile> {
  return apiClient.request<UserProfile>({ path: "/auth/me/", signal });
}

/** Changes the current user's password. Resolves on 200. */
export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<void> {
  await apiClient.request<void>({
    method: "POST",
    path: "/auth/password/change/",
    body: { current_password: currentPassword, new_password: newPassword },
  });
}
