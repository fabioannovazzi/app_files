"""Keep the web identity consistent, including OAuth and browser journals."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "static/css"
WEB = ROOT / "modules/hosted_services"


def test_shared_identity():
    files = list(WEB.glob("orbita*.html")) + [
        WEB / "orbita_grants.py",
    ]
    assert WEB / "orbita_workspace.html" in files
    for file in files:
        text = file.read_text()
        assert "/static/css/orbita-brand.css" in text, file
        assert 'class="orbita-brand"' in text, file
        assert "/static/css/orbita-mark.svg" not in text, file
        assert 'class="brand" href' not in text
        assert not re.search(
            r"\.brand::?before|\.orbita-brand::?before|#006557|#e8f1ed|Georgia,serif",
            text,
        ), file
    style = (CSS / "orbita-brand.css").read_text()
    assert "--blue: #002060" in style
    assert "orbita-mark.svg" not in style
    assert (CSS / "orbita-instrument-sans.woff2").read_bytes()[:4] == b"wOF2"
    assert not re.search(r"\.orbita-brand::?(before|after)", style)
