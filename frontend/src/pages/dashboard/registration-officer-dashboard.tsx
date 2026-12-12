import { PageContainer } from "@/components/layout/page-container";
import {
  DashboardDataNotice,
  DashboardEntryPoints,
  type DashboardEntryPoint,
} from "@/pages/dashboard/dashboard-shared";

const ENTRY_POINTS: readonly DashboardEntryPoint[] = [
  {
    label: "Application review queue",
    description:
      "Review submitted applications, register walk-in applicants, and record physical verification of original documents.",
    to: "/applications/review",
  },
  {
    label: "Walk-in registration",
    description: "Register a land service application for a walk-in applicant at the counter.",
    to: "/applications/walk-in",
  },
  {
    label: "Office appointment booking",
    description:
      "Book office appointment slots for walk-in applicants within the schedule configured by the Manager.",
    to: "/appointments",
  },
  {
    label: "Certificate printing and delivery",
    description:
      "Print authorized certificates and record scanned signed copies and applicant delivery.",
    to: "/certificates",
  },
  {
    label: "Profile",
    description: "Review the account information associated with this login.",
    to: "/profile",
  },
];

/** Registration Officer landing page for office counter workflows. */
export function RegistrationOfficerDashboard() {
  return (
    <PageContainer
      title="Registration Officer dashboard"
      description="Entry points for application intake, verification, appointments, and certificate issuance support."
    >
      <DashboardDataNotice />
      <DashboardEntryPoints points={ENTRY_POINTS} />
      <p className="max-w-3xl text-sm text-muted-foreground">
        Queue contents and task lists reflect backend permissions and endpoints
        once the agreed API contract lands; nothing here authorizes access on
        its own.
      </p>
    </PageContainer>
  );
}
