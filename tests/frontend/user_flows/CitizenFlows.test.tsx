import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../../../frontend/src/App";

function jsonResp(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Frontend Citizen User Flows", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    URL.createObjectURL = vi.fn(() => "blob:preview-url");
    URL.revokeObjectURL = vi.fn();
  });

  it("handles GPS permission denied via manual fallback and tests No discard confirmation option", async () => {
    localStorage.setItem("ocr_access_token", "jwt-token");
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: vi.fn((_, err) => err({ message: "User denied Geolocation" })),
      },
    });

    const user = userEvent.setup();
    const draft = {
      analysis_id: "ANL-NO-OPTION",
      user_id: "u1",
      image_hash: "hash1",
      image_mime_type: "image/jpeg",
      sector: "roads",
      sector_label: "Road Damage & Footpaths",
      issue_type: "road_pothole_damage",
      issue_label: "Potholes or Road Surface Damage",
      severity: "HIGH" as const,
      confidence: 0.9,
      visual_evidence: ["Deep pothole"],
      authority_id: "ap_cdma_puraseva",
      authority_name: "AP CDMA / Puraseva",
      integration_method: "official_portal_handoff",
      authority_portal_url: "https://cdma.ap.gov.in/",
      authority_configured: true,
      category_id: "AP_ENG_ROAD_01",
      category_name: "Roads & Potholes Repair",
      eligible_authorities: [],
      location: {
        latitude: 16.501,
        longitude: 80.672,
        gps_accuracy: null,
        formatted_address: "MG Road, Vijayawada, Andhra Pradesh",
      },
      formal_description: "Deep pothole on MG Road.",
      public_safety_impact: "Motorist hazard.",
      action_required: "Repair asphalt.",
      suggested_landmark: "MG Road",
      rag_sources: [],
      rag_status: "retrieved",
      status: "Prepared",
      created_at: new Date().toISOString(),
    };

    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          jsonResp({
            user: { id: "u1", email: "c@example.com", full_name: "Citizen", mobile_number: "9876543210" },
            login_history: [],
          }),
        );
      }
      if (url.endsWith("/api/complaints/analyze")) {
        return Promise.resolve(jsonResp(draft));
      }
      if (url.endsWith(`/api/complaints/drafts/${draft.analysis_id}`) && init?.method === "DELETE") {
        return Promise.resolve(jsonResp({ discarded: true }));
      }
      return Promise.resolve(jsonResp({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/report"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/User denied Geolocation/i, {}, { timeout: 5000 })).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Latitude/i), "16.501");
    await user.type(screen.getByLabelText(/Longitude/i), "80.672");

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    await user.upload(fileInput, new File(["img"], "pothole.jpg", { type: "image/jpeg" }));
    await user.click(screen.getByRole("button", { name: /Analyze Civic Issue/i }));

    expect(await screen.findByText("Generated Formal Complaint")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /No — Retake \/ Discard/i }));

    expect(await screen.findByText(/Capture or Upload Photo Evidence/i)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining(`/api/complaints/drafts/${draft.analysis_id}`),
      expect.objectContaining({ method: "DELETE" }),
    );
  });

  it("handles denied webcam camera permission gracefully without crashing", async () => {
    localStorage.setItem("ocr_access_token", "jwt-token");
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: vi.fn((ok) => ok({ coords: { latitude: 16.501, longitude: 80.672, accuracy: 12 } })),
      },
    });
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: vi.fn().mockRejectedValue(new DOMException("Permission denied", "NotAllowedError")),
      },
    });

    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      if (String(input).endsWith("/api/auth/me")) {
        return Promise.resolve(
          jsonResp({
            user: { id: "u1", email: "c@example.com", full_name: "Citizen", mobile_number: "9876543210" },
            login_history: [],
          }),
        );
      }
      return Promise.resolve(jsonResp({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/report"]}>
        <App />
      </MemoryRouter>,
    );

    await screen.findByRole("button", { name: /Open Webcam/i });
    await user.click(screen.getByRole("button", { name: /Open Webcam/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Could not access device camera/i);
  });
});
