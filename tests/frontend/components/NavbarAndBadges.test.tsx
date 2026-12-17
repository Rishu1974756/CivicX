import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { Navbar } from "../../../frontend/src/components/Navbar";
import { ProtectedRoute } from "../../../frontend/src/components/ProtectedRoute";
import { IntegrationMethodBadge, SeverityBadge, StatusBadge } from "../../../frontend/src/components/StatusBadge";
import { AuthProvider } from "../../../frontend/src/context/AuthContext";

describe("Frontend Components: Navbar, Badges & ProtectedRoute", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders status, severity, and integration method badges accurately", () => {
    render(
      <div>
        <StatusBadge status="Submitted" />
        <StatusBadge status="Awaiting Citizen Action" />
        <StatusBadge status="Submission Failed" />
        <SeverityBadge severity="critical" />
        <IntegrationMethodBadge method="official_api" />
        <IntegrationMethodBadge method="official_portal_handoff" />
      </div>,
    );

    expect(screen.getByText("Submitted")).toBeInTheDocument();
    expect(screen.getByText("Awaiting Citizen Action")).toBeInTheDocument();
    expect(screen.getByText("Submission Failed")).toBeInTheDocument();
    expect(screen.getByText("CRITICAL")).toBeInTheDocument();
    expect(screen.getByText("Official API")).toBeInTheDocument();
    expect(screen.getByText("Official Portal Handoff")).toBeInTheDocument();
  });

  it("renders guest Navbar links and toggles mobile navigation drawer", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <AuthProvider>
          <Navbar />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(screen.getByRole("link", { name: "Home" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Login" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Get Started" })).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: /Toggle navigation/i });
    await user.click(toggle);
    expect(screen.getByRole("link", { name: "Register" })).toBeInTheDocument();
  });

  it("redirects unauthenticated users from ProtectedRoute to login", async () => {
    render(
      <MemoryRouter initialEntries={["/protected"]}>
        <AuthProvider>
          <Routes>
            <Route
              path="/protected"
              element={
                <ProtectedRoute>
                  <div>Secret Citizen Content</div>
                </ProtectedRoute>
              }
            />
            <Route path="/login" element={<div>Redirected To Login</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Redirected To Login")).toBeInTheDocument();
    expect(screen.queryByText("Secret Citizen Content")).not.toBeInTheDocument();
  });
});
