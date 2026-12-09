import { Link } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { SeverityBadge } from "./StatusBadge";

export default function ReportConfirmationCard({ result }) {
  if (!result) return null;

  return (
    <section
      role="status"
      aria-live="polite"
      className="bg-emerald-50 border border-emerald-300 rounded-xl p-6 space-y-3"
    >
      <div className="flex items-start gap-3">
        <CheckCircle2 className="w-6 h-6 text-emerald-700 shrink-0 mt-0.5" aria-hidden="true" />
        <div className="space-y-1 flex-1">
          <h2 className="text-lg font-bold text-emerald-950">
            Complaint Received — Tracking ID:{" "}
            <span className="font-mono underline break-all">{result.tracking_id}</span>
          </h2>
          <p className="text-sm text-emerald-900">{result.message}</p>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 text-sm">
        <div className="bg-white rounded-lg p-3 border border-emerald-200">
          <span className="text-xs text-slate-600 block">Predicted Category</span>
          <strong className="text-slate-900">{result.predicted_category}</strong>
          <span className="text-xs text-slate-700 block">
            Confidence: {(result.classification_confidence * 100).toFixed(0)}%
          </span>
        </div>
        <div className="bg-white rounded-lg p-3 border border-emerald-200">
          <span className="text-xs text-slate-600 block">Linked Incident</span>
          <strong className="text-slate-900">{result.incident_code}</strong>
          <span className="text-xs text-slate-700 block">{result.correlation_outcome}</span>
        </div>
        <div className="bg-white rounded-lg p-3 border border-emerald-200">
          <span className="text-xs text-slate-600 block">Recommended Dept</span>
          <strong className="text-slate-900">{result.department}</strong>
        </div>
        <div className="bg-white rounded-lg p-3 border border-emerald-200">
          <span className="text-xs text-slate-600 block">Priority Score</span>
          <div className="flex items-center gap-2 mt-0.5">
            <strong className="text-slate-900">{result.priority_score}/100</strong>
            <SeverityBadge level={result.severity_level} />
          </div>
        </div>
      </div>

      <div>
        <Link
          to={`/track/${result.tracking_id}`}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-700 text-white text-sm font-semibold hover:bg-emerald-800 focus:outline-none focus:ring-2 focus:ring-emerald-700"
        >
          View Tracking Status
        </Link>
      </div>
    </section>
  );
}
