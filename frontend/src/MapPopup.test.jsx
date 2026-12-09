import { describe, expect, it, vi } from "vitest";
import { render } from "@testing-library/react";

const boundPopups = [];

vi.mock("leaflet", () => {
  const makeLayer = () => ({
    addTo: vi.fn().mockReturnThis(),
    clearLayers: vi.fn(),
    addLayer: vi.fn(),
    bindPopup: vi.fn((content) => {
      boundPopups.push(content);
      return makeLayer();
    }),
    on: vi.fn(),
    setLatLng: vi.fn(),
  });
  return {
    default: {
      map: vi.fn(() => ({
        remove: vi.fn(),
        on: vi.fn(),
        panTo: vi.fn(),
        setView: vi.fn(),
        getZoom: vi.fn(() => 13),
      })),
      tileLayer: vi.fn(() => makeLayer()),
      layerGroup: vi.fn(() => makeLayer()),
      markerClusterGroup: vi.fn(() => makeLayer()),
      circle: vi.fn(() => makeLayer()),
      circleMarker: vi.fn(() => makeLayer()),
    },
  };
});

vi.mock("leaflet.markercluster", () => ({}));

import CivicMap from "./components/Map";

describe("CivicMap Popup XSS Protection", () => {
  it("renders dynamic incident, report, and hotspot values as DOM textContent instead of HTML", () => {
    boundPopups.length = 0;
    const xssPayload = "<img src=x onerror=\"window.__xss=1\">";

    render(
      <CivicMap
        incidents={[
          {
            id: 1,
            incident_code: "INC-9999",
            title: xssPayload,
            category: "Drainage",
            department: "Drainage Department",
            severity_level: "HIGH",
            priority_score: 75,
            centroid_lat: 21.2,
            centroid_lng: 81.34,
            report_count: 1,
          },
        ]}
        reports={[
          {
            id: 2,
            tracking_id: "CP-XSS",
            predicted_category: "Drainage",
            correlation_outcome: "NEW_INCIDENT",
            location_label: xssPayload,
            latitude: 21.2,
            longitude: 81.34,
          },
        ]}
        hotspots={[
          {
            cluster_id: 0,
            area_name: xssPayload,
            center_lat: 21.2,
            center_lng: 81.34,
            radius_meters: 200,
            incident_count: 2,
            dominant_category: "Drainage",
            average_priority: 75,
          },
        ]}
      />
    );

    expect(boundPopups.length).toBe(3);
    boundPopups.forEach((popupNode) => {
      expect(popupNode).toBeInstanceOf(HTMLElement);
      expect(popupNode.querySelectorAll("img").length).toBe(0);
      expect(popupNode.querySelectorAll("script").length).toBe(0);
      expect(popupNode.textContent).toContain(xssPayload);
    });
  });
});
