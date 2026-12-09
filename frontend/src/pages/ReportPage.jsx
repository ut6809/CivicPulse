import { useEffect, useState } from "react";
import { Compass, MapPin } from "lucide-react";
import CivicMap from "../components/Map";
import ReportConfirmationCard from "../components/ReportConfirmationCard";
import ReportForm from "../components/ReportForm";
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

  const handleLatChange = (value) => {
    setLatInput(value);
    const parsed = parseFloat(value);
    if (Number.isFinite(parsed)) setLatitude(parsed);
  };

  const handleLngChange = (value) => {
    setLngInput(value);
    const parsed = parseFloat(value);
    if (Number.isFinite(parsed)) setLongitude(parsed);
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
      if (citizenCategory) fd.append("citizen_category", citizenCategory);
      if (imageFile) fd.append("image", imageFile);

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

      <ReportConfirmationCard result={result} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ReportForm
          description={description}
          onDescriptionChange={setDescription}
          citizenCategory={citizenCategory}
          onCategoryChange={setCitizenCategory}
          categories={CATEGORIES}
          areas={areas}
          onAreaSelect={handleAreaSelect}
          locationLabel={locationLabel}
          onLocationLabelChange={setLocationLabel}
          latInput={latInput}
          lngInput={lngInput}
          onLatChange={handleLatChange}
          onLngChange={handleLngChange}
          onApplyManualCoords={handleApplyManualCoords}
          coordAnnouncement={coordAnnouncement}
          imageFile={imageFile}
          onImageChange={setImageFile}
          error={error}
          submitting={submitting}
          onSubmit={handleSubmit}
        />

        <section
          aria-labelledby="map-picker-heading"
          className="bg-white border border-slate-200 rounded-xl p-5 space-y-3"
        >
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
            onPickLocation={(lat, lng) => updateCoordinates(lat, lng, "map selection")}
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
