#!/usr/bin/env nix-shell
#!nix-shell -i python3 -p "python3.withPackages (p: [ p.playwright ])"
"""Headless Reader probe: load agent-browser logins, open URL, screenshot + log API calls.

usage: probe.py URL [OUT_PREFIX]
"""
import shutil, json, pathlib, sys
from playwright.sync_api import sync_playwright

STATE = pathlib.Path.home() / ".local/share/agent-browser/state.json"
CHROME = shutil.which("google-chrome-stable") or shutil.which("chromium") or "google-chrome"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data/probe"


def main(url, prefix="probe"):
    OUT.mkdir(parents=True, exist_ok=True)
    calls = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, headless=True)
        ctx = browser.new_context(storage_state=str(STATE), viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.on("request", lambda r: calls.append(f"{r.method} {r.url}") if "/api/" in r.url or "/reader/" in r.url else None)
        page.goto(url, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)
        page.screenshot(path=str(OUT / f"{prefix}.png"))
        (OUT / f"{prefix}.txt").write_text(page.inner_text("body")[:20000])
        print("url:", page.url)
        print("\n".join(sorted(set(c.split("?")[0] for c in calls))[:60]))
        browser.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
