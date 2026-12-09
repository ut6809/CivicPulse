import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  Activity,
  GitMerge,
  ListChecks,
  Network,
  PlayCircle,
  ShieldAlert,
} from "lucide-react";
import PaginationControls from "../components/PaginationControls";
import { SeverityBadge, StatusBadge } from "../components/StatusBadge";
import { api, resolveAssetUrl } from "../services/api";

const CATEGORIES = ["ALL", "Road damage", "Drainage", "Waterlogging", "Waste", "Streetlight", "Water supply", "Other"];
const SEVERITIES = ["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"];

const PHASE_BADGE = {
  OBSERVE: "bg-slate-100 text-slate-900 border-slate-300",
  ANALYZE: "bg-blue-100 text-blue-900 border-blue-300",
  REASON: "bg-indigo-100 text-indigo-900 border-indigo-300",
  PLAN: "bg-purple-100 text-purple-900 border-purple-300",
  VALIDATE: "bg-emerald-100 text-emerald-900 border-emerald-300",
  ACT: "bg-amber-100 text-amber-900 border-amber-300",
  ADAPT: "bg-rose-100 text-rose-900 border-rose-300",
};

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
          {activeDetail ? (
            <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-6">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-bold text-blue-800">
                      {activeDetail.incident_code}
                    </span>
                    <SeverityBadge level={activeDetail.severity_level} />
                    <StatusBadge status={activeDetail.status} />
                  </div>
                  <h2 className="text-xl font-bold text-slate-900 mt-1">{activeDetail.title}</h2>
                  <p className="text-xs text-slate-700 mt-0.5">
                    Department: <strong>{activeDetail.department}</strong> • Plan v{activeDetail.plan_version} •{" "}
                    Coords: {activeDetail.centroid_lat.toFixed(5)}, {activeDetail.centroid_lng.toFixed(5)}
                  </p>
                </div>
                <div className="text-right">
                  <span className="text-xs text-slate-600 block">Priority Score</span>
                  <span className="text-2xl font-bold text-slate-900">{activeDetail.priority_score}/100</span>
                </div>
              </div>

              <div className="space-y-2">
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-blue-700" aria-hidden="true" />
                  AI Decision Explanation
                </h3>
                <p className="text-sm text-slate-800 bg-slate-50 p-3 rounded-lg border border-slate-200">
                  {activeDetail.decision_explanation}
                </p>
              </div>

              {activeDetail.priority_breakdown?.factors && (
                <div className="space-y-2">
                  <h3 className="text-sm font-bold text-slate-900">
                    Transparent Priority Calculation (30 / 25 / 20 / 15 / 10%)
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
                    {Object.entries(activeDetail.priority_breakdown.factors).map(([k, f]) => (
                      <div key={k} className="p-3 rounded-lg border border-slate-200 bg-slate-50">
                        <div className="flex justify-between font-semibold text-slate-900">
                          <span className="capitalize">{k.replace("_", " ")} ({Math.round(f.weight * 100)}%)</span>
                          <span>{f.score}/100 (+{f.weighted})</span>
                        </div>
                        <p className="text-slate-700 mt-1">{(f.signals || []).join(", ")}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeDetail.priority_breakdown?.relationship_graph && (
                <div className="p-3 rounded-lg bg-indigo-50 border border-indigo-200 text-xs text-indigo-950 flex items-center gap-2">
                  <Network className="w-4 h-4 shrink-0" aria-hidden="true" />
                  <span>
                    <strong>NetworkX Graph:</strong> {activeDetail.priority_breakdown.relationship_graph.node_count} report node(s),{" "}
                    {activeDetail.priority_breakdown.relationship_graph.edge_count} correlation edge(s), avg score{" "}
                    {activeDetail.priority_breakdown.relationship_graph.average_edge_score}.
                  </span>
                </div>
              )}

              {activeDetail.relationships && activeDetail.relationships.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                    <GitMerge className="w-4 h-4 text-blue-700" aria-hidden="true" />
                    Consolidated Report Relationships
                  </h3>
                  <ul className="space-y-2 text-xs">
                    {activeDetail.relationships.map((rel) => (
                      <li key={rel.id} className="p-3 rounded-lg border border-slate-200 bg-slate-50">
                        <strong>{rel.relationship_type}</strong> — S={rel.combined_score} (Sem {rel.semantic_score}, Geo {rel.geographic_score} @ {rel.distance_meters}m, Temp {rel.temporal_score})
                        <p className="text-slate-700 mt-1">{rel.explanation}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-slate-900">
                    Response Plan v{activeDetail.plan_version}
                  </h3>
                  {activeDetail.status === "PENDING_APPROVAL" && (
                    <Link
                      to="/admin/approvals"
                      className="text-xs font-semibold text-blue-800 underline"
                    >
                      Go to Approvals Queue
                    </Link>
                  )}
                </div>
                <p className="text-xs text-slate-700">{activeDetail.response_plan?.authorization_note}</p>
                <ul className="space-y-2">
                  {(activeDetail.response_plan?.actions || []).map((a) => (
                    <li key={a.step} className="p-3 rounded-lg border border-slate-200 text-xs">
                      <strong className="text-slate-900">Step {a.step}: {a.title}</strong>
                      <p className="text-slate-700 mt-0.5">{a.detail}</p>
                    </li>
                  ))}
                </ul>

                {activeDetail.plan_history && activeDetail.plan_history.length > 0 && (
                  <div className="rounded-lg bg-rose-50 border border-rose-200 p-3 space-y-2 text-xs">
                    <strong className="text-rose-950 block">
                      Adaptive Replanning History ({activeDetail.plan_history.length} prior version(s))
                    </strong>
                    <ul className="space-y-1 text-rose-900">
                      {activeDetail.plan_history.map((snap, idx) => (
                        <li key={idx}>
                          Plan v{snap.plan_version}: {snap.report_count} report(s), priority{" "}
                          {snap.priority_score}/100 ({snap.severity_level})
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {/* Internal Tasks & Isolated Simulation Gate */}
              <div className="space-y-2 border-t border-slate-200 pt-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                    <ListChecks className="w-4 h-4 text-blue-700" aria-hidden="true" />
                    Internal Operational Tasks ({activeDetail.tasks?.length || 0})
                  </h3>
                  {activeDetail.status === "APPROVED" && (
                    <button
                      type="button"
                      disabled={simBusy}
                      onClick={handleSimulateDispatch}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-700 text-white text-xs font-semibold hover:bg-indigo-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-indigo-600"
                    >
                      <PlayCircle className="w-4 h-4" aria-hidden="true" />
                      {simBusy ? "Simulating..." : "Simulate Municipal Dispatch (Sandbox Only)"}
                    </button>
                  )}
                </div>
                <p className="text-xs text-slate-700">
                  Real municipal crews are not dispatched by this prototype. Once a human admin approves the plan, you may run an isolated sandbox dispatch simulation.
                </p>
                <ul className="space-y-1.5 text-xs">
                  {(activeDetail.tasks || []).map((t) => (
                    <li key={t.id} className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 flex items-center justify-between gap-2">
                      <span>
                        <strong className="text-slate-900">v{t.plan_version}: {t.title}</strong>
                      </span>
                      <span className="font-mono text-[11px] font-semibold px-2 py-0.5 rounded bg-white border border-slate-300 text-slate-800">
                        {t.status}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              {/* Complete 7-Stage Autonomous Agent Audit Trail */}
              <div className="space-y-2 border-t border-slate-200 pt-4">
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Activity className="w-4 h-4 text-blue-700" aria-hidden="true" />
                  7-Stage Autonomous Agent Audit Trail ({activeDetail.agent_actions?.length || 0})
                </h3>
                <ol className="space-y-2 text-xs">
                  {(activeDetail.agent_actions || []).map((act) => (
                    <li key={act.id} className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span
                          className={`px-2 py-0.5 rounded-full text-[11px] font-bold border ${
                            PHASE_BADGE[act.phase] || "bg-slate-100 text-slate-900"
                          }`}
                        >
                          {act.phase}
                        </span>
                        <time className="text-slate-600">
                          {new Date(act.created_at).toLocaleString()}
                        </time>
                      </div>
                      <p className="text-slate-900">{act.summary}</p>
                    </li>
                  ))}
                </ol>
              </div>

              <div className="space-y-2 border-t border-slate-200 pt-4">
                <h3 className="text-sm font-bold text-slate-900">
                  Preserved Citizen Submissions ({activeDetail.reports?.length || 0})
                </h3>
                <ul className="space-y-2 text-xs">
                  {(activeDetail.reports || []).map((r) => (
                    <li key={r.id} className="p-3 rounded-lg border border-slate-200 bg-slate-50 space-y-1">
                      <div className="flex flex-wrap justify-between gap-2 font-semibold">
                        <span className="font-mono text-blue-800">{r.tracking_id}</span>
                        <span>
                          {r.correlation_outcome} • Conf {(r.classification_confidence * 100).toFixed(0)}%
                          {r.is_low_confidence ? " (Low Conf)" : ""}
                        </span>
                      </div>
                      <p className="text-slate-900">{r.description}</p>
                      <p className="text-slate-700">
                        {r.location_label}
                        {r.classification_details?.top_evidence_terms?.length > 0
                          ? ` • Evidence terms: ${r.classification_details.top_evidence_terms.join(", ")}`
                          : ""}
                      </p>
                      {r.image_path && (
                        <img
                          src={resolveAssetUrl(r.image_path)}
                          alt={`Evidence uploaded with complaint ${r.tracking_id}`}
                          className="mt-2 max-h-40 rounded-lg border border-slate-300 object-cover"
                        />
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <div className="bg-white border border-slate-200 rounded-xl p-8 text-sm text-slate-700">
              Select an incident from the list to inspect its full AI reasoning, relationship graph, and response plan.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
