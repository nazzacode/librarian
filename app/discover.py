"""Today: a few new pieces from what you follow, a few near what you liked, one picture. It is made once a day, kept in data/today.json,
and does not change under you; "a few more" adds a handful, "not for me" takes one away.

Why a piece is shown is worked out here, in words that can be checked:
  mentions …     the piece names an author or a title you liked
  near …: a, b   it shares telling words with that book's title, subjects, summary; the words are shown
Liked = a favourite, four or five stars, or on one of your lists. No likes yet → what you finished. Nothing of this leaves the machine."""
import collections, datetime as dt, json, math, os, pathlib, re, threading

import catalogue, follow, paths, similar, sync
from catalogue import plain
from sources import artic
from sources.common import Quiet

FILE = pathlib.Path(os.environ.get("LIBRARIAN_TODAY") or paths.DATA / "today.json")
FEW = 5
lock = threading.RLock()
# what to ask the museum for, one a day: quiet things, and none of them says anything about you
THEMES = ("woman reading", "harbour evening", "library interior", "still life books", "garden", "lamp light", "snow", "window", "letter", "map", "orchard", "study desk", "river", "moonlight", "market street", "bridge", "clouds", "music lesson", "winter landscape", "workshop")
STOP = set("""about above after again against almost alone along already also although always among another anything around away back became because become been before began being below best better between both
called came cannot case certain come comes common could days dear deal does doing done down each early either else enough even ever every everything example face fact feel felt find first form found from full gave general
give given goes going good great half hand hands have having head hear heard held hence here high himself hold home hour house however human idea indeed into itself just keep kept kind knew know known large last later least
left less life like line little live long look made make makes making many matter mean means merely might mind mine more most much must myself name near nature never next night nothing number often once only open order other others
ought ourselves over part perhaps person place point poor power present quite rather read reader reading real really reason right round said same second seem seemed seems seen sense several shall short should show side since small some
something soon sort stand state still subject such sure take taken tell than that their them themselves then there therefore these they thing things think this those though thought three through thus till time together told took toward
towards true truth turn under until upon used useful very want water well went were what when where whether which while white whole whom whose will with within without woman women word words work world would year years young your
fiction classics novel book books chapter british american english french russian german history essay essays author story century star fave""".split())
STAR = re.compile(r"^[45]-star$")


def liked(docs, lists):
    """What your library says you liked, strongest first → [{title, by, id, about}]"""
    out = {}
    for d in docs:
        n = 3 * ("fave" in d["tags"]) + sum(2 + (t[0] == "5") for t in d["tags"] if STAR.match(t))
        if n:
            out[d["id"]] = (n, d)
    if not out:
        out = {d["id"]: (1, d) for d in docs if d["p"] >= .95}
    listed = {i.get("doc") for l in lists for i in l["items"]}
    for d in docs:
        if d["id"] in listed:
            out[d["id"]] = (out.get(d["id"], (0, d))[0] + 2, d)
    best = [d for _, d in sorted(out.values(), key=lambda x: (-x[0], x[1].get("last") or "", x[1]["t"]))][:60]
    return [{"title": d["t"], "by": d["a"], "id": d["id"], "kind": d["kind"], "about": " ".join([d["t"], *[t.replace("-", " ") for t in d["tags"] if not STAR.match(t)]])} for d in best]   # its title and subjects; the words of a blurb are chance


tokens = lambda s: [w for w in plain(s).split() if len(w) > 3 and w not in STOP and not w.isdigit()]


def near(likes, pieces, n=FEW):
    """→ [(piece key, why)], at most one for each thing you liked and two from one source. pieces = [{key, title, by, text, source}]"""
    texts = [(p, " " + plain(f"{p['title']} {p['text']}") + " ", collections.Counter(tokens(p["title"] * 3 + " " + p["text"]))) for p in pieces]
    seen = collections.Counter(w for _, _, c in texts for w in c)
    rare = {w: math.log(len(texts) / k) for w, k in seen.items() if k <= max(3, len(texts) * .2)}
    found = []
    for like in likes:
        name, title = plain(like["by"]), plain(re.sub(r"[:(\[].*", "", like["title"]))
        words = {w for w in tokens(like["about"]) if w in rare}
        for p, text, c in texts:
            if plain(p["title"]) == title or (name and plain(p["by"]) == name):
                continue
            said = f"mentions {like['by']}" if " " in name and f" {name} " in text else f"mentions {like['title']}" if (title.count(" ") >= 1 and len(title) > 9 and f" {title} " in text) else ""
            shared = sorted((w for w in words if c[w] > 1), key=lambda w: -rare[w] * min(c[w], 4))
            score = sum(rare[w] * (1 + math.log(min(c[w], 6))) for w in shared) / math.sqrt(1 + len(words) / 12) + (9 if said else 0)
            if said or (len(shared) >= 2 and score > 6):   # one word in common is chance
                found.append((score, p["key"], p["source"], like["title"], said or f"near {like['title']}: {', '.join(as_written(w, p) for w in shared[:3])}"))
    out, used, by = [], set(), collections.Counter()
    for score, key, source, title, why in sorted(found, key=lambda x: -x[0]):
        if key in {k for k, _ in out} or title in used or by[source] >= 2:
            continue
        used.add(title)
        by[source] += 1
        out.append((key, why))
        if len(out) == n:
            break
    return out


def as_written(word, p):
    """'dostoevsky' → 'Dostoevsky': the way the piece itself writes it."""
    m = re.search(rf"\b{re.escape(word)}\b", p["text"] + " " + p["title"], re.I)
    return m.group(0) if m and not m.group(0).isupper() else word


def fresh(skip, n=FEW):
    """The newest unseen piece of each source, newest source first; a second from anyone only when all have had a turn."""
    rows = follow.db().execute("""select p.key, p.date, p.source, p.pos, s.kind from pieces p join sources s on s.id = p.source where p.state = ''
                                  order by case when s.kind = 'link' then p.pos else 0 end, p.date desc, p.pos""").fetchall()
    by = collections.defaultdict(list)
    for r in rows:
        if r["key"] not in skip:
            by[r["source"]].append(r)
    turns = [[rs[i] for rs in by.values() if len(rs) > i] for i in range(n)]
    return [r["key"] for t in turns for r in sorted(t, key=lambda r: r["date"], reverse=True)][:n]


def pool(skip):
    """The unseen pieces that have words of their own."""
    return [{**json.loads(r["piece"]), "text": r["text"][:24000], "source": r["source"]} for r in follow.db().execute("select piece, text, source from pieces where state = '' and length(text) > 400 order by date desc limit 700") if json.loads(r["piece"])["key"] not in skip]


def books(likes, day, ask=False, n=3):
    """A book near each of a few you liked, a different few each day. Only what is already known here, unless somebody asked."""
    out, some = [], [l for l in likes if l["kind"] == "book"]
    if not some:
        return out
    turn = day.toordinal() * n % len(some)
    for l in (some[turn:] + some[:turn])[:n if ask else 12]:
        try:
            got = similar.similar(l["title"], l["by"], ask=ask or (paths.DEMO and similar.shipped(l["title"], l["by"])))
        except Exception:   # Open Library is slow or down
            got = None
        pick = next((b for b in got or [] if b["key"] not in {o["book"]["key"] for o in out}), None)
        if pick:
            out.append({"book": pick, "why": f"near {l['title']}"})
        if len(out) == n:
            break
    return out


def picture(day):
    """One work in the public domain. In the sample library, one that came with it."""
    if paths.DEMO:
        own = json.loads((paths.ROOT / "demo/pictures.json").read_text())
        return own[day.toordinal() % len(own)]
    try:
        got = [p for p in artic.search(THEMES[day.toordinal() % len(THEMES)], 12) if p["by"]]
    except Quiet:
        return None
    return got[day.toordinal() // len(THEMES) % len(got)] if got else None


def load():
    try:
        return json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}


def save(t):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    sync.replace(FILE, json.dumps(t, indent=1, ensure_ascii=False))


def today(docs, lists, more=False, ask=False, pic=False, day=None):
    """→ {day, new: [piece], near: [piece with why, or {book, why}], picture, books: was a book found near anything}
    Only pic (the day's picture, asked for apart so that nothing waits for it) and ask (books near your books) go outside, once each."""
    day = day or dt.date.today()
    with lock:
        t, likes = load(), None
        if t.get("day") != day.isoformat() or (not t["new"] and follow.db().execute("select 1 from pieces where state = '' limit 1").fetchone()):
            likes, new = liked(docs, lists), fresh(set())
            t = {"day": day.isoformat(), "new": new, "near": near(likes, pool(set(new))), "books": books(likes, day), "picture": t.get("picture") if t.get("day") == day.isoformat() else None}
        if more:
            likes, have = likes or liked(docs, lists), {*t["new"], *(k for k, _ in t["near"])}
            new = fresh(have)
            t["new"] += new
            t["near"] += near(likes, pool(have | set(new)))
        save(t)
    if (ask and not t["books"]) or (pic and not t["picture"]):
        got = {"books": books(likes or liked(docs, lists), day, ask=True)} if ask else {"picture": picture(day)}
        with lock:
            t = {**load(), **got}
            save(t)
    if t["picture"]:
        follow.meet([t["picture"]])
    show = lambda k: (p := follow.known(k)) and p.get("state") != "passed" and p
    have = catalogue.marks()
    rows = [b for b in t["books"] if have.get(b["book"]["key"], {}).get("mark") not in ("owned", "rejected")]
    return {"day": t["day"], "new": [p for k in t["new"] if (p := show(k))], "near": mix([{**p, "why": why} for k, why in t["near"] if (p := show(k))], rows), "picture": t["picture"], "books": bool(t["books"])}


def mix(pieces, books):
    """Two pieces, a book, two pieces, a book: neither kind pushes the other off the end."""
    out, books = [], list(books)
    for i, p in enumerate(pieces):
        out += [p, *([books.pop(0)] if i % 2 and books else [])]
    return out + books
