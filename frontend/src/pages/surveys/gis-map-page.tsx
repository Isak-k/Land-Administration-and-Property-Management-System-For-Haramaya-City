import { Map as MapIcon } from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { InternalGisMap } from "@/features/surveys/internal-gis-map";

/**
 * Authorized internal GIS map page.
 *
 * Reachable only through a role guard for internal office roles. The map is
 * a Leaflet view with no parcel geometry: no authorized internal GIS endpoint
 * exists yet, and coordinates must never be invented.
 */
export function GisMapPage() {
  return (
    <PageContainer
      title="Internal GIS map"
      description="Internal map for authorized office roles. Parcel geometry appears once an authorized internal GIS endpoint is available."
    >
      <MockDataNotice />

      <p
        className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
        data-testid="gis-unavailable-notice"
      >
        <strong>No parcel geometry loaded:</strong> an authorized internal GIS
        endpoint is not part of the agreed API contract yet, so no parcel
        boundaries or coordinates are shown. The base map below is an external
        public reference layer and is <strong>not</strong> official survey
        data. Survey processing is done by surveyors in external desktop GIS
        software (for example QGIS); this application only stores and displays
        uploaded GIS exports.
      </p>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <MapIcon className="size-4" aria-hidden="true" />
            Parcel map
          </CardTitle>
          <CardDescription>
            For authorized office use only. Not a public service, and not a
            substitute for official survey records.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <InternalGisMap />
        </CardContent>
      </Card>
    </PageContainer>
  );
}
