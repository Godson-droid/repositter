#!/usr/bin/env python3
"""Offline verifier for every headline RepoSitter evidence claim."""
from __future__ import annotations
import ast, json, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(rel): return json.loads((ROOT/rel).read_text())
def checks():
    scan=load("runs/run-0127-retest7/summary.json"); classify=load("runs/run-0127-retest8/summary.json")
    record=load("runs/run-0127-record-proof/summary.json"); held=load("runs/run-0127-propose-proof/summary.json")
    resume=load("runs/run-0127-propose-resume-proof/summary.json"); portal=load("runs/run-0127-portal-probe/proof.json"); live=load("runs/run-live-judge-demo/proof.json")
    findings=(ROOT/"FINDINGS.md").read_text(); readme=(ROOT/"README.md").read_text(); demo=(ROOT/"DEMO.md").read_text(); judge=(ROOT/"JUDGE.md").read_text(); publish=(ROOT/"scripts/publish.py").read_text(); matrix=(ROOT/"docs/FINDINGS_CONFIRMATION_MATRIX.md").read_text(); chat=(ROOT/"repositter/chat.py").read_text()
    test_count=sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith("test_") for f in sorted((ROOT/"tests").glob("test_*.py")) for n in ast.parse(f.read_text()).body)
    return [
      ("SDK pin 0.1.27","openminion==0.1.27" in (ROOT/"requirements.txt").read_text()),
      ("scan fetched 25 deterministic",scan["fetched_count"]==25 and scan["stages"]["scan"]["mode"]=="deterministic"),
      ("classify PR1202 typed report",classify["reports"][0]["item_number"]==1202 and classify["reports"][0]["category"]=="docs"),
      ("record retry verified store",record["stages"]["record"]["verified_in_store"]==[1202] and len(record["stages"]["record"]["attempts"])==2),
      ("propose held zero writes",held["propose"]["held"] and held["github_write_calls"]==0),
      ("resume one mock zero real",resume["mock_github_write_calls_after_resume"]==1 and resume["real_github_write_calls"]==0),
      ("Portal Gemma usable JSON 512",any(a.get("max_tokens")==512 and a["usable_json"] for a in portal["authenticated_follow_up"]["attempts"]) and any(a.get("max_tokens")==128 and not a["usable_json"] for a in portal["authenticated_follow_up"]["attempts"])),
      ("22 findings",all(re.search(rf"^### F{i}\.",findings,re.M) for i in range(1,23))),
      ("test count matches docs",f"{test_count} tests" in readme and f"{test_count} tests" in demo),
      ("current video only","s-pxa3iJuQ8" in demo+readme and all(old not in demo+readme for old in ("WZZWMHsCNjQ","A8kSJLWZbfE","KIV6jKdHowA","uADL-H1vrHY"))),
      ("Portal classify route in pipeline","CORTENSOR_API_KEY" in (ROOT/"repositter/portal.py").read_text() and "portal-gemma" in (ROOT/"repositter/triage.py").read_text()),
      ("live judge demo proof honest",live["ok"] and live["steps"]["live_portal_health"]["status"]==200 and live["steps"]["fallback_contract"]["portal_status"]==503),
      ("record artifact present",(ROOT/"runs/run-0127-record-proof/summary.json").exists()),
      ("quorum chat in README and JUDGE","quorum" in readme.lower() and "chat" in readme.lower() and "quorum" in judge.lower() and "chat" in judge.lower()),
      ("upstream issues 1230 and 1275 plus matrix","openminion/issues/1230" in readme and "openminion/issues/1230" in judge and "narrowing" in readme and "narrowing" in judge and "openminion/issues/1275" in readme+judge+matrix and "329" in readme+matrix and "1159" in readme+matrix and "1 maintainer confirmed" in matrix and "1275" in chat and "repository qualified" in readme+judge+matrix+chat and "broad list" in readme+judge+matrix and "7831659403" in readme+judge+matrix and "Classify live" in readme+judge+demo),
      ("publish message current",f"{test_count} tests" in publish and "quorum chat" in publish and "benchmark 90" in publish and "62 tests" not in publish),
      ("benchmark v2 preregistered proof",load("runs/benchmark/proof-expanded90-v2.json")["rubric"]=="v2" and load("runs/benchmark/proof-expanded90-v2.json")["model"]["n"]==90 and load("runs/benchmark/proof-expanded90-v2.json")["model"]["accuracy"]>=load("runs/benchmark/proof-expanded90.json")["model"]["accuracy"] and (ROOT/"docs/BENCHMARK_V2_PREREGISTRATION.md").exists()),
      ("benchmark v3 preregistered negative published",load("runs/benchmark/proof-expanded90-v3.json")["rubric"]=="v3" and load("runs/benchmark/proof-expanded90-v3.json")["model"]["n"]==90 and (ROOT/"docs/BENCHMARK_V3_PREREGISTRATION.md").exists() and "negative result" in (ROOT/"docs/BENCHMARK.md").read_text()),
      ("benchmark v4 taxonomy profile",load("runs/benchmark/proof-v4.json")["frozen90"]["v4"]["accuracy"]>load("runs/benchmark/proof-v4.json")["frozen90"]["base_v2"]["accuracy"] and load("runs/benchmark/proof-v4.json")["holdout"]["v4"]["accuracy"]>=load("runs/benchmark/proof-v4.json")["holdout"]["base_v2"]["accuracy"] and (ROOT/"docs/BENCHMARK_V4_PREREGISTRATION.md").exists()),
      ("benchmark v5 preregistered mixed negative published",load("runs/benchmark/proof-v5.json")["holdout"]["n"]==75 and load("runs/benchmark/proof-v5.json")["holdout"]["v5"]["per_category"]["docs"]["recall"]>0.40 and load("runs/benchmark/proof-v5.json")["decision"]["v5_default"]==False and (ROOT/"docs/BENCHMARK_V5_PREREGISTRATION.md").exists() and "mixed negative" in (ROOT/"docs/BENCHMARK.md").read_text()),
      ("benchmark v6 preregistered blocked negative published",load("runs/benchmark/proof-v6.json")["holdout"]["n"]==56 and load("runs/benchmark/proof-v6.json")["holdout"]["errors"]==23 and load("runs/benchmark/proof-v6.json")["decision"]["v6_default"]==False and (ROOT/"docs/BENCHMARK_V6_PREREGISTRATION.md").exists() and "infrastructure blocked negative" in (ROOT/"docs/BENCHMARK.md").read_text()),
      ("benchmark v7 repo semantics question and v8 guard neutral",load("runs/benchmark/proof-v7.json")["holdout"]["n"]==54 and load("runs/benchmark/proof-v7.json")["holdout"]["v7"]["per_category"]["question"]["recall"]>0.20 and load("runs/benchmark/proof-v7.json")["holdout"]["secondary_question_recall"]>0.70 and load("runs/benchmark/proof-v7-guard.json")["decision"]["v7_success"]==True and (ROOT/"docs/BENCHMARK_V7_PREREGISTRATION.md").exists() and load("runs/benchmark/proof-v8-guard-confirmation.json")["verdict"]=="neutral_or_inconclusive" and load("runs/benchmark/proof-v8-guard-confirmation.json")["holdout"]["n"]==66 and load("runs/benchmark/proof-v8-guard-confirmation-attempt2.json")["verdict"]=="neutral_or_inconclusive" and load("runs/benchmark/proof-v8-guard-confirmation-attempt2.json")["holdout"]["n"]==37 and load("runs/benchmark/proof-v8-guard-confirmation.json")["holdout"]["guard_blocked_promotions"]==[] and (ROOT/"docs/BENCHMARK_V8_GUARD_CONFIRMATION_PREREGISTRATION.md").exists() and "guard unconfirmed" in (ROOT/"docs/BENCHMARK.md").read_text()),
      ("benchmark expanded90 ensemble",load("runs/benchmark/proof-expanded90.json")["model"]["n"]==90 and load("runs/benchmark/proof-expanded90.json")["model"]["accuracy"]>load("runs/benchmark/proof-expanded90.json")["keyword_baseline"]["accuracy"] and load("runs/benchmark/proof-expanded90.json")["frozen_subset"]["model"]["n"]==36),
    ]
def main():
    failed=[]
    for name,ok in checks():
        print(("PASS " if ok else "FAIL ")+name)
        if not ok: failed.append(name)
    print(f"{len(checks())-len(failed)}/{len(checks())} evidence checks passed")
    return 1 if failed else 0
if __name__=="__main__": raise SystemExit(main())
