import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// Leaflet renders into a real layout and cannot mount inside jsdom, so the
// internal GIS map (features/surveys/internal-gis-map.tsx) would fail under
// test. Replace react-leaflet with inert stubs for every test file; the real
// Leaflet map renders only in the browser build.
vi.mock("react-leaflet", () => ({
  MapContainer: () => null,
  TileLayer: () => null,
}));

// react-router's createMemoryRouter tests rely on window.history.
afterEach(() => {
  cleanup();
  window.history.replaceState(null, "", "/");
});

// jsdom (Node runtime) lacks matchMedia, used by src/hooks/use-mobile.
if (typeof window !== "undefined" && !window.matchMedia) {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}
