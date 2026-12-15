import {
  BadgeCheck,
  CalendarDays,
  FileText,
  FolderOpen,
  Home,
  LandPlot,
  LayoutDashboard,
  Map as MapIcon,
  Ruler,
  Send,
  Settings,
  User,
  type LucideIcon,
} from "lucide-react";
import { ROLE_CODES, type RoleCode, type SessionRole } from "@/types/roles";

/**
 * Primary navigation of the portal, structured per role.
 *
 * Each entry lists the provisional roles that may see it. Visibility here is
 * presentation only — it never substitutes for backend authorization, which
 * remains the security boundary for confidential records and GIS data.
 * Routes themselves are additionally wrapped in role guards where a section
 * belongs to specific roles.
 */
export interface NavItem {
  label: string;
  /** react-router destination path. */
  to: string;
  icon: LucideIcon;
  /** Provisional roles for which the entry is visible. */
  roles: readonly RoleCode[];
}

/** Full navigation table. */
export const NAV_ITEMS: readonly NavItem[] = [
  { label: "Overview", to: "/", icon: Home, roles: ROLE_CODES },
  { label: "Dashboard", to: "/dashboard", icon: LayoutDashboard, roles: ROLE_CODES },
  {
    label: "Applications",
    to: "/applications",
    icon: FileText,
    roles: ["APPLICANT", "REGISTRATION_OFFICER", "MANAGER"],
  },
  {
    label: "Appointments",
    to: "/appointments",
    icon: CalendarDays,
    roles: ["APPLICANT", "REGISTRATION_OFFICER", "MANAGER"],
  },
  {
    label: "Documents",
    to: "/documents",
    icon: FolderOpen,
    roles: ["APPLICANT", "REGISTRATION_OFFICER", "MANAGER"],
  },
  {
    label: "Survey tasks",
    to: "/surveys",
    icon: Ruler,
    roles: ["MANAGER", "CADASTRAL_SURVEYOR"],
  },
  {
    label: "GIS map",
    to: "/gis",
    icon: MapIcon,
    roles: [
      "REGISTRATION_OFFICER",
      "MANAGER",
      "CADASTRAL_SURVEYOR",
      "ADMINISTRATOR",
    ],
  },
  {
    label: "Central submissions",
    to: "/central-submissions",
    icon: Send,
    roles: ["MANAGER"],
  },
  {
    label: "Land parcels",
    to: "/parcels",
    icon: LandPlot,
    roles: ["REGISTRATION_OFFICER", "MANAGER", "CADASTRAL_SURVEYOR", "ADMINISTRATOR"],
  },
  {
    label: "Certificates",
    to: "/certificates",
    icon: BadgeCheck,
    roles: ["APPLICANT", "REGISTRATION_OFFICER", "MANAGER"],
  },
  {
    label: "Administration",
    to: "/administration",
    icon: Settings,
    roles: ["ADMINISTRATOR"],
  },
  { label: "Profile", to: "/profile", icon: User, roles: ROLE_CODES },
] as const;

/**
 * Navigation visible to a session role. Sessions without a recognized role
 * (unauthenticated or UNKNOWN) receive no navigation entries; the shell
 * explains why instead of showing links.
 */
export function navItemsForRole(role: SessionRole | null): readonly NavItem[] {
  if (role === null || role === "UNKNOWN") {
    return [];
  }

  return NAV_ITEMS.filter((item) =>
    (item.roles as readonly string[]).includes(role),
  );
}
