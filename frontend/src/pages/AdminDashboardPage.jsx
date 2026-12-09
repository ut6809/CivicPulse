import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, CheckSquare, FileText, Flame, Layers } from "lucide-react";
import PaginationControls from "../components/PaginationControls";
import { SeverityBadge, StatusBadge } from "../components/StatusBadge";
import { api } from "../services/api";

export default function AdminDashboardPage() {
  const [stats, setStats] = useState(null);
  const [reportsPage, setReportsPage] = useState({ items: [], pagination: null });
  const [page, setPage] = useState(1);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getDashboard()
      .then(setStats)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    api
      .getAdminReports(page, 10)
      .then(setReportsPage)
      .catch((err) => setError(err.message));
  }, [page]);

  if (error) {
    return (
      <div role="alert" className="bg-red-50 border border-red-300 rounded-xl p-4 text-sm text-red-900">
        Failed to load dashboard: {error}
      </div>
    );
  }

  if (!stats) {
    return <p className="text-sm text-slate-700">Loading dashboard metrics...</p>;
  }

  const maxCatCount = Math.max(1, ...Object.values(stats.category_breakdown || { _: 1 }));
  const recentReports = reportsPage.items || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Municipal Operations Dashboard</h1>
        <p className="text-sm text-slate-700">
          Live metrics across consolidated incidents, citizen submissions, approvals, and spatial hotspots.
        </p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <p className="text-xs font-medium text-slate-700">Citizen Reports</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{stats.total_reports}</p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <p className="text-xs font-medium text-slate-700">Consolidated Incidents</p>
          <p className="text-2xl font-bold text-blue-800 mt-1">{stats.total_incidents}</p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <p className="text-xs font-medium text-slate-700">Pending Approvals</p>
          <p className="text-2xl font-bold text-amber-800 mt-1">{stats.pending_approvals}</p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <p className="text-xs font-medium text-slate-700">Critical / High</p>
          <p className="text-2xl font-bold text-red-800 mt-1">
            {stats.critical_incidents + stats.high_incidents}
          </p>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <p className="text-xs font-medium text-slate-700">Avg Priority Score</p>
          <p className="text-2xl font-bold text-slate-900 mt-1">{stats.average_priority}/100</p>
        </div>
      </div>

      <section aria-labelledby="recent-submissions-heading" className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FileText className="w-5 h-5 text-blue-700" aria-hidden="true" />
            <h2 id="recent-submissions-heading" className="text-base font-bold text-slate-900">
              Recent Citizen Submissions
            </h2>
          </div>
          <Link to="/admin/incidents" className="text-xs font-semibold text-blue-800 hover:underline">
            View All Incidents
          </Link>
        </div>
        {recentReports.length > 0 ? (
          <>
            <div className="overflow-x-auto">
              <table className="min-w-full text-xs text-left border-collapse">
                <caption className="sr-only">
                  Recent citizen submissions and their linked municipal incidents
                </caption>
                <thead>
                  <tr className="border-b border-slate-200 text-slate-700">
                    <th scope="col" className="py-2 pr-3">Tracking ID</th>
                    <th scope="col" className="py-2 pr-3">Issue Description</th>
                    <th scope="col" className="py-2 pr-3">Category</th>
                    <th scope="col" className="py-2 pr-3">Location</th>
                    <th scope="col" className="py-2 pr-3">Linked Incident</th>
                    <th scope="col" className="py-2 pr-3">Priority</th>
                    <th scope="col" className="py-2">Submitted</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {recentReports.map((rep) => (
                    <tr key={rep.id} className="hover:bg-slate-50">
                      <td className="py-2.5 pr-3 font-mono font-semibold text-blue-800 whitespace-nowrap">
                        {rep.tracking_id.slice(0, 14)}...
                      </td>
                      <td className="py-2.5 pr-3 text-slate-800 max-w-xs">
                        {rep.description}
                      </td>
                      <td className="py-2.5 pr-3 whitespace-nowrap font-medium">{rep.predicted_category}</td>
                      <td className="py-2.5 pr-3 text-slate-700 whitespace-nowrap">{rep.location_label}</td>
                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        {rep.incident_id ? (
                          <Link
                            to={`/admin/incidents?incidentId=${rep.incident_id}`}
                            className="font-mono font-semibold text-blue-800 hover:underline"
                          >
                            {rep.incident_code}
                          </Link>
                        ) : (
                          "—"
                        )}
                        <span className="ml-1.5 text-[11px] text-slate-700">
                          ({rep.correlation_outcome})
                        </span>
                      </td>
                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        {rep.severity_level ? (
                          <div className="flex items-center gap-1.5">
                            <SeverityBadge level={rep.severity_level} />
                            <StatusBadge status={rep.incident_status} />
                          </div>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="py-2.5 text-slate-700 whitespace-nowrap">
                        {new Date(rep.submitted_at).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <PaginationControls
              pagination={reportsPage.pagination}
              onPageChange={setPage}
              label="submissions"
            />
          </>
        ) : (
          <p className="text-sm text-slate-700">No citizen reports submitted yet.</p>
        )}
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Layers className="w-5 h-5 text-blue-700" aria-hidden="true" />
            <h2 className="text-base font-bold text-slate-900">Incidents by Category</h2>
          </div>
          <div className="space-y-3">
            {Object.entries(stats.category_breakdown || {}).map(([cat, count]) => (
              <div key={cat} className="space-y-1">
                <div className="flex justify-between text-xs font-medium text-slate-800">
                  <span>{cat}</span>
                  <span>{count}</span>
                </div>
                <div
                  role="progressbar"
                  aria-label={`${cat}: ${count} incident(s)`}
                  aria-valuenow={count}
                  aria-valuemin={0}
                  aria-valuemax={maxCatCount}
                  className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden"
                >
                  <div
                    className="h-full bg-blue-700 rounded-full"
                    style={{ width: `${Math.round((count / maxCatCount) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Flame className="w-5 h-5 text-rose-700" aria-hidden="true" />
              <h2 className="text-base font-bold text-slate-900">DBSCAN Spatial Hotspots</h2>
            </div>
            <Link to="/admin/map" className="text-xs font-semibold text-blue-800 hover:underline">
              Open Map
            </Link>
          </div>
          {stats.hotspots && stats.hotspots.length > 0 ? (
            <ul className="space-y-2">
              {stats.hotspots.map((hs) => (
                <li
                  key={hs.cluster_id}
                  className="p-3 rounded-lg bg-rose-50 border border-rose-200 flex items-center justify-between text-sm"
                >
                  <div>
                    <strong className="text-slate-900">{hs.area_name}</strong>
                    <p className="text-xs text-slate-700">
                      Dominant: {hs.dominant_category} • Radius ~{hs.radius_meters}m
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="block font-bold text-rose-900">{hs.incident_count} incidents</span>
                    <span className="text-xs text-slate-700">Avg {hs.average_priority}/100</span>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-700">No multi-incident spatial clusters currently active.</p>
          )}
        </section>
      </div>

      <section className="bg-white border border-slate-200 rounded-xl p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <CheckSquare className="w-5 h-5 text-amber-700" aria-hidden="true" />
          <p className="text-sm text-slate-800">
            <strong>{stats.pending_approvals}</strong> consequential response plan(s) waiting for human review.
          </p>
        </div>
        <Link
          to="/admin/approvals"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-700 text-white text-sm font-semibold hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          Review Approvals
          <ArrowRight className="w-4 h-4" aria-hidden="true" />
        </Link>
      </section>
    </div>
  );
}
