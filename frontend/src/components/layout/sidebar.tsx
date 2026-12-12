import { NavLink } from "react-router";
import { navItemsForRole } from "@/components/layout/nav-items";
import { useAuth } from "@/auth/use-auth";
import { cn } from "@/lib/utils";

interface SidebarProps {
  /** Rendered inside a mobile overlay drawer instead of the static column. */
  asMobileDrawer?: boolean;
  onNavigate?: () => void;
}

/**
 * Primary navigation. Static column on desktop; the mobile variant is
 * rendered inside an overlay drawer toggled from the header. Entries reflect
 * the signed-in role; without a recognized role the sidebar explains that
 * navigation is unavailable instead of showing links.
 */
export function Sidebar({ asMobileDrawer = false, onNavigate }: SidebarProps) {
  const { role } = useAuth();
  const items = navItemsForRole(role);

  return (
    <nav aria-label="Primary" className="flex flex-col gap-1 p-3">
      {items.length === 0 ? (
        <p className="px-3 py-2 text-xs text-muted-foreground" data-testid="sidebar-empty">
          Navigation is available after signing in with a recognized role.
        </p>
      ) : (
        items.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={`${item.to}-${item.label}`}
              to={item.to}
              end={item.to === "/"}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60",
                  isActive
                    ? "bg-primary/10 text-accent-foreground"
                    : "text-foreground/80 hover:bg-accent hover:text-accent-foreground",
                  asMobileDrawer && "px-3 py-3 text-base",
                )
              }
            >
              <Icon className="size-4 shrink-0" aria-hidden="true" />
              {item.label}
            </NavLink>
          );
        })
      )}
    </nav>
  );
}
