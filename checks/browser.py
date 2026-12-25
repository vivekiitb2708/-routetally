from pathlib import Path
from playwright.sync_api import sync_playwright

url = (Path(__file__).resolve().parents[1] / "docs/index.html").as_uri()
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in [375, 1280]:
        page = browser.new_page(viewport=dict(width=width, height=900))
        page.goto(url)
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        hero = page.inner_text(".hero aside")
        assert all(s in hero for s in ("SYNTHETIC", "18 reported", "11 correct"))
        assert page.input_value("#policy") == "cascade"
        page.select_option("#limit", "500")
        page.click("#run")
        assert "Over budget" in page.inner_text("#steps")
        page.click("nav a:first-child")
        assert page.inner_text("#winner") == "Cascade"
        assert "Best case, not a recommendation" in page.inner_text("main")
        assert "Adaptive (experimental)" in page.inner_text("#bars")
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        page.locator("button", has_text="Cascade").click()
        page.select_option("select", label="Retries")
        assert page.locator("tbody tr").count() == 8
        page.fill("input", "100")
        assert page.inner_text("#winner") == "None"
    browser.close()
