import pytest

from tests.e2e.conftest import open_tracked_page


@pytest.mark.parametrize(
    "label,viewport,uses_hamburger",
    [
        ("large_desktop", {"width": 1920, "height": 1080}, False),
        ("desktop", {"width": 1440, "height": 900}, False),
        ("laptop", {"width": 1024, "height": 768}, False),
        ("tablet", {"width": 768, "height": 1024}, True),
        ("mobile_430", {"width": 430, "height": 932}, True),
        ("mobile_390", {"width": 390, "height": 844}, True),
        ("mobile_360", {"width": 360, "height": 800}, True),
    ],
)
def test_responsive_layout_and_navigation(e2e_servers, chrome_browser, label, viewport, uses_hamburger):
    base_url = e2e_servers["base_url"]
    with open_tracked_page(chrome_browser, base_url, viewport=viewport) as (page, page_errors, console_errors):
        page.goto(base_url, wait_until="networkidle")
        page.get_by_text("Don't fill a complaint.").wait_for(state="visible", timeout=10000)

        overflow = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
        assert overflow is False, f"Horizontal overflow detected on {label} home page"

        home_logo_ok = page.evaluate(
            """() => {
                const imgs = Array.from(document.querySelectorAll('img[alt="CivicX"]')).filter((img) => {
                    const rect = img.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                });
                return imgs.length > 0 && imgs.every((img) => img.complete && img.naturalWidth > 0);
            }"""
        )
        assert home_logo_ok is True, f"CivicX logo failed to load visibly on {label} home page"

        if uses_hamburger:
            page.get_by_role("button", name="Toggle navigation").click()
            mobile_signin = page.get_by_role("link", name="Sign In", exact=True)
            mobile_signin.wait_for(state="visible", timeout=5000)
            mobile_signin.click()
        else:
            page.get_by_role("link", name="Sign In", exact=True).click()

        page.wait_for_url(f"{base_url}/login", timeout=5000)
        overflow_login = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
        assert overflow_login is False, f"Horizontal overflow detected on {label} login page"

        assert page_errors == []
        assert console_errors == []


@pytest.mark.parametrize(
    "label,viewport,is_mobile_shell",
    [
        ("large_desktop", {"width": 1920, "height": 1080}, False),
        ("desktop", {"width": 1440, "height": 900}, False),
        ("laptop", {"width": 1024, "height": 768}, False),
        ("tablet", {"width": 768, "height": 1024}, False),
        ("mobile_430", {"width": 430, "height": 932}, True),
        ("mobile_390", {"width": 390, "height": 844}, True),
        ("mobile_360", {"width": 360, "height": 800}, True),
        ("mobile_320", {"width": 320, "height": 568}, True),
    ],
)
def test_authenticated_citizen_pages_responsive_across_viewports(
    e2e_servers,
    chrome_browser,
    label,
    viewport,
    is_mobile_shell,
):
    base_url = e2e_servers["base_url"]
    safe_email = f"resp_{label}@example.com"
    with open_tracked_page(chrome_browser, base_url, viewport=viewport) as (page, page_errors, console_errors):
        page.goto(f"{base_url}/register", wait_until="networkidle")
        page.get_by_label("Full Name").fill("Responsive Citizen")
        page.get_by_label("Mobile Number").fill("9876543219")
        page.get_by_label("Email Address").fill(safe_email)
        page.get_by_label("Password", exact=True).fill("CitizenE2E@2026")
        page.get_by_label("Confirm Password").fill("CitizenE2E@2026")
        page.get_by_role("button", name="Create Account").click()
        page.wait_for_url(f"{base_url}/dashboard", timeout=10000)

        for route in ["/dashboard", "/report", "/complaints", "/services", "/notifications", "/help", "/profile"]:
            page.goto(f"{base_url}{route}", wait_until="networkidle")
            if is_mobile_shell:
                page.get_by_role("navigation", name="Mobile Navigation").wait_for(state="visible", timeout=5000)
            else:
                page.get_by_role("navigation").first.wait_for(state="visible", timeout=5000)
            overflow = page.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth")
            assert overflow is False, f"Horizontal overflow on {route} at {label}"

        assert page_errors == []
        assert console_errors == []
