/**
 * Authentication wire types.
 *
 * These mirror the backend Phase 2 serializers exactly (see
 * docs/API/API_CONTRACT.md §6 and apps/accounts/serializers.py):
 *   - ``UserProfile``      <- UserProfileSerializer (GET /api/auth/me/, POST /api/auth/login/)
 *   - ``ProfileRole``      <- RoleBriefSerializer
 *   - ``ProfilePerson``    <- PersonProfileSerializer
 *
 * Role *codes* are not redefined here; ``RoleCode``/``isRoleCode`` remain the
 * single source of truth in types/roles.
 */

import { isRoleCode, type SessionRole } from "@/types/roles";

/** Brief role embedded in a user profile (backend RoleBriefSerializer). */
export interface ProfileRole {
  /** Backend role code, e.g. "MANAGER". Validated against RoleCode at runtime. */
  code: string;
  name: string;
}

/** Person subset embedded in a user profile (backend PersonProfileSerializer). */
export interface ProfilePerson {
  id: number;
  full_name: string;
  first_name: string | null;
  last_name: string | null;
  national_id: string | null;
  phone: string | null;
  email: string | null;
}

/**
 * The current-user profile returned by GET /api/auth/me/ and POST /api/auth/login/.
 *
 * ``role`` is null for accounts without a business role and ``person`` is null
 * for accounts not yet linked to a Person record.
 */
export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  is_active: boolean;
  is_staff: boolean;
  is_superuser: boolean;
  role: ProfileRole | null;
  person: ProfilePerson | null;
}

/**
 * Maps a profile to the frontend session role:
 *   - no profile / no role  -> null (no business role)
 *   - recognised code       -> that RoleCode
 *   - unrecognised code     -> "UNKNOWN" (never grants access; see route guards)
 */
export function sessionRoleFromProfile(
  profile: UserProfile | null | undefined,
): SessionRole | null {
  if (!profile || profile.role === null) {
    return null;
  }
  const code = profile.role.code;
  return isRoleCode(code) ? code : "UNKNOWN";
}
