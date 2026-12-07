import importlib.util
from pathlib import Path
import zipfile

import pytest

spec = importlib.util.spec_from_file_location("package", Path(__file__).resolve().parents[1] / "tools/package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)


def test_build_archive(tmp_path):
    src = tmp_path / "skill/demo"
    src.mkdir(parents=True)
    (src / "SKILL.md").write_text("Demo skill")
    out = package.build("demo", tmp_path)
    with zipfile.ZipFile(out) as archive:
        assert archive.namelist() == ["demo/SKILL.md"]
    assert list((tmp_path / "dist").iterdir()) == [out]


def test_missing_source_preserves_archive(tmp_path):
    out = tmp_path / "dist/demo.zip"
    out.parent.mkdir()
    out.write_bytes(b"existing archive")
    with pytest.raises(FileNotFoundError):
        package.build("demo", tmp_path)
    assert out.read_bytes() == b"existing archive"
    assert list(out.parent.iterdir()) == [out]


def test_failed_archive_write_preserves_archive(tmp_path, monkeypatch):
    src = tmp_path / "skill/demo"
    src.mkdir(parents=True)
    (src / "SKILL.md").write_text("Demo")
    out = tmp_path / "dist/demo.zip"
    out.parent.mkdir()
    out.write_bytes(b"existing archive")
    def fail(*args):
        raise OSError("synthetic write failure")
    monkeypatch.setattr(package.zipfile.ZipFile, "write", fail)
    with pytest.raises(OSError):
        package.build("demo", tmp_path)
    assert out.read_bytes() == b"existing archive"
    assert list(out.parent.iterdir()) == [out]
