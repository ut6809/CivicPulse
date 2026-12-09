import { Send, Upload } from "lucide-react";
import CoordinateFieldset from "./CoordinateFieldset";

export default function ReportForm({
  description,
  onDescriptionChange,
  citizenCategory,
  onCategoryChange,
  categories,
  areas,
  onAreaSelect,
  locationLabel,
  onLocationLabelChange,
  latInput,
  lngInput,
  onLatChange,
  onLngChange,
  onApplyManualCoords,
  coordAnnouncement,
  imageFile,
  onImageChange,
  error,
  submitting,
  onSubmit,
}) {
  return (
    <form
      onSubmit={onSubmit}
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
          onChange={(e) => onDescriptionChange(e.target.value)}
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
            onChange={(e) => onCategoryChange(e.target.value)}
            className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
          >
            <option value="">Auto-detect with ML</option>
            {categories.map((cat) => (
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
            onChange={onAreaSelect}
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
          onChange={(e) => onLocationLabelChange(e.target.value)}
          className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
        />
      </div>

      <CoordinateFieldset
        latInput={latInput}
        lngInput={lngInput}
        onLatChange={onLatChange}
        onLngChange={onLngChange}
        onApply={onApplyManualCoords}
        announcement={coordAnnouncement}
      />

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
            onChange={(e) => onImageChange(e.target.files?.[0] || null)}
            className="sr-only"
          />
          {imageFile && (
            <button
              type="button"
              onClick={() => onImageChange(null)}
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
  );
}
