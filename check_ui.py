import os
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=os.getenv("CHROME"),
        args=["--no-sandbox", "--enable-unsafe-swiftshader"],
    )
    page = b.new_page(viewport={"width": 1320, "height": 950})
    page.set_default_timeout(12000)
    page.on("pageerror", lambda e: print(e))
    page.on("console", lambda m: print(m.text[:200]) if m.type == "error" else None)
    page.goto("http://127.0.0.1:8765")
    page.wait_for_function(
        """Number(document.querySelector('[data-rendered]')?.dataset.rendered) >= 120""",
        timeout=12000,
    )
    page.wait_for_selector(".town")
    page.get_by_text("◆ USGS",exact=False).click()
    page.wait_for_selector(".deposit")
    assert page.locator(".deposit").count()==34
    page.get_by_label("USGS deposit").select_option("92")
    assert "2.17%" in page.locator(".site").inner_text()
    page.get_by_text("◆ USGS",exact=False).click()
    page.wait_for_selector(".deposit",state="detached")
    print("USGS passed")
