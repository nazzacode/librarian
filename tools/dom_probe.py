#!/usr/bin/env nix-shell
#!nix-shell -i python3 -p "python3.withPackages (p: [ p.playwright ])"
"""How does Reader render its document list? Virtualised? What's in IndexedDB? Read-only."""
import shutil, json, pathlib
from playwright.sync_api import sync_playwright

PROFILE = pathlib.Path.home() / ".local/share/agent-browser/profile"
CHROME = shutil.which("google-chrome-stable") or shutil.which("chromium") or "google-chrome"

JS = """async () => {
  const hit = [...document.querySelectorAll('h1,h2,h3,span,div,a')].find(e => e.children.length === 0 && /\\w{4,}/.test(e.textContent) && e.closest('ul,[role=list],[role=grid],[class*=List],[class*=list]'));
  const chain = [];
  for (let e = hit; e && chain.length < 9; e = e.parentElement) {
    const s = getComputedStyle(e);
    chain.push({tag: e.tagName, cls: String(e.className).slice(0, 80), h: Math.round(e.getBoundingClientRect().height),
                pos: s.position, top: s.top, transform: s.transform, kids: e.children.length});
  }
  const rows = [];
  const sample = rows.slice(0, 3).map(r => {
    const s = getComputedStyle(r), p = r.parentElement, ps = getComputedStyle(p);
    return {tag: r.tagName, cls: r.className.slice(0, 120), h: r.getBoundingClientRect().height,
            pos: s.position, transform: s.transform, top: s.top,
            parentCls: p.className.slice(0, 120), parentPos: ps.position, parentH: p.getBoundingClientRect().height};
  });
  const dbs = indexedDB.databases ? (await indexedDB.databases()).map(d => d.name) : [];
  return {url: location.href, hitText: hit && hit.textContent.slice(0, 60), chain, dbs,
          scrollers: [...document.querySelectorAll('*')].filter(e => {
            const s = getComputedStyle(e); return /(auto|scroll)/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 50;
          }).map(e => ({cls: e.className.toString().slice(0, 100), scrollH: e.scrollHeight, clientH: e.clientHeight, kids: e.children.length}))};
}"""

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(PROFILE), executable_path=CHROME, headless=True,
                                               viewport={"width": 1440, "height": 900})
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://read.readwise.io/filter/category%3Aepub", wait_until="domcontentloaded")
    page.wait_for_function("!document.body.innerText.includes('Adding documents')", timeout=180000)
    page.wait_for_timeout(5000)
    print(json.dumps(page.evaluate(JS), indent=1))
    ctx.close()
