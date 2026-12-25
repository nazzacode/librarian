"""Where the library keeps its things. LIBRARY_DATA moves all of it (the demo uses that), so a copy never touches the real one."""
import os, pathlib

APP = pathlib.Path(__file__).resolve().parent
ROOT = APP.parent
OWN = not os.environ.get("LIBRARY_DATA")   # False in the demo and in any other set-aside copy
DATA = ROOT / "data" if OWN else pathlib.Path(os.environ["LIBRARY_DATA"]).resolve()
BUILT = APP / "data/library.js" if OWN else DATA / "library.js"
DEMO = os.environ.get("LIBRARY_DEMO") == "1"


def books():
    """The built library as the front end sees it: {docs, hl, shelves}."""
    import json
    return json.loads(BUILT.read_text()[len("window.LIB = "):-2])
