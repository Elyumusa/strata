from playwright.sync_api import sync_playwright
import os

with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=os.getenv("CHROME"),
        args=["--no-sandbox", "--enable-unsafe-swiftshader"],
    )
    page = b.new_page(viewport={"width": 1400, "height": 950})
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(os.getenv("STRATA_CHECK_URL", "http://127.0.0.1:8765"))
    page.get_by_text("Explore", exact=True).first.click()
    label = page.get_by_label
    label("Rock unit", exact=True).wait_for()
    assert page.locator(".atlas circle").count() == 103
    label("Element", exact=True).select_option("nickel_ppm")
    page.wait_for_function("document.querySelectorAll('.atlas circle').length < 103")
    assert 0 < page.locator(".atlas circle").count() < 103
    label("Element", exact=True).select_option("copper")
    label("Rock unit", exact=True).select_option("Shale")
    page.wait_for_function("document.querySelectorAll('.atlas circle').length < 103")
    assert 0 < page.locator(".atlas circle").count() < 103
    label("Rock unit", exact=True).select_option("")
    assert not errors, errors
    print("Lithology and element checks passed")
    label("Map mode").select_option("Clusters")
    page.locator(".membership").wait_for()
    initial = page.locator(".scale b").inner_text()
    assert initial != "0 clusters"
    label("Cluster radius").select_option("1")
    assert page.locator(".scale b").inner_text() != initial
    print("DBSCAN passed", initial)
    label("Map mode").select_option("Heatmap")
    page.locator(".cellInfo").wait_for()
    count = page.locator(".atlas rect").count()
    assert 0 < count < 103
    label("Grid size").select_option("25")
    assert page.locator(".atlas rect").count() < count
    page.locator(".atlas rect").nth(2).click()
    assert "Cell mean" in page.locator(".cellInfo").inner_text()
    print("Grade heatmap passed", count)
    label("Map mode").select_option("Drillholes")
    page.locator(".collar").first.wait_for()
    assert page.locator(".collar").count() == 3
    label("Depth interval").select_option("2")
    assert "2.58%" in page.locator(".interval").inner_text()
    label("Depth interval").select_option("4")
    assert "Unassayed" in page.locator(".interval").inner_text()
    page.locator(".collar").nth(1).click()
    assert "SYN-02" in page.locator(".log").inner_text()
    assert not errors, errors
    print("Drillhole logs passed")
    assert page.locator(".log svg").bounding_box()["height"] > 200
    if not os.getenv("STRATA_CHECK_URL"):
        label("Load drillholes").set_input_files("public/drillholes.csv")
        page.get_by_text("drillholes.csv", exact=True).first.wait_for()
        label("Load drillholes").set_input_files("demo.csv")
        page.get_by_role("alert").wait_for()
        assert page.locator(".collar").count() == 3
        label("Load lithology").set_input_files("public/synthetic.geojson")
        page.get_by_text("synthetic.geojson", exact=True).first.wait_for()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    print("Drillhole sizing, layout and session checks passed")
