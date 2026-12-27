"""Browser check: ppm, below-detection values and accept-with-reason."""

import os
from playwright.sync_api import sync_playwright

CSV = "sample_id,latitude,longitude,copper,unit\n" + "\n".join(
    [
        "PPM,-12.80,28.20,18000,ppm",
        "LIMIT,-12.81,28.21,<0.01,%",
        "CODE,-12.82,28.22,-0.005,%",
        "BLANK,-12.83,28.23,,%",
        "BAD,-12.84,28.24,136,%",
    ]
)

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

    def row(name):
        return page.locator("tbody tr").filter(has_text=name)

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    page.get_by_text("Import CSV").first.click()
    page.locator("input[type=file]").set_input_files(
        dict(name="review.csv", mimeType="text/csv", buffer=CSV.encode())
    )
    row("PPM").wait_for()
    assert "Valid" in row("PPM").inner_text() and "18000 ppm" in row("PPM").inner_text()
    assert "Valid" in row("LIMIT").inner_text()
    assert "1 below detection" in page.locator(".summary").inner_text()
    print("ppm and below detection passed")

    row("BAD").click()
    assert button("Accept as recorded").count() == 0
    page.get_by_label("Close", exact=True).click()

    row("BLANK").click()
    accept = button("Accept as recorded")
    assert accept.is_disabled()
    page.get_by_label("Reason").fill("Core lost")
    page.get_by_label("copper", exact=True).fill("1")
    assert accept.is_disabled()
    page.get_by_label("copper", exact=True).fill("")
    accept.click()
    page.locator("form").wait_for(state="hidden")
    assert "Accepted" in row("BLANK").inner_text()

    row("CODE").click()
    button("Apply suggested changes").click()
    assert page.get_by_label("copper", exact=True).input_value() == "<0.005"
    page.get_by_label("Reason").fill("Lab certificate uses negatives")
    button("Save correction").click()
    page.locator("form").wait_for(state="hidden")
    assert "Valid" in row("CODE").inner_text()
    if os.getenv("SHOT"):
        page.screenshot(path=os.environ["SHOT"], full_page=True)

    button("History").click()
    page.get_by_text("Accepted as recorded · Missing copper grade").wait_for()
    button("Export").click()
    with page.expect_download() as dl:
        page.locator("a.option").first.click()
    lines = dl.value.path().read_text().splitlines()[1:]
    assert [r.split(",")[0] for r in lines] == ["PPM", "LIMIT", "CODE", "BLANK"]
    assert ",<0.01,%" in lines[1] and ",18000,ppm" in lines[0]
    page.get_by_label("Close", exact=True).click()
    print("Accept with reason passed")

    button("Explore").click()
    page.locator(".atlas circle").first.wait_for()
    titles = page.locator(".atlas circle title").all_text_contents()
    assert len(titles) == 3, titles
    assert any("1.8 Cu %" in t for t in titles), titles
    assert any("<0.01 Cu %" in t for t in titles), titles
    assert not errors, errors
    print("Explore units passed")
