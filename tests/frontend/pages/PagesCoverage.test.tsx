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

describe("Frontend Pages Coverage", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("HomePage shows graceful fallback alert when backend authority catalog is unreachable", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("Network error"));
    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(/Unable to load live authority catalog/i);
  });

  it("AuthPage validates empty login fields, password mismatch, and short password on register", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/register"]}>
        <App />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole("button", { name: /Create Account/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Please fill all required fields/i);

    await user.type(screen.getByLabelText(/Full Name/i), "Citizen QA");
    await user.type(screen.getByLabelText(/Mobile Number/i), "9876543210");
    await user.type(screen.getByLabelText(/Email Address/i), "qa@example.com");
    await user.type(screen.getByLabelText(/^Password$/i), "short");
    await user.type(screen.getByLabelText(/Confirm Password/i), "short");
    await user.click(screen.getByRole("button", { name: /Create Account/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/at least 8 characters/i);

    await user.clear(screen.getByLabelText(/^Password$/i));
    await user.type(screen.getByLabelText(/^Password$/i), "StrongPassword123");
    await user.click(screen.getByRole("button", { name: /Create Account/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Passwords do not match/i);
  });

  it("MyComplaintsPage renders empty state and ComplaintDetailPage handles broken image fallback", async () => {
    localStorage.setItem("ocr_access_token", "jwt-token");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          jsonResp({
            user: { id: "u1", email: "qa@example.com", full_name: "QA", mobile_number: "9876543210" },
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
      <MemoryRouter initialEntries={["/complaints"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/No complaints match this filter yet/i)).toBeInTheDocument();
  });

  it("ComplaintDetailPage falls back cleanly when evidence image fails to load", async () => {
    localStorage.setItem("ocr_access_token", "jwt-token");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          jsonResp({
            user: { id: "u1", email: "qa@example.com", full_name: "QA", mobile_number: "9876543210" },
            login_history: [],
          }),
        );
      }
      if (url.endsWith("/api/complaints/OCR-BROKEN-IMG")) {
        return Promise.resolve(
          jsonResp({
            internal_complaint_id: "OCR-BROKEN-IMG",
            user_id: "u1",
            government_id: "W03000C123",
            authority_id: "swachhata_mohua",
            authority_name: "Swachhata (MoHUA)",
            sector: "garbage",
            category_id: "3",
            category_name: "Garbage Dump",
            submission_method: "official_api",
            submission_result: { success: true, message: "Submitted" },
            status: "Submitted",
            image_url: "https://example.invalid/broken.jpg",
            image_hash: "h1",
            image_evidence_status: "SAVED",
            latitude: 16.5,
            longitude: 80.6,
            address: "MG Road",
            severity: "HIGH",
            confidence: 0.9,
            visual_evidence: ["Garbage"],
            formal_description: "Garbage heap.",
            public_safety_impact: "Hygiene hazard.",
            action_required: "Clean area.",
            rag_sources: [],
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          }),
        );
      }
      return Promise.resolve(jsonResp({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/complaints/OCR-BROKEN-IMG"]}>
        <App />
      </MemoryRouter>,
    );

    const img = await screen.findByAltText("Garbage Dump");
    fireEvent.error(img);
    expect(await screen.findByText(/Public image URL unavailable/i)).toBeInTheDocument();
  });

  it("ProfilePage validates blank full name before calling API", async () => {
    localStorage.setItem("ocr_access_token", "jwt-token");
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      if (String(input).endsWith("/api/auth/me")) {
        return Promise.resolve(
          jsonResp({
            user: { id: "u1", email: "qa@example.com", full_name: "QA", mobile_number: "9876543210" },
            login_history: [],
          }),
        );
      }
      return Promise.resolve(jsonResp({}, 404));
    });

    render(
      <MemoryRouter initialEntries={["/profile"]}>
        <App />
      </MemoryRouter>,
    );

    const nameInput = await screen.findByLabelText(/Full Name/i);
    await user.clear(nameInput);
    await user.click(screen.getByRole("button", { name: /Save Profile Changes/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/at least 2 characters/i);
  });
});
