"""Shopping and staff journeys in a clean local database. Set PREVIEW_DIR to save real screens."""
from contextlib import ExitStack
import os
from pathlib import Path
import subprocess
import tempfile
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
output = os.getenv("PREVIEW_DIR")

def capture(page, name, section=None):
    if output:
        dest = Path(output)
        dest.mkdir(parents=True, exist_ok=True)
        target = page.locator(section) if section else page
        target.screenshot(path=dest / (name + ".png"), animations="disabled")

def stop(process):
    process.terminate()
    process.wait(timeout=10)

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw, ExitStack() as stack:
    env = dict(os.environ, STORE_FILE=str(Path(tmp)/"browser.sqlite"), PORT="0")
    env.pop("MONGODB_URI", None)
    admin = subprocess.check_output(["node", "admin.mjs", "manager@example.test"], cwd=root, env=env, text=True)
    password = admin.split("Password: ")[1].strip()
    process = subprocess.Popen(["node", "server.mjs"], cwd=root, env=env, stdout=subprocess.PIPE, text=True)
    stack.callback(stop, process)
    url = process.stdout.readline().strip().split(" ")[-1]
    browser = pw.chromium.launch()
    stack.callback(browser.close)
    page = browser.new_page(viewport={"width":1280,"height":950})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(url)
    expect(page.get_by_role("heading",name="Paper & print")).to_be_visible()
    expect(page.locator(".product")).to_have_count(6)
    assert page.locator(".product img").evaluate_all("(imgs) => imgs.every(i => i.complete && i.naturalWidth > 0)")
    capture(page,"storefront")
    page.get_by_label("Search",exact=True).fill("Monsoon")
    expect(page.locator(".product")).to_have_count(1)
    page.locator(".product").click()
    page.get_by_label("Quantity").fill("2")
    page.get_by_role("button",name="Add to bag").click()
    expect(page.get_by_role("heading",name="Your bag")).to_be_visible()
    page.get_by_role("link",name="Sign in to checkout").click()
    page.get_by_role("button",name="Create an account").click()
    page.get_by_label("Name",exact=True).fill("Demo Shopper")
    page.get_by_label("Email").fill("shopper@example.test")
    page.get_by_label("Password").fill("demo-visitor-2024")
    page.get_by_role("button",name="Register",exact=True).click()
    page.get_by_label("Delivery address").fill("12 Sample Lane, Demo City")
    expect(page.locator(".total")).to_contain_text("1,380")
    capture(page,"checkout")
    page.get_by_role("button",name="Place demo order").click()
    expect(page.locator(".receipt")).to_contain_text("Monsoon Lines × 2")
    expect(page.locator(".receipt")).to_contain_text("1,380")
    capture(page,"order-confirmation",".receipt")
    page.get_by_role("link",name="View orders").click()
    page.get_by_role("button",name="Sign out").click()
    page.get_by_role("link",name="Sign in",exact=True).click()
    page.get_by_label("Email").fill("manager@example.test")
    page.get_by_label("Password").fill(password)
    page.get_by_role("button",name="Sign in",exact=True).click()
    page.get_by_role("link",name="Staff",exact=True).click()
    page.get_by_role("button",name="Mark shipped").click()
    expect(page.get_by_role("button",name="Mark delivered")).to_be_visible()
    capture(page,"staff-desk")
    for width in (390,320):
        page.set_viewport_size({"width":width,"height":844})
        for route in ("shop","item/monsoon-lines","bag","staff"):
            page.goto(url+"/#"+route)
            page.wait_for_function("document.querySelector('main h1') !== null")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width,route)
    assert not errors, errors
    print("Verified storefront, search, cart, account, checkout, receipt, staff fulfilment and mobile layouts.")
