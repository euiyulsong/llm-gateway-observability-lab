"""Capture Langfuse UI (traces, sessions, users) with Playwright."""
import os, time
from playwright.sync_api import sync_playwright
OUT = os.path.join(os.path.dirname(__file__), "..", "screenshots")
EMAIL, PW = os.environ["LANGFUSE_INIT_USER_EMAIL"], os.environ["LANGFUSE_INIT_USER_PASSWORD"]
PROJ = os.environ["LANGFUSE_INIT_PROJECT_ID"]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.path.expanduser("~/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome"), args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1600, "height": 900})
    pg.goto("http://localhost:3100/auth/sign-in", wait_until="networkidle")
    pg.fill("input[name=email]", EMAIL); pg.fill("input[name=password]", PW)
    pg.click("button[type=submit]"); pg.wait_for_load_state("networkidle"); time.sleep(3)
    for name, path in [("langfuse-traces", "traces"), ("langfuse-sessions", "sessions"), ("langfuse-users", "users")]:
        pg.goto(f"http://localhost:3100/project/{PROJ}/{path}", wait_until="networkidle"); time.sleep(4)
        pg.screenshot(path=f"{OUT}/{name}.png")
        print("saved", name, pg.url)
    b.close()
