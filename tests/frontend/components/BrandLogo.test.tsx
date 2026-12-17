import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../../../frontend/src/App";
import { AppErrorBoundary } from "../../../frontend/src/components/AppErrorBoundary";
import { BrandLogo } from "../../../frontend/src/components/BrandLogo";
import { Footer } from "../../../frontend/src/components/Footer";
import { BRAND_CONFIG, formatPageTitle } from "../../../frontend/src/config/branding";

describe("CivicX Branding & BrandLogo System", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("centralizes CivicX branding config and document title formatting", () => {
    expect(BRAND_CONFIG.name).toBe("CivicX");
    expect(BRAND_CONFIG.tagline).toBe("Don't fill a complaint. Just show the problem.");
    expect(BRAND_CONFIG.logoSrc).toBeTruthy();
    expect(BRAND_CONFIG.compactLogoSrc).toBeTruthy();
    expect(BRAND_CONFIG.iconSrc).toBeTruthy();

    expect(formatPageTitle()).toBe("CivicX — Don't fill a complaint. Just show the problem.");
    expect(formatPageTitle("Sign In")).toBe("Sign In | CivicX");
  });

  it("renders BrandLogo across sizes and surfaces while preserving aspect ratio", () => {
    const { rerender } = render(<BrandLogo size="mobile" />);
    const mobileLogo = screen.getByAltText("CivicX");
    expect(mobileLogo.className).toContain("h-8");
    expect(mobileLogo.className).toContain("w-auto");
    expect(mobileLogo.className).toContain("object-contain");

    rerender(<BrandLogo size="nav" />);
    expect(screen.getByAltText("CivicX").className).toContain("h-8 sm:h-9");

    rerender(<BrandLogo size="auth" showTagline />);
    expect(screen.getByAltText("CivicX").className).toContain("h-11 sm:h-12");
    expect(screen.getByText(BRAND_CONFIG.tagline)).toBeInTheDocument();

    rerender(<BrandLogo size="nav" surface="dark" />);
    const darkWrapper = screen.getByAltText("CivicX").parentElement;
    expect(darkWrapper?.className).toContain("bg-white/95");
  });

  it("renders Footer with CivicX logo, subtitle, and copyright without duplicate CivicX heading", () => {
    render(<Footer />);
    expect(screen.getByAltText("CivicX")).toBeInTheDocument();
    expect(screen.getByText(BRAND_CONFIG.subtitle)).toBeInTheDocument();
    expect(screen.getByText(/CivicX • Verified Civic Grievance Routing/i)).toBeInTheDocument();
  });

  it("updates document.title cleanly across CivicX routes", () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );
    expect(document.title).toBe("Sign In | CivicX");
    unmount();

    const { unmount: unmountReg } = render(
      <MemoryRouter initialEntries={["/register"]}>
        <App />
      </MemoryRouter>,
    );
    expect(document.title).toBe("Create Account | CivicX");
    unmountReg();

    render(
      <MemoryRouter initialEntries={["/forgot-password"]}>
        <App />
      </MemoryRouter>,
    );
    expect(document.title).toBe("Forgot Password | CivicX");
  });

  it("renders branded CivicX error boundary fallback when a child crashes", () => {
    const spy = vi.spyOn(console, "error").mockImplementation(() => {});
    const BrokenChild = () => {
      throw new Error("Simulated render crash");
    };

    render(
      <AppErrorBoundary>
        <BrokenChild />
      </AppErrorBoundary>,
    );

    expect(screen.getByAltText("CivicX")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Something went wrong" })).toBeInTheDocument();
    expect(screen.getByText(/CivicX encountered an unexpected display error/i)).toBeInTheDocument();
    spy.mockRestore();
  });
});
