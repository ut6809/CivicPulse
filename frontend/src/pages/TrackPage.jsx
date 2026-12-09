import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Search } from "lucide-react";
import { SeverityBadge, StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";

export default function TrackPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [queryId, setQueryId] = useState(id || "");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!id) return;
    let active = true;
    api
      .trackReport(id)
      .then((res) => {
        if (!active) return;
        setData(res);
        setError("");
        setQueryId(id);
      })
      .catch((err) => {
        if (!active) return;
        setData(null);
        setError(err.message || "Complaint not found.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  const handleSearch = (e) => {
    e.preventDefault();
    if (!queryId.trim()) return;
    navigate(`/track/${encodeURIComponent(queryId.trim().toUpperCase())}`);
  };

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
          Track Citizen Complaint
        </h1>
        <p className="text-sm text-slate-700 mt-1">
          Enter your CivicPulse tracking ID to view your complaint status, assigned department, and public response progress.
        </p>
      </div>

      <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-3">
        <label htmlFor="tracking-search" className="sr-only">
          Tracking ID
        </label>
        <input
          id="tracking-search"
          type="text"
          value={queryId}
          onChange={(e) => setQueryId(e.target.value)}
          placeholder="Enter Tracking ID (e.g., CP-...)"
          className="flex-1 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
        />
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-blue-700 text-white text-sm font-semibold hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          <Search className="w-4 h-4" aria-hidden="true" />
          {loading ? "Searching..." : "Track Status"}
        </button>
      </form>

      {error && (
        <div role="alert" className="bg-red-50 border border-red-300 rounded-xl p-4 text-sm text-red-900">
          {error}
        </div>
      )}

      {data && (
        <div aria-live="polite" className="space-y-6">
          <section className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-xs font-semibold text-slate-600">TRACKING ID</p>
                <h2 className="text-lg font-bold font-mono text-slate-900 break-all">
                  {data.tracking_id}
                </h2>
              </div>
              <div className="flex items-center gap-2">
                {data.severity_level && <SeverityBadge level={data.severity_level} />}
                <StatusBadge status={data.status} />
              </div>
            </div>

            <p className="text-sm text-slate-800 bg-slate-50 p-4 rounded-lg border border-slate-200">
              {data.status_note}
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
              <div>
                <span className="text-xs text-slate-600 block">Category</span>
                <strong className="text-slate-900">{data.category}</strong>
              </div>
              <div>
                <span className="text-xs text-slate-600 block">Service Area</span>
                <strong className="text-slate-900">{data.location_area}</strong>
              </div>
              <div>
                <span className="text-xs text-slate-600 block">Assigned Department</span>
                <strong className="text-slate-900">{data.department || "Pending Assignment"}</strong>
              </div>
            </div>

            <p className="text-xs text-slate-600">
              Submitted: {new Date(data.submitted_at).toLocaleString()}
              {data.incident_code ? ` • Reference: ${data.incident_code}` : ""}
            </p>
          </section>

          {data.plan_steps && data.plan_steps.length > 0 && (
            <section className="bg-white border border-slate-200 rounded-xl p-6 space-y-3">
              <h2 className="text-lg font-bold text-slate-900">
                Planned Civic Response Steps {data.plan_version ? `(v${data.plan_version})` : ""}
              </h2>
              <ul className="space-y-2">
                {data.plan_steps.map((step) => (
                  <li
                    key={step.step}
                    className="p-3 rounded-lg border border-slate-200 bg-slate-50 text-sm text-slate-900"
                  >
                    <strong>Step {step.step}:</strong> {step.title}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
