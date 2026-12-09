import { IncidentAuditSections } from "./IncidentAuditSections";
import { IncidentReasoningSections } from "./IncidentReasoningSections";
import { SeverityBadge, StatusBadge } from "./StatusBadge";

export default function IncidentDetailPanel({ detail, simBusy, onSimulateDispatch }) {
  if (!detail) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-8 text-sm text-slate-700">
        Select an incident from the list to inspect its full AI reasoning, relationship graph, and response plan.
      </div>
    );
  }

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm font-bold text-blue-800">
              {detail.incident_code}
            </span>
            <SeverityBadge level={detail.severity_level} />
            <StatusBadge status={detail.status} />
          </div>
          <h2 className="text-xl font-bold text-slate-900 mt-1">{detail.title}</h2>
          <p className="text-xs text-slate-700 mt-0.5">
            Department: <strong>{detail.department}</strong> • Plan v{detail.plan_version} •{" "}
            Coords: {detail.centroid_lat.toFixed(5)}, {detail.centroid_lng.toFixed(5)}
          </p>
        </div>
        <div className="text-right">
          <span className="text-xs text-slate-600 block">Priority Score</span>
          <span className="text-2xl font-bold text-slate-900">{detail.priority_score}/100</span>
        </div>
      </div>

      <IncidentReasoningSections detail={detail} />
      <IncidentAuditSections
        detail={detail}
        simBusy={simBusy}
        onSimulateDispatch={onSimulateDispatch}
      />
    </div>
  );
}
