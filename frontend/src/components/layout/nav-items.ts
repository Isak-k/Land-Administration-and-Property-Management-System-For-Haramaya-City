import {
  BadgeCheck,
  CalendarDays,
  FileText,
  Home,
  LandPlot,
  type LucideIcon,
} from "lucide-react";

/**
 * Primary navigation sections of the portal.
 *
 * Phase 1 renders these as clearly-labeled placeholders. Route content,
 * visibility rules, and role-based access arrive with later phases once the
 * API contract and role permissions are agreed; do not treat these entries
 * as authorization decisions.
 */
export interface NavItem {
  label: string;
  /** react-router destination path. */
  to: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: readonly NavItem[] = [
  { label: "Overview", to: "/", icon: Home },
  { label: "Applications", to: "/applications", icon: FileText },
  { label: "Appointments", to: "/appointments", icon: CalendarDays },
  { label: "Land parcels", to: "/parcels", icon: LandPlot },
  { label: "Certificates", to: "/certificates", icon: BadgeCheck },
] as const;
