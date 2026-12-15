import { PageContainer } from "@/components/layout/page-container";
import {
  DashboardDataNotice,
  DashboardEntryPoints,
  type DashboardEntryPoint,
} from "@/pages/dashboard/dashboard-shared";

const ENTRY_POINTS: readonly DashboardEntryPoint[] = [
  {
    label: "Employee accounts",
    description: "Manage staff accounts for the land administration office.",
    to: "/administration",
  },
  {
    label: "Roles and permissions",
    description:
      "Review role assignments for the five approved system roles.",
    to: "/administration",
  },
  {
    label: "Categories and document requirements",
    description:
      "Maintain service categories and the supporting documents each application requires.",
    to: "/administration",
  },
  {
    label: "System settings",
    description: "Review portal configuration maintained by administrators.",
    to: "/administration",
  },
  {
    label: "Profile",
    description: "Review the account information associated with this login.",
    to: "/profile",
  },
];

/**
 * Administrator landing page for account and configuration management.
 * Administration is configuration only; legal approval actions belong to the
 * Manager role, not to administrators.
 */
export function AdministratorDashboard() {
  return (
    <PageContainer
      title="Administrator dashboard"
      description="Account, role, category, document requirement, and system settings management."
    >
      <DashboardDataNotice />
      <DashboardEntryPoints points={ENTRY_POINTS} />
      <p className="max-w-3xl text-sm text-muted-foreground">
        The Administrator role carries no legal approval actions by default:
        application decisions, survey review, central submission, and
        certificate authorization remain with the Manager.
      </p>
    </PageContainer>
  );
}
