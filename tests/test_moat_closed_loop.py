"""Closed loop moat integration: every stage feeds the next.

Offline only. Recorded artifacts are read, injected votes are labelled
injected in the proof, and the only write is a counted mock behind an
exact approval string. No network, no model, no GitHub write.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from repositter import moat

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def proof():
    return moat.run_closed_loop()


def stage(proof, name):
    return next(s for s in proof["stages"] if s["stage"] == name)


def test_loop_ok_and_zero_real_writes(proof):
    assert proof["ok"] is True
    assert proof["real_github_write_calls"] == 0
    assert [s["stage"] for s in proof["stages"]] == [
        "repo label semantics profile", "quorum dissent",
        "quorum deadline", "secondary taxonomy proposal",
        "chat memory and correction",
        "maintainer correction learning",
        "approval gated write hold", "benchmark negatives",
        "multi repo probes"]


def test_profile_is_recorded_maintainer_history(proof):
    s = stage(proof, "repo label semantics profile")
    assert s["repo"] == "astral-sh/ruff"
    assert s["profile_n"] == 142
    assert s["cell"] == "symptom_uncertainty"
    assert s["cell_n"] == 26
    assert s["cell_rates"]["question"] == 0.2308
    assert s["probe_item"]["source"] == "constructed probe item"


def test_quorum_dissent_preserved_and_labelled(proof):
    s = stage(proof, "quorum dissent")
    assert s["consensus_category"] == "bug"
    assert s["agreement"] == "majority"
    assert [(d["router"], d["category"]) for d in s["dissent"]] == [
        ("portal-gemma", "question")]
    assert "injected" in s["mode"]
    portal = s["recorded_replay"]["portal"]
    assert portal["source"] == "recorded replay"
    assert portal["category"] == "bug"
    assert "not a live vote" in portal["recorded"]["note"]
    assert all(v["source"] == "recorded replay"
               for v in s["recorded_replay"]["gemini_groq"])


def test_deadline_vote_recorded_not_dropped(proof):
    s = stage(proof, "quorum deadline")
    assert s["deadline_vote_recorded"] is True
    assert s["agreement"] == "tie-broken"
    groq = next(v for v in s["votes"] if v["router"] == "groq")
    assert groq["ok"] is False
    assert "deadline exceeded" in groq["error"]


def test_secondary_proposal_from_dissent_held_by_profile(proof):
    s = stage(proof, "secondary taxonomy proposal")
    assert s["secondary_proposal"] == "question"
    assert s["dissent_categories"] == ["question"]
    assert s["promotion_before_correction"] is None
    assert s["primary_after_profile"] == "bug"
    assert s["held_secondary"] == "question"


def test_chat_memory_correction_note_and_no_write(proof):
    s = stage(proof, "chat memory and correction")
    intents = [t["intent"] for t in s["transcript"]]
    assert intents == ["dissent", "correction", "note", "label",
                       "compare", "gate"]
    assert s["correction"]["from_category"] == "bug"
    assert s["correction"]["to_category"] == "question"
    assert s["correction"]["cell"] == "symptom_uncertainty"
    assert s["chat_executed_write"] is False
    label_reply = s["transcript"][3]["reply"]
    assert "question" in label_reply
    compare_reply = s["transcript"][4]["reply"]
    assert "portal-gemma voted question" in compare_reply
    assert "bug to question" in compare_reply


def test_correction_learning_moves_rate_without_hijack(proof):
    s = stage(proof, "maintainer correction learning")
    assert s["question_rate_before"] == 0.2308
    assert s["question_rate_after_one_correction"] == 0.2593
    assert s["corrections_applied"] == 1
    assert s["promotion_after_one_correction"] is None
    probe = s["threshold_probe"]
    assert probe["total_corrections_to_flip"] == 3
    assert probe["promotion_when_flipped"]["to"] == "question"
    assert "simulated" in probe["source"]


def test_approval_gate_blocks_then_writes_once_mock_only(proof):
    s = stage(proof, "approval gated write hold")
    results = [a["result"] for a in s["attempts"]]
    assert results == ["blocked", "blocked", "one mock write",
                       "blocked second write"]
    assert s["mock_write_calls"] == 1
    assert s["real_write_calls"] == 0
    assert s["real_write_pack"]["mode"].startswith("dry run")
    assert "not landed" in s["real_write_pack"]["status"]


def test_gate_unit_exact_string_only():
    gate = moat.ApprovalGate("o", "r", 7, "bug")
    assert gate.attempt("APPROVE o/r#7 label docs") is False
    assert gate.attempt("approve o/r#7 label bug") is False
    assert gate.mock_write_calls == 0
    assert gate.attempt("APPROVE o/r#7 label bug") is True
    assert gate.attempt("APPROVE o/r#7 label bug") is False
    assert gate.mock_write_calls == 1
    assert gate.real_write_calls == 0


def test_benchmark_negatives_published_with_decisions(proof):
    s = stage(proof, "benchmark negatives")
    by_version = {n["version"]: n for n in s["negatives"]}
    assert set(by_version) == {"v3", "v5", "v6", "v8"}
    assert by_version["v3"]["accuracy"] == 0.6889
    assert by_version["v5"]["decision"]["v5_default"] is False
    assert by_version["v6"]["decision"]["v6_default"] is False
    assert by_version["v8"]["decision"]["guard_confirmed"] is False
    for negative in s["negatives"]:
        assert (ROOT / negative["artifact"]).exists()


def test_multi_repo_same_item_diverges_by_profile(proof):
    s = stage(proof, "multi repo probes")
    assert len(s["rows"]) == 8
    assert s["promoted_repos"] == ["astral-sh/ruff"]
    rust = next(r for r in s["rows"] if r["repo"] == "rust-lang/rust")
    assert rust["promoted_to"] is None
    assert rust["question_prior"] == 0.0
    assert s["recorded_scan"][0]["repo"] == "openminion/openminion"
    assert s["recorded_scan"][0]["fetched"] == 25


def test_evidence_chain_verifies_and_tamper_breaks_it(proof):
    assert moat.verify_chain(proof)["ok"] is True
    tampered = copy.deepcopy(proof)
    tampered["stages"][1]["consensus_category"] = "docs"
    result = moat.verify_chain(tampered)
    assert result["ok"] is False
    assert "quorum dissent" in result["broken"]


def test_every_stage_states_its_rival_gap(proof):
    for s in proof["stages"]:
        assert len(s["rival_gap"]) > 80, s["stage"]
    rivals = {r["name"]: r["score"]
              for r in proof["rivals_at_last_resweep"]}
    assert rivals["Quorum"] == 91
    assert rivals["RepoSitter before this loop"] == 88


def test_written_artifact_matches_fresh_loop(proof):
    artifact = ROOT / "runs/moat-closed-loop/proof.json"
    if not artifact.exists():
        pytest.skip("run scripts/moat_proof.py first")
    recorded = json.loads(artifact.read_text())
    assert recorded["ok"] is True
    assert moat.verify_chain(recorded)["ok"] is True
    assert recorded["evidence_chain"]["head"] == \
        proof["evidence_chain"]["head"]
