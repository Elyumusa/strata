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
    page.get_by_text("Import CSV").first.click()
    page.locator("input[type=file]").set_input_files("demo.csv")
    page.get_by_text("demo.csv").first.wait_for()
    page.locator(".issue").first.click()
    page.locator("form input").nth(3).fill("1.36")
    page.locator("form input").last.fill("Synthetic benchmark")
    page.get_by_text("Save correction").click()
    page.locator("form").wait_for(state="hidden")
    page.wait_for_function(
        """Number(document.querySelector('[data-rendered]')?.dataset.rendered) >= 120""",
        timeout=12000,
    )
    page.get_by_text("94.2%").first.wait_for()
    page.get_by_text("History").first.click()
    page.get_by_text("Synthetic benchmark", exact=False).first.wait_for()
    page.get_by_text("Overview").first.click()
    page.get_by_text("Export").first.click()
    for i in range(2):
        with page.expect_download() as dl:
            page.locator("a.option").nth(i).click()
        blob = dl.value.path().read_bytes()
        if i:
            assert blob == open("demo.csv", "rb").read()
        else:
            assert b"1.36,%" in blob and b"136,%" not in blob
    print("OK")
