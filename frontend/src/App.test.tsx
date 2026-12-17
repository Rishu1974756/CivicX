import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "./App";

function mockJsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("CivicX Citizen Frontend", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    if (!URL.createObjectURL) {
      URL.createObjectURL = vi.fn(() => "blob:preview");
    } else {
      vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:preview");
    }
    URL.revokeObjectURL = vi.fn();
  });

  it("renders home page with authority catalog and canonical sectors", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/authorities")) {
        return Promise.resolve(
          mockJsonResponse({
            authorities: [
              {
                authority_id: "swachhata_mohua",
                authority_name: "Swachhata (MoHUA)",
                level: "national",
                states: ["ALL"],
                cities: ["ALL"],
                supported_sectors: ["garbage", "drainage_sewerage"],
                submission_method: "official_api",
                supports_status_retrieval: true,
                official_portal_url: "https://swachh.city/",
                configured: false,
                description: "National Swachh Bharat Mission grievance integration.",
              },
            ],
            total: 1,
          }),
        );
      }
      if (url.endsWith("/api/authorities/sectors")) {
        return Promise.resolve(
          mockJsonResponse({
            sectors: [{ id: "drainage_sewerage", label: "Drainage & Sewerage", description: "Open manholes & drains." }],
          }),
        );
      }
      return Promise.resolve(mockJsonResponse({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByText(/Don't fill a complaint\./i)).toBeInTheDocument();
    expect(await screen.findByText("Swachhata (MoHUA)")).toBeInTheDocument();
    expect(screen.getByText("Drainage & Sewerage")).toBeInTheDocument();
  });

  it("completes login, GPS + photo analysis, authority switch, portal handoff, and tracking sync", async () => {
    const mockGeolocation = {
      getCurrentPosition: vi.fn((success) =>
        success({
          coords: { latitude: 16.501066, longitude: 80.672676, accuracy: 22.5 },
        }),
      ),
    };
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: mockGeolocation,
    });

    const user = userEvent.setup();

    const baseDraft = {
      analysis_id: "ANL-TEST1234",
      user_id: "u1",
      image_hash: "abc123",
      image_mime_type: "image/jpeg",
      sector: "drainage_sewerage",
      sector_label: "Drainage & Sewerage",
      issue_type: "open_manhole_or_drain",
      issue_label: "Open Manholes or Drains",
      severity: "CRITICAL" as const,
      confidence: 0.97,
      visual_evidence: ["Open manhole pit", "Displaced metal cover"],
      authority_id: "swachhata_mohua",
      authority_name: "Swachhata (MoHUA)",
      integration_method: "official_api",
      authority_portal_url: "https://swachh.city/",
      authority_configured: true,
      category_id: "10",
      category_name: "Open Manholes or Drains",
      eligible_authorities: [
        {
          authority_id: "swachhata_mohua",
          authority_name: "Swachhata (MoHUA)",
          level: "national",
          submission_method: "official_api",
          supports_status_retrieval: true,
          configured: true,
          category_id: "10",
          category_name: "Open Manholes or Drains",
          sector: "drainage_sewerage",
          official_portal_url: "https://swachh.city/",
          official_documentation_ref: "Swachhata PDF",
          required_fields: [],
          score: 120,
          match_reason: "Official API",
        },
        {
          authority_id: "ap_cdma_puraseva",
          authority_name: "AP CDMA / Puraseva (Andhra Pradesh Municipalities)",
          level: "state",
          submission_method: "official_portal_handoff",
          supports_status_retrieval: false,
          configured: true,
          category_id: "AP_SAN_DRAIN_01",
          category_name: "Open Manhole / Storm Water Drain",
          sector: "drainage_sewerage",
          official_portal_url: "https://cdma.ap.gov.in/",
          official_documentation_ref: "AP CDMA Guide",
          required_fields: [],
          score: 90,
          match_reason: "State coverage",
        },
      ],
      location: {
        latitude: 16.501066,
        longitude: 80.672676,
        gps_accuracy: 22.5,
        formatted_address: "MG Road, Vijayawada, Andhra Pradesh",
        city: "Vijayawada",
        state: "Andhra Pradesh",
      },
      formal_description: "Open manhole on MG Road requiring immediate cover.",
      public_safety_impact: "High fall hazard for pedestrians.",
      action_required: "Barricade and restore cover.",
      suggested_landmark: "MG Road Junction",
      rag_sources: [
        {
          authority_id: "swachhata_mohua",
          source_name: "Integrate_With_Swachhata_App_V2.2.pdf",
          document_type: "official_api_pdf",
          page: 2,
          snippet: "Category 10: Open Manholes or Drains",
          score: 0.9,
        },
      ],
      rag_status: "retrieved",
      status: "Prepared",
      created_at: new Date().toISOString(),
    };

    const reselectedDraft = {
      ...baseDraft,
      authority_id: "ap_cdma_puraseva",
      authority_name: "AP CDMA / Puraseva (Andhra Pradesh Municipalities)",
      integration_method: "official_portal_handoff",
      authority_portal_url: "https://cdma.ap.gov.in/",
      category_id: "AP_SAN_DRAIN_01",
      category_name: "Open Manhole / Storm Water Drain",
    };

    const createdComplaint = {
      internal_complaint_id: "OCR-20261211-12345678",
      user_id: "u1",
      government_id: null,
      authority_id: "ap_cdma_puraseva",
      authority_name: "AP CDMA / Puraseva (Andhra Pradesh Municipalities)",
      sector: "drainage_sewerage",
      category_id: "AP_SAN_DRAIN_01",
      category_name: "Open Manhole / Storm Water Drain",
      submission_method: "official_portal_handoff",
      submission_result: {
        success: true,
        message: "Prepared official portal handoff package for AP CDMA.",
      },
      authority_portal_url: "https://cdma.ap.gov.in/",
      handoff_instructions: "Open https://cdma.ap.gov.in/ and paste the prepared summary.",
      status: "Awaiting Citizen Action",
      government_status: "Awaiting manual portal submission by citizen",
      image_url: "https://res.cloudinary.com/demo/manhole.jpg",
      image_hash: "abc123",
      image_evidence_status: "SAVED",
      latitude: 16.501066,
      longitude: 80.672676,
      gps_accuracy: 22.5,
      address: "MG Road, Vijayawada, Andhra Pradesh",
      severity: "CRITICAL",
      confidence: 0.97,
      visual_evidence: ["Open manhole pit"],
      formal_description: "Open manhole on MG Road requiring immediate cover.",
      public_safety_impact: "High fall hazard for pedestrians.",
      action_required: "Barricade and restore cover.",
      rag_sources: baseDraft.rag_sources,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.endsWith("/api/auth/login")) {
        return Promise.resolve(
          mockJsonResponse({
            access_token: "fake-jwt",
            user: { id: "u1", email: "citizen@example.com", full_name: "Rishu", mobile_number: "9876543210" },
          }),
        );
      }
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          mockJsonResponse({
            user: { id: "u1", email: "citizen@example.com", full_name: "Rishu", mobile_number: "9876543210" },
            login_history: [{ login_time: new Date().toISOString(), ip_address: "127.0.0.1" }],
          }),
        );
      }
      if (url.endsWith("/api/complaints/analyze")) {
        return Promise.resolve(mockJsonResponse(baseDraft));
      }
      if (url.endsWith(`/api/complaints/drafts/${baseDraft.analysis_id}/reselect-authority`)) {
        return Promise.resolve(mockJsonResponse(reselectedDraft));
      }
      if (url.endsWith("/api/complaints/confirm")) {
        return Promise.resolve(mockJsonResponse(createdComplaint, 201));
      }
      if (url.endsWith(`/api/complaints/${createdComplaint.internal_complaint_id}`) && (!init?.method || init.method === "GET")) {
        return Promise.resolve(mockJsonResponse(createdComplaint));
      }
      if (url.endsWith(`/api/tracking/${createdComplaint.internal_complaint_id}/sync`)) {
        return Promise.resolve(
          mockJsonResponse({
            internal_complaint_id: createdComplaint.internal_complaint_id,
            government_id: null,
            authority_id: "ap_cdma_puraseva",
            authority_name: createdComplaint.authority_name,
            status: "Awaiting Citizen Action",
            government_status: "Awaiting manual portal submission by citizen",
            supports_status_retrieval: false,
            sync_message: "Portal handoff authority does not provide API status sync.",
            last_status_sync_at: new Date().toISOString(),
          }),
        );
      }
      return Promise.resolve(mockJsonResponse({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );

    await user.type(screen.getByLabelText(/Email Address/i), "citizen@example.com");
    await user.type(screen.getByLabelText(/Password/i), "StrongPassword123!");
    await user.click(screen.getByRole("button", { name: /Sign In/i }));

    expect(await screen.findByText(/Good (morning|afternoon|evening), Rishu/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Report an Issue/i }));

    expect(await screen.findByText(/Report a Civic Problem/i)).toBeInTheDocument();
    expect(screen.getByText("16.501066")).toBeInTheDocument();

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    const testFile = new File(["dummy-jpeg"], "issue.jpg", { type: "image/jpeg" });
    await user.upload(fileInput, testFile);

    await user.click(screen.getByRole("button", { name: /Analyze Civic Issue/i }));
    expect(await screen.findByText("Resolved Target Authority")).toBeInTheDocument();
    expect(screen.getByText(/Integrate_With_Swachhata_App_V2\.2\.pdf/i)).toBeInTheDocument();

    // Switch eligible authority to AP CDMA portal handoff
    await user.click(screen.getByRole("button", { name: /AP CDMA \/ Puraseva/i }));
    expect(await screen.findByText("AP_SAN_DRAIN_01")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Yes — Confirm & Submit/i }));
    expect(await screen.findByText("Official Portal Handoff Required")).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: /View Tracking & Details/i }));
    expect(await screen.findByRole("button", { name: /Sync Government Status/i })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Sync Government Status/i }));
    await waitFor(() => {
      expect(screen.getByText(/does not provide API status sync/i)).toBeInTheDocument();
    });
  }, 15000);

  it("renders My Complaints filtering and Profile updates", async () => {
    localStorage.setItem("ocr_access_token", "fake-jwt");
    const user = userEvent.setup();

    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          mockJsonResponse({
            user: { id: "u1", email: "citizen@example.com", full_name: "Rishu", mobile_number: "9876543210" },
            login_history: [{ id: "lh1", login_time: new Date().toISOString(), ip_address: "127.0.0.1" }],
          }),
        );
      }
      if (url.endsWith("/api/complaints")) {
        return Promise.resolve(
          mockJsonResponse({
            complaints: [
              {
                internal_complaint_id: "OCR-1",
                user_id: "u1",
                government_id: "W03000C1",
                authority_id: "swachhata_mohua",
                authority_name: "Swachhata (MoHUA)",
                sector: "garbage",
                category_id: "3",
                category_name: "Garbage Dump",
                submission_method: "official_api",
                submission_result: { success: true, message: "Submitted" },
                status: "Submitted",
                image_hash: "h1",
                image_evidence_status: "SAVED",
                latitude: 16.5,
                longitude: 80.6,
                address: "Patamata",
                severity: "HIGH",
                confidence: 0.9,
                visual_evidence: ["Garbage"],
                formal_description: "Garbage dump along street.",
                public_safety_impact: "Hygiene hazard.",
                action_required: "Clear garbage.",
                rag_sources: [],
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
            summary: { total: 1, submitted: 1, assigned: 0, resolved: 0, awaiting_action: 0, failed: 0 },
          }),
        );
      }
      if (url.endsWith("/api/auth/profile") && init?.method === "PUT") {
        return Promise.resolve(
          mockJsonResponse({
            id: "u1",
            email: "citizen@example.com",
            full_name: "Rishu Updated",
            mobile_number: "9123456789",
          }),
        );
      }
      return Promise.resolve(mockJsonResponse({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/complaints"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("link", { name: "Garbage Dump" })).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /^Profile$/i }));

    expect(await screen.findByText("Profile & Account Settings")).toBeInTheDocument();
    expect(screen.getByText(/IP: 127\.0\.0\.1/i)).toBeInTheDocument();

    const nameField = screen.getByLabelText(/Full Name/i);
    await user.clear(nameField);
    await user.type(nameField, "Rishu Updated");
    await user.click(screen.getByRole("button", { name: /Save Profile Changes/i }));

    expect(await screen.findByText("Profile updated successfully.")).toBeInTheDocument();
  });
});
