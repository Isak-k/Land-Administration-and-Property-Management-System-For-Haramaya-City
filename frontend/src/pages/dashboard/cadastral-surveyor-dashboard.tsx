import { PageContainer } from "@/components/layout/page-container";
import {
  DashboardDataNotice,
  DashboardEntryPoints,
  type DashboardEntryPoint,
} from "@/pages/dashboard/dashboard-shared";

const ENTRY_POINTS: readonly DashboardEntryPoint[] = [
  {
    label: "Assigned survey tasks",
    description:
      "View survey tasks assigned by the Manager and their scheduled survey dates.",
    to: "/surveys",
  },
  {
    label: "GIS export and report uploads",
    description:
      "Upload GIS exports and survey reports produced in external GIS software through the web application.",
    to: "/surveys",
  },
  {
    label: "Profile",
    description: "Review the account information associated with this login.",
    to: "/profile",
  },
];

/** Cadastral Surveyor landing page for assigned field-survey work. */
export function CadastralSurveyorDashboard() {
  return (
    <PageContainer
      title="Cadastral Surveyor dashboard"
      description="Assigned survey tasks, survey dates, and upload points for processed GIS results."
    >
      <DashboardDataNotice />
      <DashboardEntryPoints points={ENTRY_POINTS} />
      <p className="max-w-3xl text-sm text-muted-foreground">
        Survey measurement and processing happen outside the browser in QGIS;
        this portal only lists assignments and receives compatible exports
        and reports.
      </p>
    </PageContainer>
  );
}
