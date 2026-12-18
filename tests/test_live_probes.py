"""Live probe suite contract: count, clusters, tiers, honesty.

Runs the suite offline (live network tier skipped and labelled) so
the test needs no network, key or GitHub write. The recorded proof
in runs/live-probes/proof.json is the full network run.
"""
import importlib.util
import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@lru_cache(maxsize=1)
def offline_result():
    spec = importlib.util.spec_from_file_location(
        "live_probes", ROOT / "scripts/live_probes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_probes(include_network=False)


def test_probe_suite_exceeds_rival_counts_offline():
    result = offline_result()
    # Offline already clears the 36 and 37 probe rival bars; the full
    # network run adds the multi repo live tier on top.
    assert result["total_probes"] > 40
    assert result["skipped_offline"] > 0


def test_probe_clusters_cover_moat_semantics():
    result = offline_result()
    assert set(result["clusters"]) >= {
        "classify_routes", "portal_health_shape",
        "quorum_dissent_deadline", "secondary_correction",
        "maintainer_chat", "endpoint_security_failure",
        "recorded_verifier", "closed_loop_live_items"}
    for entry in result["clusters"].values():
        assert entry["rival_gap"]


def test_probe_tiers_distinguish_live_local_recorded():
    result = offline_result()
    assert set(result["tiers"]) == {
        "local_live_server", "local_deterministic", "recorded"}
    for row in result["probes"]:
        assert row["tier"] in {
            "live_network", "local_live_server",
            "local_deterministic", "recorded"}


def test_offline_probes_all_pass():
    result = offline_result()
    assert result["failed"] == []
    assert result["passed"] == result["total_probes"]


def test_recorded_live_probe_proof_shape():
    proof = json.loads((ROOT / "runs/live-probes/proof.json").read_text())
    assert proof["total_probes"] > 40
    assert proof["passed"] == proof["total_probes"]
    assert proof["network_included"] is True
    assert set(proof["tiers"]) >= {"live_network", "local_live_server",
                                    "local_deterministic", "recorded"}
    assert {"github_multirepo_scan", "closed_loop_live_items"} <= set(
        proof["clusters"])


def test_live_probe_proof_carries_no_secret():
    text = (ROOT / "runs/live-probes/proof.json").read_text()
    assert not re.search(
        r"(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|"
        r"Bearer [A-Za-z0-9._-]{20,}|probe-fake)", text)
    docs = (ROOT / "docs/LIVE_PROBES.md").read_text()
    assert "live_network" in docs and "recorded" in docs
