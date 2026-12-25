#!/usr/bin/env python3
"""Political leaning of a work → data/leaning.json {id: {lean: left|right|neither|null}}. Local only; nothing written to Readwise.
Asks Claude (CLI login). Works on the Politics shelf or with a political tag."""
import getpass, json, pathlib, shutil, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/leaning.json"
CLAUDE = shutil.which("claude") or f"/etc/profiles/per-user/{getpass.getuser()}/bin/claude"
TAGS = {"politics", "political-theory", "revolution", "governance", "economics", "socialism", "liberalism", "reactionary", "ideology", "elite-theory"}
SYSTEM = ("For each numbered work say where it leans politically, as its author argued and as it is usually read: "
          "lean = 'left', 'right', or 'neither' (classical, descriptive, or genuinely mixed). Use null when you do not know the work. Do not guess.")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["works"], "properties": {"works": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["i", "lean"],
    "properties": {"i": {"type": "integer"}, "lean": {"type": ["string", "null"]}}}}}}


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
    shelf = set(next((s["ids"] for s in lib["shelves"] if s["name"] == "Politics"), []))
    docs = lib["docs"]
    known = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = [(i, d) for i, d in enumerate(docs) if d["id"] not in known and (d["id"] in shelf or TAGS & set(d["tags"]))]
    for n in range(0, len(todo), 40):
        try:
            for w in ask(todo[n:n + 40]):
                if 0 <= w["i"] < len(docs):
                    known[docs[w["i"]]["id"]] = {"lean": w["lean"]}
        except Exception as e:
            print("batch failed:", type(e).__name__, e, flush=True)
        OUT.write_text(json.dumps(known, indent=0))
        print(f"{min(n + 40, len(todo))}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
