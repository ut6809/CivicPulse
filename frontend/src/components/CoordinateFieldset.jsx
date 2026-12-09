export default function CoordinateFieldset({
  latInput,
  lngInput,
  onLatChange,
  onLngChange,
  onApply,
  announcement,
}) {
  return (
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
            onChange={(e) => onLatChange(e.target.value)}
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
            onChange={(e) => onLngChange(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600"
          />
        </div>
      </div>
      <button
        type="button"
        onClick={onApply}
        className="px-3 py-1.5 rounded-lg border border-slate-300 bg-slate-50 text-xs font-semibold text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-600"
      >
        Apply Coordinates to Map Pin
      </button>
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>
    </fieldset>
  );
}
