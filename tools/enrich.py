#!/usr/bin/env python3
"""First-publication year + author birth year per book → data/enrich.json. Local only; nothing written to Readwise.
Reader's published_date on epubs is the edition date (Wigan Pier = 2010). Asks Claude (CLI login) in batches;
null where unsure. Re-run to fill gaps: known ids are skipped."""
import getpass, json, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data/enrich.json"
CLAUDE = shutil.which("claude") or f"/etc/profiles/per-user/{getpass.getuser()}/bin/claude"
SYSTEM = ("For each numbered work give: year = year the work was FIRST published or written in its original language "
          "(not this edition or translation; negative for BCE; for an article or report, its publication year), and "
          "born = birth year of the first-named author (negative for BCE). Use null when you are not confident. "
          "Titles may be messy file names. Never guess.")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["works"], "properties": {"works": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["i", "year", "born"],
    "properties": {"i": {"type": "integer"}, "year": {"type": ["integer", "null"]}, "born": {"type": ["integer", "null"]}}}}}}


def ask(batch):
    prompt = "\n".join(f"{i} | {d['t'][:90]} | {d['a'][:60]}" for i, d in batch)
    out = subprocess.run(
        [CLAUDE, "-p", "--model", "claude-sonnet-5-5", "--output-format", "json", "--no-session-persistence",
         "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--setting-sources", "",
         "--json-schema", json.dumps(SCHEMA), "--system-prompt", SYSTEM, prompt],
        capture_output=True, text=True, timeout=300, cwd="/tmp")
    return (json.loads(out.stdout).get("structured_output") or {}).get("works", [])


def main():
    docs = json.loads((ROOT / "app/data/library.js").read_text()[len("window.LIB = "):-2])["docs"]
    known = json.loads(OUT.read_text()) if OUT.exists() else {}
    todo = [(i, d) for i, d in enumerate(docs) if d["kind"] in ("book", "paper") and d["id"] not in known]
    for n in range(0, len(todo), 40):
        batch = todo[n:n + 40]
        try:
            for w in ask(batch):
                if 0 <= w["i"] < len(docs):
                    known[docs[w["i"]]["id"]] = {"year": w["year"], "born": w["born"]}
        except Exception as e:  # one bad batch must not lose the rest
            print("batch failed:", type(e).__name__, e, flush=True)
        OUT.write_text(json.dumps(known, indent=0))
        print(f"{min(n + 40, len(todo))}/{len(todo)}", flush=True)


if __name__ == "__main__":
    main()
