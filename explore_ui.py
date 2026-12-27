from playwright.sync_api import sync_playwright
import os
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.getenv("CHROME"),args=["--no-sandbox","--enable-unsafe-swiftshader"])
    page=b.new_page(viewport={"width":1400,"height":950})
    page.set_default_timeout(8000)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto("http://127.0.0.1:8765")
    page.get_by_text("Explore",exact=True).first.click()
    label=page.get_by_label
    label("Rock unit",exact=True).wait_for()
    assert page.locator(".atlas circle").count()==103
    label("Element",exact=True).select_option("nickel_ppm")
    page.wait_for_function("document.querySelectorAll('.atlas circle').length < 103")
    assert 0<page.locator(".atlas circle").count()<103
    label("Element",exact=True).select_option("copper")
    label("Rock unit",exact=True).select_option("Shale")
    page.wait_for_function("document.querySelectorAll('.atlas circle').length < 103")
    assert 0<page.locator(".atlas circle").count()<103
    label("Rock unit",exact=True).select_option("")
    assert not errors,errors
    print("Lithology and element checks passed")
    label("Map mode").select_option("Clusters")
    page.locator(".membership").wait_for()
    initial=page.locator(".scale b").inner_text()
    assert initial!="0 clusters"
    label("Cluster radius").select_option("1")
    assert page.locator(".scale b").inner_text()!=initial
    print("DBSCAN passed",initial)
    label("Map mode").select_option("Heatmap")
    page.locator(".cellInfo").wait_for()
    count=page.locator(".atlas rect").count()
    assert 0<count<103
    label("Grid size").select_option("25")
    assert page.locator(".atlas rect").count()<count
    page.locator(".atlas rect").nth(2).click()
    assert "Cell mean" in page.locator(".cellInfo").inner_text()
    print("Grade heatmap passed",count)
