from tests.e2e.conftest import open_tracked_page


def test_signup_validation_login_and_logout_protection(e2e_servers, chrome_browser):
    base_url = e2e_servers["base_url"]
    with open_tracked_page(chrome_browser, base_url) as (page, page_errors, console_errors):
        # 1. Protected pages redirect to /login when unauthenticated
        for protected_path in ["/dashboard", "/report", "/complaints", "/services", "/help", "/profile"]:
            page.goto(f"{base_url}{protected_path}", wait_until="domcontentloaded")
            page.wait_for_url(f"{base_url}/login")

        # 2. Switch to Register & test client-side error handling
        page.goto(f"{base_url}/register", wait_until="domcontentloaded")
        page.get_by_role("button", name="Create Account").wait_for(state="visible", timeout=10000)
        page.get_by_role("button", name="Create Account").click()
        assert "Please fill all required fields" in page.get_by_role("alert").inner_text()

        # 3. Register new citizen account
        email = "e2e_citizen@example.com"
        page.get_by_label("Full Name").fill("E2E Citizen")
        page.get_by_label("Mobile Number").fill("9876543210")
        page.get_by_label("Email Address").fill(email)
        page.get_by_label("Password", exact=True).fill("CitizenE2E@2026")
        page.get_by_label("Confirm Password").fill("CitizenE2E@2026")
        page.get_by_role("button", name="Create Account").click()

        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)
        assert page.get_by_role("heading", name="See a problem around you?").is_visible()

        # 4. Logout clears session and restores protected redirect
        page.get_by_role("button", name="Logout").click()
        page.wait_for_url(f"{base_url}/")

        page.goto(f"{base_url}/complaints", wait_until="networkidle")
        page.wait_for_url(f"{base_url}/login")

        # 5. Wrong password displays safe error alert
        page.get_by_label("Email Address").fill(email)
        page.get_by_label("Password").fill("WrongPass@123")
        page.get_by_role("button", name="Sign In").click()
        assert "Invalid email or password" in page.get_by_role("alert").inner_text()

        # 6. Valid login succeeds and returns user to intended /complaints page
        page.get_by_label("Password").fill("CitizenE2E@2026")
        page.get_by_role("button", name="Sign In").click()
        page.wait_for_url(f"{base_url}/complaints", timeout=10000)

        assert page_errors == []
        assert console_errors == []


def test_auth_ui_google_unconfigured_password_toggle_and_forgot_password_e2e(e2e_servers, chrome_browser):
    base_url = e2e_servers["base_url"]
    with open_tracked_page(chrome_browser, base_url) as (page, page_errors, console_errors):
        page.goto(f"{base_url}/login", wait_until="networkidle")
        assert page.get_by_role("heading", name="Welcome Back").is_visible()
        # Login card fits cleanly in standard desktop viewport with Back to Home unclipped and zero cartoon SVGs
        back_link = page.get_by_role("link", name="Back to Home")
        assert back_link.is_visible()
        back_box = back_link.bounding_box()
        assert back_box is not None and back_box["y"] >= 0
        assert page.evaluate("() => document.querySelectorAll('div[aria-hidden=\"true\"] svg').length") == 0
        assert page.evaluate("() => document.documentElement.scrollHeight <= document.documentElement.clientHeight") is True

        assert page.get_by_role("button", name="Continue with Google").is_visible()
        assert page.get_by_role("button", name="Continue with Facebook").count() == 0
        assert page.get_by_role("button", name="Continue with Apple").count() == 0

        # Show / hide password toggle
        pw_box = page.get_by_label("Password", exact=True)
        assert pw_box.get_attribute("type") == "password"
        page.get_by_role("button", name="Show entry characters").click()
        assert pw_box.get_attribute("type") == "text"
        page.get_by_role("button", name="Hide entry characters").click()
        assert pw_box.get_attribute("type") == "password"

        # Google OAuth unconfigured shows clear configuration alert without fake login
        page.get_by_role("button", name="Continue with Google").click()
        assert "not configured" in page.get_by_role("alert").inner_text().lower()
        assert page.url.endswith("/login")

        # Forgot password flow
        page.get_by_role("link", name="Forgot Password?").click()
        page.wait_for_url(f"{base_url}/forgot-password")
        page.get_by_label("Email Address").fill("citizen@example.com")
        page.get_by_role("button", name="Request Password Reset").click()
        assert "not configured" in page.get_by_role("status").inner_text().lower()

        assert page_errors == []
        assert console_errors == []


def test_google_account_linking_existing_local_user_e2e(e2e_servers, chrome_browser):
    import json
    from app.core.config import Settings
    from app.core.security import create_google_link_token

    base_url = e2e_servers["base_url"]
    test_settings = Settings(JWT_SECRET_KEY="e2e-test-secret-key-with-at-least-32-chars")
    email = "link_e2e_citizen@example.com"

    with open_tracked_page(chrome_browser, base_url) as (page, page_errors, console_errors):
        # 1. Create an existing local user account first
        page.goto(f"{base_url}/register", wait_until="domcontentloaded")
        page.get_by_label("Full Name").wait_for(state="visible", timeout=10000)
        page.get_by_label("Full Name").fill("Linked Citizen")
        page.get_by_label("Mobile Number").fill("9876543288")
        page.get_by_label("Email Address").fill(email)
        page.get_by_label("Password", exact=True).fill("CitizenLink@2026")
        page.get_by_label("Confirm Password").fill("CitizenLink@2026")
        page.get_by_role("button", name="Create Account").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)

        page.get_by_role("button", name="Logout").click()
        page.wait_for_url(f"{base_url}/", timeout=10000)

        # 2. Simulate Google OAuth redirect returning a real backend-signed link token challenge
        signed_link_token = create_google_link_token(
            google_id="e2e-google-sub-linked-1",
            email=email,
            full_name="Linked Citizen",
            profile_picture=None,
            email_verified=True,
            settings=test_settings,
        )

        def fulfill_google_challenge(route):
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {
                        "status": "requires_account_linking",
                        "requires_linking": True,
                        "link_token": signed_link_token,
                        "email": email,
                        "full_name": "Linked Citizen",
                        "message": "Welcome back! You already have a CivicX account. Securely connect your Google account to continue.",
                    }
                ),
            )

        page.route("**/api/auth/google/callback", fulfill_google_challenge)
        page.goto(f"{base_url}/auth/google/callback?code=mock-code&state=mock-state", wait_until="domcontentloaded")
        page.get_by_text("Welcome back! You already have a CivicX account. Securely connect your Google account to continue.").wait_for(
            state="visible", timeout=10000
        )

        # 3. Wrong password shows error cleanly; valid password hits real FastAPI /api/auth/google/link
        page.get_by_label("CivicX Account Password").fill("WrongLinkPass@1")
        page.get_by_role("button", name="Verify & Connect Google").click()
        page.get_by_role("alert").wait_for(state="visible", timeout=5000)
        assert "incorrect" in page.get_by_role("alert").inner_text().lower()

        page.get_by_label("CivicX Account Password").fill("CitizenLink@2026")
        page.get_by_role("button", name="Verify & Connect Google").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)
        assert page.get_by_role("heading", name="See a problem around you?").is_visible()

        # 4. Verify Profile reflects both linked authentication methods
        page.get_by_role("link", name="Profile").click()
        page.wait_for_url(f"{base_url}/profile", timeout=10000)
        page.get_by_text("Google Connected").wait_for(state="visible", timeout=5000)
        assert page.get_by_text("Email & Password").is_visible()

        # 5. Subsequent email/password login continues working normally
        page.get_by_role("complementary").get_by_role("button", name="Logout").click()
        page.wait_for_url(f"{base_url}/", timeout=10000)
        page.goto(f"{base_url}/login", wait_until="domcontentloaded")
        page.get_by_label("Email Address").fill(email)
        page.get_by_label("Password").fill("CitizenLink@2026")
        page.get_by_role("button", name="Sign In").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)

        assert page_errors == []
        assert console_errors == []
