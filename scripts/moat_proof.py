#!/usr/bin/env python3
"""Run the RepoSitter closed loop moat proof and write its artifact.

Default is offline and deterministic apart from recorded timing: the
Portal leg is the recorded Portal Gemma vote, Gemini and Groq legs are
recorded replay, and the dissent and deadline exhibits use injected
votes, each labelled in the artifact. With --live and provider keys in
the environment (CORTENSOR_API_KEY, GEMINI_API_KEY, GROQ_API_KEY) the
quorum votes live under a deadline. No mode writes to GitHub: the only
write is a counted mock behind an exact approval string.

Run: .venv/bin/python scripts/moat_proof.py [--live]
Writes runs/moat-closed-loop/proof.json and exits nonzero if any stage
assertion fails or the evidence hash chain does not verify.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from repositter.moat import run_closed_loop, verify_chain


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true",
                        help="vote live with provider keys from the "
                             "environment; falls back to labelled "
                             "offline exhibits when no key is set")
    args = parser.parse_args(argv)
    proof = run_closed_loop(live=args.live)
    out = ROOT / "runs/moat-closed-loop/proof.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proof, indent=2), encoding="utf-8")
    for stage in proof["stages"]:
        print(f"{stage['stage']}: hash {stage['hash'][:12]}")
    chain = verify_chain(proof)
    print(f"mode {proof['mode']}")
    print(f"evidence chain {'ok' if chain['ok'] else 'BROKEN'} "
          f"{chain['stages']} stages head {chain['head'][:12]}")
    print(f"real GitHub write calls {proof['real_github_write_calls']}")
    print(f"wrote {out}")
    print("PASS closed loop moat" if proof["ok"] and chain["ok"]
          else "FAIL closed loop moat")
    return 0 if proof["ok"] and chain["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
