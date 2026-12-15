import { PlaceholderPage } from "@/pages/placeholder-page";
import { useAuth } from "@/auth/use-auth";
import { ApplicantDocumentsPage } from "@/pages/documents/applicant-documents-page";
import { OfficerDocumentsPage } from "@/pages/documents/officer-documents-page";
import { ManagerDocumentsPage } from "@/pages/documents/manager-documents-page";

/**
 * Renders the appropriate documents page for the current session role.
 *
 * The route guard (RequireRoles) already enforces who may reach the section;
 * this component only chooses which role view to show.
 */
export function DocumentIndexDispatch() {
  const { role } = useAuth();

  if (role === "APPLICANT") return <ApplicantDocumentsPage />;
  if (role === "REGISTRATION_OFFICER") return <OfficerDocumentsPage />;
  if (role === "MANAGER") return <ManagerDocumentsPage />;

  return (
    <PlaceholderPage
      title="Documents"
      description="Document management is available for Applicants, Registration Officers, and Managers."
    />
  );
}
