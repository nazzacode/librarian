"""Covers at the size they are shown. Reader's originals run to 10 MB each (101 MB for the library); a small copy is
made once with ImageMagick and kept in data/thumbs/. A dead or blank image → None, and the app draws a first page instead."""
import hashlib, os, pathlib, shutil, subprocess, sys, threading, urllib.error, urllib.request

APP = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(APP))
import paths as paths_  # noqa: E402

DIR = paths_.DATA / "thumbs"
SIZES = (320, 800)
MAGIC = ((b"\xff\xd8\xff", "jpeg"), (b"\x89PNG", "png"), (b"GIF8", "gif"))
busy = threading.Semaphore(4)
MAGICK = shutil.which("magick")


def kind(data):
    """By content, never by name: only plain picture formats are handed to ImageMagick."""
    return next((k for m, k in MAGIC if data.startswith(m)), None) or \
        ("webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else "avif" if data[4:12] == b"ftypavif" else
         "rsvg" if b"<svg" in data[:2000] else None)   # Standard Ebooks covers are 1 MB SVGs; librsvg opens nothing outside the file


def paths(url):
    name = hashlib.sha1(url.encode()).hexdigest()[:20]
    return {w: DIR / f"{name}-{w}.webp" for w in SIZES}, DIR / f"{name}.bad"


def original(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read(25_000_000)


def make(url, get=original):
    files, bad = paths(url)
    DIR.mkdir(parents=True, exist_ok=True)
    try:
        data = get(url)
    except urllib.error.HTTPError as e:
        if e.code in (403, 404, 410):
            bad.write_text(str(e.code))
        return
    fmt = kind(data)
    if not fmt:
        bad.write_text("not a picture")
        return
    run = lambda args, data: subprocess.run([MAGICK, *args], input=data, capture_output=True, timeout=60, check=True, env={**os.environ, "MAGICK_THREAD_LIMIT": "1"}).stdout
    look = run([f"{fmt}:-[0]", "-resize", "400x", "-colorspace", "Gray", "-format", "%[fx:mean] %[fx:standard_deviation]", "info:"], data)
    mean, sd = map(float, look.split()[:2])
    if sd < .06 and mean > .95:
        bad.write_text("blank")
        return
    for w, f in files.items():
        tmp = f.with_suffix(f".{threading.get_ident()}.part")
        tmp.write_bytes(run([f"{fmt}:-[0]", "-auto-orient", "-resize", f"{w}x>", "-strip", "-quality", "80", "webp:-"], data))
        tmp.replace(f)


def get(url, w, get=original):
    """→ path of the small copy, or None when there is no usable picture. get(url) → bytes fetches one that is not here yet."""
    if not MAGICK or not url.startswith(("https://", "http://")):
        return None
    w = min(SIZES, key=lambda s: abs(s - w))
    files, bad = paths(url)
    if not files[w].exists() and not bad.exists():
        with busy:
            if not files[w].exists() and not bad.exists():
                make(url, get)
    return files[w] if files[w].exists() else None


def warm(urls):
    """Make every small copy ahead of time, four at a time."""
    from concurrent.futures import ThreadPoolExecutor

    def one(u):
        try:
            get(u, SIZES[0])
        except Exception as e:
            print("cover:", type(e).__name__, u[:90], flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, urls))
