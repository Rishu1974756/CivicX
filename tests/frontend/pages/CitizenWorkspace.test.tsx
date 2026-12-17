import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../../../frontend/src/App";

function jsonResp(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function mockMatchMedia(desktop: boolean) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: query.includes("768px") ? desktop : false,
      media: query,
      onchange: null,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

describe("CivicX Authenticated Citizen Workspace", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    mockMatchMedia(true);
  });

  it("renders Citizen Dashboard with honest stats (excluding email dispatch from official registration) and empty state", async () => {
    localStorage.setItem("ocr_access_token", "jwt-token");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          jsonResp({
            user: {
              id: "u-g1",
              email: "googleuser@example.com",
              full_name: "Ananya Rao",
              mobile_number: "",
              auth_provider: "google",
              email_verified: true,
              profile_picture: "https://example.invalid/avatar.png",
            },
            login_history: [],
          }),
        );
      }
      if (url.endsWith("/api/complaints")) {
        return Promise.resolve(
          jsonResp({
            complaints: [
              {
                internal_complaint_id: "OCR-EMAIL-1",
                reference_number: "CIVICX-EMAIL-1",
                user_id: "u-g1",
                government_id: null,
                authority_id: "email_body",
                authority_name: "Municipal Email Grievance",
                sector: "water_supply",
                category_id: "WTR-1",
                category_name: "Water Pipeline Leak",
                submission_method: "official_email",
                submission_result: { success: true, message: "Dispatched via email" },
                status: "Submitted",
                image_hash: "h1",
                image_evidence_status: "SAVED",
                latitude: 16.5,
                longitude: 80.6,
                address: "Benz Circle",
                severity: "MEDIUM",
                confidence: 0.88,
                visual_evidence: ["Water leak"],
                formal_description: "Water pipe leaking",
                public_safety_impact: "Wastage",
                action_required: "Repair pipe",
                rag_sources: [],
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
              {
                internal_complaint_id: "OCR-RES-1",
                reference_number: "CIVICX-RES-1",
                user_id: "u-g1",
                government_id: "SW-9911",
                authority_id: "swachhata_mohua",
                authority_name: "Swachhata (MoHUA)",
                sector: "garbage",
                category_id: "3",
                category_name: "Garbage Dump",
                submission_method: "official_api",
                submission_result: { success: true, message: "Submitted" },
                status: "Government Resolved",
                image_hash: "h2",
                image_evidence_status: "SAVED",
                latitude: 16.5,
                longitude: 80.6,
                address: "MG Road",
                severity: "HIGH",
                confidence: 0.94,
                visual_evidence: ["Garbage"],
                formal_description: "Cleared garbage",
                public_safety_impact: "Hygiene",
                action_required: "Clear",
                rag_sources: [],
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
            summary: { total: 2, submitted: 1, assigned: 0, resolved: 1, awaiting_action: 0, failed: 0 },
          }),
        );
      }
      return Promise.resolve(jsonResp({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Good (morning|afternoon|evening), Ananya/i)).toBeInTheDocument();
    expect(screen.getByText(/doesn't have a mobile number yet/i)).toBeInTheDocument();
    expect(await screen.findByText(/Includes 1 sent via official email/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Report an Issue/i })).toBeInTheDocument();
    expect(screen.getByText("Water Pipeline Leak")).toBeInTheDocument();
    expect(screen.getByText("Garbage Dump")).toBeInTheDocument();
  });

  it("renders Supported Services with state/city filtering and Help & Support page", async () => {
    localStorage.setItem("ocr_access_token", "jwt-token");
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          jsonResp({
            user: { id: "u1", email: "c@example.com", full_name: "Rishu", mobile_number: "9876543210" },
            login_history: [],
          }),
        );
      }
      if (url.endsWith("/api/authorities")) {
        return Promise.resolve(
          jsonResp({
            authorities: [
              {
                authority_id: "ap_cdma_puraseva",
                authority_name: "AP CDMA / Puraseva",
                level: "state",
                states: ["IN-AP", "Andhra Pradesh"],
                cities: ["Vijayawada"],
                supported_sectors: ["roads"],
                submission_method: "official_portal_handoff",
                supports_status_retrieval: false,
                official_portal_url: "https://cdma.ap.gov.in/",
                configured: true,
                description: "Andhra Pradesh municipal grievance portal.",
              },
            ],
            total: 1,
          }),
        );
      }
      if (url.endsWith("/api/authorities/sectors")) {
        return Promise.resolve(
          jsonResp({
            sectors: [{ id: "roads", label: "Road Damage & Footpaths", description: "Potholes and cracks." }],
          }),
        );
      }
      if (url.endsWith("/api/authorities/states")) {
        return Promise.resolve(jsonResp({ states: [{ id: "IN-AP", name: "Andhra Pradesh" }], total: 1 }));
      }
      if (url.includes("/api/authorities/cities")) {
        return Promise.resolve(jsonResp({ cities: [{ id: "vja", name: "Vijayawada", state_id: "IN-AP" }], total: 1 }));
      }
      if (url.endsWith("/api/integrations")) {
        return Promise.resolve(
          jsonResp({
            integrations: [
              {
                id: "ap_cdma_puraseva",
                name: "AP CDMA / Puraseva",
                adapter_key: "ap_cdma_puraseva",
                submission_method: "official_portal_handoff",
                supports_image: true,
                supports_gps: true,
                supports_tracking: false,
                access_status: "portal_only",
                enabled: true,
                portal_url: "https://cdma.ap.gov.in/",
                documentation_ref: "AP CDMA",
              },
            ],
            total: 1,
          }),
        );
      }
      return Promise.resolve(jsonResp({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/services"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByText("AP CDMA / Puraseva", {}, { timeout: 5000 })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Road Damage & Footpaths/i })).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Filter by state"), "IN-AP");
    expect(await screen.findByRole("option", { name: "Vijayawada" })).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: /Help & Support/i }));
    expect(await screen.findByText(/Help & Citizen Guide/i)).toBeInTheDocument();
    expect(screen.getByText(/independent civic-tech tool/i)).toBeInTheDocument();
  });

  it("renders native mobile bottom navigation and offline banner cleanly on mobile viewports", async () => {
    mockMatchMedia(false);
    localStorage.setItem("ocr_access_token", "jwt-token");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          jsonResp({
            user: { id: "u1", email: "c@example.com", full_name: "Rishu", mobile_number: "9876543210" },
            login_history: [],
          }),
        );
      }
      if (url.endsWith("/api/complaints")) {
        return Promise.resolve(
          jsonResp({
            complaints: [],
            summary: { total: 0, submitted: 0, assigned: 0, resolved: 0, awaiting_action: 0, failed: 0 },
          }),
        );
      }
      return Promise.resolve(jsonResp({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <App />
      </MemoryRouter>,
    );

    const mobileNav = await screen.findByRole("navigation", { name: "Mobile Navigation" });
    expect(mobileNav).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Home" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Complaints" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Report" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Services" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Profile" })).toBeInTheDocument();
    expect(await screen.findByText(/You haven't reported any issues yet/i)).toBeInTheDocument();

    fireEvent(window, new Event("offline"));
    expect(await screen.findByText(/You appear to be offline/i)).toBeInTheDocument();
    fireEvent(window, new Event("online"));
    expect(screen.queryByText(/You appear to be offline/i)).not.toBeInTheDocument();
  });
});
