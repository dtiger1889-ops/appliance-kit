from pathlib import Path
import sys

import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill/appliance-kit/scripts"))
import convert_manual


def test_conversion_and_failed_rerender(tmp_path, monkeypatch, capsys):
    pdf = tmp_path / "source.pdf"
    with pymupdf.open() as doc:
        for text in ("First page", "Second page"):
            doc.new_page().insert_text((72, 72), text)
        doc.save(pdf)
    out = tmp_path / "manual"
    monkeypatch.setattr(sys, "argv", ["convert", str(pdf), "--out-dir", str(out)])
    convert_manual.main()
    capsys.readouterr()
    paths = [out / "manual.md", out / "pages/page-1.png", out / "pages/page-2.png"]
    before = [p.read_bytes() for p in paths]
    assert not list(out.rglob("*.part"))
    render = pymupdf.Page.get_pixmap
    def fail_second(page, **kwargs):
        if page.number == 1:
            raise RuntimeError("synthetic render failure")
        return render(page, **kwargs)
    monkeypatch.setattr(pymupdf.Page, "get_pixmap", fail_second)
    with pytest.raises(RuntimeError, match="synthetic render failure"):
        convert_manual.main()
    assert [p.read_bytes() for p in paths] == before
    assert not list(out.rglob("*.part"))
