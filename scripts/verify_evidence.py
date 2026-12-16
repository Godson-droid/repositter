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
    resume=load("runs/run-0127-propose-resume-proof/summary.json"); portal=load("runs/run-0127-portal-probe/proof.json")
    findings=(ROOT/"FINDINGS.md").read_text(); readme=(ROOT/"README.md").read_text(); demo=(ROOT/"DEMO.md").read_text()
    tests=ast.parse((ROOT/"tests/test_repositter.py").read_text())
    test_count=sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith("test_") for n in tests.body)
    return [
      ("SDK pin 0.1.27","openminion==0.1.27" in (ROOT/"requirements.txt").read_text()),
      ("scan fetched 25 deterministic",scan["fetched_count"]==25 and scan["stages"]["scan"]["mode"]=="deterministic"),
      ("classify PR1202 typed report",classify["reports"][0]["item_number"]==1202 and classify["reports"][0]["category"]=="docs"),
      ("record retry verified store",record["stages"]["record"]["verified_in_store"]==[1202] and len(record["stages"]["record"]["attempts"])==2),
      ("propose held zero writes",held["propose"]["held"] and held["github_write_calls"]==0),
      ("resume one mock zero real",resume["mock_github_write_calls_after_resume"]==1 and resume["real_github_write_calls"]==0),
      ("Portal 200 429 503 no JSON",[a["status"] for a in portal["authenticated_follow_up"]["attempts"]]==[200,429,503] and not any(a["usable_json"] for a in portal["authenticated_follow_up"]["attempts"])),
      ("21 findings",all(re.search(rf"^### F{i}\.",findings,re.M) or f"F{i}" in findings for i in range(1,22))),
      ("test count matches docs",f"{test_count} tests" in readme and f"{test_count} tests" in demo),
      ("current video only","5-HeD0r-clk" in demo and "Y56ADLbgwMk" not in demo+readme),
      ("record artifact present",(ROOT/"runs/run-0127-record-proof/summary.json").exists()),
    ]
def main():
    failed=[]
    for name,ok in checks():
        print(("PASS " if ok else "FAIL ")+name)
        if not ok: failed.append(name)
    print(f"{len(checks())-len(failed)}/{len(checks())} evidence checks passed")
    return 1 if failed else 0
if __name__=="__main__": raise SystemExit(main())
