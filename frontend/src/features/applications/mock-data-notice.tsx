import { Info } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";

/**
 * Persistent notice shown on every page that is backed by dev-mock data
 * rather than a live backend endpoint. It must never be hidden or removed
 * from mock-backed pages; it is removed only when real API calls replace
 * the mock query function.
 */
export function MockDataNotice() {
  return (
    <Card
      data-testid="mock-data-notice"
      className="border-warning/40 bg-warning/5"
    >
      <CardContent className="flex items-start gap-3 pt-4 pb-4">
        <Info className="mt-0.5 size-4 shrink-0 text-warning" aria-hidden="true" />
        <p className="text-xs text-warning">
          <strong>Development data:</strong> This page shows mock fixture data.
          No real applications have been loaded. Live data will replace this
          content once the agreed API endpoint is available.
        </p>
      </CardContent>
    </Card>
  );
}
