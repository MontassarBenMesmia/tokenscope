"""Optional browser check. Pass a running dashboard URL and an output PNG path."""

import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True)
    page = browser.new_page(viewport={"width": 1320, "height": 1040})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(sys.argv[1])
    page.wait_for_selector(".card")
    page.click("#levels button:last-child")
    assert page.inner_text(".active") == "4"
    page.screenshot(path=sys.argv[2])
    for option in page.locator("#model option").all():
        page.select_option("#model", value=option.get_attribute("value"))
        assert page.locator("details").count() == 32
        page.select_option("#filter", label="Ungraded")
        assert page.locator("details").count() == 8
        page.select_option("#filter", index=0)
    page.fill("#rate", "0")
    assert page.locator("#comparison tr:last-child td:last-child").inner_text() == "0"
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors, errors
    browser.close()
