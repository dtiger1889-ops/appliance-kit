"""Offline failure-path checks for appliance kit creation and rendering."""
import builtins
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skill" / "appliance-kit" / "scripts"))

import build_kit


def test_render_missing_kit_json_writes_no_briefing(tmp_path, capsys):
    with pytest.raises(FileNotFoundError):
        build_kit.cmd_render(SimpleNamespace(kit_dir=str(tmp_path)))
    assert list(tmp_path.iterdir()) == []
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("payload", ["", "{broken"])
def test_render_invalid_json_preserves_existing_briefing(tmp_path, capsys, payload):
    (tmp_path / "kit.json").write_text(payload, encoding="utf-8")
    briefing = tmp_path / "briefing.md"
    briefing.write_text("previous briefing", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        build_kit.cmd_render(SimpleNamespace(kit_dir=str(tmp_path)))
    assert briefing.read_text(encoding="utf-8") == "previous briefing"
    assert not (tmp_path / "briefing.html").exists()
    assert not (tmp_path / "briefing.pdf").exists()
    assert capsys.readouterr().out == ""


def test_refresh_index_skips_missing_corrupt_and_unreadable_kits(tmp_path, monkeypatch):
    for name, payload in (("Good kit", '{}'), ("Corrupt", '{broken'), ("Unreadable", '{}')):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "kit.json").write_text(payload, encoding="utf-8")
    (tmp_path / "No metadata").mkdir()
    original_open = builtins.open
    unreadable = tmp_path / "Unreadable" / "kit.json"

    def guarded_open(file, *args, **kwargs):
        if Path(file) == unreadable:
            raise PermissionError("synthetic denied read")
        return original_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", guarded_open)
    assert build_kit.refresh_index(str(tmp_path)) == 1
    index = (tmp_path / "index.md").read_text(encoding="utf-8")
    assert "[Good kit](Good%20kit/briefing.md) |  | ? | not checked |" in index
    for name in ("Corrupt", "Unreadable", "No metadata"):
        assert name not in index


def test_refresh_index_empty_root_replaces_stale_rows(tmp_path):
    index = tmp_path / "index.md"
    index.write_text("stale appliance row", encoding="utf-8")
    assert build_kit.refresh_index(str(tmp_path)) == 0
    text = index.read_text(encoding="utf-8")
    assert "| Appliance | Serial | Built | Recall | Kit made |" in text
    assert "stale appliance row" not in text
    assert text.count("\n") == 4


@pytest.mark.parametrize("verdict", ["", "check failed", "unclear"])
def test_missing_assets_and_inconclusive_recall_are_actionable(tmp_path, verdict):
    existing = {"what": "MODEL NUMBER", "why": "blurred", "try": "retake photo"}
    data = {"manual": {"pdf": "missing.pdf", "markdown": "missing.md"},
            "care": [{"guide": "missing.png"}], "recall": {"verdict": verdict},
            "age": {"note": "Unknown date code"}, "missing": [existing]}
    missing = build_kit.auto_missing(str(tmp_path), data)
    assert {m["what"].lower() for m in missing} == {
        "model number", "serial number", "owner's manual (pdf)", "manual as text",
        "build date", "recall check", "care diagram"}
    assert sum(m["what"].lower() == "model number" for m in missing) == 1
    assert next(m for m in missing if m["what"] == "Build date")["why"] == "Unknown date code"
    assert all(m["why"] and m["try"] for m in missing)
    assert data["missing"] == [existing]


@pytest.mark.parametrize("recalls", [None, [], [{"serial_verdict": "not covered", "url": "https://example.invalid/other"}]])
def test_covered_recall_without_matching_notice_uses_cpsc_fallback(recalls):
    line = build_kit.recall_line({"verdict": "covered", "recalls": recalls})
    assert "covered by a safety recall" in line
    assert "cpsc.gov/Recalls" in line
    assert "example.invalid" not in line


def test_missing_care_diagram_keeps_steps_in_printable_html(tmp_path):
    data = {"care": [{"title": "Filter", "guide": "missing.png",
                      "steps": [{"text": "Inspect the filter"}]}]}
    page = build_kit.briefing_html(str(tmp_path), data, [])
    assert "<ol>" in page and "Inspect the filter" in page
    assert "no source" in page
    assert "<img" not in page


def test_render_missing_pdf_dependency_reports_unsourced_steps(tmp_path, monkeypatch, capsys):
    kit = tmp_path / "Synthetic kit"
    kit.mkdir()
    text = "Synthetic care instruction " * 4
    data = {"care": [{"steps": [{"text": text}, {"text": "Sourced step", "source": "Manual p. 1"}]}]}
    metadata = json.dumps(data)
    (kit / "kit.json").write_text(metadata, encoding="utf-8")

    def unavailable(*args):
        raise ImportError("synthetic missing pymupdf")

    monkeypatch.setattr(build_kit, "html_to_pdf", unavailable)
    build_kit.cmd_render(SimpleNamespace(kit_dir=str(kit)))
    out = json.loads(capsys.readouterr().out)
    assert out["written"] == ["briefing.md", "briefing.html"]
    assert out["index_entries"] == 1
    assert out["errors"] == ["briefing.pdf: ImportError: synthetic missing pymupdf",
                             "Care steps with no source: " + text[:60]]
    assert "Printable PDF" in out["missing"]
    assert not (kit / "briefing.pdf").exists()
    for filename in ("briefing.md", "briefing.html"):
        page = (kit / filename).read_text(encoding="utf-8")
        assert "Printable PDF" in page
        assert text in page and "Sourced step" in page
    assert (kit / "kit.json").read_text(encoding="utf-8") == metadata


def test_copy_missing_photo_preserves_existing_destination(tmp_path):
    folder = tmp_path / "label"
    folder.mkdir()
    existing = folder / "photo.jpg"
    existing.write_bytes(b"synthetic original")
    with pytest.raises(FileNotFoundError):
        build_kit.copy_photo(str(tmp_path / "photo.jpg"), str(folder))
    assert existing.read_bytes() == b"synthetic original"
    assert list(folder.iterdir()) == [existing]


@pytest.mark.parametrize("name,target", [("receipt#123.jpg", "records/receipt%23123.jpg"),
    ("50% off receipt.jpg", "<records/50%25 off receipt.jpg>")])
def test_receipt_reserved_characters(tmp_path, name, target):
    (tmp_path / "records").mkdir()
    (tmp_path / "records" / name).write_bytes(b"receipt")
    lines = build_kit.ownership_lines(str(tmp_path), {"receipt": "records/" + name})
    assert "](" + target + ")" in "\n".join(lines)


@pytest.mark.parametrize("source,expected", [
    ("https://example.com/page", "- Fact. ([source](https://example.com/page))"),
    ("https://example.com/page read 2026-12-06", "- Fact. ([source](https://example.com/page) read 2026-12-06)"),
    ("https://example.com/a; Manual p. 3", "- Fact. ([source](https://example.com/a) Manual p. 3)"),
    ("Manual p. 5", "- Fact. _(Source: Manual p. 5)_"),
])
def test_fact_source_url_with_trailing_text(tmp_path, source, expected):
    k = {"facts": [{"text": "Fact.", "source": source}]}
    assert expected in build_kit.briefing_md(str(tmp_path), k, []).splitlines()


def test_came_with_home_no_records_keeps_no_receipt_sentence(tmp_path):
    lines = build_kit.ownership_lines(str(tmp_path), {"how": "came with the home", "date": "2020"})
    assert "There's no receipt or price of your own" in lines[0]


@pytest.mark.parametrize("extra", [{"receipt": "records/r.jpg"}, {"price": 120}])
def test_came_with_home_with_receipt_or_price_drops_no_receipt_sentence(tmp_path, extra):
    o = {"how": "came with the home", "date": "2020", **extra}
    lines = build_kit.ownership_lines(str(tmp_path), o)
    assert lines[0] == "- **Came with the home**, 2020."
    assert "no receipt" not in "\n".join(lines)
    assert len(lines) == 2
