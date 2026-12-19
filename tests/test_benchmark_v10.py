"""V10 classifier tests, preregistered in
docs/BENCHMARK_V10_PREREGISTRATION.md."""
from repositter.taxonomy import build_semantics_profile
from repositter.v10_classifier import (classify_v10, explicit_uncertainty,
                                       signal_category_v10,
                                       signal_scores_v10)


def item(title, body=""):
    return {"number": 1, "title": title, "body_excerpt": body, "labels": []}


def test_bracketed_docs_title_is_docs():
    cat, scores = signal_category_v10(item("[DOCS] Confusing hint for config"))
    assert cat == "docs" and scores["docs"] >= 3


def test_docs_marker_mid_title_is_docs():
    cat, _ = signal_category_v10(item("Update Docs for new shortcuts"))
    assert cat == "docs"


def test_feature_imperative_title_is_feature_not_bug_default():
    for title in ("Support modbus command 16", "Make printing functions public",
                  "New Rule: no-explicit-coercion", "Keep size of titlebar"):
        cat, scores = signal_category_v10(item(title))
        assert cat == "feature", (title, scores)


def test_presence_cap_body_template_words_do_not_outvote_title():
    body = "documentation example guide " * 20
    cat, scores = signal_category_v10(item("Crash error on save", body))
    assert scores["docs"] <= 4  # one body hit per pattern, capped
    assert cat == "bug"


def test_zero_signal_defaults_to_bug_and_is_recorded():
    rec = classify_v10(item("Zebra quokka wobble"))
    assert rec["base_predicted"] == "bug" and rec["zero_signal"] is True
    assert rec["promotion"] is None


def test_route_a_explicit_uncertainty_on_bug_surface_promotes():
    # Legacy preregistered v10 route: body explicit uncertainty alone.
    rec = classify_v10(item("Export fails silently",
                            "The export produces nothing. Is this intended?"),
                       intent_guard=False)
    assert rec["base_predicted"] == "bug"
    assert rec["predicted"] == "question"
    assert rec["promotion"]["route"] == "explicit_uncertainty_bug_surface"
    # Intent guard: body only uncertainty is template boilerplate
    # without repo question evidence, so it no longer promotes.
    guarded = classify_v10(item("Export fails silently",
                                "The export produces nothing. Is this intended?"))
    assert guarded["predicted"] == "bug" and guarded["promotion"] is None


def test_no_promotion_without_explicit_uncertainty_or_cell_history():
    rec = classify_v10(item("Export fails silently",
                            "It seems maybe broken somehow, please help"))
    assert rec["predicted"] == "bug" and rec["promotion"] is None


def test_route_b_repo_cell_question_history_promotes():
    profile = build_semantics_profile("o/r", [
        {"number": 10, "title": "Zebra quokka wobble",
         "body_excerpt": "help", "category": "question"}])
    rec = classify_v10(item("Support export to CSV",
                            "It seems maybe unsupported, please help"),
                       profile)
    assert rec["base_predicted"] == "feature"
    assert rec["predicted"] == "question"
    assert rec["promotion"]["route"] == "repo_cell_question_history"


def test_docs_guard_blocks_promotion_over_docs_primary():
    profile = build_semantics_profile("o/r", [
        {"number": 10, "title": "docs question example",
         "body_excerpt": "help", "category": "question"}])
    rec = classify_v10(item("docs: clarify example usage",
                            "Is this intended? any way to know?"),
                       profile)
    assert rec["base_predicted"] == "docs"
    assert rec["predicted"] == "docs" and rec["promotion"] is None


def test_explicit_change_request_vetoes_promotion():
    rec = classify_v10(item("Export fails, please add support",
                            "Is this intended? feature request"))
    assert rec["predicted"] != "question" or rec["promotion"] is None


def test_specification_assertion_vetoes_promotion():
    rec = classify_v10(item("Crash with traceback on export",
                            "Is this intended? exception raised"))
    assert rec["promotion"] is None and rec["predicted"] == "bug"


def test_explicit_uncertainty_detector():
    assert explicit_uncertainty(item("Why does it fail?"))
    assert explicit_uncertainty(item("Export", "am i missing a step"))
    assert not explicit_uncertainty(item("Export fails", "it is broken"))


def test_correction_learning_enables_route_b_promotion():
    """Moat chain: maintainer correction updates the repo cell,
    and the next matching item promotes on that learned history.
    No GitHub write occurs; the profile is a new object."""
    from repositter.taxonomy import apply_correction
    profile = build_semantics_profile("o/r", [
        {"number": 10, "title": "Zebra quokka wobble",
         "body_excerpt": "help", "category": "feature"}])
    probe = item("Support export to CSV",
                 "It seems maybe unsupported, please help")
    before = classify_v10(probe, profile)
    assert before["predicted"] == "feature" and before["promotion"] is None
    updated = apply_correction(profile, {
        "repo": "o/r", "cell": before["surface_cell"],
        "to_category": "question"})
    assert updated["corrections_applied"] == 1
    assert profile["corrections_applied"] == 0  # original untouched
    after = classify_v10(probe, updated)
    assert after["predicted"] == "question"
    assert after["promotion"]["route"] == "repo_cell_question_history"
    assert after["promotion"]["cell_question_count"] == 1
