import { Outlet } from "react-router";
import { Header } from "@/components/layout/header";
import { Sidebar } from "@/components/layout/sidebar";

/**
 * Desktop-first application shell: persistent header, static sidebar on
 * desktop (drawer navigation on small screens), and a main content outlet.
 */
export function AppShell() {
  return (
    <div className="flex min-h-screen flex-col bg-background">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-sm focus:text-primary-foreground"
      >
        Skip to main content
      </a>
      <Header />
      <div className="flex flex-1">
        <aside className="sticky top-14 hidden h-[calc(100vh-3.5rem)] w-60 shrink-0 border-r border-border bg-card md:block">
          <Sidebar />
        </aside>
        <main id="main-content" className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>
      <footer className="border-t border-border bg-card px-4 py-3 text-xs text-muted-foreground md:px-6">
        Haramaya City Land Administration and Property Management System —
        authorized use only. Confidential land records and applicant data.
      </footer>
    </div>
  );
}
