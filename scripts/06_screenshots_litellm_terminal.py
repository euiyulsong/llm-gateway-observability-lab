"""LiteLLM admin UI (virtual keys) screenshot + terminal-style screenshots of test output."""
import os, subprocess, time, html, sys
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "screenshots")
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome")
MASTER = os.environ["LITELLM_MASTER_KEY"]

def run(script):
    r = subprocess.run([sys.executable, os.path.join(HERE, script)], capture_output=True, text=True, timeout=110)
    return (r.stdout + r.stderr).strip()

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1500, "height": 900})
    pg.goto("http://localhost:4000/ui", wait_until="networkidle"); time.sleep(2)
    pg.screenshot(path=f"{OUT}/litellm-ui-login.png")
    try:
        pg.fill("input[name=username]", "admin"); pg.fill("input[name=password]", MASTER)
        pg.keyboard.press("Enter"); pg.wait_for_load_state("networkidle"); time.sleep(3)
        pg.goto("http://localhost:4000/ui/?page=api-keys", wait_until="networkidle"); time.sleep(4)
        pg.screenshot(path=f"{OUT}/litellm-virtual-keys.png")
        print("saved litellm-virtual-keys.png")
    except Exception as e:
        print("litellm ui login failed:", str(e)[:200])
    b.close()

# Terminal-style captures of the quick tests
tpl = """<html><body style="margin:0;background:#0d1117;color:#c9d1d9;font:14px/1.45 'DejaVu Sans Mono',monospace">
<div style="background:#161b22;padding:8px 14px;color:#8b949e;border-bottom:1px solid #30363d">$ {cmd}</div>
<pre style="margin:0;padding:14px 16px;white-space:pre-wrap">{body}</pre></body></html>"""
b = None
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
    for name, script, cmd in [
        ("test-throttle-keys", "03_keys_throttle.py", "python 03_keys_throttle.py"),
        ("test-portkey-loadbalance", "04_portkey_via_litellm.py", "python 04_portkey_via_litellm.py"),
        ("test-traffic-langfuse", "02_traffic_langfuse.py", "python 02_traffic_langfuse.py"),
    ]:
        body = html.escape(run(script))
        pg = b.new_page(viewport={"width": 1100, "height": 600})
        pg.set_content(tpl.format(cmd=html.escape(cmd), body=body))
        pg.screenshot(path=f"{OUT}/{name}.png", full_page=True)
        print("saved", name)
    b.close()
