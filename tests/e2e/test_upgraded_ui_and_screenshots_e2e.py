from pathlib import Path
from tests.e2e.conftest import open_tracked_page


SCREENSHOT_DIR = Path(
    r"C:\Users\rishu\.gemini\antigravity\brain\a5ee4cc3-8b9c-434a-a5ea-084fccbbbbed\screenshots"
)


def test_notifications_services_registry_and_capture_screenshots_e2e(e2e_servers, chrome_browser):
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    base_url = e2e_servers["base_url"]
    img_path = e2e_servers["sample_image_path"]

    # Desktop 1440x900 tour & screenshot capture
    with open_tracked_page(
        chrome_browser,
        base_url,
        viewport={"width": 1440, "height": 900},
        permissions=["geolocation"],
        geolocation={"latitude": 16.501066, "longitude": 80.672676, "accuracy": 18.0},
    ) as (page, page_errors, console_errors):
        page.goto(base_url, wait_until="networkidle")
        page.get_by_text("Don't fill a complaint.").wait_for(state="visible", timeout=10000)
        page.screenshot(path=str(SCREENSHOT_DIR / "desktop_home.png"), full_page=False)

        page.goto(f"{base_url}/register", wait_until="domcontentloaded")
        page.get_by_label("Full Name").wait_for(state="visible", timeout=10000)
        page.get_by_label("Full Name").fill("Demo Showcase Citizen")
        page.get_by_label("Mobile Number").fill("9876543255")
        page.get_by_label("Email Address").fill("showcase_desktop@example.com")
        page.get_by_label("Password", exact=True).fill("CitizenE2E@2026")
        page.get_by_label("Confirm Password").fill("CitizenE2E@2026")
        page.get_by_role("button", name="Create Account").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)

        # Submit one report so Dashboard, Detail & Notifications populate
        page.goto(f"{base_url}/report", wait_until="networkidle")
        page.get_by_text("16.501066").wait_for(state="visible", timeout=10000)
        page.locator('input[type="file"]').set_input_files(img_path)
        page.screenshot(path=str(SCREENSHOT_DIR / "desktop_report_capture.png"), full_page=False)

        page.get_by_role("button", name="Analyze Civic Issue").click()
        page.get_by_text("Resolved Target Authority").wait_for(state="visible", timeout=15000)
        page.screenshot(path=str(SCREENSHOT_DIR / "desktop_report_review.png"), full_page=True)

        page.get_by_role("button", name="Yes — Confirm & Submit").click()
        page.get_by_text("W03000C55544433").wait_for(state="visible", timeout=10000)
        page.screenshot(path=str(SCREENSHOT_DIR / "desktop_submission_result.png"), full_page=False)

        # Detail timeline
        page.get_by_role("link", name="View Tracking & Details").click()
        page.wait_for_url(f"{base_url}/complaints/*", timeout=10000)
        page.get_by_text("Lifecycle Progress").first.wait_for(state="visible", timeout=10000)
        page.screenshot(path=str(SCREENSHOT_DIR / "desktop_complaint_detail.png"), full_page=True)

        # Notifications page
        page.get_by_role("link", name="Notifications").first.click()
        page.wait_for_url(f"{base_url}/notifications", timeout=10000)
        page.get_by_text("Complaint Notifications").wait_for(state="visible", timeout=10000)
        page.screenshot(path=str(SCREENSHOT_DIR / "desktop_notifications.png"), full_page=False)

        # Supported Services (28/28 States & 8/8 UTs summary)
        page.get_by_role("link", name="Supported Services").first.click()
        page.wait_for_url(f"{base_url}/services", timeout=10000)
        page.get_by_text("28 / 28").wait_for(state="visible", timeout=10000)
        page.screenshot(path=str(SCREENSHOT_DIR / "desktop_services.png"), full_page=False)

        # Dashboard overview
        page.get_by_role("link", name="Overview").first.click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)
        page.get_by_text("Officially Registered").wait_for(state="visible", timeout=10000)
        page.screenshot(path=str(SCREENSHOT_DIR / "desktop_dashboard.png"), full_page=False)

        assert page_errors == []
        assert console_errors == []

    # Mobile 390x844 tour & screenshot capture
    with open_tracked_page(
        chrome_browser,
        base_url,
        viewport={"width": 390, "height": 844},
        permissions=["geolocation"],
        geolocation={"latitude": 16.501066, "longitude": 80.672676, "accuracy": 18.0},
    ) as (page, page_errors, console_errors):
        page.goto(f"{base_url}/register", wait_until="domcontentloaded")
        page.get_by_label("Full Name").fill("Mobile Citizen")
        page.get_by_label("Mobile Number").fill("9876543266")
        page.get_by_label("Email Address").fill("showcase_mobile@example.com")
        page.get_by_label("Password", exact=True).fill("CitizenE2E@2026")
        page.get_by_label("Confirm Password").fill("CitizenE2E@2026")
        page.get_by_role("button", name="Create Account").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)
        page.get_by_role("navigation", name="Mobile Navigation").wait_for(state="visible", timeout=5000)
        page.screenshot(path=str(SCREENSHOT_DIR / "mobile_dashboard.png"), full_page=False)

        page.goto(f"{base_url}/report", wait_until="networkidle")
        page.get_by_text("16.501066").wait_for(state="visible", timeout=10000)
        page.screenshot(path=str(SCREENSHOT_DIR / "mobile_report.png"), full_page=False)

        page.goto(f"{base_url}/notifications", wait_until="networkidle")
        page.get_by_text("Complaint Notifications").wait_for(state="visible", timeout=5000)
        page.screenshot(path=str(SCREENSHOT_DIR / "mobile_notifications.png"), full_page=False)

        assert page_errors == []
        assert console_errors == []
