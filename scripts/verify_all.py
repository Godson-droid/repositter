#!/usr/bin/env python3
"""Timed one-command verification for judges and CI.

  python3 scripts/verify_all.py            # offline, about ten seconds
  python3 scripts/verify_all.py --live     # plus live judge demo

Stages, each timed: the three approval/record proof runs checked
against their artifacts, the offline evidence verifier (run three
times, must be identical every time), the Portal scenario matrix,
approval artifact hashes, and the unit test suite. Writes
runs/verify-all/proof.json with per-stage seconds.
"""
from __future__ import annotations
import argparse, json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def load(rel): return json.loads((ROOT / rel).read_text())

def three_proof_runs() -> dict:
    record = load("runs/run-0127-record-proof/summary.json")
    held = load("runs/run-0127-propose-proof/summary.json")
    resume = load("runs/run-0127-propose-resume-proof/summary.json")
    checks = {
        "record_retry_verified": record["stages"]["record"]["verified_in_store"] == [1202],
        "propose_held_zero_writes": bool(held["propose"]["held"]) and held["github_write_calls"] == 0,
        "resume_one_mock_zero_real": resume["mock_github_write_calls_after_resume"] == 1
            and resume["real_github_write_calls"] == 0,
    }
    if not all(checks.values()):
        raise RuntimeError(f"proof run checks failed: {checks}")
    return {"runs": ["run-0127-record-proof", "run-0127-propose-proof",
                     "run-0127-propose-resume-proof"], "checks": checks}

def run_cmd(*argv: str) -> dict:
    proc = subprocess.run([sys.executable, *argv], cwd=ROOT,
                          capture_output=True, text=True, timeout=900)
    tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(argv)} exited {proc.returncode}: {tail}")
    return {"command": " ".join(argv), "tail": tail}

def evidence_three_times() -> dict:
    outputs = []
    for _ in range(3):
        proc = subprocess.run([sys.executable, "scripts/verify_evidence.py"],
                              cwd=ROOT, capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise RuntimeError("evidence verifier failed: " + proc.stdout[-500:])
        outputs.append(proc.stdout)
    if len(set(outputs)) != 1:
        raise RuntimeError("evidence verifier output differed across 3 runs")
    return {"runs": 3, "identical": True, "last_line": outputs[0].strip().splitlines()[-1]}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="also run the live judge demo")
    parser.add_argument("--skip-pytest", action="store_true")
    args = parser.parse_args()
    stages = [
        ("three_proof_runs", three_proof_runs),
        ("evidence_verifier_x3", evidence_three_times),
        ("scenario_matrix", lambda: run_cmd("scripts/scenario_matrix.py")),
        ("approval_hashes", lambda: run_cmd("scripts/approval_hashes.py", "--check")),
    ]
    if not args.skip_pytest:
        stages.append(("pytest", lambda: run_cmd("-m", "pytest", "-q")))
    if args.live:
        stages.append(("live_judge_demo", lambda: run_cmd("scripts/live_judge_demo.py")))
    proof = {"verify": "verify-all", "stages": {}}
    started = time.time()
    ok = True
    for name, fn in stages:
        stage_started = time.time()
        try:
            detail = fn()
            proof["stages"][name] = {"ok": True,
                "seconds": round(time.time() - stage_started, 2), **detail}
            print(f"PASS {name} ({proof['stages'][name]['seconds']}s)")
        except Exception as exc:
            ok = False
            proof["stages"][name] = {"ok": False,
                "seconds": round(time.time() - stage_started, 2), "error": str(exc)}
            print(f"FAIL {name}: {exc}")
    proof["ok"] = ok
    proof["total_seconds"] = round(time.time() - started, 2)
    out = ROOT / "runs/verify-all/proof.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proof, indent=2) + "\n")
    print(f"verify-all ok={ok} total={proof['total_seconds']}s proof={out}")
    return 0 if ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
