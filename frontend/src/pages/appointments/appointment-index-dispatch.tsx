import { PlaceholderPage } from "@/pages/placeholder-page";
import { useAuth } from "@/auth/use-auth";
import { ApplicantAppointmentsPage } from "@/pages/appointments/applicant-appointments-page";
import { OfficerAppointmentsPage } from "@/pages/appointments/officer-appointments-page";
import { ManagerAppointmentsPage } from "@/pages/appointments/manager-appointments-page";

/**
 * Renders the appropriate appointments page for the current session role.
 *
 * The route guard (RequireRoles) already enforces who may reach the section;
 * this component only chooses which role view to show. It lives in its own
 * module so the route table stays free of component definitions.
 */
export function AppointmentIndexDispatch() {
  const { role } = useAuth();

  if (role === "APPLICANT") return <ApplicantAppointmentsPage />;
  if (role === "REGISTRATION_OFFICER") return <OfficerAppointmentsPage />;
  if (role === "MANAGER") return <ManagerAppointmentsPage />;

  return (
    <PlaceholderPage
      title="Appointments"
      description="Appointments are available for Applicants, Registration Officers, and Managers."
    />
  );
}
