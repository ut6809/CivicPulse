import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.markercluster";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";

const BHILAI_CENTER = [21.198, 81.345];

const SEVERITY_COLORS = {
  CRITICAL: "#dc2626",
  HIGH: "#ea580c",
  MEDIUM: "#d97706",
  LOW: "#2563eb",
};

function buildPopupContent(titleText, lines) {
  const container = document.createElement("div");
  container.style.minWidth = "200px";

  const heading = document.createElement("strong");
  heading.textContent = titleText;
  container.appendChild(heading);

  lines.forEach((line) => {
    container.appendChild(document.createElement("br"));
    const span = document.createElement("span");
    span.textContent = line;
    container.appendChild(span);
  });

  return container;
}

/**
 * Interactive Leaflet + OpenStreetMap component.
 * Supports two modes:
 * - pickerMode: citizen clicks map to pick complaint lat/lng
 * - adminMode: displays consolidated incidents (with clustering), individual reports, and DBSCAN hotspots
 */
export default function CivicMap({
  pickerMode = false,
  selectedLat = 21.198,
  selectedLng = 81.345,
  onPickLocation = null,
  incidents = [],
  reports = [],
  hotspots = [],
  selectedIncidentId = null,
  onSelectIncident = null,
  showReportsLayer = true,
  showHotspotsLayer = true,
  heightClass = "h-[460px]",
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layersRef = useRef(null);
  const pickerMarkerRef = useRef(null);
  const onPickRef = useRef(onPickLocation);
  const onSelectRef = useRef(onSelectIncident);
  const initialCoordsRef = useRef([selectedLat, selectedLng]);

  useEffect(() => {
    onPickRef.current = onPickLocation;
    onSelectRef.current = onSelectIncident;
  }, [onPickLocation, onSelectIncident]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const [initLat, initLng] = initialCoordsRef.current;
    const map = L.map(containerRef.current, {
      center: pickerMode ? [initLat, initLng] : BHILAI_CENTER,
      zoom: pickerMode ? 14 : 13,
      scrollWheelZoom: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    const layerGroup = L.layerGroup().addTo(map);
    mapRef.current = map;
    layersRef.current = layerGroup;

    if (pickerMode) {
      const marker = L.circleMarker([initLat, initLng], {
        radius: 10,
        color: "#1e40af",
        fillColor: "#2563eb",
        fillOpacity: 0.85,
        weight: 3,
      }).addTo(map);
      pickerMarkerRef.current = marker;

      map.on("click", (e) => {
        const lat = Number(e.latlng.lat.toFixed(6));
        const lng = Number(e.latlng.lng.toFixed(6));
        marker.setLatLng([lat, lng]);
        if (onPickRef.current) {
          onPickRef.current(lat, lng);
        }
      });
    }

    return () => {
      map.remove();
      mapRef.current = null;
      layersRef.current = null;
      pickerMarkerRef.current = null;
    };
  }, [pickerMode]);

  // Sync picker coordinates when user picks a Bhilai area preset or types lat/lng
  useEffect(() => {
    if (!pickerMode || !mapRef.current || !pickerMarkerRef.current) return;
    if (Number.isFinite(selectedLat) && Number.isFinite(selectedLng)) {
      pickerMarkerRef.current.setLatLng([selectedLat, selectedLng]);
      mapRef.current.setView([selectedLat, selectedLng], Math.max(mapRef.current.getZoom(), 14));
    }
  }, [pickerMode, selectedLat, selectedLng]);

  // Render admin incidents, clustered markers, individual reports, and DBSCAN hotspots
  useEffect(() => {
    if (pickerMode || !mapRef.current || !layersRef.current) return;
    const map = mapRef.current;
    const group = layersRef.current;
    group.clearLayers();

    if (showHotspotsLayer && hotspots.length > 0) {
      hotspots.forEach((hs) => {
        L.circle([hs.center_lat, hs.center_lng], {
          radius: hs.radius_meters || 220,
          color: "#be123c",
          fillColor: "#fb7185",
          fillOpacity: 0.18,
          weight: 2,
          dashArray: "6 4",
        })
          .bindPopup(
            buildPopupContent(`DBSCAN Hotspot (${hs.area_name})`, [
              `Incidents: ${hs.incident_count}`,
              `Dominant: ${hs.dominant_category}`,
              `Avg Priority: ${hs.average_priority}/100`,
            ])
          )
          .addTo(group);
      });
    }

    const clusterGroup = L.markerClusterGroup({
      maxClusterRadius: 38,
      spiderfyOnMaxZoom: true,
      showCoverageOnHover: false,
    });

    incidents.forEach((inc) => {
      const color = SEVERITY_COLORS[inc.severity_level] || "#2563eb";
      const isSelected = inc.id === selectedIncidentId;

      const marker = L.circleMarker([inc.centroid_lat, inc.centroid_lng], {
        radius: isSelected ? 13 : 10,
        color: isSelected ? "#0f172a" : "#ffffff",
        weight: isSelected ? 3 : 2,
        fillColor: color,
        fillOpacity: 0.92,
      });

      marker.bindPopup(
        buildPopupContent(`${inc.incident_code}: ${inc.title}`, [
          `Category: ${inc.category}`,
          `Priority: ${inc.priority_score}/100 (${inc.severity_level})`,
          `Reports: ${inc.report_count} | Dept: ${inc.department}`,
        ])
      );

      marker.on("click", () => {
        if (onSelectRef.current) {
          onSelectRef.current(inc);
        }
      });

      clusterGroup.addLayer(marker);
    });

    group.addLayer(clusterGroup);

    if (showReportsLayer && reports.length > 0) {
      reports.forEach((rep) => {
        L.circleMarker([rep.latitude, rep.longitude], {
          radius: 5,
          color: "#334155",
          weight: 1,
          fillColor: "#64748b",
          fillOpacity: 0.75,
        })
          .bindPopup(
            buildPopupContent(`Report ${rep.tracking_id}`, [
              `Category: ${rep.predicted_category}`,
              `Outcome: ${rep.correlation_outcome}`,
              `Location: ${rep.location_label}`,
            ])
          )
          .addTo(group);
      });
    }

    if (selectedIncidentId) {
      const target = incidents.find((i) => i.id === selectedIncidentId);
      if (target) {
        map.panTo([target.centroid_lat, target.centroid_lng]);
      }
    }
  }, [
    pickerMode,
    incidents,
    reports,
    hotspots,
    selectedIncidentId,
    showReportsLayer,
    showHotspotsLayer,
  ]);

  return (
    <div
      ref={containerRef}
      className={`w-full ${heightClass} rounded-xl border border-slate-200 overflow-hidden bg-slate-100`}
      role="region"
      aria-label={
        pickerMode
          ? "Interactive Bhilai map to select complaint coordinates"
          : "Interactive Bhilai civic incidents and hotspots map"
      }
    />
  );
}
