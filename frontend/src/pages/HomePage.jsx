import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  Compass,
  FilePlus2,
  Search,
  Shield,
} from "lucide-react";
import { api, saveAuthSession } from "../services/api";

const PIPELINE_STEPS = [
  { stage: "OBSERVE", desc: "Ingest citizen report, coordinates & optional photo" },
  { stage: "ANALYZE", desc: "TF-IDF + LogReg classify & MiniLM-L6-v2 embed" },
  { stage: "REASON", desc: "Haversine + temporal + semantic score S + NetworkX" },
  { stage: "PLAN", desc: "Generate department-mapped operational response plan" },
  { stage: "VALIDATE", desc: "Verify coordinates, constraints & approval gate" },
  { stage: "ACT", desc: "Create internal tasks & queue admin authorization" },
  { stage: "ADAPT", desc: "Recalculate priority & revise plan on new evidence" },
];

export default function HomePage() {
  const navigate = useNavigate();
  const [overview, setOverview] = useState(null);
  const [error, setError] = useState("");
  const [demoLoading, setDemoLoading] = useState(false);

  useEffect(() => {
    api
      .getPublicOverview()
      .then(setOverview)
      .catch((err) => setError(err.message));
  }, []);

  const handleExploreDemo = async () => {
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
      setError(err.message || "Unable to open demo sandbox.");
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-12">
      <section className="bg-white border border-slate-200 rounded-2xl p-8 sm:p-10 shadow-sm">
        <div className="max-w-3xl space-y-4">
          <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-800 border border-blue-200">
            <BrainCircuit className="w-4 h-4" aria-hidden="true" />
            Autonomous Civic Intelligence Platform
          </span>
          <h1 className="text-3xl sm:text-4xl font-bold text-slate-900 tracking-tight">
            From fragmented citizen complaints to explainable municipal response plans.
          </h1>
          <p className="text-base sm:text-lg text-slate-700 leading-relaxed">
            CivicPulse autonomously classifies reports, detects semantic and geospatial duplicates,
            consolidates related complaints into tracked incidents, scores severity transparently, and prepares
            human-approved action plans.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to="/report"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-blue-700 text-white font-semibold hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
            >
              <FilePlus2 className="w-5 h-5" aria-hidden="true" />
              Submit Civic Complaint
            </Link>
            <Link
              to="/track"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-white text-slate-900 border border-slate-300 font-semibold hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
            >
              <Search className="w-5 h-5" aria-hidden="true" />
              Track by ID
            </Link>
            <button
              type="button"
              onClick={handleExploreDemo}
              disabled={demoLoading}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-indigo-700 text-white font-semibold hover:bg-indigo-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-indigo-600 focus:ring-offset-2"
            >
              <Compass className="w-5 h-5" aria-hidden="true" />
              {demoLoading ? "Opening Demo..." : "Explore Demo"}
            </button>
            <Link
              to="/admin/login"
              className="inline-flex items-center gap-2 px-5 py-3 rounded-lg bg-slate-900 text-white font-semibold hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-700 focus:ring-offset-2"
            >
              <Shield className="w-5 h-5" aria-hidden="true" />
              Admin Command Center
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Link>
          </div>
        </div>

        <div className="mt-8 pt-6 border-t border-slate-200 grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <p className="text-xs font-medium text-slate-700">Reports Ingested</p>
            <p className="text-2xl font-bold text-slate-900 mt-1">
              {overview ? overview.total_reports : "—"}
            </p>
          </div>
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <p className="text-xs font-medium text-slate-700">Consolidated Incidents</p>
            <p className="text-2xl font-bold text-slate-900 mt-1">
              {overview ? overview.total_incidents : "—"}
            </p>
          </div>
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <p className="text-xs font-medium text-slate-700">Pending Approvals</p>
            <p className="text-2xl font-bold text-amber-800 mt-1">
              {overview ? overview.pending_approvals : "—"}
            </p>
          </div>
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200">
            <p className="text-xs font-medium text-slate-700">Approved Plans</p>
            <p className="text-2xl font-bold text-emerald-800 mt-1">
              {overview ? overview.approved_incidents : "—"}
            </p>
          </div>
        </div>
        {error && (
          <p role="alert" className="mt-3 text-sm text-red-800">
            Unable to load live platform details: {error}
          </p>
        )}
      </section>

      <section aria-labelledby="workflow-heading" className="space-y-4">
        <div>
          <h2 id="workflow-heading" className="text-2xl font-bold text-slate-900">
            Autonomous Agent Loop
          </h2>
          <p className="text-sm text-slate-700 mt-1">
            Every submitted complaint executes real backend ML, correlation, planning, and human-in-the-loop governance steps.
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-7 gap-3">
          {PIPELINE_STEPS.map((item, idx) => (
            <div
              key={item.stage}
              className="bg-white border border-slate-200 rounded-xl p-4 flex flex-col justify-between"
            >
              <div>
                <span className="text-xs font-bold text-blue-800">
                  0{idx + 1}. {item.stage}
                </span>
                <p className="text-xs text-slate-700 mt-2 leading-relaxed">{item.desc}</p>
              </div>
              <CheckCircle2 className="w-4 h-4 text-emerald-700 mt-3" aria-hidden="true" />
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
