import { Activity, ListChecks, PlayCircle } from "lucide-react";
import { resolveAssetUrl } from "../services/api";

const PHASE_BADGE = {
  OBSERVE: "bg-slate-100 text-slate-900 border-slate-300",
  ANALYZE: "bg-blue-100 text-blue-900 border-blue-300",
  REASON: "bg-indigo-100 text-indigo-900 border-indigo-300",
  PLAN: "bg-purple-100 text-purple-900 border-purple-300",
  VALIDATE: "bg-emerald-100 text-emerald-900 border-emerald-300",
  ACT: "bg-amber-100 text-amber-900 border-amber-300",
  ADAPT: "bg-rose-100 text-rose-900 border-rose-300",
};

export function IncidentAuditSections({ detail, simBusy, onSimulateDispatch }) {
  return (
    <>
      <div className="space-y-2 border-t border-slate-200 pt-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <ListChecks className="w-4 h-4 text-blue-700" aria-hidden="true" />
            Internal Operational Tasks ({detail.tasks?.length || 0})
          </h3>
          {detail.status === "APPROVED" && (
            <button
              type="button"
              disabled={simBusy}
              onClick={onSimulateDispatch}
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
          {(detail.tasks || []).map((t) => (
            <li
              key={t.id}
              className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 flex items-center justify-between gap-2"
            >
              <span>
                <strong className="text-slate-900">
                  v{t.plan_version}: {t.title}
                </strong>
              </span>
              <span className="font-mono text-[11px] font-semibold px-2 py-0.5 rounded bg-white border border-slate-300 text-slate-800">
                {t.status}
              </span>
            </li>
          ))}
        </ul>
      </div>

      <div className="space-y-2 border-t border-slate-200 pt-4">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Activity className="w-4 h-4 text-blue-700" aria-hidden="true" />
          7-Stage Autonomous Agent Audit Trail ({detail.agent_actions?.length || 0})
        </h3>
        <ol className="space-y-2 text-xs">
          {(detail.agent_actions || []).map((act) => (
            <li key={act.id} className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 space-y-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-bold border ${
                    PHASE_BADGE[act.phase] || "bg-slate-100 text-slate-900"
                  }`}
                >
                  {act.phase}
                </span>
                <time className="text-slate-600">{new Date(act.created_at).toLocaleString()}</time>
              </div>
              <p className="text-slate-900">{act.summary}</p>
            </li>
          ))}
        </ol>
      </div>

      <div className="space-y-2 border-t border-slate-200 pt-4">
        <h3 className="text-sm font-bold text-slate-900">
          Preserved Citizen Submissions ({detail.reports?.length || 0})
        </h3>
        <ul className="space-y-2 text-xs">
          {(detail.reports || []).map((r) => (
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
    </>
  );
}
