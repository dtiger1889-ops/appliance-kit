"""Offline failure paths for the CPSC client and recall command."""
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch
import urllib.error

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skill" / "appliance-kit" / "scripts"))

import recall_check


@pytest.mark.parametrize("payload,error", [
    (b"", json.JSONDecodeError),
    (b"<html>unavailable</html>", json.JSONDecodeError),
    (b"\xff", UnicodeDecodeError),
])
def test_query_rejects_unreadable_response(payload, error):
    response = io.BytesIO(payload)
    with patch.object(recall_check.urllib.request, "urlopen", return_value=response), \
            pytest.raises(error):
        recall_check.query(RecallDescription="TEST123")
    assert response.closed


def test_query_propagates_http_failure():
    failure = urllib.error.HTTPError(recall_check.API, 503, "Unavailable", {}, None)
    with patch.object(recall_check.urllib.request, "urlopen", side_effect=failure) as opening, \
            pytest.raises(urllib.error.HTTPError) as caught:
        recall_check.query(RecallDescription="TEST123")
    assert caught.value is failure
    assert opening.call_count == 1
    assert opening.call_args.kwargs["timeout"] == 60


def test_main_missing_model_exits_before_query(capsys):
    with patch.object(sys, "argv", ["recall_check.py"]), \
            patch.object(recall_check, "query") as query, \
            pytest.raises(SystemExit) as caught:
        recall_check.main()
    assert caught.value.code == 2
    query.assert_not_called()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "--model" in captured.err


def test_main_empty_results_exhaust_stems_without_inventing_recall(capsys):
    with patch.object(sys, "argv", ["recall_check.py", "--model", "ABC123"]), \
            patch.object(recall_check, "query", return_value=[]) as query:
        recall_check.main()
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "no recall found"
    assert out["error"] is None
    assert out["matched_stem"] is None
    assert out["recalls"] == [] and out["brand_type_recalls"] == []
    assert [call.kwargs for call in query.call_args_list] == [
        {"RecallDescription": "ABC123"}, {"RecallDescription": "ABC12"}]


@pytest.mark.parametrize("hits,error_name", [(None, "TypeError"), ([None], "AttributeError")])
def test_main_malformed_records_report_failed_check(capsys, hits, error_name):
    with patch.object(sys, "argv", ["recall_check.py", "--model", "TEST123"]), \
            patch.object(recall_check, "query", return_value=hits):
        recall_check.main()
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "check failed"
    assert out["error"].startswith(error_name + ":")
    assert out["recalls"] == []


def test_main_broad_lookup_failure_is_not_a_clean_empty_result(capsys):
    def query(**params):
        if "ProductName" in params:
            raise TimeoutError("broad lookup unavailable")
        return []

    with patch.object(sys, "argv", ["recall_check.py", "--model", "TEST123",
                                   "--brand", "Synthetic", "--type", "washer"]), \
            patch.object(recall_check, "query", side_effect=query):
        recall_check.main()
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "check failed"
    assert out["error"] == "TimeoutError: broad lookup unavailable"
    assert out["recalls"] == [] and out["brand_type_recalls"] == []


@pytest.mark.parametrize("clause", [
    "serial numbers beginning with VH through VF",
    "serial numbers beginning with VF through VHH",
])
def test_invalid_prefix_range_cannot_rule_out_serial(clause):
    verdict, evidence = recall_check.serial_verdict(clause, "VG1234")
    assert verdict == "unclear"
    assert evidence == clause


def test_unreadable_range_keeps_other_negative_rule_unclear():
    text = "serial letters ZZ; serial numbers 2000 through 1000"
    verdict, clause = recall_check.serial_verdict(text, "1500")
    assert verdict == "unclear"
    assert "serial letters ZZ" in clause
    assert "serial numbers 2000 through 1000" in clause


@pytest.mark.parametrize("text,serial,expected", [
    ("serial letters VF; also units manufactured before June 2004", "DF123456", "unclear"),
    ("serial letters VF; also units manufactured before June 2004", "VF123456", "covered"),
    ("Units with date codes 0104 through 0504 and serial letters VF", "DF123456", "unclear"),
    ("sold after January 20, 2004 ... the serial letters VF", "DF123456", "not covered"),
    ("Made in China. Units have the serial letters VF", "DF123456", "not covered"),
    ("Units built in 2004 with serial letters VF", "DF123456", "unclear"),
])
def test_unread_manufacture_dates(text, serial, expected):
    verdict, clause = recall_check.serial_verdict(text, serial)
    assert verdict == expected
    if "manufactured" in text and expected == "unclear":
        assert "manufactured before" in clause
