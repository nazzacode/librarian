#!/usr/bin/env nix-shell
#!nix-shell -i python3 -p "python3.withPackages (p: [ p.playwright ])"
"""Create Reader filtered views headlessly via the UI (no public API for views).

usage: make_views.py [--apply]   default: preview counts only
"""
import shutil, pathlib, re, sys, urllib.parse
from playwright.sync_api import sync_playwright

PROFILE = pathlib.Path.home() / ".local/share/agent-browser/profile"
CHROME = shutil.which("google-chrome-stable") or shutil.which("chromium") or "google-chrome"

VIEWS = [(n, q) for n, q in (a.split("=", 1) for a in sys.argv[1:] if "=" in a)] or [
    ("📚 Books · unread", "category:epub AND progress:0 AND in:later"),
    # without a location clause this returns nothing (Reader bug?)
    ("📖 Books · reading", "category:epub AND progress__gt:1 AND progress__lt:95 AND in:later"),
    ("✅ Books · finished", "category:epub AND progress__gte:95"),
    ("💎 Most highlighted", "highlights__gt:10"),
    ("🕰 Rediscover", 'progress:0 AND saved__before:"6 months ago" AND in:later'),
    ("📜 Long articles", "category:article AND words__gt:5000 AND progress:0"),
    # no "Untagged": has: can't be negated (has__not, NOT, - all fail)
]


def count(page):
    for _ in range(20):  # list renders lazily; Count badge can take a while
        page.wait_for_timeout(1000)
        m = re.search(r"Count:\s*(\d+)", page.inner_text("body"))
        if m:
            return int(m.group(1))
    return None


def main(apply):
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(PROFILE), executable_path=CHROME, headless=True,
            viewport={"width": 1440, "height": 900}, args=["--password-store=basic"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.on("request", lambda r: print("  WRITE", r.method, r.url.split("?")[0], (r.post_data or "")[:1500])
                if r.method != "GET" and "readwise.io/reader/api" in r.url else None)
        for name, query in VIEWS:
            page.goto("https://read.readwise.io/filter/" + urllib.parse.quote(query), wait_until="domcontentloaded")
            page.wait_for_function("!document.body.innerText.includes('Adding documents')", timeout=180000)
            n = count(page)
            print(f"{n!s:>5}  {name:22} {query}", flush=True)
            if apply and n:
                page.get_by_text("Save view", exact=True).first.click()
                page.wait_for_timeout(800)
                page.keyboard.insert_text(name)
                page.wait_for_timeout(1500)  # Enter too soon truncates the name
                page.keyboard.press("Enter")
                page.wait_for_timeout(2500)
                print(f"       saved → {page.url}", flush=True)
        ctx.close()


if __name__ == "__main__":
    main("--apply" in sys.argv)
