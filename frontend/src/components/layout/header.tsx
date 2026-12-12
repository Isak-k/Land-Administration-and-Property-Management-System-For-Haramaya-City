import { Landmark, Menu, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Sidebar } from "@/components/layout/sidebar";
import { useIsMobile } from "@/hooks/use-mobile";
import { env } from "@/lib/env";

/**
 * Application header. Includes the mobile navigation toggle; authentication
 * controls are added in a later phase alongside the agreed auth contract.
 */
export function Header() {
  const isMobile = useIsMobile();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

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

        <span className="ml-auto hidden rounded-full bg-secondary px-3 py-1 text-xs font-medium text-secondary-foreground md:inline-flex">
          Internal staff portal
        </span>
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
