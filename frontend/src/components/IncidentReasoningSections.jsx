import { Link } from "react-router-dom";
import { GitMerge, Network, ShieldAlert } from "lucide-react";

export function IncidentReasoningSections({ detail }) {
  return (
    <>
      <div className="space-y-2">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-blue-700" aria-hidden="true" />
          AI Decision Explanation
        </h3>
        <p className="text-sm text-slate-800 bg-slate-50 p-3 rounded-lg border border-slate-200">
          {detail.decision_explanation}
        </p>
      </div>

      {detail.priority_breakdown?.factors && (
        <div className="space-y-2">
          <h3 className="text-sm font-bold text-slate-900">
            Transparent Priority Calculation (30 / 25 / 20 / 15 / 10%)
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
            {Object.entries(detail.priority_breakdown.factors).map(([k, f]) => (
              <div key={k} className="p-3 rounded-lg border border-slate-200 bg-slate-50">
                <div className="flex justify-between font-semibold text-slate-900">
                  <span className="capitalize">
                    {k.replace("_", " ")} ({Math.round(f.weight * 100)}%)
                  </span>
                  <span>
                    {f.score}/100 (+{f.weighted})
                  </span>
                </div>
                <p className="text-slate-700 mt-1">{(f.signals || []).join(", ")}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {detail.priority_breakdown?.relationship_graph && (
        <div className="p-3 rounded-lg bg-indigo-50 border border-indigo-200 text-xs text-indigo-950 flex items-center gap-2">
          <Network className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>
            <strong>NetworkX Graph:</strong> {detail.priority_breakdown.relationship_graph.node_count} report node(s),{" "}
            {detail.priority_breakdown.relationship_graph.edge_count} correlation edge(s), avg score{" "}
            {detail.priority_breakdown.relationship_graph.average_edge_score}.
          </span>
        </div>
      )}

      {detail.relationships && detail.relationships.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <GitMerge className="w-4 h-4 text-blue-700" aria-hidden="true" />
            Consolidated Report Relationships
          </h3>
          <ul className="space-y-2 text-xs">
            {detail.relationships.map((rel) => (
              <li key={rel.id} className="p-3 rounded-lg border border-slate-200 bg-slate-50">
                <strong>{rel.relationship_type}</strong> — S={rel.combined_score} (Sem {rel.semantic_score}, Geo{" "}
                {rel.geographic_score} @ {rel.distance_meters}m, Temp {rel.temporal_score})
                <p className="text-slate-700 mt-1">{rel.explanation}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-slate-900">Response Plan v{detail.plan_version}</h3>
          {detail.status === "PENDING_APPROVAL" && (
            <Link to="/admin/approvals" className="text-xs font-semibold text-blue-800 underline">
              Go to Approvals Queue
            </Link>
          )}
        </div>
        <p className="text-xs text-slate-700">{detail.response_plan?.authorization_note}</p>
        <ul className="space-y-2">
          {(detail.response_plan?.actions || []).map((a) => (
            <li key={a.step} className="p-3 rounded-lg border border-slate-200 text-xs">
              <strong className="text-slate-900">
                Step {a.step}: {a.title}
              </strong>
              <p className="text-slate-700 mt-0.5">{a.detail}</p>
            </li>
          ))}
        </ul>

        {detail.plan_history && detail.plan_history.length > 0 && (
          <div className="rounded-lg bg-rose-50 border border-rose-200 p-3 space-y-2 text-xs">
            <strong className="text-rose-950 block">
              Adaptive Replanning History ({detail.plan_history.length} prior version(s))
            </strong>
            <ul className="space-y-1 text-rose-900">
              {detail.plan_history.map((snap, idx) => (
                <li key={idx}>
                  Plan v{snap.plan_version}: {snap.report_count} report(s), priority{" "}
                  {snap.priority_score}/100 ({snap.severity_level})
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </>
  );
}
