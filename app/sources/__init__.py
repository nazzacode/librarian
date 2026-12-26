"""Places outside that can be asked. One file each, all the same shape:

  NAME     what it is called on the page
  KIND     what it gives: essay · picture · paper · link
  search(words, n) → [piece]      asks, and hands the answer to parse
  parse(...) → [piece]            no network; tested on a saved answer in tests/fixtures/

A piece: {key, kind, title, by, source, url, img, date, sum, …} made by common.piece. To add a source: a file here and its name in ALL.
Which kinds are asked, the time each gets, and what is remembered: app/look.py."""
from . import arena, artic, arxiv, commons, feed, hackernews, met, substack  # noqa: F401

ALL = {"substack": substack, "artic": artic, "met": met, "commons": commons, "arxiv": arxiv, "hackernews": hackernews, "arena": arena}
