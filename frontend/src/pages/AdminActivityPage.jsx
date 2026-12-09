import { useEffect, useState } from "react";
import PaginationControls from "../components/PaginationControls";
import { api } from "../services/api";

const PHASES = ["ALL", "OBSERVE", "ANALYZE", "REASON", "PLAN", "VALIDATE", "ACT", "ADAPT"];

const PHASE_COLORS = {
  OBSERVE: "bg-slate-100 text-slate-900 border-slate-300",
  ANALYZE: "bg-blue-100 text-blue-900 border-blue-300",
  REASON: "bg-indigo-100 text-indigo-900 border-indigo-300",
  PLAN: "bg-purple-100 text-purple-900 border-purple-300",
  VALIDATE: "bg-emerald-100 text-emerald-900 border-emerald-300",
  ACT: "bg-amber-100 text-amber-900 border-amber-300",
  ADAPT: "bg-rose-100 text-rose-900 border-rose-300",
};

export default function AdminActivityPage() {
  const [actions, setActions] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [phase, setPhase] = useState("ALL");
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getAgentActivity(phase, page, 25)
      .then((res) => {
        setActions(res.items || []);
        setPagination(res.pagination || null);
      })
      .catch((err) => setError(err.message));
  }, [phase, page]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Autonomous Agent Activity Log</h1>
          <p className="text-sm text-slate-700">
            Immutable audit trail across OBSERVE → ANALYZE → REASON → PLAN → VALIDATE → ACT → ADAPT.
          </p>
        </div>
        <select
          aria-label="Filter agent activity by phase"
          value={phase}
          onChange={(e) => {
            setPhase(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          {PHASES.map((p) => (
            <option key={p} value={p}>{p === "ALL" ? "All Agent Phases" : p}</option>
          ))}
        </select>
      </div>

      {error && (
        <div role="alert" className="bg-red-50 border border-red-300 rounded-xl p-3 text-sm text-red-900">
          {error}
        </div>
      )}

      <div className="bg-white border border-slate-200 rounded-xl divide-y divide-slate-200">
        {actions.map((act) => (
          <div key={act.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-bold border ${
                    PHASE_COLORS[act.phase] || "bg-slate-100 text-slate-900"
                  }`}
                >
                  {act.phase}
                </span>
                <span className="text-xs font-mono text-slate-700">{act.action_name}</span>
              </div>
              <p className="text-sm text-slate-900">{act.summary}</p>
            </div>
            <time className="text-xs text-slate-700 shrink-0">
              {new Date(act.created_at).toLocaleString()}
            </time>
          </div>
        ))}
        {actions.length === 0 && (
          <p className="p-6 text-sm text-slate-700">No agent actions recorded for this filter.</p>
        )}
      </div>

      <PaginationControls pagination={pagination} onPageChange={setPage} label="activity events" />
    </div>
  );
}
