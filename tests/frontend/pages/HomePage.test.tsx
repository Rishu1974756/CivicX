import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import App from "../../../frontend/src/App";

function mockJson(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function mockCatalogFetch() {
  return vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
    const url = String(input);
    if (url.endsWith("/api/authorities")) {
      return Promise.resolve(
        mockJson({
          authorities: [
            {
              authority_id: "swachhata_mohua",
              authority_name: "Swachhata (MoHUA)",
              level: "national",
              states: ["ALL"],
              cities: ["ALL"],
              supported_sectors: ["garbage", "drainage_sewerage", "public_toilets", "environment"],
              submission_method: "official_api",
              supports_status_retrieval: true,
              official_portal_url: "https://swachh.city/",
              configured: false,
              description: "National Swachh Bharat Mission integration.",
            },
            {
              authority_id: "ap_cdma_puraseva",
              authority_name: "AP CDMA / Puraseva (Andhra Pradesh Municipalities)",
              level: "state",
              states: ["Andhra Pradesh"],
              cities: ["ALL"],
              supported_sectors: ["roads", "water_supply", "street_lighting"],
              submission_method: "official_portal_handoff",
              supports_status_retrieval: false,
              official_portal_url: "https://cdma.ap.gov.in/",
              configured: true,
              description: "State municipal portal handoff.",
            },
          ],
          total: 2,
        }),
      );
    }
    if (url.endsWith("/api/authorities/sectors")) {
      return Promise.resolve(
        mockJson({
          sectors: [
            { id: "drainage_sewerage", label: "Drainage & Sewerage", description: "Open manholes & drains." },
            { id: "roads", label: "Road Damage & Footpaths", description: "Potholes and road damage." },
          ],
        }),
      );
    }
    return Promise.resolve(mockJson({}, 404));
  });
}

describe("CivicX Public Homepage", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders all required sections, interactive ProductDemo controls, and FAQ accordion", async () => {
    mockCatalogFetch();
    const user = userEvent.setup();

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    // Navbar links
    const nav = within(screen.getByRole("navigation", { name: "Homepage sections" }));
    expect(nav.getByRole("link", { name: "Home" })).toHaveAttribute("href", "#hero");
    expect(nav.getByRole("link", { name: "How It Works" })).toHaveAttribute("href", "#how-it-works");
    expect(nav.getByRole("link", { name: "Features" })).toHaveAttribute("href", "#features");
    expect(nav.getByRole("link", { name: "Supported Services" })).toHaveAttribute("href", "#supported-services");
    expect(nav.getByRole("link", { name: "FAQ" })).toHaveAttribute("href", "#faq");
    expect(screen.getByRole("link", { name: "Sign In" })).toHaveAttribute("href", "/login");
    expect(screen.getByRole("link", { name: "Get Started" })).toHaveAttribute("href", "/register");

    // Hero + Smartphone Demo
    expect(screen.getByText("AI-Powered Civic Reporting")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Report a Problem/i })).toHaveAttribute("href", "/register");
    expect(screen.getByRole("link", { name: "See How It Works" })).toHaveAttribute("href", "#how-it-works");
    expect(screen.getByLabelText("Interactive CivicX smartphone demonstration")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Replay demonstration" })).toBeInTheDocument();

    // Advance ProductDemo manually through stages & replay
    await user.click(screen.getByRole("tab", { name: "2. AI Scan" }));
    expect(screen.getByText("AI Vision Classification")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "3. Location" }));
    expect(screen.getByText("GPS Coordinates Locked")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Replay demonstration" }));
    expect(screen.getByText("Step 1: Photo Evidence Ready")).toBeInTheDocument();

    // All required section headings
    expect(
      screen.getByRole("heading", { name: "Reporting a civic problem shouldn't be complicated." }),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "One photo. Four simple steps." })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "One platform. Multiple civic problems." })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Smarter reporting. Less effort." })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Intelligence behind every report." })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Your report. Your control." })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "See a problem? Make it count." })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Get Started with CivicX/i })).toHaveAttribute("href", "/register");

    // Live registry authorities loaded
    expect(await screen.findByText("Swachhata (MoHUA)")).toBeInTheDocument();

    // Interactive FAQ accordion toggles properly
    const emailFaqBtn = screen.getByRole("button", { name: "Can CivicX send complaints through email?" });
    expect(emailFaqBtn).toHaveAttribute("aria-expanded", "false");
    await user.click(emailFaqBtn);
    expect(emailFaqBtn).toHaveAttribute("aria-expanded", "true");
    expect(
      screen.getByText(/sending an email does not necessarily mean an official government complaint/i),
    ).toBeInTheDocument();

    // Footer disclaimer
    expect(
      screen.getByText(/CivicX is an independent civic-tech platform and is not an official government application\./i),
    ).toBeInTheDocument();
  });

  it("navigates cleanly on mobile drawer Toggle navigation and Sign In", async () => {
    mockCatalogFetch();
    const user = userEvent.setup();

    render(
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route path="/*" element={<App />} />
        </Routes>
      </MemoryRouter>,
    );

    const toggle = screen.getByRole("button", { name: "Toggle navigation" });
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByRole("link", { name: "Sign In" }).length).toBeGreaterThanOrEqual(2);
  });
});
