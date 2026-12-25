#!/usr/bin/env python3
"""A library of any size, made by repeating the sample one: for measuring speed (tests/speed.js).
  python3 tests/big.py 3000 data/big3000
  LIBRARY_DATA=data/big3000 LIBRARY_DEMO=1 LIBRARY_SYNC_MIN=0 python3 app/server.py 8843"""
import datetime as dt, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
n, out = int(sys.argv[1]), pathlib.Path(sys.argv[2])
lib = json.loads((ROOT / "demo/library.js").read_text()[len("window.LIB = "):-2])
docs, k = [], len(lib["docs"])
for i in range(n):
    d, r = lib["docs"][i % k], i // k
    day = lambda s: (dt.date.fromisoformat(s) - dt.timedelta(days=r * 3)).isoformat() if s else s
    docs.append({**d, "id": f"{d['id']}-{r}", "t": d["t"] + (f" {r + 1}" if r else ""), "y": d["y"] and d["y"] - r % 40, "saved": day(d["saved"]), "last": day(d["last"])})
name = lambda x, r: f"{x}-{r}"
rounds = range((n + k - 1) // k)
have = {d["id"] for d in docs}
lib.update(docs=docs, hl={name(i, r): h for i, h in lib["hl"].items() for r in rounds if name(i, r) in have},
           shelves=[{**s, "ids": [name(i, r) for r in rounds for i in s["ids"] if name(i, r) in have]} for s in lib["shelves"]])
out.mkdir(parents=True, exist_ok=True)
(out / "library.js").write_text("window.LIB = " + json.dumps(lib, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(len(docs), "documents ·", sum(map(len, lib["hl"].values())), "highlights →", out)
