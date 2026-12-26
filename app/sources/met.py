"""The Metropolitan Museum of Art, open access (https://metmuseum.github.io): no key. The search gives numbers; each work is one more
question, so only a few are asked for, all at once."""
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
        return parse(pool.map(one, ids[:n + 4]))[:n]


def parse(works):
    return [piece(KIND, w["title"], w["objectURL"], w.get("artistDisplayName") or w.get("culture") or "", NAME, w["primaryImageSmall"], w.get("objectDate") or "", w.get("medium") or "", licence="Public domain")
            for w in works if w.get("isPublicDomain") and w.get("primaryImageSmall") and w.get("title") and w.get("objectURL")]
