import { PageContainer } from "@/components/layout/page-container";
import {
  DashboardDataNotice,
  DashboardEntryPoints,
  type DashboardEntryPoint,
} from "@/pages/dashboard/dashboard-shared";

const ENTRY_POINTS: readonly DashboardEntryPoint[] = [
  {
    label: "Application decisions",
    description:
      "Accept applications, reject them with a reason, or return them for correction.",
    to: "/applications/decide",
  },
  {
    label: "Applications requiring correction",
    description:
      "Track applications returned for correction and their resubmission status.",
    to: "/applications/decide",
  },
  {
    label: "Appointment configuration",
    description:
      "Configure office working days, working hours, appointment duration, and capacity.",
    to: "/appointments",
  },
  {
    label: "Survey assignments",
    description:
      "Assign survey tasks and survey dates to Cadastral Surveyors.",
    to: "/surveys",
  },
  {
    label: "Survey reviews",
    description:
      "Review uploaded survey results and return them for correction when needed.",
    to: "/surveys",
  },
  {
    label: "Central submissions",
    description:
      "Submit approved information to the external Central Land Administration Server and follow confirmation of official Land IDs and certificates.",
    to: "/central-submissions",
  },
  {
    label: "Certificate authorization",
    description:
      "Review certificates returned by the central authority and authorize issuance.",
    to: "/certificates",
  },
  {
    label: "Land parcels",
    description:
      "Access parcel records, ownership, and transfer history for authorized staff.",
    to: "/parcels",
  },
];

/** Manager landing page for decision, assignment, and authorization queues. */
export function ManagerDashboard() {
  return (
    <PageContainer
      title="Manager dashboard"
      description="Decision queues and office administration entry points for the land administration office."
    >
      <DashboardDataNotice />
      <DashboardEntryPoints points={ENTRY_POINTS} />
      <p className="max-w-3xl text-sm text-muted-foreground">
        Managers never assign legal identifiers themselves: official Land IDs
        and certificates are confirmed by the central authority. Only actions
        supported by the agreed backend contract will be enabled here.
      </p>
    </PageContainer>
  );
}
