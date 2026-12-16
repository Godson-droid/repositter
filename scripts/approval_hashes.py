#!/usr/bin/env python3
"""SHA256 manifest for the approval-gate proof artifacts.

  python3 scripts/approval_hashes.py          # write runs/approval-hashes.json
  python3 scripts/approval_hashes.py --check  # verify against the manifest
"""
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = [
    "runs/run-0127-propose-proof/approval_held_attempt1.json",
    "runs/run-0127-propose-proof/approval_held_attempt2.json",
    "runs/run-0127-propose-proof/summary.json",
    "runs/run-0127-propose-resume-proof/approval_held_attempt1.json",
    "runs/run-0127-propose-resume-proof/approval_resumed.json",
    "runs/run-0127-propose-resume-proof/summary.json",
    "runs/run-09-scratch/approval_held.json",
    "runs/run-09-scratch/approval_resumed.json",
]
MANIFEST = ROOT / "runs/approval-hashes.json"

def build_manifest() -> dict:
    entries = {}
    for rel in ARTIFACTS:
        data = (ROOT / rel).read_bytes()
        entries[rel] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    return {"manifest": "approval-artifact-hashes", "algorithm": "sha256",
            "artifacts": entries}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    current = build_manifest()
    if args.check:
        saved = json.loads(MANIFEST.read_text())
        ok = saved == current
        for rel, entry in current["artifacts"].items():
            match = saved["artifacts"].get(rel) == entry
            print(("PASS " if match else "FAIL ") + rel + " " + entry["sha256"][:16])
        print("approval hashes match" if ok else "approval hashes MISMATCH")
        return 0 if ok else 1
    MANIFEST.write_text(json.dumps(current, indent=2) + "\n")
    for rel, entry in current["artifacts"].items():
        print(entry["sha256"] + "  " + rel)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
