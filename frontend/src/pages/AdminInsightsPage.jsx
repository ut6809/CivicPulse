import { useState } from "react";
import { RefreshCw, Sparkles } from "lucide-react";
import { api } from "../services/api";

export default function AdminInsightsPage() {
  const [insights, setInsights] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleGenerate = async (forceRefresh = false) => {
    setLoading(true);
    setError("");
    try {
      const res = await api.generateInsights(forceRefresh);
      setInsights(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">CivicPulse AI Insights</h1>
          <p className="text-sm text-slate-600">
            On-demand executive summary powered by Gemini API (with anonymized metrics, caching, and automatic local analytics fallback).
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={loading}
            onClick={() => handleGenerate(false)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-blue-700 text-white text-sm font-semibold hover:bg-blue-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <Sparkles className="w-4 h-4" aria-hidden="true" />
            {loading ? "Generating..." : "Generate AI Insights"}
          </button>
          {insights && (
            <button
              type="button"
              disabled={loading}
              onClick={() => handleGenerate(true)}
              className="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-lg border border-slate-300 bg-white text-slate-800 text-xs font-semibold hover:bg-slate-50"
            >
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              Refresh
            </button>
          )}
        </div>
      </div>

      {error && (
        <div role="alert" className="bg-red-50 border border-red-300 rounded-xl p-4 text-sm text-red-800">
          {error}
        </div>
      )}

      {!insights ? (
        <div className="bg-white border border-slate-200 rounded-xl p-8 text-center space-y-2">
          <Sparkles className="w-8 h-8 text-blue-700 mx-auto" aria-hidden="true" />
          <p className="text-sm font-semibold text-slate-900">
            Click &ldquo;Generate AI Insights&rdquo; to analyze current civic incident statistics on demand.
          </p>
          <p className="text-xs text-slate-600">
            No personal citizen data is sent externally. If Gemini quota is exhausted or unconfigured, local analytics fallback activates seamlessly.
          </p>
        </div>
      ) : (
        <div aria-live="polite" className="space-y-4">
          {insights.notice && (
            <div className="bg-amber-50 border border-amber-300 rounded-xl p-3 text-xs text-amber-900">
              {insights.notice}
            </div>
          )}

          <div className="bg-white border border-slate-200 rounded-xl p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
              <span>
                Source:{" "}
                <strong className="text-slate-900 uppercase">
                  {insights.source === "gemini" ? "Google Gemini API" : "Local Analytics Fallback"}
                </strong>
                {insights.cached ? " (Cached)" : ""}
              </span>
              <time>{new Date(insights.generated_at).toLocaleString()}</time>
            </div>

            <div>
              <h2 className="text-sm font-bold text-slate-900">City Situation Overview</h2>
              <p className="text-sm text-slate-800 mt-1 leading-relaxed">{insights.situation_overview}</p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                <h3 className="text-sm font-bold text-slate-900">Three Key Observations</h3>
                <ul className="list-disc list-inside space-y-1.5 text-sm text-slate-700">
                  {insights.key_observations.map((obs, idx) => (
                    <li key={idx}>{obs}</li>
                  ))}
                </ul>
              </div>
              <div className="p-4 rounded-xl bg-blue-50 border border-blue-200 space-y-2">
                <h3 className="text-sm font-bold text-blue-950">Two Suggested Focus Areas</h3>
                <ul className="list-disc list-inside space-y-1.5 text-sm text-blue-900">
                  {insights.suggested_focus_areas.map((focus, idx) => (
                    <li key={idx}>{focus}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
