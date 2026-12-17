from tests.e2e.conftest import open_tracked_page


def test_my_complaints_empty_populated_and_profile_settings_e2e(e2e_servers, chrome_browser):
    base_url = e2e_servers["base_url"]
    img_path = e2e_servers["sample_image_path"]

    with open_tracked_page(
        chrome_browser,
        base_url,
        permissions=["geolocation"],
        geolocation={"latitude": 16.501066, "longitude": 80.672676, "accuracy": 15.0},
    ) as (page, page_errors, console_errors):
        # Register new user
        page.goto(f"{base_url}/register", wait_until="domcontentloaded")
        page.get_by_label("Full Name").wait_for(state="visible", timeout=10000)
        page.get_by_label("Full Name").fill("Profile Citizen")
        page.get_by_label("Mobile Number").fill("9876543213")
        page.get_by_label("Email Address").fill("profile_e2e@example.com")
        page.get_by_label("Password", exact=True).fill("CitizenE2E@2026")
        page.get_by_label("Confirm Password").fill("CitizenE2E@2026")
        page.get_by_role("button", name="Create Account").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)
        page.get_by_text("You haven't reported any issues yet.").wait_for(state="visible", timeout=5000)

        # Empty My Complaints state
        page.get_by_role("link", name="My Complaints").click()
        page.wait_for_url(f"{base_url}/complaints", timeout=10000)
        page.get_by_text("No complaints match this filter yet.").wait_for(state="visible", timeout=5000)

        # Submit one complaint so My Complaints becomes populated
        page.get_by_role("button", name="Report Problem").click()
        page.wait_for_url(f"{base_url}/report", timeout=10000)
        page.get_by_text("16.501066").wait_for(state="visible", timeout=10000)
        page.locator('input[type="file"]').set_input_files(img_path)
        page.get_by_role("button", name="Analyze Civic Issue").click()
        page.get_by_role("button", name="Yes — Confirm & Submit").wait_for(state="visible", timeout=15000)
        page.get_by_role("button", name="Yes — Confirm & Submit").click()
        page.get_by_text("W03000C55544433").wait_for(state="visible", timeout=10000)

        # Visit My Complaints and verify summary + filter + image detail
        page.get_by_role("link", name="My Complaints").click()
        page.get_by_role("link", name="Open Manholes or Drains").wait_for(state="visible", timeout=10000)
        page.get_by_role("button", name="Submitted", exact=True).click()
        page.get_by_text("W03000C55544433").wait_for(state="visible", timeout=5000)

        page.get_by_role("link", name="Open Manholes or Drains").click()
        page.wait_for_url(f"{base_url}/complaints/*", timeout=10000)
        assert page.title() == "Complaint Tracking | CivicX"
        evidence_img = page.get_by_role("img", name="Open Manholes or Drains")
        evidence_img.wait_for(state="visible", timeout=5000)
        assert evidence_img.evaluate("el => el.complete && el.naturalWidth > 0")

        # Visit Profile & edit full name + mobile
        page.get_by_role("link", name="Profile").click()
        page.wait_for_url(f"{base_url}/profile", timeout=10000)
        assert page.title() == "Profile & Settings | CivicX"
        assert page.evaluate(
            "() => Array.from(document.querySelectorAll('img[alt=\"CivicX\"]')).every(el => el.complete && el.naturalWidth > 0)"
        )
        name_input = page.get_by_label("Full Name")
        name_input.fill("Profile Updated Citizen")
        page.get_by_role("button", name="Save Profile Changes").click()
        page.get_by_text("Profile updated successfully.").wait_for(state="visible", timeout=5000)

        page.reload(wait_until="networkidle")
        assert page.get_by_label("Full Name").input_value() == "Profile Updated Citizen"

        assert page_errors == []
        assert console_errors == []
