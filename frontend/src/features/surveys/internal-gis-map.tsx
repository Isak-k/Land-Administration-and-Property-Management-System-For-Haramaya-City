import { MapContainer, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";

/**
 * Placeholder viewport for the internal GIS map.
 *
 * [0, 0] at zoom 2 is a neutral world view. It is deliberately NOT the
 * location of any parcel: no parcel geometry or GIS endpoint is part of the
 * agreed API contract yet, so this app must not invent coordinates. The map
 * renders a public base layer only; parcel/geometry overlays are added once
 * an authorized internal GIS endpoint exists.
 */
const PLACEHOLDER_CENTER: [number, number] = [0, 0];
const PLACEHOLDER_ZOOM = 2;

interface InternalGisMapProps {
  /** Height of the map canvas in pixels. */
  height?: number;
}

/**
 * Authorized internal GIS map (Leaflet / React Leaflet).
 *
 * Security and honesty rules:
 * - Only rendered behind a role guard for internal office roles; never for
 *   applicants or the public.
 * - Renders no parcel markers, boundaries, or coordinates, because no
 *   authorized geometry source exists yet.
 * - The base tiles come from a public reference provider and are NOT
 *   official survey data.
 */
export function InternalGisMap({ height = 420 }: InternalGisMapProps) {
  return (
    <div
      data-testid="internal-gis-map"
      className="overflow-hidden rounded-md border border-border"
    >
      <MapContainer
        center={PLACEHOLDER_CENTER}
        zoom={PLACEHOLDER_ZOOM}
        scrollWheelZoom={false}
        style={{ height: `${height}px`, width: "100%" }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
      </MapContainer>
    </div>
  );
}
