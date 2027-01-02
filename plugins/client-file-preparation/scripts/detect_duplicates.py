from pathlib import Path
import sys

for _root in (
    Path(__file__).resolve().parents[1] / "vendor/modules",
    Path(__file__).resolve().parents[3] / "vendor/modules",
    Path(__file__).resolve().parents[2] / "_shared/vendor/modules",
):
    if (_root / "vera_documents").is_dir():
        if str(_root) not in sys.path:
            sys.path.insert(0, str(_root))
        break
from vera_documents import detect_duplicates as _shared

sys.modules[__name__] = _shared
