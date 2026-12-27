"""Browser check: match a lab file's headers and keep its extra columns."""

import os
from playwright.sync_api import sync_playwright

LAB = (
    "SAMPLE,HOLE_ID,FROM,TO,Cu_ppm,Co_ppm,Au_ppb,Comment\n"
    'KB1,DD001,100,101,18000,240,<5,"Vein, oxidised"\n'
    "KB2,DD001,101,102,<20,<5,7,\n"
    "KB3,DD001,102,103,,12,,Core lost\n"
)
PLAIN = "Sample No,Lat,Long,Cu\nP1,-12.8,28.2,1.8\nP2,-12.81,28.21,0.4\n"
SHOT = os.getenv("SHOT")

with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=os.getenv("CHROME"),
        args=["--no-sandbox", "--enable-unsafe-swiftshader"],
    )
    page = b.new_page(viewport={"width": 1320, "height": 950})
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:8765")

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def upload(name, text):
        page.get_by_text("Import CSV").first.click()
        page.locator("input[type=file]").set_input_files(
            dict(name=name, mimeType="text/csv", buffer=text.encode())
        )
        page.get_by_role("dialog", name="Match columns").wait_for()

    def chosen(label):
        return page.get_by_label(label, exact=True).evaluate(
            "e => e.selectedOptions[0].text"
        )

    upload("lab.csv", LAB)
    assert chosen("Sample ID") == "SAMPLE" and chosen("Copper") == "Cu_ppm"
    assert chosen("Copper unit") == "All values are ppm"
    assert page.get_by_label("Copper unit", exact=True).is_disabled()
    dialog = page.get_by_role("dialog").inner_text()
    assert "(5): HOLE_ID, FROM, TO, Au_ppb, Comment" in dialog, dialog
    page.get_by_label("Copper", exact=True).select_option(label="Au_ppb")
    assert button("Import samples").is_disabled()
    page.get_by_label("Copper", exact=True).select_option(label="Cu_ppm")
    if SHOT:
        page.screenshot(path=SHOT + "-match.png")
    button("Import samples").click()
    page.get_by_role("dialog").wait_for(state="hidden")
    assert page.locator("tbody tr").count() == 3
    assert "Latitude" not in page.locator("thead").inner_text()
    page.locator("tbody tr").first.click()
    page.get_by_text("Other columns (5)").click()
    page.get_by_text("Comment · Vein, oxidised").wait_for()
    page.get_by_label("Close", exact=True).click()
    page.locator("tbody tr").nth(2).click()
    page.get_by_label("Reason").fill("Core lost")
    button("Accept as recorded").click()
    page.locator("form").wait_for(state="hidden")
    if SHOT:
        page.screenshot(path=SHOT + "-lab.png", full_page=True)
    button("Export").click()
    with page.expect_download() as dl:
        page.locator("a.option").first.click()
    lines = dl.value.path().read_text().splitlines()
    assert len(lines) == 4 and '"Vein, oxidised"' in lines[1], lines
    page.get_by_label("Close", exact=True).click()
    button("History").click()
    page.get_by_text("Cu_ppm → copper", exact=False).wait_for()
    page.get_by_text("Kept unchecked · HOLE_ID", exact=False).wait_for()
    button("Explore").click()
    page.get_by_text("0 valid measurements", exact=False).wait_for()
    print("Lab file passed")

    button("Overview").click()
    upload("plain.csv", PLAIN)
    assert chosen("Copper unit") == "Choose a unit"
    assert button("Import samples").is_disabled()
    page.get_by_label("Copper unit", exact=True).select_option("%")
    button("Import samples").click()
    page.get_by_role("dialog").wait_for(state="hidden")
    page.wait_for_function(
        "document.querySelector('[data-rendered]')?.dataset.rendered == '2'"
    )
    assert "1.8 %" in page.locator("tbody tr").first.inner_text()

    page.set_viewport_size({"width": 390, "height": 844})
    upload("lab.csv", LAB)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    button("Import samples").scroll_into_view_if_needed()
    button("Import samples").click()
    page.get_by_role("dialog").wait_for(state="hidden")
    assert not errors, errors
    print("Unit choice and small screen passed")
