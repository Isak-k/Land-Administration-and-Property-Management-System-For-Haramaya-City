import { createBrowserRouter, type RouteObject } from "react-router";
import { AppShell } from "@/components/layout/app-shell";
import { HomePage } from "@/pages/home-page";
import { NotFoundPage } from "@/pages/not-found-page";
import { PlaceholderPage } from "@/pages/placeholder-page";

/**
 * Route table for the application shell.
 *
 * Placeholder routes exist so navigation structure is verifiable end to end;
 * each renders a clearly labeled "later phase" page until the corresponding
 * workflow and endpoints are agreed.
 */
export const appRoutes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    children: [
      { index: true, element: <HomePage /> },
      {
        path: "applications",
        element: (
          <PlaceholderPage
            title="Applications"
            description="Land service applications submitted online or registered at the office by a Registration Officer."
          />
        ),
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
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];

export function createAppRouter() {
  return createBrowserRouter(appRoutes);
}
