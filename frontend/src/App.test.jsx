import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import HomePage from "./pages/HomePage";
import ReportPage from "./pages/ReportPage";
import TrackPage from "./pages/TrackPage";
import AdminLoginPage from "./pages/AdminLoginPage";
import AdminLayout from "./layouts/AdminLayout";
import AdminDashboardPage from "./pages/AdminDashboardPage";
import AdminMapPage from "./pages/AdminMapPage";
import AdminIncidentsPage from "./pages/AdminIncidentsPage";
import { SeverityBadge, StatusBadge } from "./components/StatusBadge";

vi.mock("./components/Map", () => ({
  default: ({ selectedLat, selectedLng }) => (
    <div data-testid="mock-civic-map">
      Civic Map ({selectedLat}, {selectedLng})
    </div>
  ),
}));

beforeEach(() => {
  sessionStorage.clear();
  vi.restoreAllMocks();
});

describe("CivicPulse Frontend", () => {
  it("renders HomePage and triggers isolated Explore Demo login", async () => {
    globalThis.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes("/api/auth/demo-login")) {
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({
            access_token: "demo-token",
            username: "demo-evaluator@civicpulse.local",
            role: "demo_evaluator",
            scope: "demo",
          }),
        });
      }
      if (url.includes("/api/admin/dashboard")) {
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({
            total_reports: 13,
            total_incidents: 9,
            pending_approvals: 9,
            critical_incidents: 2,
            high_incidents: 3,
            average_priority: 62.5,
            category_breakdown: { Drainage: 1 },
            hotspots: [],
          }),
        });
      }
      if (url.includes("/api/admin/reports")) {
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({ items: [], pagination: { page: 1, page_size: 10, total: 0, total_pages: 1 } }),
        });
      }
      return Promise.resolve({
        ok: true,
        headers: { get: () => "application/json" },
        json: async () => ({
          total_reports: 0,
          total_incidents: 0,
          approved_incidents: 0,
          pending_approvals: 0,
          areas: [],
        }),
      });
    });

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={["/"]}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/admin" element={<AdminLayout />}>
            <Route path="dashboard" element={<AdminDashboardPage />} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByText(/OBSERVE/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Explore Demo/i }));

    await waitFor(() => {
      expect(screen.getByText(/Demo Sandbox Mode:/i)).toBeInTheDocument();
    });
  });

  it("renders accessible SeverityBadge and StatusBadge text without relying on color alone", () => {
    render(
      <div>
        <SeverityBadge level="CRITICAL" />
        <StatusBadge status="PENDING_APPROVAL" />
      </div>
    );
    expect(screen.getByText("CRITICAL")).toBeInTheDocument();
    expect(screen.getByText("Pending Approval")).toBeInTheDocument();
  });

  it("supports keyboard coordinate entry on ReportPage and displays 128-bit tracking ID", async () => {
    globalThis.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes("/api/public/overview")) {
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({
            areas: [
              { name: "Supela, Bhilai", lat: 21.2094, lng: 81.344 },
              { name: "Sector 6, Bhilai", lat: 21.1938, lng: 81.334 },
            ],
          }),
        });
      }
      return Promise.resolve({
        ok: true,
        headers: { get: () => "application/json" },
        json: async () => ({
          tracking_id: "CP-0123456789ABCDEF0123456789ABCDEF",
          incident_code: "INC-1001",
          correlation_outcome: "NEW_INCIDENT",
          predicted_category: "Drainage",
          classification_confidence: 0.91,
          department: "Drainage Department",
          priority_score: 72.5,
          severity_level: "HIGH",
          message: "Report processed.",
        }),
      });
    });

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <ReportPage />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText(/Latitude/i), { target: { value: "21.1955" } });
    fireEvent.change(screen.getByLabelText(/Longitude/i), { target: { value: "81.3388" } });
    fireEvent.click(screen.getByRole("button", { name: /Apply Coordinates to Map Pin/i }));

    expect(screen.getByTestId("mock-civic-map")).toHaveTextContent("21.1955, 81.3388");

    fireEvent.change(screen.getByLabelText(/Complaint Description/i), {
      target: { value: "Blocked roadside drain overflowing near Sector 6 lane" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Submit Complaint/i }));

    await waitFor(() => {
      expect(screen.getByText("CP-0123456789ABCDEF0123456789ABCDEF")).toBeInTheDocument();
      expect(screen.getByText("Drainage Department")).toBeInTheDocument();
    });
  });

  it("renders minimal citizen-facing tracking response on TrackPage", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: { get: () => "application/json" },
      json: async () => ({
        tracking_id: "CP-ABCDEF0123456789ABCDEF0123456789",
        status: "PENDING_APPROVAL",
        category: "Drainage",
        location_area: "Supela",
        submitted_at: "2026-12-09T04:00:00Z",
        incident_code: "INC-1001",
        department: "Drainage Department",
        severity_level: "HIGH",
        plan_version: 1,
        plan_steps: [{ step: 1, title: "Proposed field drain inspection" }],
        status_note: "Complaint logged and grouped; response plan is awaiting municipal review.",
      }),
    });

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={["/track/CP-ABCDEF0123456789ABCDEF0123456789"]}>
        <Routes>
          <Route path="/track/:id" element={<TrackPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Drainage Department")).toBeInTheDocument();
      expect(screen.getByText(/Proposed field drain inspection/i)).toBeInTheDocument();
    });
  });

  it("allows keyboard incident selection from accessible map table and supports pagination", async () => {
    globalThis.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes("/api/admin/map")) {
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({
            pagination: { page: 1, page_size: 25, total: 2, total_pages: 1 },
            incidents: [
              {
                id: 1,
                incident_code: "INC-1001",
                title: "Drainage — Supela",
                category: "Drainage",
                department: "Drainage Department",
                status: "PENDING_APPROVAL",
                severity_level: "HIGH",
                priority_score: 74,
                centroid_lat: 21.2094,
                centroid_lng: 81.344,
                area_name: "Supela",
                report_count: 3,
                decision_explanation: "Supela explanation",
              },
              {
                id: 2,
                incident_code: "INC-1002",
                title: "Streetlight — Risali",
                category: "Streetlight",
                department: "Electrical",
                status: "OPEN",
                severity_level: "LOW",
                priority_score: 38,
                centroid_lat: 21.1745,
                centroid_lng: 81.3375,
                area_name: "Risali",
                report_count: 1,
                decision_explanation: "Risali explanation",
              },
            ],
            reports: [],
            hotspots: [],
          }),
        });
      }
      if (url.includes("/api/admin/incidents?")) {
        const isPage2 = url.includes("page=2");
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({
            pagination: { page: isPage2 ? 2 : 1, page_size: 10, total: 12, total_pages: 2 },
            items: [
              {
                id: isPage2 ? 11 : 1,
                incident_code: isPage2 ? "INC-1011" : "INC-1001",
                title: isPage2 ? "Waste — Power House" : "Drainage — Supela",
                category: isPage2 ? "Waste" : "Drainage",
                department: isPage2 ? "Sanitation" : "Drainage Department",
                status: "PENDING_APPROVAL",
                severity_level: "MEDIUM",
                priority_score: 52,
                report_count: 1,
              },
            ],
          }),
        });
      }
      return Promise.resolve({
        ok: true,
        headers: { get: () => "application/json" },
        json: async () => ({
          id: 1,
          incident_code: "INC-1001",
          title: "Drainage — Supela",
          department: "Drainage Department",
          status: "PENDING_APPROVAL",
          severity_level: "HIGH",
          priority_score: 74,
          plan_version: 1,
          centroid_lat: 21.2094,
          centroid_lng: 81.344,
          decision_explanation: "Explanation",
          reports: [],
          relationships: [],
        }),
      });
    });

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AdminMapPage />
        <AdminIncidentsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Select incident INC-1002" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Select incident INC-1002" }));
    await waitFor(() => {
      expect(screen.getByText(/Selected: INC-1002 — Streetlight — Risali/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Next/i }));
    await waitFor(() => {
      expect(screen.getByText("INC-1011")).toBeInTheDocument();
    });
  });

  it("redirects unauthenticated admin access to /admin/login and keeps login inputs empty", () => {
    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={["/admin/dashboard"]}>
        <Routes>
          <Route path="/admin/login" element={<AdminLoginPage />} />
          <Route path="/admin" element={<AdminLayout />}>
            <Route path="dashboard" element={<AdminDashboardPage />} />
          </Route>
        </Routes>
      </MemoryRouter>
    );

    expect(screen.getByRole("heading", { name: /Admin Sign In/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Admin Username/i)).toHaveValue("");
    expect(screen.getByLabelText(/Password/i)).toHaveValue("");
  });

  it("renders 7-stage audit trail, tasks, and sandbox dispatch simulation button when APPROVED", async () => {
    globalThis.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes("/simulate-dispatch")) {
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({
            incident_id: 1,
            incident_code: "INC-1001",
            status: "SIMULATED_DISPATCH",
            simulation_only: true,
            message: "SIMULATION ONLY — No real municipal workers were dispatched.",
          }),
        });
      }
      if (url.includes("/api/admin/incidents?")) {
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({
            pagination: { page: 1, page_size: 10, total: 1, total_pages: 1 },
            items: [
              {
                id: 1,
                incident_code: "INC-1001",
                title: "Drainage — Supela",
                category: "Drainage",
                department: "Drainage Department",
                status: "APPROVED",
                severity_level: "HIGH",
                priority_score: 74,
                report_count: 2,
                plan_version: 2,
              },
            ],
          }),
        });
      }
      return Promise.resolve({
        ok: true,
        headers: { get: () => "application/json" },
        json: async () => ({
          id: 1,
          incident_code: "INC-1001",
          title: "Drainage — Supela",
          department: "Drainage Department",
          status: "APPROVED",
          severity_level: "HIGH",
          priority_score: 74,
          plan_version: 2,
          centroid_lat: 21.2094,
          centroid_lng: 81.344,
          decision_explanation: "Consolidated via DUPLICATE_OF.",
          plan_history: [{ plan_version: 1, report_count: 1, priority_score: 58, severity_level: "HIGH" }],
          tasks: [{ id: 1, plan_version: 2, title: "Proposed field drain inspection", status: "APPROVED" }],
          agent_actions: [
            { id: 1, phase: "OBSERVE", summary: "Observed complaint.", created_at: "2026-12-09T04:00:00Z" },
            { id: 2, phase: "ADAPT", summary: "Adaptive reassessment triggered.", created_at: "2026-12-09T04:05:00Z" },
          ],
          reports: [],
          relationships: [],
        }),
      });
    });

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AdminIncidentsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/7-Stage Autonomous Agent Audit Trail/i)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: /Simulate Municipal Dispatch/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Simulate Municipal Dispatch/i }));
    await waitFor(() => {
      expect(screen.getByText(/SIMULATION ONLY — No real municipal workers were dispatched/i)).toBeInTheDocument();
    });
  });
});
