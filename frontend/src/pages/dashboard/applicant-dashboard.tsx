import { PageContainer } from "@/components/layout/page-container";
import {
  DashboardDataNotice,
  DashboardEntryPoints,
  type DashboardEntryPoint,
} from "@/pages/dashboard/dashboard-shared";

const ENTRY_POINTS: readonly DashboardEntryPoint[] = [
  {
    label: "My applications",
    description:
      "Track submitted land service applications and their current status. Online applicants bring original supporting documents to the office for physical verification.",
    to: "/applications",
  },
  {
    label: "Office appointments",
    description:
      "View upcoming office appointments and select available slots configured by the office.",
    to: "/appointments",
  },
  {
    label: "Certificates",
    description:
      "Follow certificate status and delivery for completed applications.",
    to: "/certificates",
  },
  {
    label: "Profile",
    description: "Review the account information associated with this login.",
    to: "/profile",
  },
];

/**
 * Applicant landing page. Applicants see entry points for their own
 * applications, appointments, certificates, and profile only — never other
 * applicants' records and never internal GIS maps.
 */
export function ApplicantDashboard() {
  return (
    <PageContainer
      title="Applicant dashboard"
      description="Your applications, office appointments, and certificate progress in one place."
    >
      <DashboardDataNotice />
      <DashboardEntryPoints points={ENTRY_POINTS} />
      <p className="max-w-3xl text-sm text-muted-foreground">
        Correction notices, survey appointment information, and certificate
        delivery details appear alongside applications once the agreed API
        contract provides those endpoints. Applicants only ever see their own
        records.
      </p>
    </PageContainer>
  );
}
