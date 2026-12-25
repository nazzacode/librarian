#!/usr/bin/env nix-shell
#!nix-shell -i python3 -p "python3.withPackages (p: [ p.playwright ])"
"""Headless Reader on the agent-browser profile (already synced, no focus steal).

usage: ui.py URL PREFIX [click-text ...]
Opens URL, clicks each visible text in order, screenshots, logs non-GET /reader/api calls + bodies.
"""
import shutil, pathlib, sys
from playwright.sync_api import sync_playwright

PROFILE = pathlib.Path.home() / ".local/share/agent-browser/profile"
CHROME = shutil.which("google-chrome-stable") or shutil.which("chromium") or "google-chrome"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data/probe"


def log_write(req):
    if req.method != "GET" and "readwise.io" in req.url and "sentry" not in req.url:
        print("WRITE", req.method, req.url.split("?")[0], (req.post_data or "")[:3000])


def main(url, prefix, *clicks):
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE), executable_path=CHROME, headless=True,
            viewport={"width": 1440, "height": 900}, args=["--password-store=basic"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.on("request", log_write)
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_function("!document.body.innerText.includes('Adding documents')", timeout=180000)
        page.wait_for_timeout(4000)
        for i, text in enumerate(clicks):
            if text.startswith("type:"):
                page.keyboard.type(text[5:])
            elif text.startswith("key:"):
                page.keyboard.press(text[4:])
            else:
                page.get_by_text(text, exact=True).first.click()
            page.wait_for_timeout(2500)
            page.screenshot(path=str(OUT / f"{prefix}-{i}.png"))
        page.screenshot(path=str(OUT / f"{prefix}.png"))
        (OUT / f"{prefix}.txt").write_text(page.inner_text("body")[:20000])
        print("url:", page.url)
        ctx.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
