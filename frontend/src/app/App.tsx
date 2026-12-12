import { RouterProvider } from "react-router";
import { AppProviders } from "@/app/providers";
import { createAppRouter } from "@/routes";

export function App() {
  return (
    <AppProviders>
      <RouterProvider router={createAppRouter()} />
    </AppProviders>
  );
}
