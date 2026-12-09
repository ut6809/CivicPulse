import { useEffect, useState } from "react";
import { Table } from "lucide-react";
import CivicMap from "../components/Map";
import PaginationControls from "../components/PaginationControls";
import { SeverityBadge, StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";

const CATEGORIES = ["ALL", "Road damage", "Drainage", "Waterlogging", "Waste", "Streetlight", "Water supply", "Other"];
const SEVERITIES = ["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"];
const STATUSES = ["ALL", "PENDING_APPROVAL", "APPROVED", "OPEN", "RESOLVED"];

export default function AdminMapPage() {
  const [mapData, setMapData] = useState({
    incidents: [],
    reports: [],
    hotspots: [],
    pagination: null,
  });
  const [category, setCategory] = useState("ALL");
  const [severity, setSeverity] = useState("ALL");
  const [status, setStatus] = useState("ALL");
  const [page, setPage] = useState(1);
  const [showReports, setShowReports] = useState(true);
  const [showHotspots, setShowHotspots] = useState(true);
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getMapData({ category, severity, status, page, pageSize: 25 })
      .then((res) => {
        setMapData(res);
        if (res.incidents.length > 0) {
          setSelectedIncident((prev) =>
            prev && res.incidents.some((i) => i.id === prev.id) ? prev : res.incidents[0]
          );
        } else {
          setSelectedIncident(null);
        }
      })
      .catch((err) => setError(err.message));
  }, [category, severity, status, page]);

  const handleFilterChange = (setter) => (e) => {
    setter(e.target.value);
    setPage(1);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Geospatial Intelligence Map</h1>
          <p className="text-sm text-slate-700">
            Synchronized consolidated incidents, clustered markers, individual reports, and DBSCAN hotspots.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            aria-label="Filter map by category"
            value={category}
            onChange={handleFilterChange(setCategory)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            {CATEGORIES.map((c) => <option key={c} value={c}>{c === "ALL" ? "All Categories" : c}</option>)}
          </select>
          <select
            aria-label="Filter map by priority severity"
            value={severity}
            onChange={handleFilterChange(setSeverity)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            {SEVERITIES.map((s) => <option key={s} value={s}>{s === "ALL" ? "All Priorities" : s}</option>)}
          </select>
          <select
            aria-label="Filter map by status"
            value={status}
            onChange={handleFilterChange(setStatus)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            {STATUSES.map((s) => <option key={s} value={s}>{s === "ALL" ? "All Statuses" : s}</option>)}
          </select>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4 text-xs text-slate-800 bg-white border border-slate-200 rounded-xl px-4 py-2.5">
        <label className="inline-flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={showReports}
            onChange={(e) => setShowReports(e.target.checked)}
          />
          Show raw citizen reports ({mapData.reports.length})
        </label>
        <label className="inline-flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={showHotspots}
            onChange={(e) => setShowHotspots(e.target.checked)}
          />
          Highlight DBSCAN hotspots ({mapData.hotspots.length})
        </label>
      </div>

      {error && (
        <div role="alert" className="bg-red-50 border border-red-300 rounded-xl p-3 text-sm text-red-900">
          {error}
        </div>
      )}

      <div className="sr-only" aria-live="polite">
        {selectedIncident
          ? `Selected incident ${selectedIncident.incident_code}, ${selectedIncident.title}, priority ${selectedIncident.priority_score} out of 100.`
          : "No incident selected."}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 space-y-4">
          <CivicMap
            incidents={mapData.incidents}
            reports={mapData.reports}
            hotspots={mapData.hotspots}
            selectedIncidentId={selectedIncident?.id || null}
            onSelectIncident={setSelectedIncident}
            showReportsLayer={showReports}
            showHotspotsLayer={showHotspots}
            heightClass="h-[460px]"
          />

          {selectedIncident && (
            <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-bold text-slate-900">
                  Selected: {selectedIncident.incident_code} — {selectedIncident.title}
                </h2>
                <div className="flex items-center gap-2">
                  <SeverityBadge level={selectedIncident.severity_level} />
                  <StatusBadge status={selectedIncident.status} />
                </div>
              </div>
              <p className="text-xs text-slate-800">{selectedIncident.decision_explanation}</p>
              <p className="text-xs text-slate-700 font-mono">
                Dept: {selectedIncident.department} • Priority: {selectedIncident.priority_score}/100 •
                Coords: {selectedIncident.centroid_lat.toFixed(5)}, {selectedIncident.centroid_lng.toFixed(5)}
              </p>
            </div>
          )}
        </div>

        <div className="lg:col-span-4 bg-white border border-slate-200 rounded-xl p-4 space-y-2 max-h-[600px] overflow-y-auto">
          <h2 className="text-sm font-bold text-slate-900">
            Synchronized Incident List ({mapData.incidents.length})
          </h2>
          {mapData.incidents.map((inc) => (
            <button
              key={inc.id}
              type="button"
              onClick={() => setSelectedIncident(inc)}
              aria-pressed={selectedIncident?.id === inc.id}
              className={`w-full text-left p-3 rounded-lg border text-xs transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 ${
                selectedIncident?.id === inc.id
                  ? "bg-blue-50 border-blue-600"
                  : "bg-slate-50 border-slate-200 hover:bg-slate-100"
              }`}
            >
              <div className="flex items-center justify-between gap-1">
                <span className="font-mono font-bold text-blue-800">{inc.incident_code}</span>
                <SeverityBadge level={inc.severity_level} />
              </div>
              <p className="font-semibold text-slate-900 mt-1">{inc.title}</p>
              <p className="text-slate-700 mt-0.5">
                {inc.area_name} • {inc.report_count} report(s) • Score {inc.priority_score}
              </p>
            </button>
          ))}
          <PaginationControls
            pagination={mapData.pagination}
            onPageChange={setPage}
            label="map incidents"
          />
        </div>
      </div>

      {/* Accessible Text & Keyboard Alternative to the Interactive Map */}
      <section
        aria-labelledby="map-text-alt-heading"
        className="bg-white border border-slate-200 rounded-xl p-5 space-y-3"
      >
        <div className="flex items-center gap-2">
          <Table className="w-4 h-4 text-slate-700" aria-hidden="true" />
          <h2 id="map-text-alt-heading" className="text-sm font-bold text-slate-900">
            Accessible Text Alternative — Incident Coordinates Table
          </h2>
        </div>
        <p className="text-xs text-slate-700">
          Keyboard and screen-reader alternative to selecting pins on the map. Activate any row&apos;s Select button to inspect its details.
        </p>
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs text-left border-collapse">
            <caption className="sr-only">
              Accessible table of incidents with coordinates and selection controls
            </caption>
            <thead>
              <tr className="border-b border-slate-200 text-slate-700">
                <th scope="col" className="py-2 pr-4">Code</th>
                <th scope="col" className="py-2 pr-4">Area</th>
                <th scope="col" className="py-2 pr-4">Category</th>
                <th scope="col" className="py-2 pr-4">Priority</th>
                <th scope="col" className="py-2 pr-4">Status</th>
                <th scope="col" className="py-2 pr-4">Coordinates</th>
                <th scope="col" className="py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {mapData.incidents.map((inc) => (
                <tr key={inc.id} className="border-b border-slate-100">
                  <td className="py-2 pr-4 font-mono font-semibold">{inc.incident_code}</td>
                  <td className="py-2 pr-4">{inc.area_name}</td>
                  <td className="py-2 pr-4">{inc.category}</td>
                  <td className="py-2 pr-4">
                    {inc.priority_score}/100 ({inc.severity_level})
                  </td>
                  <td className="py-2 pr-4">{inc.status}</td>
                  <td className="py-2 pr-4 font-mono">
                    {inc.centroid_lat.toFixed(5)}, {inc.centroid_lng.toFixed(5)}
                  </td>
                  <td className="py-2">
                    <button
                      type="button"
                      onClick={() => setSelectedIncident(inc)}
                      aria-label={`Select incident ${inc.incident_code}`}
                      className="px-2.5 py-1 rounded border border-slate-300 bg-slate-50 font-semibold text-slate-800 hover:bg-blue-50 hover:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
                    >
                      {selectedIncident?.id === inc.id ? "Selected" : "Select"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
