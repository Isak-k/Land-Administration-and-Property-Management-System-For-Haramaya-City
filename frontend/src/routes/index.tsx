import { createBrowserRouter, type RouteObject } from "react-router";
import { AppShell } from "@/components/layout/app-shell";
import { HomePage } from "@/pages/home-page";
import { NotFoundPage } from "@/pages/not-found-page";
import { PlaceholderPage } from "@/pages/placeholder-page";
import { LoginPage } from "@/pages/login-page";

// Applications — applicant-facing
import { ApplicantApplicationsPage } from "@/pages/applications/applicant-applications-page";
import { NewApplicationPage } from "@/pages/applications/new-application-page";
import { ApplicationDetailPage } from "@/pages/applications/application-detail-page";

// Applications — officer-facing
import { OfficerQueuePage } from "@/pages/applications/officer-queue-page";
import { OfficerReviewPage } from "@/pages/applications/officer-review-page";
import { WalkInRegistrationPage } from "@/pages/applications/walkin-registration-page";

// Applications — manager-facing
import { ManagerQueuePage } from "@/pages/applications/manager-queue-page";
import { ManagerReviewPage } from "@/pages/applications/manager-review-page";

// Appointments
import { AppointmentIndexDispatch } from "@/pages/appointments/appointment-index-dispatch";
import { AppointmentDetailPage } from "@/pages/appointments/appointment-detail-page";
import { ManagerSchedulePage } from "@/pages/appointments/manager-schedule-page";

// Documents
import { DocumentIndexDispatch } from "@/pages/documents/document-index-dispatch";
import { DocumentDetailPage } from "@/pages/documents/document-detail-page";

// Surveys & GIS
import { SurveyIndexDispatch } from "@/pages/surveys/survey-index-dispatch";
import { SurveyDetailPage } from "@/pages/surveys/survey-detail-page";
import { GisMapPage } from "@/pages/surveys/gis-map-page";

// Auth & guards
import { RequireAuth, RequireRoles } from "@/routes/guards";

// Dashboards
import { DashboardIndexPage } from "@/pages/dashboard/dashboard-index";
import { ApplicantDashboard } from "@/pages/dashboard/applicant-dashboard";
import { RegistrationOfficerDashboard } from "@/pages/dashboard/registration-officer-dashboard";
import { ManagerDashboard } from "@/pages/dashboard/manager-dashboard";
import { CadastralSurveyorDashboard } from "@/pages/dashboard/cadastral-surveyor-dashboard";
import { AdministratorDashboard } from "@/pages/dashboard/administrator-dashboard";

/**
 * Route table for the application shell.
 *
 * Phase 3B adds document management and office appointment routes:
 *   /appointments               — role-dispatched appointment pages
 *   /appointments/schedule      — manager schedule configuration (MANAGER)
 *   /appointments/:id           — appointment details + status management
 *   /documents                  — role-dispatched document pages
 *   /documents/:id              — document details
 *
 * Phase 3C adds survey task management and the internal GIS map:
 *   /surveys                    — role-dispatched survey pages (MANAGER, CADASTRAL_SURVEYOR)
 *   /surveys/:id                — survey task details, progress, results, review
 *   /gis                        — authorized internal GIS map (office roles only)
 */
export const appRoutes: RouteObject[] = [
  { path: "/login", element: <LoginPage /> },
  {
    path: "/",
    element: <AppShell />,
    children: [
      {
        element: <RequireAuth />,
        children: [
          { index: true, element: <HomePage /> },

          // ----------------------------------------------------------------
          // Dashboards
          // ----------------------------------------------------------------
          {
            path: "dashboard",
            children: [
              { index: true, element: <DashboardIndexPage /> },
              {
                path: "applicant",
                element: (
                  <RequireRoles roles={["APPLICANT"]}>
                    <ApplicantDashboard />
                  </RequireRoles>
                ),
              },
              {
                path: "registration-officer",
                element: (
                  <RequireRoles roles={["REGISTRATION_OFFICER"]}>
                    <RegistrationOfficerDashboard />
                  </RequireRoles>
                ),
              },
              {
                path: "manager",
                element: (
                  <RequireRoles roles={["MANAGER"]}>
                    <ManagerDashboard />
                  </RequireRoles>
                ),
              },
              {
                path: "cadastral-surveyor",
                element: (
                  <RequireRoles roles={["CADASTRAL_SURVEYOR"]}>
                    <CadastralSurveyorDashboard />
                  </RequireRoles>
                ),
              },
              {
                path: "administrator",
                element: (
                  <RequireRoles roles={["ADMINISTRATOR"]}>
                    <AdministratorDashboard />
                  </RequireRoles>
                ),
              },
            ],
          },

          // ----------------------------------------------------------------
          // Applications — multi-role section
          // ----------------------------------------------------------------
          {
            path: "applications",
            children: [
              {
                index: true,
                element: (
                  <RequireRoles roles={["APPLICANT"]}>
                    <ApplicantApplicationsPage />
                  </RequireRoles>
                ),
              },
              { path: "new", element: <NewApplicationPage /> },
              {
                path: ":id",
                element: (
                  <RequireRoles roles={["APPLICANT"]}>
                    <ApplicationDetailPage
                      showCorrectionInstructions
                      backLabel="Back to my applications"
                    />
                  </RequireRoles>
                ),
              },
              {
                path: "review",
                children: [
                  {
                    index: true,
                    element: (
                      <RequireRoles roles={["REGISTRATION_OFFICER"]}>
                        <OfficerQueuePage />
                      </RequireRoles>
                    ),
                  },
                  {
                    path: ":id",
                    element: (
                      <RequireRoles roles={["REGISTRATION_OFFICER"]}>
                        <OfficerReviewPage />
                      </RequireRoles>
                    ),
                  },
                ],
              },
              {
                path: "walk-in",
                element: (
                  <RequireRoles roles={["REGISTRATION_OFFICER"]}>
                    <WalkInRegistrationPage />
                  </RequireRoles>
                ),
              },
              {
                path: "decide",
                children: [
                  {
                    index: true,
                    element: (
                      <RequireRoles roles={["MANAGER"]}>
                        <ManagerQueuePage />
                      </RequireRoles>
                    ),
                  },
                  {
                    path: ":id",
                    element: (
                      <RequireRoles roles={["MANAGER"]}>
                        <ManagerReviewPage />
                      </RequireRoles>
                    ),
                  },
                ],
              },
            ],
          },

          // ----------------------------------------------------------------
          // Appointments — role-aware section
          // ----------------------------------------------------------------
          {
            path: "appointments",
            children: [
              {
                index: true,
                element: (
                  <RequireRoles
                    roles={["APPLICANT", "REGISTRATION_OFFICER", "MANAGER"]}
                  >
                    {/* Role dispatch: each role sees its own view */}
                    <AppointmentIndexDispatch />
                  </RequireRoles>
                ),
              },
              {
                path: "schedule",
                element: (
                  <RequireRoles roles={["MANAGER"]}>
                    <ManagerSchedulePage />
                  </RequireRoles>
                ),
              },
              {
                path: ":id",
                element: (
                  <RequireRoles
                    roles={["APPLICANT", "REGISTRATION_OFFICER", "MANAGER"]}
                  >
                    <AppointmentDetailPage />
                  </RequireRoles>
                ),
              },
            ],
          },

          // ----------------------------------------------------------------
          // Documents — role-aware section
          // ----------------------------------------------------------------
          {
            path: "documents",
            children: [
              {
                index: true,
                element: (
                  <RequireRoles
                    roles={["APPLICANT", "REGISTRATION_OFFICER", "MANAGER"]}
                  >
                    <DocumentIndexDispatch />
                  </RequireRoles>
                ),
              },
              {
                path: ":id",
                element: (
                  <RequireRoles
                    roles={["APPLICANT", "REGISTRATION_OFFICER", "MANAGER"]}
                  >
                    <DocumentDetailPage />
                  </RequireRoles>
                ),
              },
            ],
          },

          // ----------------------------------------------------------------
          // Surveys & GIS — role-aware section
          // ----------------------------------------------------------------
          {
            path: "surveys",
            children: [
              {
                index: true,
                element: (
                  <RequireRoles roles={["MANAGER", "CADASTRAL_SURVEYOR"]}>
                    {/* Role dispatch: Manager view or Surveyor view */}
                    <SurveyIndexDispatch />
                  </RequireRoles>
                ),
              },
              {
                path: ":id",
                element: (
                  <RequireRoles roles={["MANAGER", "CADASTRAL_SURVEYOR"]}>
                    <SurveyDetailPage />
                  </RequireRoles>
                ),
              },
            ],
          },
          {
            path: "gis",
            element: (
              <RequireRoles
                roles={[
                  "REGISTRATION_OFFICER",
                  "MANAGER",
                  "CADASTRAL_SURVEYOR",
                  "ADMINISTRATOR",
                ]}
              >
                <GisMapPage />
              </RequireRoles>
            ),
          },

          // ----------------------------------------------------------------
          // Other sections (placeholders until later phases)
          // ----------------------------------------------------------------
          {
            path: "parcels",
            element: (
              <PlaceholderPage
                title="Land parcels"
                description="Parcel records, ownership, and transfer history. Internal GIS map views are planned for authorized officers only."
              />
            ),
          },
          {
            path: "certificates",
            element: (
              <PlaceholderPage
                title="Certificates"
                description="Certificates confirmed by the Central Land Administration Server and issued to applicants by authorized officers."
              />
            ),
          },
          {
            path: "central-submissions",
            element: (
              <RequireRoles roles={["MANAGER"]}>
                <PlaceholderPage
                  title="Central submissions"
                  description="Packages submitted to the external Central Land Administration Server and official confirmations."
                />
              </RequireRoles>
            ),
          },
          {
            path: "administration",
            element: (
              <RequireRoles roles={["ADMINISTRATOR"]}>
                <PlaceholderPage
                  title="Administration"
                  description="Employee accounts, roles, categories, document requirements, and system settings."
                />
              </RequireRoles>
            ),
          },
          {
            path: "profile",
            element: (
              <PlaceholderPage
                title="Profile"
                description="Account information for the signed-in user, using only fields provided by the agreed API contract."
              />
            ),
          },
        ],
      },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];

export function createAppRouter() {
  return createBrowserRouter(appRoutes);
}
