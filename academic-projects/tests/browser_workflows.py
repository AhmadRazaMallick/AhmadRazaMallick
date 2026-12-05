"""Exercise both web interfaces from clean copies with Playwright Chromium."""
from contextlib import ExitStack
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

SOURCE = Path(__file__).resolve().parents[1]
BILL = "2022-telephone-billing-system"
NEWS = "2023-news-portal"
billing_url = "http://127.0.0.1:8080"
news_url = "http://127.0.0.1:8000"


def stop(p):
    p.terminate()
    try:
        p.wait(timeout=6)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


def start(stack, cwd, command, url):
    process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stack.callback(stop, process)
    for _ in range(150):
        if process.poll() is not None:
            raise RuntimeError(f"Launch failed in {cwd}: {process.returncode}")
        try:
            with urlopen(url, timeout=.5) as r:
                if r.status == 200:
                    return process
        except (OSError, URLError):
            time.sleep(.1)
    raise RuntimeError(f"No response from {url}")


def fits(page):
    result = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert result, (page.url, page.viewport_size)


with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw, ExitStack() as resources:
    testroot = Path(tmp)
    for folder in (BILL, NEWS):
        shutil.copytree(SOURCE / folder, testroot / folder, ignore=shutil.ignore_patterns("data", "__pycache__", "*.class"))
    start(resources, testroot / BILL, ["java", "BillingServer.java"], billing_url)
    start(resources, testroot / NEWS, [sys.executable, "app.py"], news_url)
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), headless=True)
    resources.callback(browser.close)
    ctx = browser.new_context(viewport={"width": 1366, "height": 900})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(billing_url)
    expect(page.get_by_role("heading", name="Telephone billing")).to_be_visible()
    page.get_by_role("button", name="Use example").click()
    expect(page.locator("#preview .total dd")).to_have_text("₹274.65")
    page.get_by_label("Call minutes").fill("100")
    expect(page.get_by_role("button", name="Save bill")).to_be_disabled()
    page.get_by_role("button", name="Calculate bill").click()
    expect(page.locator("#preview .total dd")).to_have_text("₹234.82")
    page.get_by_role("button", name="Use example").click()
    page.get_by_role("button", name="Save bill").click()
    expect(page.locator("#invoice .total dd")).to_have_text("₹274.65")
    expect(page.get_by_role("status")).to_have_text("Bill saved.")
    invoice_url = page.url
    page.evaluate("window.print = () => { document.body.dataset.printRequested = 'true' }")
    page.get_by_role("button", name="Print bill").click()
    assert page.locator("body").get_attribute("data-print-requested") == "true"
    assert page.pdf(format="A4").startswith(b"%PDF-")
    page.reload()
    expect(page.locator("#invoice .total dd")).to_have_text("₹274.65")
    page.get_by_role("navigation").get_by_role("link", name="Saved bills").click()
    page.get_by_label("Find a bill").fill("0000000123")
    expect(page.locator(".bill-row")).to_have_count(1)
    page.get_by_label("Find a bill").fill("No such subscriber")
    expect(page.locator("#register")).to_contain_text("No bills match")
    page.get_by_role("navigation").get_by_role("link", name="New bill").click()
    page.get_by_role("button", name="Use example").click()
    page.get_by_role("button", name="Save bill").click()
    expect(page.get_by_role("status")).to_contain_text("already has a bill")
    print("Billing UI: estimate, allowance change, save, reload, search, duplicate handling and print passed.")

    page.goto(news_url)
    expect(page.get_by_role("heading", name="The library after five")).to_be_visible()
    page.get_by_role("navigation").get_by_role("link", name="Technology").click()
    expect(page.get_by_role("heading", name="At the repair café", exact=False)).to_be_visible()
    page.get_by_role("navigation").get_by_role("link", name="Breaking").click()
    expect(page.get_by_role("heading", name="Evening shuttle moves", exact=False)).to_be_visible()
    page.get_by_role("navigation").get_by_role("link", name="Archive").click()
    page.get_by_label("Edition date").select_option("2023-11-19")
    page.get_by_role("button", name="View edition").click()
    expect(page.get_by_role("heading", name="Inside the poster room")).to_be_visible()
    page.get_by_role("searchbox", name="Search stories").fill("keyboards")
    page.get_by_role("search").get_by_role("button", name="Search").click()
    page.get_by_role("link", name="At the repair café", exact=False).click()
    expect(page.locator(".copy")).to_contain_text("Six keyboards")
    page.get_by_role("link", name="Newsroom").click()
    page.get_by_role("link", name="Write a story").click()
    for label, value in (("Headline","Evening reading club"), ("Byline","Sample Editor"), ("Summary","A new space for readers."), ("Story text","First paragraph.\n\nSecond paragraph.")):
        page.get_by_label(label, exact=True).fill(value)
    page.get_by_label("Section", exact=True).select_option("culture")
    page.get_by_label("Mark as breaking").check()
    page.get_by_role("button", name="Save story").click()
    expect(page.get_by_role("status")).to_have_text("Draft saved.")
    page.get_by_role("link", name="Evening reading club").click()
    page.get_by_label("Publication status").select_option("published")
    page.get_by_role("button", name="Save story").click()
    expect(page.get_by_role("status")).to_have_text("Story published.")
    page.get_by_role("navigation").get_by_role("link", name="Breaking").click()
    page.get_by_role("link", name="Evening reading club").click()
    expect(page.locator(".copy p")).to_have_count(2)
    expect(page.locator(".article")).to_contain_text("Sample Editor")
    print("News UI: categories, breaking desk, archive, search, article reading and draft-to-publication passed.")

    for width in (390, 320):
        page.set_viewport_size({"width": width, "height": 844})
        for url in (billing_url, invoice_url, billing_url + "/#ledger", news_url, news_url + "/story/the-library-after-five",
                    news_url + "/desk", news_url + "/desk/new", news_url + "/?edition=archive"):
            page.goto(url)
            fits(page)
        page.goto(billing_url)
        page.get_by_role("button", name="Use example").click()
        expect(page.locator("#preview .total dd")).to_be_visible()
        fits(page)
    print("Mobile layouts: 390 px and 320 px; all eight views fit and sample bill remains usable.")
    assert not errors, errors
