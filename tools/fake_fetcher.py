#!/usr/bin/env python3
"""Stand-in for a real book fetcher, so the Librarian UI can be built and tested. Same contract as app/providers.py Command:

  fake_fetcher.py search "<query>"         → JSON list of results (invented editions of whatever was asked for)
  fake_fetcher.py get '<book JSON>' --out <dir>   → writes a one-page placeholder .epub, prints {"path": ...}  (a bare id also works)

Nothing is downloaded from anywhere."""
import json, pathlib, sys, zipfile


def search(q):
    return [{"id": f"fake:{q}:{i}", "title": q.title(), "author": "Unknown Author", "year": y, "format": fmt, "size": size, "cover": ""}
            for i, (y, fmt, size) in enumerate([(1999, "epub", "0.6 MB"), (2012, "epub", "1.4 MB"), (2012, "pdf", "9.8 MB")])]


def get(book_id, out):
    if book_id.lstrip().startswith("{"):   # the whole book object from search, as the contract hands it back
        book_id = json.loads(book_id).get("id", book_id)
    title = book_id.split(":")[1].title() if book_id.count(":") >= 2 else book_id
    path = pathlib.Path(out) / f"{title} (placeholder).epub"
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("content.opf", f'<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">{book_id}</dc:identifier><dc:title>{title}</dc:title><dc:language>en</dc:language></metadata><manifest><item id="p" href="p.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="p"/></spine></package>')
        z.writestr("p.xhtml", f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>{title}</title></head><body><h1>{title}</h1><p>Placeholder written by fake_fetcher.py.</p></body></html>')
    return {"path": str(path)}


if __name__ == "__main__":
    a = sys.argv[1:]
    print(json.dumps(search(a[1]) if a[:1] in (["search"], ["author"]) else get(a[1], a[a.index("--out") + 1]) if a[:1] == ["get"] else {"error": "usage: search <q> | get <id> --out <dir>"}))
