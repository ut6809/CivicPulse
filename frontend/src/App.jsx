import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AdminLayout from "./layouts/AdminLayout";
import PublicLayout from "./layouts/PublicLayout";
import AdminActivityPage from "./pages/AdminActivityPage";
import AdminApprovalsPage from "./pages/AdminApprovalsPage";
import AdminDashboardPage from "./pages/AdminDashboardPage";
import AdminIncidentsPage from "./pages/AdminIncidentsPage";
import AdminInsightsPage from "./pages/AdminInsightsPage";
import AdminLoginPage from "./pages/AdminLoginPage";
import AdminMapPage from "./pages/AdminMapPage";
import HomePage from "./pages/HomePage";
import ReportPage from "./pages/ReportPage";
import TrackPage from "./pages/TrackPage";

export default function App() {
  return (
    <BrowserRouter
      future={{
        v7_startTransition: true,
        v7_relativeSplatPath: true,
      }}
    >
      <Routes>
        <Route element={<PublicLayout />}>
          <Route path="/" element={<HomePage />} />
          <Route path="/report" element={<ReportPage />} />
          <Route path="/track" element={<TrackPage />} />
          <Route path="/track/:id" element={<TrackPage />} />
          <Route path="/admin/login" element={<AdminLoginPage />} />
        </Route>

        <Route path="/admin" element={<AdminLayout />}>
          <Route index element={<Navigate to="/admin/dashboard" replace />} />
          <Route path="dashboard" element={<AdminDashboardPage />} />
          <Route path="incidents" element={<AdminIncidentsPage />} />
          <Route path="map" element={<AdminMapPage />} />
          <Route path="approvals" element={<AdminApprovalsPage />} />
          <Route path="activity" element={<AdminActivityPage />} />
          <Route path="insights" element={<AdminInsightsPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
