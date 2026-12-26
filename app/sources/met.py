"""The Metropolitan Museum of Art, open access (https://metmuseum.github.io): no key. The search gives numbers; each work is one more
question, so only a few are asked for, all at once."""
import re
from concurrent.futures import ThreadPoolExecutor
from .common import Quiet, ask, piece

NAME, KIND = "The Met", "picture"
API = "https://collectionapi.metmuseum.org/public/collection/"


def search(q, n=6):
    ids = ask(API + "v1.1/search", hasImages="true", isPublicDomain="true", q=q, limit=n + 4).get("objectIDs") or []

    def one(i):
        try:
            return ask(f"{API}v1/objects/{int(i)}")
        except Quiet:
            return {}
    with ThreadPoolExecutor(5) as pool:
        return parse(w for w in pool.map(one, ids[:n + 4]) if about(w, q))[:n]


def about(w, q):
    """Its search also finds a word in the notes on the frame: the work itself, its maker or its subject has to have one of them."""
    said = " ".join(str(w.get(k) or "") for k in ("title", "artistDisplayName", "culture", "period", "objectName", "classification", "medium")) + " ".join(t.get("term", "") for t in w.get("tags") or [])
    return any(x[:max(4, len(x) - 2)] in said.lower() for x in re.findall(r"\w{3,}", q.lower()))


def parse(works):
    return [piece(KIND, w["title"], w["objectURL"], w.get("artistDisplayName") or w.get("culture") or "", NAME, w["primaryImageSmall"], w.get("objectDate") or "", w.get("medium") or "", licence="Public domain")
            for w in works if w.get("isPublicDomain") and w.get("primaryImageSmall") and w.get("title") and w.get("objectURL")]
