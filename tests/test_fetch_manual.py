import io
import json
from pathlib import Path
import sys

import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill/appliance-kit/scripts"))
import fetch_manual


@pytest.mark.parametrize("model,text,hit", [
    ("ABC123", "Model ABC1239 owner's manual", False),
    ("ABC123", "ABC123\n2024 edition", True),
    ("GSD5560G00SS", "Models GSD 5560G00SS and GSD-5500", True),
    ("GSD5560G00SS", "GSD5599 owner's manual", False),
])
def test_model_boundaries(model, text, hit):
    assert bool(fetch_manual.found_patterns(model, text)) == hit


@pytest.mark.parametrize("text,verdict", [("ABC123", "ok"), ("XYZ999", "wrong-model")])
def test_download_cleans_temporary_file(tmp_path, monkeypatch, capsys, text, verdict):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), text)
        data = doc.tobytes()
    monkeypatch.setattr(fetch_manual.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(data))
    monkeypatch.setattr(sys, "argv", ["fetch", "https://example.invalid/manual.pdf", "--out-dir", str(tmp_path), "--model", "ABC123"])
    fetch_manual.main()
    result = json.loads(capsys.readouterr().out)
    assert result["verdict"] == verdict
    assert Path(result["path"]).exists()
    assert result["path"].endswith(".unverified") == (verdict == "wrong-model")
    assert not list(tmp_path.glob("*.part"))
