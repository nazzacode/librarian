"""What every source shares: one careful way out to the network, and the shape of a piece. Stdlib only."""
import hashlib, html, ipaddress, json, os, re, socket, time, urllib.error, urllib.parse, urllib.request

UA = "Librarian/0.3 (a reader's own library tool)"   # says what it is, not whose
LIMIT = 12_000_000
KINDS = ("book", "essay", "picture", "paper", "link")


class Quiet(Exception):
    """Something to tell the reader in a few words, not a fault in the app."""


def outside(url):
    """Only the open web: http(s), and never an address on this machine or its own network, whatever a page or a feed points at."""
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise Quiet("that is not a web address")
    if os.environ.get("LIBRARIAN_SOURCES_LOCAL") == "1":   # the tests' stand-ins
        return url
    try:
        found = {a[4][0] for a in socket.getaddrinfo(u.hostname, u.port or 443, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        raise Quiet("there is no such site") from None
    if not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in found):
        raise Quiet("that address is not on the open web")
    return url


class Careful(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, outside(newurl))


WAY = urllib.request.build_opener(Careful)


def ascii_url(url):
    """'…/Café?q=a b' → what may be put on the wire."""
    u = urllib.parse.urlsplit(url.strip())
    try:
        host = u.netloc.encode("idna").decode() if not u.netloc.isascii() else u.netloc
    except UnicodeError:
        raise Quiet("that is not a web address") from None
    return urllib.parse.urlunsplit((u.scheme, host, urllib.parse.quote(u.path, safe="/%:@!$&'()*+,;=~-._"), urllib.parse.quote(u.query, safe="=&%/:?@!$'()*+,;~-._[]"), ""))


def fetch(url, timeout=7, headers=None, limit=LIMIT):
    """→ (bytes, where it ended up, headers). timeout is for the whole answer, not for each piece of it: a source that drips is as slow
    as one that is silent. 304 → (None, url, headers)."""
    end = time.monotonic() + timeout
    req = urllib.request.Request(outside(ascii_url(url)), headers={"User-Agent": UA, "Accept": "*/*", **(headers or {})})
    try:
        with WAY.open(req, timeout=timeout) as r:
            got = b""
            while chunk := r.read1(1 << 16):
                got += chunk
                if len(got) > limit:
                    raise Quiet("too big to read")
                if time.monotonic() > end:
                    raise TimeoutError
            return got, r.url, r.headers
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return None, url, e.headers
        raise Quiet({429: "asks us to wait", 403: "does not let programs in", 401: "wants a login", 404: "nothing at that address", 410: "nothing at that address"}.get(e.code, "is having trouble" if e.code >= 500 else f"said {e.code}")) from None
    except (OSError, ValueError) as e:   # URLError and TimeoutError are OSErrors
        raise Quiet("did not answer") from e


def ask(url, **q):
    """A question to an API → its JSON."""
    head = q.pop("headers", None)
    try:
        return json.loads(fetch(url + ("?" + urllib.parse.urlencode(q, doseq=True) if q else ""), headers=head)[0])
    except ValueError:
        raise Quiet("gave an answer that could not be read") from None


GONE = re.compile(r"<(script|style|svg|figcaption|button|form|noscript)\b.*?</\1\s*>|<!--.*?-->", re.S | re.I)
BREAK = re.compile(r"</?(p|div|br|li|h[1-6]|blockquote|tr|figure|ul|ol|hr|section|article)\b[^>]*>", re.I)


def words(markup, keep_lines=False):
    """HTML → plain words. Nothing from outside is ever put on the page as HTML."""
    s = GONE.sub(" ", markup or "")
    s = html.unescape(re.sub(r"<[^>]*>", "", BREAK.sub("\n\n", s)))
    s = re.sub(r"[ \t\r\f\v\u00a0\u200b\ufeff\u00ad]+", " ", s)
    return re.sub(r" ?\n\s*\n\s*", "\n\n", s).strip() if keep_lines else re.sub(r"\s+", " ", s).strip()


def short(s, n=300):
    """The first sentences that fit, else a clean cut."""
    s = re.sub(r"\s+", " ", s or "").strip()
    if len(s) <= n:
        return s
    end = max((m.end() for m in re.finditer(r"[.!?][”\"’)]?(?= )", s[:n])), default=0)
    return s[:end] if end > n * .4 else s[:n].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def web(url, base=""):
    """An address a page may link to, or nothing: never javascript: or a path into this machine."""
    try:
        url = urllib.parse.urljoin(base, html.unescape((url or "").strip()))
        return url if urllib.parse.urlsplit(url).scheme in ("http", "https") and urllib.parse.urlsplit(url).hostname else ""
    except ValueError:
        return ""


def piece(kind, title, url, by="", source="", img="", date="", sum="", **more):
    """The one shape. key comes from the address, so the same thing met twice is the same piece."""
    url = web(url)
    tidy = re.sub(r"^https?://(www\.)?|[?&](utm_[^&]*|ref=[^&]*)|#.*$|/$", "", url)
    return {"key": f"{kind[0]}-{hashlib.sha1(tidy.encode()).hexdigest()[:14]}", "kind": kind, "title": words(title)[:300] or url, "by": words(by)[:160], "source": source, "url": url,
            "img": web(img), "date": str(date or "")[:20], "sum": sum if len(sum or "") <= 340 else short(sum), **{k: v for k, v in more.items() if v not in (None, "")}}
