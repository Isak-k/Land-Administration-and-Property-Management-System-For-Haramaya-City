import { PlaceholderPage } from "@/pages/placeholder-page";
import { useAuth } from "@/auth/use-auth";
import { ManagerSurveysPage } from "@/pages/surveys/manager-surveys-page";
import { SurveyorSurveysPage } from "@/pages/surveys/surveyor-surveys-page";

/**
 * Renders the appropriate survey page for the current session role.
 *
 * The route guard (RequireRoles) already enforces who may reach the section;
 * this component only chooses which role view to show.
 */
export function SurveyIndexDispatch() {
  const { role } = useAuth();

  if (role === "MANAGER") return <ManagerSurveysPage />;
  if (role === "CADASTRAL_SURVEYOR") return <SurveyorSurveysPage />;

  return (
    <PlaceholderPage
      title="Survey tasks"
      description="Survey task management is available for Managers and Cadastral Surveyors."
    />
  );
}
