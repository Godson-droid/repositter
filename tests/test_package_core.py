"""Installable triage core: public API and CLI, offline, no secrets."""

import json

import repositter
from repositter import classify_issue, classify_items
from repositter.cli import main


def test_public_api_categories():
    assert classify_issue("Crash on save", "Traceback on export")["category"] == "bug"
    assert classify_issue("Please add support for CSV export")["category"] == "feature"
    assert classify_issue("docs: clarify the setup example")["category"] == "docs"
    assert classify_issue("How do I configure the relay?")["category"] == "question"


def test_result_shape_and_label():
    result = classify_issue("Crash on save")
    assert result["suggested_label"] == "bug"
    for key in ("category", "base_category", "secondary_question",
                "signal_scores", "surface_cell", "promotion", "zero_signal"):
        assert key in result


def test_classify_items_preserves_order_and_titles():
    items = [{"title": "Crash on save"},
             {"title": "Add support for dark mode", "body": "Would be nice"}]
    results = classify_items(items)
    assert [r["title"] for r in results] == [i["title"] for i in items]
    assert results[1]["category"] == "feature"


def test_cli_classify_json(capsys):
    assert main(["classify", "--title", "Crash on save"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["category"] == "bug"


def test_cli_classify_file(tmp_path, capsys):
    path = tmp_path / "issues.json"
    path.write_text(json.dumps([{"title": "How do I export?"}]))
    assert main(["classify-file", str(path)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["category"] == "question"


def test_cli_missing_file_is_clean_error(capsys):
    assert main(["classify-file", "/nonexistent/issues.json"]) == 2
    assert "cannot read items" in capsys.readouterr().err


def test_version_matches_package():
    assert repositter.__version__ == "0.2.0"
