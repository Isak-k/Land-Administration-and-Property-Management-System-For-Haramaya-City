import { Link, Landmark, LogIn, LogOut, Menu, X } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { Button } from "@/components/ui/button";
import { Sidebar } from "@/components/layout/sidebar";
import { useIsMobile } from "@/hooks/use-mobile";
import { env } from "@/lib/env";
import { useAuth } from "@/auth/use-auth";
import { roleLabel } from "@/types/roles";

/**
 * Application header, including the mobile navigation toggle and the session
 * area. The session area shows the authenticated user's name and role, and
 * signs out through POST /api/auth/logout/.
 */
export function Header() {
  const isMobile = useIsMobile();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const navigate = useNavigate();
  const { authenticated, user, role, logout } = useAuth();

  const displayName = user?.full_name ?? roleLabel(role);

  async function handleSignOut() {
    if (signingOut) return;
    setSigningOut(true);
    try {
      // Clears local auth state even if the request fails, so the UI never
      // stays in a stale authenticated state.
      await logout();
    } finally {
      setSigningOut(false);
      navigate("/login", { replace: true });
    }
  }

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-card">
      <div className="flex h-14 items-center gap-3 px-4 md:px-6">
        {isMobile ? (
          <Button
            variant="ghost"
            size="icon"
            aria-label={mobileNavOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileNavOpen}
            aria-controls="mobile-navigation"
            onClick={() => setMobileNavOpen((open) => !open)}
          >
            {mobileNavOpen ? (
              <X className="size-5" aria-hidden="true" />
            ) : (
              <Menu className="size-5" aria-hidden="true" />
            )}
          </Button>
        ) : null}

        <div className="flex items-center gap-2">
          <Landmark className="size-5 text-primary" aria-hidden="true" />
          <span className="text-sm font-semibold tracking-tight md:text-base">
            {env.VITE_APP_NAME}
          </span>
        </div>

        <div className="ml-auto flex items-center gap-2">
          <span
            data-testid="session-indicator"
            className="hidden rounded-full bg-secondary px-3 py-1 text-xs font-medium text-secondary-foreground md:inline-flex"
          >
            {authenticated ? `${displayName} — ${roleLabel(role)}` : "Not signed in"}
          </span>
          {authenticated ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => void handleSignOut()}
              disabled={signingOut}
              aria-label="Sign out"
            >
              <LogOut className="size-4" aria-hidden="true" />
              {signingOut ? "Signing out…" : "Sign out"}
            </Button>
          ) : (
            <Button asChild variant="outline" size="sm">
              <Link to="/login">
                <LogIn className="size-4" aria-hidden="true" />
                Sign in
              </Link>
            </Button>
          )}
        </div>
      </div>

      {isMobile && mobileNavOpen ? (
        <div
          id="mobile-navigation"
          className="border-t border-border bg-card"
          data-testid="mobile-navigation"
        >
          <Sidebar asMobileDrawer onNavigate={() => setMobileNavOpen(false)} />
        </div>
      ) : null}
    </header>
  );
}
