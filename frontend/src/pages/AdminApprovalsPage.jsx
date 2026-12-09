import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import PaginationControls from "../components/PaginationControls";
import { SeverityBadge, StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";

export default function AdminApprovalsPage() {
  const [approvals, setApprovals] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [statusFilter, setStatusFilter] = useState("PENDING");
  const [page, setPage] = useState(1);
  const [notesById, setNotesById] = useState({});
  const [busyId, setBusyId] = useState(null);
  const [statusMessage, setStatusMessage] = useState("");
  const [error, setError] = useState("");

  const loadApprovals = useCallback(() => {
    api
      .getApprovals(statusFilter, page, 12)
      .then((res) => {
        setApprovals(res.items || []);
        setPagination(res.pagination || null);
      })
      .catch((err) => setError(err.message));
  }, [statusFilter, page]);

  useEffect(() => {
    loadApprovals();
  }, [loadApprovals]);

  const handleDecision = async (id, decision) => {
    setBusyId(id);
    setError("");
    setStatusMessage("");
    try {
      const res = await api.decideApproval(id, decision, notesById[id] || "");
      setStatusMessage(
        `Approval #${id} (${res.incident_code || "Incident"}) marked ${res.status}.`
      );
      loadApprovals();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Response Plan Approvals</h1>
          <p className="text-sm text-slate-700">
            Consequential autonomous response plans require human-in-the-loop authorization before departmental scheduling.
          </p>
        </div>
        <select
          aria-label="Filter approvals by status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          <option value="PENDING">Pending Only</option>
          <option value="APPROVED">Approved</option>
          <option value="REJECTED">Rejected</option>
          <option value="SUPERSEDED">Superseded</option>
          <option value="ALL">All Requests</option>
        </select>
      </div>

      {error && (
        <div role="alert" className="bg-red-50 border border-red-300 rounded-xl p-3 text-sm text-red-900">
          {error}
        </div>
      )}

      {statusMessage && (
        <div role="status" aria-live="polite" className="bg-emerald-50 border border-emerald-300 rounded-xl p-3 text-xs text-emerald-950 font-medium">
          {statusMessage}
        </div>
      )}

      <div className="space-y-4">
        {approvals.map((ap) => (
          <article
            key={ap.id}
            className="bg-white border border-slate-200 rounded-xl p-5 space-y-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-bold text-blue-800">
                  {ap.incident_code || `Incident #${ap.incident_id}`}
                </span>
                <SeverityBadge level={ap.risk_level} />
                <StatusBadge status={ap.status} />
                <span className="text-xs text-slate-700">Plan v{ap.plan_version}</span>
              </div>
              <span className="text-xs text-slate-700">
                SLA Target: {ap.action_details?.target_sla_hours || "—"}h
              </span>
            </div>

            <h2 className="text-base font-bold text-slate-900">{ap.proposed_action}</h2>

            {ap.action_details?.steps && (
              <ul className="list-disc list-inside text-xs text-slate-800 space-y-1">
                {ap.action_details.steps.map((st, idx) => (
                  <li key={idx}>{st}</li>
                ))}
              </ul>
            )}

            {ap.status === "PENDING" ? (
              <div className="pt-2 space-y-3 border-t border-slate-100">
                <div>
                  <label htmlFor={`notes-${ap.id}`} className="sr-only">
                    Reviewer notes for {ap.incident_code}
                  </label>
                  <input
                    id={`notes-${ap.id}`}
                    type="text"
                    placeholder="Optional authorization notes..."
                    value={notesById[ap.id] || ""}
                    onChange={(e) =>
                      setNotesById((prev) => ({ ...prev, [ap.id]: e.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600"
                  />
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={busyId === ap.id}
                    aria-busy={busyId === ap.id}
                    onClick={() => handleDecision(ap.id, "APPROVED")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-emerald-700"
                  >
                    <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                    Approve Plan
                  </button>
                  <button
                    type="button"
                    disabled={busyId === ap.id}
                    aria-busy={busyId === ap.id}
                    onClick={() => handleDecision(ap.id, "REJECTED")}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-red-700 text-white text-xs font-semibold hover:bg-red-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-red-700"
                  >
                    <XCircle className="w-4 h-4" aria-hidden="true" />
                    Reject Plan
                  </button>
                </div>
              </div>
            ) : (
              ap.reviewer_notes && (
                <p className="text-xs text-slate-700 bg-slate-50 p-2.5 rounded-lg border border-slate-200">
                  <strong>Review Notes:</strong> {ap.reviewer_notes}
                </p>
              )
            )}
          </article>
        ))}

        {approvals.length === 0 && (
          <p className="text-sm text-slate-700 bg-white border border-slate-200 rounded-xl p-6">
            No approval records match this filter.
          </p>
        )}

        <PaginationControls pagination={pagination} onPageChange={setPage} label="approvals" />
      </div>
    </div>
  );
}
