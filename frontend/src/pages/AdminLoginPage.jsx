import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Compass, Lock } from "lucide-react";
import { api, saveAuthSession } from "../services/api";

export default function AdminLoginPage() {
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await api.adminLogin(username, password);
      saveAuthSession(res.access_token, {
        username: res.username,
        role: res.role,
        scope: res.scope || "live",
      });
      navigate("/admin/dashboard");
    } catch (err) {
      setError(err.message || "Invalid admin credentials.");
    } finally {
      setLoading(false);
    }
  };

  const handleDemoExplore = async () => {
    setError("");
    setDemoLoading(true);
    try {
      const res = await api.demoLogin();
      saveAuthSession(res.access_token, {
        username: res.username,
        role: res.role,
        scope: res.scope || "demo",
      });
      navigate("/admin/dashboard");
    } catch (err) {
      setError(err.message || "Demo sandbox is unavailable.");
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto px-4 py-12 space-y-6">
      <div className="bg-white border border-slate-200 rounded-2xl p-8 shadow-sm space-y-6">
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center justify-center w-10 h-10 rounded-xl bg-slate-900 text-white">
            <Lock className="w-5 h-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-xl font-bold text-slate-900">Admin Sign In</h1>
            <p className="text-xs text-slate-700">
              Backend-verified municipal operations access
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="admin-username" className="block text-sm font-semibold text-slate-800">
              Admin Username
            </label>
            <input
              id="admin-username"
              type="text"
              required
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="admin@civicpulse.local"
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
            />
          </div>

          <div>
            <label htmlFor="admin-password" className="block text-sm font-semibold text-slate-800">
              Password
            </label>
            <input
              id="admin-password"
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
            />
          </div>

          {error && (
            <div role="alert" className="rounded-lg bg-red-50 border border-red-300 p-3 text-sm text-red-900">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-slate-900 text-white text-sm font-semibold hover:bg-slate-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-slate-700"
          >
            {loading ? "Verifying..." : "Sign In to Command Center"}
          </button>
        </form>

        <p className="text-xs text-slate-600">
          Credentials are verified against hashed backend records provisioned via environment configuration.
        </p>
      </div>

      <section
        aria-labelledby="demo-sandbox-heading"
        className="bg-indigo-50 border border-indigo-200 rounded-2xl p-6 space-y-3"
      >
        <h2 id="demo-sandbox-heading" className="text-sm font-bold text-indigo-950">
          Evaluator Demo Sandbox
        </h2>
        <p className="text-xs text-indigo-900 leading-relaxed">
          Explore pre-populated synthetic civic incidents, correlation graphs, and response plans inside a separate, isolated demo database without touching live data.
        </p>
        <button
          type="button"
          onClick={handleDemoExplore}
          disabled={demoLoading}
          className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg bg-indigo-700 text-white text-sm font-semibold hover:bg-indigo-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-indigo-600"
        >
          <Compass className="w-4 h-4" aria-hidden="true" />
          {demoLoading ? "Launching Demo..." : "Explore Demo"}
        </button>
      </section>
    </div>
  );
}
