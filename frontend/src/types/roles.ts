/**
 * Frontend role vocabulary for routing and navigation.
 *
 * PROVISIONAL: the codes below are frontend working values for building the
 * role-aware navigation and route-guard structure. They are NOT confirmed
 * backend role codes. The authoritative role codes, names, and permissions
 * must come from docs/API/API_CONTRACT.md once agreed with the backend
 * developer, at which point this module is updated to match exactly.
 *
 * Nothing here defines backend permissions. The backend remains the source
 * of truth for authorization; the frontend only shapes navigation and gives
 * users clear access-denied feedback.
 */

/** The five approved system roles. Do not rename, combine, or extend. */
export const ROLE_CODES = [
  "APPLICANT",
  "REGISTRATION_OFFICER",
  "MANAGER",
  "CADASTRAL_SURVEYOR",
  "ADMINISTRATOR",
] as const;

export type RoleCode = (typeof ROLE_CODES)[number];

/**
 * Role value carried by the (placeholder) frontend session. "UNKNOWN" marks
 * an authenticated account whose role the frontend does not recognize;
 * such sessions receive access-denied feedback instead of silent access.
 */
export type SessionRole = RoleCode | "UNKNOWN";

/** Display labels for the approved roles. */
export const ROLE_LABELS: Readonly<Record<RoleCode, string>> = {
  APPLICANT: "Applicant",
  REGISTRATION_OFFICER: "Registration Officer",
  MANAGER: "Manager",
  CADASTRAL_SURVEYOR: "Cadastral Surveyor",
  ADMINISTRATOR: "Administrator",
};

/** Route of each role's dashboard landing page. */
export const DASHBOARD_ROUTES: Readonly<Record<RoleCode, string>> = {
  APPLICANT: "/dashboard/applicant",
  REGISTRATION_OFFICER: "/dashboard/registration-officer",
  MANAGER: "/dashboard/manager",
  CADASTRAL_SURVEYOR: "/dashboard/cadastral-surveyor",
  ADMINISTRATOR: "/dashboard/administrator",
};

/** Type guard for the provisional role codes. */
export function isRoleCode(value: unknown): value is RoleCode {
  return (
    typeof value === "string" &&
    (ROLE_CODES as readonly string[]).includes(value)
  );
}

/** Human-readable label for any session role, including unrecognized ones. */
export function roleLabel(role: SessionRole | null | undefined): string {
  return role !== null && role !== undefined && isRoleCode(role)
    ? ROLE_LABELS[role]
    : "Unrecognized role";
}
