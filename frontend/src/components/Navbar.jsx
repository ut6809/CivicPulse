import { Link, NavLink, useNavigate } from "react-router-dom";
import { Activity, LogOut, ShieldCheck } from "lucide-react";
import { clearAuthSession, getStoredToken } from "../services/api";

export default function Navbar() {
  const navigate = useNavigate();
  const isLoggedIn = Boolean(getStoredToken());

  const linkClass = ({ isActive }) =>
    `px-3 py-2 rounded-md text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 ${
      isActive
        ? "bg-blue-700 text-white"
        : "text-slate-700 hover:bg-slate-100 hover:text-slate-900"
    }`;

  const handleLogout = () => {
    clearAuthSession();
    navigate("/admin/login");
  };

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>
      <nav
        aria-label="Primary Navigation"
        className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4"
      >
        <Link
          to="/"
          className="flex items-center gap-2.5 text-slate-900 font-bold text-lg focus:outline-none focus:ring-2 focus:ring-blue-600 rounded-md px-1"
        >
          <span className="inline-flex items-center justify-center w-9 h-9 rounded-lg bg-blue-700 text-white">
            <Activity className="w-5 h-5" aria-hidden="true" />
          </span>
          <span>CivicPulse</span>
        </Link>

        <div className="flex items-center gap-1 sm:gap-2">
          <NavLink to="/" end className={linkClass}>
            Home
          </NavLink>
          <NavLink to="/report" className={linkClass}>
            Report Issue
          </NavLink>
          <NavLink to="/track" className={linkClass}>
            Track Complaint
          </NavLink>
          {isLoggedIn ? (
            <>
              <NavLink to="/admin/dashboard" className={linkClass}>
                <span className="inline-flex items-center gap-1">
                  <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                  Admin
                </span>
              </NavLink>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-md text-sm font-medium text-slate-700 hover:bg-red-50 hover:text-red-700 focus:outline-none focus:ring-2 focus:ring-red-600"
              >
                <LogOut className="w-4 h-4" aria-hidden="true" />
                <span className="hidden sm:inline">Sign Out</span>
              </button>
            </>
          ) : (
            <NavLink to="/admin/login" className={linkClass}>
              Admin Portal
            </NavLink>
          )}
        </div>
      </nav>
    </header>
  );
}
