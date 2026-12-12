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
 * Phase 3A expands /applications with:
 *   /applications              — applicant's own list (ApplicantApplicationsPage)
 *   /applications/new          — new application wizard (all authenticated)
 *   /applications/:id          — applicant-visible detail (APPLICANT)
 *   /applications/review       — officer review queue (REGISTRATION_OFFICER)
 *   /applications/review/:id   — officer document-verification view
 *   /applications/walk-in      — walk-in registration form (REGISTRATION_OFFICER)
 *   /applications/decide       — manager decision queue (MANAGER)
 *   /applications/decide/:id   — manager accept/reject/return form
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
              // Applicant: own list + wizard + detail
              {
                index: true,
                element: (
                  <RequireRoles roles={["APPLICANT"]}>
                    <ApplicantApplicationsPage />
                  </RequireRoles>
                ),
              },
              {
                path: "new",
                element: <NewApplicationPage />,
              },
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

              // Officer: review queue, detail+verification, walk-in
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

              // Manager: decision queue + manager review form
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
          // Other sections (placeholders until later phases)
          // ----------------------------------------------------------------
          {
            path: "appointments",
            element: (
              <PlaceholderPage
                title="Appointments"
                description="Office appointment slots configured by the Manager and booked by applicants or Registration Officers."
              />
            ),
          },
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
            path: "surveys",
            element: (
              <RequireRoles roles={["MANAGER", "CADASTRAL_SURVEYOR"]}>
                <PlaceholderPage
                  title="Survey tasks"
                  description="Survey assignments and dates set by the Manager, plus GIS export and report uploads from surveyors."
                />
              </RequireRoles>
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
