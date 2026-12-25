#!/usr/bin/env python3
"""Period a history book covers → data/periods.json {id: {from, to}}. Local only; nothing written to Readwise.
Asks Claude (CLI login). Books on the History shelf or tagged history/biography/war. null where the book is not about a period."""
import getpass, json, pathlib, shutil, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/periods.json"
CLAUDE = shutil.which("claude") or f"/etc/profiles/per-user/{getpass.getuser()}/bin/claude"
TAGS = {"history", "biography", "war", "memoir", "world-war-ii", "world-war-i", "ancient"}
SYSTEM = ("For each numbered book give the span of history it is ABOUT (not when it was written): from = first year, to = last year "
          "(negative for BCE). A biography covers its subject's life. A survey covers its whole span (e.g. a history of England: 400 to 2000). "
          "Use null for both when the book is not about a datable period (theory, fiction, how-to). Titles may be messy. Do not guess wildly.")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["works"], "properties": {"works": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["i", "from", "to"],
    "properties": {"i": {"type": "integer"}, "from": {"type": ["integer", "null"]}, "to": {"type": ["integer", "null"]}}}}}}


def ask(batch):
    prompt = "\n".join(f"{i} | {d['t'][:90]} | {d['a'][:50]} | {' '.join(d['tags'][:8])}" for i, d in batch)
    out = subprocess.run(
        [CLAUDE, "-p", "--model", "claude-sonnet-5-5", "--output-format", "json", "--no-session-persistence",
         "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "",
         "--json-schema", json.dumps(SCHEMA), "--system-prompt", SYSTEM, prompt],
        capture_output=True, text=True, timeout=300, cwd="/tmp")
    return (json.loads(out.stdout).get("structured_output") or {}).get("works", [])


def main():
    lib = json.loads((ROOT / "app/data/library.js").read_text()[len("window.LIB = "):-2])
    shelf = set(next((s["ids"] for s in lib["shelves"] if s["name"] == "History"), []))
    docs = lib["docs"]
    known = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = [(i, d) for i, d in enumerate(docs) if d["kind"] == "book" and d["id"] not in known and (d["id"] in shelf or TAGS & set(d["tags"]))]
    for n in range(0, len(todo), 40):
        try:
            for w in ask(todo[n:n + 40]):
                if 0 <= w["i"] < len(docs):
                    known[docs[w["i"]]["id"]] = {"from": w["from"], "to": w["to"]}
        except Exception as e:
            print("batch failed:", type(e).__name__, e, flush=True)
        OUT.write_text(json.dumps(known, indent=0))
        print(f"{min(n + 40, len(todo))}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
