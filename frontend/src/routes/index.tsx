import { createBrowserRouter, type RouteObject } from "react-router";
import { AppShell } from "@/components/layout/app-shell";
import { HomePage } from "@/pages/home-page";
import { NotFoundPage } from "@/pages/not-found-page";
import { PlaceholderPage } from "@/pages/placeholder-page";
import { LoginPage } from "@/pages/login-page";
import { ApplicationsPage } from "@/pages/applications/applications-page";
import { NewApplicationPage } from "@/pages/applications/new-application-page";
import { RequireAuth, RequireRoles } from "@/routes/guards";
import { DashboardIndexPage } from "@/pages/dashboard/dashboard-index";
import { ApplicantDashboard } from "@/pages/dashboard/applicant-dashboard";
import { RegistrationOfficerDashboard } from "@/pages/dashboard/registration-officer-dashboard";
import { ManagerDashboard } from "@/pages/dashboard/manager-dashboard";
import { CadastralSurveyorDashboard } from "@/pages/dashboard/cadastral-surveyor-dashboard";
import { AdministratorDashboard } from "@/pages/dashboard/administrator-dashboard";

/**
 * Route table for the application shell.
 *
 * Phase 2A adds the role-based structure: a public sign-in placeholder, a
 * protected area behind RequireAuth, per-role dashboards guarded by
 * RequireRoles, and role-restricted placeholder sections. Business workflows
 * remain clearly labeled placeholders until the API contract is agreed.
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
          {
            path: "applications",
            children: [
              { index: true, element: <ApplicationsPage /> },
              { path: "new", element: <NewApplicationPage /> },
            ],
          },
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
                  description="Survey assignments and dates set by the Manager, plus GIS export and report uploads from surveyors. Survey processing happens in external GIS software, not in the browser."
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
                  description="Packages submitted to the external Central Land Administration Server and the official confirmations returned by it."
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
                  description="Employee accounts, roles, categories, document requirements, and system settings. Legal approval actions stay with the Manager."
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
