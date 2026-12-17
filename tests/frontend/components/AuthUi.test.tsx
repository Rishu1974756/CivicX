import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "../../../frontend/src/App";
import { GoogleLoginButton } from "../../../frontend/src/components/auth";

function mockJson(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("Authentication UI (Login, Register, Forgot Password, Google OAuth)", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders Login page with civic branding, single Google button, password toggle, and Forgot Password link", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByAltText("CivicX")).toBeInTheDocument();
    expect(screen.queryByText(/One Click Report/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Don't fill a complaint\. Just show the problem\./i)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Welcome Back" })).toBeInTheDocument();
    expect(
      screen.getByText("Sign in to continue reporting and tracking civic issues."),
    ).toBeInTheDocument();

    const passwordInput = screen.getByLabelText("Password") as HTMLInputElement;
    expect(passwordInput.type).toBe("password");
    await user.click(screen.getByRole("button", { name: "Show entry characters" }));
    expect(passwordInput.type).toBe("text");
    await user.click(screen.getByRole("button", { name: "Hide entry characters" }));
    expect(passwordInput.type).toBe("password");

    expect(screen.getByRole("link", { name: "Forgot Password?" })).toHaveAttribute(
      "href",
      "/forgot-password",
    );
    expect(screen.getByRole("button", { name: "Sign In" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue with Google" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Facebook|Apple/i })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Create Account" })).toHaveAttribute("href", "/register");
    expect(document.querySelectorAll('div[aria-hidden="true"] svg').length).toBe(0);
  });

  it("renders Register page with required fields, password strength meter, and match feedback", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/register"]}>
        <App />
      </MemoryRouter>,
    );

    expect(screen.getByRole("heading", { name: "Create Your Account" })).toBeInTheDocument();
    expect(
      screen.getByText("Join us to report public issues and make your community better."),
    ).toBeInTheDocument();

    expect(screen.getByLabelText("Full Name")).toBeInTheDocument();
    expect(screen.getByLabelText("Email Address")).toBeInTheDocument();
    expect(screen.getByLabelText("Mobile Number")).toBeInTheDocument();

    const pwInput = screen.getByLabelText("Password");
    const confirmInput = screen.getByLabelText("Confirm Password");

    await user.type(pwInput, "abc");
    expect(screen.getByText(/Strength: Too short/i)).toBeInTheDocument();

    await user.clear(pwInput);
    await user.type(pwInput, "StrongPass@2026!");
    expect(screen.getByText(/Strength: Strong/i)).toBeInTheDocument();

    await user.type(confirmInput, "StrongPass@2026!");
    expect(screen.getByText("Passwords match")).toBeInTheDocument();

    expect(screen.getByRole("button", { name: "Create Account" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue with Google" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign In" })).toHaveAttribute("href", "/login");
  });

  it("validates email format and mobile format on Login and Register without network calls", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    const user = userEvent.setup();

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );

    await user.type(screen.getByLabelText("Email Address"), "invalid-email");
    await user.type(screen.getByLabelText("Password"), "SomePassword123");
    await user.click(screen.getByRole("button", { name: "Sign In" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/valid email address/i);

    await user.click(screen.getByRole("link", { name: "Create Account" }));
    await user.type(screen.getByLabelText("Full Name"), "Aarav Sharma");
    await user.type(screen.getByLabelText("Email Address"), "aarav@example.com");
    await user.type(screen.getByLabelText("Mobile Number"), "12345");
    await user.type(screen.getByLabelText("Password"), "StrongPass@2026");
    await user.type(screen.getByLabelText("Confirm Password"), "StrongPass@2026");
    await user.click(screen.getByRole("button", { name: "Create Account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(/10-digit Indian mobile number/i);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("prevents duplicate submissions while login request is in flight and shows incorrect credential errors", async () => {
    let resolveFetch!: (val: Response) => void;
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(
      () =>
        new Promise<Response>((resolve) => {
          resolveFetch = resolve;
        }),
    );

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );

    await user.type(screen.getByLabelText("Email Address"), "citizen@example.com");
    await user.type(screen.getByLabelText("Password"), "WrongPass123!");
    const submitBtn = screen.getByRole("button", { name: "Sign In" });

    await user.click(submitBtn);
    await user.click(submitBtn);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: /Signing In/i })).toBeDisabled();

    resolveFetch(mockJson({ message: "Invalid email or password." }, 401));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid email or password.");
  });

  it("displays clear Google OAuth configuration notice when backend returns 503", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJson(
        {
          message:
            "Google Sign-In is not configured on the server yet. Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_REDIRECT_URI in .env.",
        },
        503,
      ),
    );

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole("button", { name: "Continue with Google" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/not configured on the server yet/i);
    expect(localStorage.getItem("ocr_access_token")).toBeNull();
  });

  it("redirects via callback when Google OAuth URL is configured", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      mockJson({
        authorization_url: "https://accounts.google.com/o/oauth2/v2/auth?client_id=abc",
        configured: true,
      }),
    );
    const onError = vi.fn();
    const onRedirect = vi.fn();
    const user = userEvent.setup();

    render(<GoogleLoginButton onError={onError} onRedirect={onRedirect} />);
    await user.click(screen.getByRole("button", { name: "Continue with Google" }));

    await waitFor(() => {
      expect(onRedirect).toHaveBeenCalledWith(
        "https://accounts.google.com/o/oauth2/v2/auth?client_id=abc",
      );
    });
    expect(onError).not.toHaveBeenCalled();
  });

  it("handles Google OAuth callback error state and Forgot Password flow", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      if (String(input).endsWith("/api/auth/forgot-password")) {
        return Promise.resolve(
          mockJson({
            status: "email_delivery_unconfigured",
            message: "Password reset email delivery is not configured on this server yet.",
          }),
        );
      }
      return Promise.resolve(mockJson({}, 404));
    });

    const user = userEvent.setup();
    const { unmount } = render(
      <MemoryRouter initialEntries={["/auth/google/callback?error=access_denied"]}>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(/cancelled before completion/i);
    unmount();

    render(
      <MemoryRouter initialEntries={["/forgot-password"]}>
        <App />
      </MemoryRouter>,
    );
    await user.type(screen.getByLabelText("Email Address"), "citizen@example.com");
    await user.click(screen.getByRole("button", { name: "Request Password Reset" }));
    expect(await screen.findByRole("status")).toHaveTextContent(/not configured on this server yet/i);
  });

  it("handles existing local account Google linking flow with wrong-password guard and dashboard redirect", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.endsWith("/api/auth/google/callback")) {
        return Promise.resolve(
          mockJson({
            status: "requires_account_linking",
            requires_linking: true,
            link_token: "signed-link-token",
            email: "citizen@example.com",
            full_name: "Citizen Local",
            profile_picture: "https://example.invalid/avatar.jpg",
            message:
              "Welcome back! You already have a CivicX account. Securely connect your Google account to continue.",
          }),
        );
      }
      if (url.endsWith("/api/auth/google/link")) {
        const body = JSON.parse(String(init?.body || "{}")) as { link_token?: string; password?: string };
        if (body.password !== "LocalPass@2026") {
          return Promise.resolve(mockJson({ message: "Incorrect CivicX password." }, 401));
        }
        return Promise.resolve(
          mockJson({
            access_token: "linked-jwt-token",
            user: {
              id: "u-local-1",
              email: "citizen@example.com",
              full_name: "Citizen Local",
              mobile_number: "9876543210",
              auth_provider: "local",
              auth_providers: ["local", "google"],
              email_verified: true,
            },
          }),
        );
      }
      if (url.endsWith("/api/auth/me")) {
        return Promise.resolve(
          mockJson({
            user: {
              id: "u-local-1",
              email: "citizen@example.com",
              full_name: "Citizen Local",
              mobile_number: "9876543210",
              auth_provider: "local",
              auth_providers: ["local", "google"],
              email_verified: true,
            },
            login_history: [],
          }),
        );
      }
      if (url.endsWith("/api/complaints")) {
        return Promise.resolve(
          mockJson({
            complaints: [],
            summary: { total: 0, submitted: 0, assigned: 0, resolved: 0, awaiting_action: 0, failed: 0 },
          }),
        );
      }
      return Promise.resolve(mockJson({}, 404));
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/auth/google/callback?code=g-code&state=g-state"]}>
        <App />
      </MemoryRouter>,
    );

    expect(
      await screen.findByText(/Welcome back! You already have a CivicX account\. Securely connect your Google account to continue\./i),
    ).toBeInTheDocument();
    expect(localStorage.getItem("ocr_access_token")).toBeNull();

    // Incorrect password keeps account unlinked and displays alert
    await user.type(screen.getByLabelText(/CivicX Account Password/i), "WrongPass!");
    await user.click(screen.getByRole("button", { name: /Verify & Connect Google/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Incorrect CivicX password/i);
    expect(localStorage.getItem("ocr_access_token")).toBeNull();

    // Valid password connects Google account and redirects cleanly to Citizen Dashboard
    await user.clear(screen.getByLabelText(/CivicX Account Password/i));
    await user.type(screen.getByLabelText(/CivicX Account Password/i), "LocalPass@2026");
    await user.click(screen.getByRole("button", { name: /Verify & Connect Google/i }));

    expect(await screen.findByText(/Good (morning|afternoon|evening), Citizen/i)).toBeInTheDocument();
    expect(localStorage.getItem("ocr_access_token")).toBe("linked-jwt-token");
  });
});
