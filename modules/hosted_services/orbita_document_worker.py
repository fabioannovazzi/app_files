"""Run with an operator-selected interpreter. No product application imports."""

from pathlib import Path
import json, sys, os
from contextlib import redirect_stdout

if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        for kind, limit in [
            (resource.RLIMIT_CPU, 120),
            (resource.RLIMIT_AS, 4 * 1024**3),
            (resource.RLIMIT_FSIZE, 64 * 1024**2),
        ]:
            soft, hard = resource.getrlimit(kind)
            if soft == resource.RLIM_INFINITY or soft > limit:
                resource.setrlimit(kind, (limit, hard))
    root = Path(__file__).resolve().parents[2]
    modules = root / "modules"
    if not (modules / "vera_documents").is_dir():
        modules = root / "plugins/_shared/vendor/modules"
    sys.path.insert(0, str(modules))
    from vera_documents.reader import read

    with redirect_stdout(sys.stderr):
        result = read(
            sys.argv[1],
            sys.stdin.buffer.read(),
            ocr=os.environ.get("ORBITA_OCR") == "1",
            lang=os.environ.get("ORBITA_OCR_LANG", "it"),
        )
    print(json.dumps(result, ensure_ascii=True))
