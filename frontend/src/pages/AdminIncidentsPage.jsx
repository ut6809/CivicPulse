import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import IncidentDetailPanel from "../components/IncidentDetailPanel";
import PaginationControls from "../components/PaginationControls";
import { SeverityBadge, StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";

const CATEGORIES = ["ALL", "Road damage", "Drainage", "Waterlogging", "Waste", "Streetlight", "Water supply", "Other"];
const SEVERITIES = ["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"];

export default function AdminIncidentsPage() {
  const [searchParams] = useSearchParams();
  const initialIncidentId = Number(searchParams.get("incidentId")) || null;
  const [incidents, setIncidents] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [selectedId, setSelectedId] = useState(initialIncidentId);
  const [detail, setDetail] = useState(null);
  const [category, setCategory] = useState("ALL");
  const [severity, setSeverity] = useState("ALL");
  const [sortBy, setSortBy] = useState("recent");
  const [page, setPage] = useState(1);
  const [simBusy, setSimBusy] = useState(false);
  const [simNotice, setSimNotice] = useState("");
  const [error, setError] = useState("");

  const loadIncidentList = useCallback(() => {
    api
      .getIncidents({ category, severity, sortBy, page, pageSize: 10 })
      .then((res) => {
        const list = res.items || [];
        setIncidents(list);
        setPagination(res.pagination || null);
        setSelectedId((prev) =>
          list.length > 0 && (!prev || !list.some((i) => i.id === prev)) ? list[0].id : prev
        );
      })
      .catch((err) => setError(err.message));
  }, [category, severity, sortBy, page]);

  useEffect(() => {
    loadIncidentList();
  }, [loadIncidentList]);

  const loadDetail = useCallback((id) => {
    if (!id) return;
    api
      .getIncidentDetail(id)
      .then(setDetail)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    loadDetail(selectedId);
  }, [selectedId, loadDetail]);

  const handleFilterChange = (setter) => (e) => {
    setter(e.target.value);
    setPage(1);
  };

  const handleSimulateDispatch = async () => {
    if (!selectedId) return;
    setSimBusy(true);
    setError("");
    setSimNotice("");
    try {
      const res = await api.simulateDispatch(selectedId);
      setSimNotice(res.message);
      loadIncidentList();
      loadDetail(selectedId);
    } catch (err) {
      setError(err.message);
    } finally {
      setSimBusy(false);
    }
  };

  const activeDetail = selectedId ? detail : null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Incident Intelligence & Explainability</h1>
          <p className="text-sm text-slate-700">
            Audit the complete autonomous loop, priority breakdown, NetworkX relationships, plan revisions, and approval-gated dispatch simulation.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <label className="sr-only" htmlFor="filter-cat">Category</label>
          <select
            id="filter-cat"
            value={category}
            onChange={handleFilterChange(setCategory)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c === "ALL" ? "All Categories" : c}</option>
            ))}
          </select>

          <label className="sr-only" htmlFor="filter-sev">Severity</label>
          <select
            id="filter-sev"
            value={severity}
            onChange={handleFilterChange(setSeverity)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>{s === "ALL" ? "All Severities" : s}</option>
            ))}
          </select>

          <label className="sr-only" htmlFor="sort-incidents">Sort Order</label>
          <select
            id="sort-incidents"
            value={sortBy}
            onChange={handleFilterChange(setSortBy)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <option value="recent">Newest / Recently Updated</option>
            <option value="priority">Highest Priority</option>
          </select>
        </div>
      </div>

      {error && (
        <div role="alert" className="bg-red-50 border border-red-300 rounded-xl p-3 text-sm text-red-900">
          {error}
        </div>
      )}

      {simNotice && (
        <div role="status" aria-live="polite" className="bg-indigo-50 border border-indigo-300 rounded-xl p-3 text-xs text-indigo-950">
          {simNotice}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 space-y-2">
          <div className="space-y-2 max-h-[680px] overflow-y-auto pr-1">
            {incidents.map((inc) => {
              const active = inc.id === selectedId;
              return (
                <button
                  key={inc.id}
                  type="button"
                  onClick={() => {
                    setSimNotice("");
                    setSelectedId(inc.id);
                  }}
                  aria-pressed={active}
                  className={`w-full text-left p-4 rounded-xl border transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 ${
                    active
                      ? "bg-blue-50 border-blue-600"
                      : "bg-white border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-mono font-bold text-blue-800">
                      {inc.incident_code}
                    </span>
                    <SeverityBadge level={inc.severity_level} />
                  </div>
                  <p className="text-sm font-bold text-slate-900 mt-1">{inc.title}</p>
                  <div className="flex flex-wrap items-center justify-between gap-2 mt-2 text-xs text-slate-700">
                    <span>{inc.department}</span>
                    <span>Priority: <strong>{inc.priority_score}</strong> | Reports: {inc.report_count}</span>
                  </div>
                  <div className="mt-2 flex items-center gap-2">
                    <StatusBadge status={inc.status} />
                    {inc.plan_version > 1 && (
                      <span className="text-[11px] font-semibold text-rose-900 bg-rose-100 border border-rose-200 px-2 py-0.5 rounded-full">
                        Adapted v{inc.plan_version}
                      </span>
                    )}
                  </div>
                </button>
              );
            })}
            {incidents.length === 0 && (
              <p className="text-sm text-slate-700 p-4 bg-white rounded-xl border border-slate-200">
                No incidents match the selected filters.
              </p>
            )}
          </div>
          <PaginationControls pagination={pagination} onPageChange={setPage} label="incidents" />
        </div>

        <div className="lg:col-span-7" aria-live="polite">
          <IncidentDetailPanel
            detail={activeDetail}
            simBusy={simBusy}
            onSimulateDispatch={handleSimulateDispatch}
          />
        </div>
      </div>
    </div>
  );
}
