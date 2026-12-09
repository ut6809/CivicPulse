import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Compass, MapPin, Send, Upload } from "lucide-react";
import CivicMap from "../components/Map";
import { SeverityBadge } from "../components/StatusBadge";
import { api, getStoredAdminUser } from "../services/api";

const DEFAULT_AREAS = [
  { name: "Civic Centre, Bhilai", lat: 21.1865, lng: 81.3488 },
  { name: "Sector 6, Bhilai", lat: 21.1938, lng: 81.3340 },
  { name: "Supela, Bhilai", lat: 21.2094, lng: 81.3440 },
  { name: "Power House, Bhilai", lat: 21.2135, lng: 81.3785 },
  { name: "Nehru Nagar, Bhilai", lat: 21.2035, lng: 81.3195 },
  { name: "Risali, Bhilai", lat: 21.1745, lng: 81.3375 },
  { name: "Junwani, Bhilai", lat: 21.2195, lng: 81.3265 },
];

const CATEGORIES = [
  "Road damage",
  "Drainage",
  "Waterlogging",
  "Waste",
  "Streetlight",
  "Water supply",
  "Other",
];

export default function ReportPage() {
  const [areas, setAreas] = useState(DEFAULT_AREAS);
  const [description, setDescription] = useState("");
  const [citizenCategory, setCitizenCategory] = useState("");
  const [locationLabel, setLocationLabel] = useState("Supela, Bhilai");
  const [latitude, setLatitude] = useState(21.2094);
  const [longitude, setLongitude] = useState(81.344);
  const [latInput, setLatInput] = useState("21.2094");
  const [lngInput, setLngInput] = useState("81.3440");
  const [coordAnnouncement, setCoordAnnouncement] = useState("");
  const [imageFile, setImageFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const isDemoSession = getStoredAdminUser()?.scope === "demo";

  useEffect(() => {
    api
      .getPublicOverview()
      .then((data) => {
        if (Array.isArray(data?.areas) && data.areas.length > 0) {
          setAreas(data.areas);
        }
      })
      .catch(() => {});
  }, []);

  const updateCoordinates = (lat, lng, sourceLabel) => {
    const fixedLat = Number(lat.toFixed(6));
    const fixedLng = Number(lng.toFixed(6));
    setLatitude(fixedLat);
    setLongitude(fixedLng);
    setLatInput(String(fixedLat));
    setLngInput(String(fixedLng));
    setCoordAnnouncement(
      `Location coordinates set to ${fixedLat}, ${fixedLng} via ${sourceLabel}.`
    );
  };

  const handleAreaSelect = (e) => {
    const chosen = areas.find((a) => a.name === e.target.value);
    if (chosen) {
      setLocationLabel(chosen.name);
      updateCoordinates(chosen.lat, chosen.lng, chosen.name);
    }
  };

  const handleApplyManualCoords = () => {
    const parsedLat = parseFloat(latInput);
    const parsedLng = parseFloat(lngInput);
    if (
      !Number.isFinite(parsedLat) ||
      !Number.isFinite(parsedLng) ||
      parsedLat < -90 ||
      parsedLat > 90 ||
      parsedLng < -180 ||
      parsedLng > 180
    ) {
      setError("Please enter valid latitude (-90 to 90) and longitude (-180 to 180).");
      return;
    }
    setError("");
    updateCoordinates(parsedLat, parsedLng, "manual coordinate entry");
  };

  const handleMapPick = (lat, lng) => {
    updateCoordinates(lat, lng, "map selection");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("description", description);
      fd.append("location_label", locationLabel);
      fd.append("latitude", String(latitude));
      fd.append("longitude", String(longitude));
      if (citizenCategory) {
        fd.append("citizen_category", citizenCategory);
      }
      if (imageFile) {
        fd.append("image", imageFile);
      }
      const res = isDemoSession
        ? await api.submitDemoReport(fd)
        : await api.submitReport(fd);
      setResult(res);
      setDescription("");
      setImageFile(null);
    } catch (err) {
      setError(err.message || "Failed to submit complaint.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">
          Submit a Civic Complaint
        </h1>
        <p className="text-sm text-slate-700 mt-1">
          No registration required. Your report is processed autonomously to classify, correlate, prioritize, and draft a municipal response plan.
        </p>
        {isDemoSession && (
          <div
            role="status"
            className="mt-3 rounded-lg bg-indigo-50 border border-indigo-200 px-3.5 py-2.5 text-xs text-indigo-950 flex items-center gap-2"
          >
            <Compass className="w-4 h-4 text-indigo-700 shrink-0" aria-hidden="true" />
            <span>
              <strong>Demo Sandbox Active:</strong> Submissions here are routed to the isolated demo database so you can test consolidation and adaptive replanning safely.
            </span>
          </div>
        )}
      </div>

      {result && (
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
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form
          onSubmit={handleSubmit}
          aria-describedby={error ? "report-form-error" : undefined}
          className="bg-white border border-slate-200 rounded-xl p-6 space-y-5"
        >
          <h2 className="text-lg font-bold text-slate-900">Complaint Details</h2>

          <div>
            <label htmlFor="description" className="block text-sm font-semibold text-slate-800">
              Complaint Description <span className="text-red-700">*</span>
            </label>
            <textarea
              id="description"
              required
              minLength={10}
              maxLength={2000}
              rows={4}
              aria-describedby="description-help"
              aria-invalid={Boolean(error)}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe the civic issue clearly (e.g., Blocked roadside drain overflowing near Supela market gate)..."
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
            />
            <p id="description-help" className="mt-1 text-xs text-slate-700">
              Minimum 10 characters. Include nearby landmarks for faster triage.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="citizen_category" className="block text-sm font-semibold text-slate-800">
                Optional Category
              </label>
              <select
                id="citizen_category"
                value={citizenCategory}
                onChange={(e) => setCitizenCategory(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
              >
                <option value="">Auto-detect with ML</option>
                {CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="area_preset" className="block text-sm font-semibold text-slate-800">
                Area Quick Select (Keyboard Alternative)
              </label>
              <select
                id="area_preset"
                onChange={handleAreaSelect}
                defaultValue="Supela, Bhilai"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
              >
                {areas.map((a) => (
                  <option key={a.name} value={a.name}>
                    {a.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="location_label" className="block text-sm font-semibold text-slate-800">
              Location / Street Address <span className="text-red-700">*</span>
            </label>
            <input
              id="location_label"
              type="text"
              required
              minLength={2}
              maxLength={160}
              value={locationLabel}
              onChange={(e) => setLocationLabel(e.target.value)}
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
            />
          </div>

          <fieldset className="border border-slate-200 rounded-lg p-3.5 space-y-3">
            <legend className="text-xs font-bold text-slate-800 px-1">
              Keyboard Coordinate Entry (Alternative to Map Click)
            </legend>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label htmlFor="latitude" className="block text-xs font-semibold text-slate-800">
                  Latitude <span className="text-red-700">*</span>
                </label>
                <input
                  id="latitude"
                  type="number"
                  step="0.000001"
                  min={-90}
                  max={90}
                  required
                  value={latInput}
                  onChange={(e) => {
                    setLatInput(e.target.value);
                    const val = parseFloat(e.target.value);
                    if (Number.isFinite(val)) setLatitude(val);
                  }}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
                />
              </div>
              <div>
                <label htmlFor="longitude" className="block text-xs font-semibold text-slate-800">
                  Longitude <span className="text-red-700">*</span>
                </label>
                <input
                  id="longitude"
                  type="number"
                  step="0.000001"
                  min={-180}
                  max={180}
                  required
                  value={lngInput}
                  onChange={(e) => {
                    setLngInput(e.target.value);
                    const val = parseFloat(e.target.value);
                    if (Number.isFinite(val)) setLongitude(val);
                  }}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
                />
              </div>
            </div>
            <button
              type="button"
              onClick={handleApplyManualCoords}
              className="px-3 py-1.5 rounded-lg border border-slate-300 bg-slate-50 text-xs font-semibold text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-600"
            >
              Apply Coordinates to Map Pin
            </button>
            <p className="sr-only" aria-live="polite">
              {coordAnnouncement}
            </p>
          </fieldset>

          <div>
            <label htmlFor="image_upload" className="block text-sm font-semibold text-slate-800">
              Optional Photo Evidence (PNG, JPG, WEBP up to 5 MB)
            </label>
            <div className="mt-1.5 flex items-center gap-3">
              <label
                htmlFor="image_upload"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    document.getElementById("image_upload")?.click();
                  }
                }}
                className="inline-flex items-center gap-2 px-3 py-2 rounded-lg border border-slate-300 bg-slate-50 text-sm font-medium text-slate-800 hover:bg-slate-100 cursor-pointer focus:outline-none focus:ring-2 focus:ring-blue-600"
              >
                <Upload className="w-4 h-4" aria-hidden="true" />
                <span>{imageFile ? imageFile.name : "Choose image"}</span>
              </label>
              <input
                id="image_upload"
                type="file"
                accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
                onChange={(e) => setImageFile(e.target.files?.[0] || null)}
                className="sr-only"
              />
              {imageFile && (
                <button
                  type="button"
                  onClick={() => setImageFile(null)}
                  className="text-xs font-semibold text-red-800 underline focus:outline-none focus:ring-2 focus:ring-red-600 rounded px-1"
                >
                  Remove
                </button>
              )}
            </div>
          </div>

          {error && (
            <div
              id="report-form-error"
              role="alert"
              className="rounded-lg bg-red-50 border border-red-300 p-3 text-sm text-red-900"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-lg bg-blue-700 text-white font-semibold hover:bg-blue-800 disabled:opacity-60 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
          >
            <Send className="w-4 h-4" aria-hidden="true" />
            {submitting ? "Running Autonomous Pipeline..." : "Submit Complaint"}
          </button>
        </form>

        <section aria-labelledby="map-picker-heading" className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <MapPin className="w-5 h-5 text-blue-700" aria-hidden="true" />
            <h2 id="map-picker-heading" className="text-base font-bold text-slate-900">
              Pin Location on Map
            </h2>
          </div>
          <p className="text-xs text-slate-700">
            Click anywhere on the map to update coordinates, or use the keyboard Area Quick Select and Latitude/Longitude fields on the left.
          </p>
          <CivicMap
            pickerMode
            selectedLat={latitude}
            selectedLng={longitude}
            onPickLocation={handleMapPick}
            heightClass="h-[440px]"
          />
          <p className="text-xs text-slate-700 font-mono">
            Selected Coordinates: {latitude.toFixed(6)}, {longitude.toFixed(6)}
          </p>
        </section>
      </div>
    </div>
  );
}
