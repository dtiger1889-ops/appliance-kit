"""Offline failure and boundary checks for the skill's user-facing commands."""
import datetime as dt
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skill" / "appliance-kit" / "scripts"))

import fetch_manual
import recall_check
import serial_decode


@pytest.mark.parametrize("serial,expected", [
    ("0999", "not covered"), ("1000", "covered"), ("2000", "covered"),
    ("2001", "not covered"), ("100", "unclear"),
])
def test_recall_numeric_range_boundaries(serial, expected):
    verdict, clause = recall_check.serial_verdict("serial numbers 1000 through 2000", serial)
    assert verdict == expected
    assert clause


@pytest.mark.parametrize("serial", ["", "-", "V"])
def test_recall_incomplete_serial_is_unclear(serial):
    assert recall_check.serial_verdict("serial numbers 1000 through 2000", serial)[0] == "unclear"


@pytest.mark.parametrize("failure", [TimeoutError("slow"), ValueError("invalid JSON")])
def test_recall_initial_query_failure_is_reported(failure):
    with patch.object(sys, "argv", ["recall_check.py", "--model", "MODEL123"]), \
            patch.object(recall_check, "query", side_effect=failure), \
            patch.object(sys, "stdout", new_callable=io.StringIO) as stdout:
        recall_check.main()
    out = json.loads(stdout.getvalue())
    assert out["verdict"] == "check failed"
    assert type(failure).__name__ in out["error"]
    assert out["recalls"] == []


def test_recall_duplicate_hits_without_serial_remain_unclear():
    record = {"RecallNumber": "SYNTHETIC-1", "Description": "serial letters VF"}
    with patch.object(sys, "argv", ["recall_check.py", "--model", "MODEL123XX"]), \
            patch.object(recall_check, "query", return_value=[record, dict(record)]), \
            patch.object(sys, "stdout", new_callable=io.StringIO) as stdout:
        recall_check.main()
    out = json.loads(stdout.getvalue())
    assert out["verdict"] == "unclear"
    assert len(out["recalls"]) == 1
    assert out["recalls"][0]["serial_clause"] is None


@pytest.mark.parametrize("payload", [b"", b"<html>sign in</html>"])
def test_manual_non_pdf_preserves_existing_file(tmp_path, payload):
    manual = tmp_path / "manual.pdf"
    manual.write_bytes(b"existing verified manual")
    with patch.object(sys, "argv", ["fetch_manual.py", "https://example.invalid/manual.pdf",
                                   "--out-dir", str(tmp_path), "--model", "MODEL123"]), \
            patch.object(fetch_manual.urllib.request, "urlopen", return_value=io.BytesIO(payload)), \
            patch.object(sys, "stdout", new_callable=io.StringIO) as stdout:
        fetch_manual.main()
    out = json.loads(stdout.getvalue())
    assert out["verdict"] == "not-pdf" and out["path"] is None
    assert manual.read_bytes() == b"existing verified manual"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["manual.pdf"]


@pytest.mark.parametrize("failure", [TimeoutError("slow"), OSError("connection refused")])
def test_manual_download_failure_leaves_no_partial_file(tmp_path, failure):
    with patch.object(sys, "argv", ["fetch_manual.py", "https://example.invalid/manual.pdf",
                                   "--out-dir", str(tmp_path), "--model", "MODEL123"]), \
            patch.object(fetch_manual.urllib.request, "urlopen", side_effect=failure), \
            patch.object(sys, "stdout", new_callable=io.StringIO) as stdout:
        fetch_manual.main()
    out = json.loads(stdout.getvalue())
    assert out["verdict"] == "failed" and out["path"] is None
    assert type(failure).__name__ in out["error"]
    assert list(tmp_path.iterdir()) == []


def test_manual_corrupt_pdf_preserves_existing_file_and_cleans_partial(tmp_path):
    manual = tmp_path / "manual.pdf"
    manual.write_bytes(b"existing verified manual")
    import pymupdf
    with patch.object(sys, "argv", ["fetch_manual.py", "https://example.invalid/manual.pdf",
                                   "--out-dir", str(tmp_path), "--model", "MODEL123"]), \
            patch.object(fetch_manual.urllib.request, "urlopen", return_value=io.BytesIO(b"%PDF broken")), \
            patch.object(pymupdf, "open", side_effect=ValueError("corrupt PDF")), \
            patch.object(sys, "stdout", new_callable=io.StringIO) as stdout:
        fetch_manual.main()
    out = json.loads(stdout.getvalue())
    assert out["verdict"] == "failed" and "corrupt PDF" in out["error"]
    assert manual.read_bytes() == b"existing verified manual"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["manual.pdf"]


@pytest.mark.parametrize("brand,serial,fd", [
    ("GE", "", None), ("GE", "QZ123456", None), ("GE", "DQ123456", None),
    ("Whirlpool", "K900123", None), ("Whirlpool", "K954123", None),
    ("Frigidaire", "NF100123", None), ("Frigidaire", "NF154123", None),
    ("LG", "500ABC", None), ("LG", "513ABC", None),
    ("Bosch", "", "9200"), ("Bosch", "", "9213"),
    (None, None, None),
])
def test_serial_invalid_or_missing_date_fields_are_not_decoded(brand, serial, fd):
    out = serial_decode.decode(brand, serial, fd=fd)
    assert out["decoded"] is False
    assert out["year"] is None and out["confidence"] == "none"


@pytest.mark.parametrize("week,month", [("01", 1), ("53", 12)])
def test_serial_whirlpool_week_limits(week, month):
    out = serial_decode.decode("Whirlpool", f"CA{week}1234")
    assert out["decoded"] and out["month"] == month and out["year"] == 2021


def test_serial_future_hint_does_not_invent_a_year():
    out = serial_decode.decode("LG", "503ABC", hint_year=dt.date.today().year + 100)
    assert out["decoded"] and out["year"] is None
    assert all(y <= dt.date.today().year for y in out["candidates"])


def test_recall_punctuation_only_serial_cannot_rule_out_a_recall():
    assert recall_check.serial_verdict("serial letters VF", "---")[0] == "unclear"


def test_recall_reversed_range_is_unclear():
    assert recall_check.serial_verdict("serial numbers 2000 through 1000", "1500")[0] == "unclear"


def test_serial_whirlpool_truncated_before_sequence_is_not_decoded():
    assert serial_decode.decode("Whirlpool", "CA24")["decoded"] is False


def test_serial_whirlpool_letter_after_week_is_not_a_sequence():
    assert serial_decode.decode("Whirlpool", "CA24X")["decoded"] is False


def test_recall_reversed_first_letter_range_is_unclear():
    text = "first letter T through A and the second letter G"
    assert recall_check.serial_verdict(text, "MG123")[0] == "unclear"
