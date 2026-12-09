import { Navigate, NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  CheckSquare,
  Compass,
  FileWarning,
  LayoutDashboard,
  MapPin,
  Sparkles,
} from "lucide-react";
import Navbar from "../components/Navbar";
import { getStoredAdminUser, getStoredToken } from "../services/api";

const SIDEBAR_ITEMS = [
  { to: "/admin/dashboard", label: "Dashboard", Icon: LayoutDashboard },
  { to: "/admin/incidents", label: "Incidents", Icon: FileWarning },
  { to: "/admin/map", label: "Incident Map", Icon: MapPin },
  { to: "/admin/approvals", label: "Approvals", Icon: CheckSquare },
  { to: "/admin/activity", label: "Agent Activity", Icon: Activity },
  { to: "/admin/insights", label: "AI Insights", Icon: Sparkles },
];

export default function AdminLayout() {
  const token = getStoredToken();
  const user = getStoredAdminUser();
  const isDemo = user?.scope === "demo" || user?.role === "demo_evaluator";

  if (!token) {
    return <Navigate to="/admin/login" replace />;
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Navbar />
      {isDemo && (
        <div
          role="status"
          className="bg-indigo-700 text-white text-xs font-medium py-2 px-4 text-center flex items-center justify-center gap-2"
        >
          <Compass className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>
            <strong>Demo Sandbox Mode:</strong> You are signed into a least-privilege demo account backed by an isolated synthetic demo database. Live data is protected.
          </span>
        </div>
      )}
      <div className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col md:flex-row gap-6">
        <aside
          aria-label="Admin Sidebar"
          className="w-full md:w-64 shrink-0 bg-white border border-slate-200 rounded-xl p-4 h-fit"
        >
          <div className="pb-3 mb-3 border-b border-slate-200">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-600">
              {isDemo ? "Demo Sandbox" : "Admin Operations"}
            </p>
            <p className="text-sm font-medium text-slate-900 truncate mt-0.5">
              {user?.username || "Authenticated Admin"}
            </p>
          </div>
          <nav aria-label="Admin Navigation" className="flex md:flex-col gap-1 overflow-x-auto">
            {SIDEBAR_ITEMS.map(({ to, label, Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-medium whitespace-nowrap transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 ${
                    isActive
                      ? "bg-blue-700 text-white"
                      : "text-slate-700 hover:bg-slate-100 hover:text-slate-900"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
        </aside>

        <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 focus:outline-none">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
