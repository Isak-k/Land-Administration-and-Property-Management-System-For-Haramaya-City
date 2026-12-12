import { Link } from "react-router";
import { Info } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

/** One entry point advertised on a role dashboard. */
export interface DashboardEntryPoint {
  label: string;
  description: string;
  /** Destination inside the portal (an existing placeholder route in 2A). */
  to: string;
}

/**
 * Shared building blocks for the five role dashboards so every dashboard has
 * the same layout, density, and states.
 */

export function DashboardEntryPoints({ points }: { points: readonly DashboardEntryPoint[] }) {
  return (
    <section aria-label="Dashboard entry points" className="grid gap-4 sm:grid-cols-2">
      {points.map((point) => (
        <Card key={`${point.to}-${point.label}`}>
          <CardHeader>
            <CardTitle>{point.label}</CardTitle>
            <CardDescription>{point.description}</CardDescription>
          </CardHeader>
          <CardContent>
            <Button asChild variant="outline" size="sm">
              <Link to={point.to}>Open</Link>
            </Button>
          </CardContent>
        </Card>
      ))}
    </section>
  );
}

/**
 * Persistent, explicit statement that no live records are shown in Phase 2A.
 * Every dashboard renders it; live data replaces it only once the agreed
 * API contract and backend endpoints exist.
 */
export function DashboardDataNotice() {
  return (
    <Card data-testid="dashboard-data-notice">
      <CardContent className="flex items-start gap-3 pt-6">
        <Info className="mt-0.5 size-5 shrink-0 text-muted-foreground" aria-hidden="true" />
        <p className="text-sm text-muted-foreground">
          Live records will appear here once the agreed API contract and backend
          endpoints are available. Nothing on this page represents real system
          data.
        </p>
      </CardContent>
    </Card>
  );
}
