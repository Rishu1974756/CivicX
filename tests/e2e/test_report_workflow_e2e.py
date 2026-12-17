from tests.e2e.conftest import open_tracked_page


def test_complete_report_flow_gps_granted_no_yes_and_portal_handoff(e2e_servers, chrome_browser):
    base_url = e2e_servers["base_url"]
    img_path = e2e_servers["sample_image_path"]

    with open_tracked_page(
        chrome_browser,
        base_url,
        permissions=["geolocation"],
        geolocation={"latitude": 16.501066, "longitude": 80.672676, "accuracy": 18.0},
    ) as (page, page_errors, console_errors):
        # Register fresh user
        page.goto(f"{base_url}/register", wait_until="domcontentloaded")
        page.get_by_label("Full Name").wait_for(state="visible", timeout=10000)
        page.get_by_label("Full Name").fill("Workflow Citizen")
        page.get_by_label("Mobile Number").fill("9876543211")
        page.get_by_label("Email Address").fill("workflow_e2e@example.com")
        page.get_by_label("Password", exact=True).fill("CitizenE2E@2026")
        page.get_by_label("Confirm Password").fill("CitizenE2E@2026")
        page.get_by_role("button", name="Create Account").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)
        page.get_by_role("button", name="Report an Issue").click()
        page.wait_for_url(f"{base_url}/report", timeout=10000)

        # Verify automatic GPS acquired
        page.get_by_text("16.501066").wait_for(state="visible", timeout=10000)
        assert page.get_by_text("80.672676").is_visible()

        # Upload sample image & analyze
        page.locator('input[type="file"]').set_input_files(img_path)
        page.get_by_role("button", name="Analyze Civic Issue").click()

        # Verify AI Preview, Authority Resolver, RAG Citations
        page.get_by_text("Resolved Target Authority").wait_for(state="visible", timeout=15000)
        assert page.get_by_text("Swachhata (MoHUA)").first.is_visible()
        assert page.get_by_text("Integrate_With_Swachhata_App_V2.2.pdf").first.is_visible()

        # Test "No — Retake / Discard" confirmation flow
        page.get_by_role("button", name="No — Retake / Discard").click()
        page.get_by_text("Capture or Upload Photo Evidence").wait_for(state="visible", timeout=5000)

        # Re-upload, analyze, and confirm "Yes — Confirm & Submit" (Swachhata official API mock)
        page.locator('input[type="file"]').set_input_files(img_path)
        page.get_by_role("button", name="Analyze Civic Issue").click()
        page.get_by_text("Resolved Target Authority").wait_for(state="visible", timeout=15000)
        page.get_by_label("Landmark").fill("Opposite Central Park Gate")
        page.get_by_role("button", name="Yes — Confirm & Submit").click()

        # Verify Submission Result page displays Government Complaint ID
        page.get_by_text("W03000C55544433").wait_for(state="visible", timeout=10000)
        assert page.get_by_text("Submitted", exact=True).is_visible()

        # Verify Detail & Tracking page + Sync Government Status
        page.get_by_role("link", name="View Tracking & Details").click()
        page.wait_for_url(f"{base_url}/complaints/*", timeout=10000)
        page.get_by_role("button", name="Sync Government Status").click()
        page.get_by_text("Government Resolved").first.wait_for(state="visible", timeout=10000)

        assert page_errors == []
        assert console_errors == []


def test_report_flow_gps_denied_uses_manual_fallback_and_portal_handoff(e2e_servers, chrome_browser):
    base_url = e2e_servers["base_url"]
    img_path = e2e_servers["sample_image_path"]

    # Context WITHOUT geolocation permission -> triggers manual fallback cleanly
    with open_tracked_page(chrome_browser, base_url, permissions=[]) as (page, page_errors, console_errors):
        page.goto(f"{base_url}/register", wait_until="domcontentloaded")
        page.get_by_label("Full Name").wait_for(state="visible", timeout=10000)
        page.get_by_label("Full Name").fill("Handoff Citizen")
        page.get_by_label("Mobile Number").fill("9876543212")
        page.get_by_label("Email Address").fill("handoff_e2e@example.com")
        page.get_by_label("Password", exact=True).fill("CitizenE2E@2026")
        page.get_by_label("Confirm Password").fill("CitizenE2E@2026")
        page.get_by_role("button", name="Create Account").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)
        page.get_by_role("button", name="Report an Issue").click()
        page.wait_for_url(f"{base_url}/report", timeout=10000)

        # Manual fallback inputs appear when GPS permission denied
        page.get_by_label("Latitude").wait_for(state="visible", timeout=10000)
        page.get_by_label("Latitude").fill("16.501066")
        page.get_by_label("Longitude").fill("80.672676")

        page.locator('input[type="file"]').set_input_files(img_path)
        page.get_by_role("button", name="Analyze Civic Issue").click()
        page.get_by_text("Resolved Target Authority").wait_for(state="visible", timeout=15000)

        # Switch to AP CDMA Portal Handoff & confirm
        page.get_by_role("button", name="AP CDMA / Puraseva (Andhra Pradesh Municipalities) (official portal handoff)").click()
        page.get_by_text("AP_SAN_DRAIN_01").wait_for(state="visible", timeout=10000)
        page.get_by_role("button", name="Yes — Confirm & Submit").click()

        page.get_by_text("Official Portal Handoff Required").wait_for(state="visible", timeout=10000)
        assert page.get_by_role("link", name="Open AP CDMA / Puraseva (Andhra Pradesh Municipalities) Portal").is_visible()

        assert page_errors == []
        assert console_errors == []
