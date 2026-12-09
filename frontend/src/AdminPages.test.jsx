import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdminActivityPage from "./pages/AdminActivityPage";
import AdminApprovalsPage from "./pages/AdminApprovalsPage";
import AdminInsightsPage from "./pages/AdminInsightsPage";

beforeEach(() => {
  sessionStorage.clear();
  vi.restoreAllMocks();
});

describe("CivicPulse Admin Operations Pages", () => {
  it("approves pending response plans and announces status via aria-live", async () => {
    globalThis.fetch = vi.fn().mockImplementation((url) => {
      if (url.includes("/decision")) {
        return Promise.resolve({
          ok: true,
          headers: { get: () => "application/json" },
          json: async () => ({
            id: 7,
            incident_code: "INC-1001",
            status: "APPROVED",
          }),
        });
      }
      return Promise.resolve({
        ok: true,
        headers: { get: () => "application/json" },
        json: async () => ({
          pagination: { page: 1, page_size: 12, total: 1, total_pages: 1 },
          items: [
            {
              id: 7,
              incident_id: 1,
              incident_code: "INC-1001",
              plan_version: 1,
              proposed_action: "Authorize Drainage Department plan v1 for INC-1001",
              action_details: { target_sla_hours: 12, steps: ["Proposed field drain inspection"] },
              risk_level: "HIGH",
              status: "PENDING",
            },
          ],
        }),
      });
    });

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AdminApprovalsPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/Authorize Drainage Department plan v1/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Approve Plan/i }));
    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(/INC-1001.*APPROVED/i);
    });
  });

  it("renders agent activity phases and supports phase filtering", async () => {
    globalThis.fetch = vi.fn().mockImplementation((url) => {
      const adaptOnly = url.includes("phase=ADAPT");
      return Promise.resolve({
        ok: true,
        headers: { get: () => "application/json" },
        json: async () => ({
          pagination: { page: 1, page_size: 25, total: 1, total_pages: 1 },
          items: [
            {
              id: adaptOnly ? 2 : 1,
              phase: adaptOnly ? "ADAPT" : "OBSERVE",
              action_name: adaptOnly ? "reassess_and_replan_incident" : "ingest_citizen_report",
              summary: adaptOnly ? "Adaptive reassessment triggered." : "Observed complaint.",
              created_at: "2026-12-09T04:00:00Z",
            },
          ],
        }),
      });
    });

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AdminActivityPage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Observed complaint.")).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/Filter agent activity by phase/i), {
      target: { value: "ADAPT" },
    });

    await waitFor(() => {
      expect(screen.getByText("Adaptive reassessment triggered.")).toBeInTheDocument();
    });
  });

  it("generates on-demand AI insights and displays overview, observations, and focus areas", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      headers: { get: () => "application/json" },
      json: async () => ({
        source: "local_fallback",
        generated_at: "2026-12-09T04:10:00Z",
        cached: false,
        situation_overview: "CivicPulse consolidated 13 reports into 9 active incidents.",
        key_observations: ["Obs 1", "Obs 2", "Obs 3"],
        suggested_focus_areas: ["Focus 1", "Focus 2"],
        notice: "Demo sandbox uses deterministic local analytics insights.",
      }),
    });

    render(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AdminInsightsPage />
      </MemoryRouter>
    );

    fireEvent.click(screen.getByRole("button", { name: /Generate AI Insights/i }));

    await waitFor(() => {
      expect(screen.getByText(/CivicPulse consolidated 13 reports/i)).toBeInTheDocument();
      expect(screen.getByText("Obs 1")).toBeInTheDocument();
      expect(screen.getByText("Focus 2")).toBeInTheDocument();
    });
  });
});
