from tests.e2e.conftest import open_tracked_page


def test_home_page_loads_catalog_and_navigation(e2e_servers, chrome_browser):
    base_url = e2e_servers["base_url"]
    with open_tracked_page(chrome_browser, base_url) as (page, page_errors, console_errors):
        page.goto(base_url, wait_until="networkidle")

        assert "CivicX" in page.title()
        assert "One Click Report" not in page.evaluate("() => document.body.innerText")
        assert page.get_by_text("Don't fill a complaint.", exact=True).is_visible()
        assert page.get_by_text("Just show the problem.", exact=True).is_visible()

        # Verify CivicX favicon links, manifest, and loaded BrandLogo + demo images
        favicon_href = page.locator('link[rel="icon"][sizes="32x32"]').get_attribute("href")
        manifest_href = page.locator('link[rel="manifest"]').get_attribute("href")
        assert favicon_href == "/favicon-32x32.png"
        assert manifest_href == "/manifest.webmanifest"
        assert page.request.get(f"{base_url}{favicon_href}").status == 200
        assert page.request.get(f"{base_url}{manifest_href}").status == 200

        logos_loaded = page.evaluate(
            """() => {
                const imgs = Array.from(document.querySelectorAll('img[alt="CivicX"]'));
                return imgs.length >= 2 && imgs.every((img) => img.complete && img.naturalWidth > 0);
            }"""
        )
        assert logos_loaded is True

        all_imgs_loaded = page.evaluate(
            """() => {
                const imgs = Array.from(document.querySelectorAll('img'));
                return imgs.length >= 4 && imgs.every((img) => img.complete && img.naturalWidth > 0);
            }"""
        )
        assert all_imgs_loaded is True

        # Verify interactive hero ProductDemo controls and replay
        page.get_by_role("tab", name="2. AI Scan").click()
        assert page.get_by_text("AI Vision Classification").is_visible()
        page.get_by_role("button", name="Replay demonstration").click()
        assert page.get_by_text("Step 1: Photo Evidence Ready").is_visible()

        # Verify major section headings render cleanly
        for heading in [
            "Reporting a civic problem shouldn't be complicated.",
            "One photo. Four simple steps.",
            "One platform. Multiple civic problems.",
            "Smarter reporting. Less effort.",
            "Intelligence behind every report.",
            "Your report. Your control.",
            "Frequently Asked Questions",
            "See a problem? Make it count.",
        ]:
            assert page.get_by_role("heading", name=heading).is_visible()

        # Verify FAQ accordion toggles cleanly
        email_faq = page.get_by_role("button", name="Can CivicX send complaints through email?")
        email_faq.click()
        assert email_faq.get_attribute("aria-expanded") == "true"

        # Verify backend-populated canonical sectors & integrated authorities render
        page.get_by_text("Drainage & Sewerage").wait_for(state="visible", timeout=10000)
        page.get_by_role("heading", name="Swachhata (MoHUA)").wait_for(state="visible", timeout=10000)
        page.get_by_role("heading", name="AP CDMA / Puraseva (Andhra Pradesh Municipalities)").wait_for(state="visible")
        page.get_by_role("heading", name="CPGRAMS (Centralized Public Grievance Redress)").wait_for(state="visible")

        # Verify primary Report a Problem CTA navigates to register when unauthenticated
        page.get_by_role("link", name="Report a Problem").first.click()
        page.wait_for_url(f"{base_url}/register")
        assert "Create Account | CivicX" == page.title()
        assert page.get_by_role("heading", name="Create Your Account").is_visible()
        page.wait_for_function(
            "() => { const img = document.querySelector('img[alt=\"CivicX\"]'); return !!img && img.complete && img.naturalWidth > 0; }",
            timeout=5000,
        )

        assert page_errors == []
        assert console_errors == []
