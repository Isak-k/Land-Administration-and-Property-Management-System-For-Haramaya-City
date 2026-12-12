import { NavLink } from "react-router";
import { NAV_ITEMS } from "@/components/layout/nav-items";
import { cn } from "@/lib/utils";

interface SidebarProps {
  /** Rendered inside a mobile overlay drawer instead of the static column. */
  asMobileDrawer?: boolean;
  onNavigate?: () => void;
}

/**
 * Primary navigation. Static column on desktop; the mobile variant is
 * rendered inside an overlay drawer toggled from the header.
 */
export function Sidebar({ asMobileDrawer = false, onNavigate }: SidebarProps) {
  return (
    <nav aria-label="Primary" className="flex flex-col gap-1 p-3">
      {NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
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
      })}
    </nav>
  );
}
