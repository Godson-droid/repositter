#!/usr/bin/env python3
"""Recorded quorum proof with a real Portal Gemma vote.

Refuses to run without CORTENSOR_API_KEY in the environment: a Portal
vote is never simulated, stubbed or replayed as live. The key is read
from the environment only, never printed, never written to the proof.
With the key set, the same four recorded items as
runs/quorum-chat/proof.json vote through Portal Gemma, Gemini and Groq
concurrently, and every vote, failure, latency and completion id is
kept with dissent preserved.

Run: CORTENSOR_API_KEY=... python scripts/portal_quorum_proof.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ITEMS = [
    {"number": 1, "kind": "issue",
     "title": "Crash on startup with traceback",
     "body_excerpt": "The app crashes on startup. Traceback attached, "
                     "worked in the previous release."},
    {"number": 2, "kind": "issue",
     "title": "Docs: how to enable polling",
     "body_excerpt": "The guide never explains how to enable polling "
                     "or what interval to use. An example would help."},
    {"number": 3, "kind": "issue",
     "title": "Add support for webhook retries",
     "body_excerpt": "Please add configurable retries with backoff "
                     "for failed webhook deliveries."},
    {"number": 4, "kind": "issue",
     "title": "Polling confusing and incompatible",
     "body_excerpt": "Polling behaviour is confusing and seems "
                     "incompatible with the documented interval. "
                     "Clarify what is supported."},
]


def main(argv=None) -> int:
    if not os.environ.get("CORTENSOR_API_KEY"):
        print("REFUSED: CORTENSOR_API_KEY is not set. A Portal quorum "
              "vote is never simulated; set the key in the environment "
              "and rerun. See docs/PORTAL_QUORUM_PLAN.md.")
        return 2
    from repositter.quorum import quorum_classify

    rows = []
    for item in ITEMS:
        result = quorum_classify(item)
        row = {"title": item["title"], **result.public()}
        rows.append(row)
        print(item["title"], "->", row["consensus_category"],
              row["agreement"],
              [(v["router"], v.get("category"), v["seconds"])
               for v in row["votes"]], flush=True)
    portal_votes = [v for row in rows for v in row["votes"]
                    if v["router"] == "portal-gemma"]
    proof = {
        "portal_key_present": True,
        "key_stored": False,
        "items": rows,
        "portal_votes_answered": sum(1 for v in portal_votes if v["ok"]),
        "portal_votes_total": len(portal_votes),
        "note": "Live concurrent quorum with Portal Gemma voting. "
                "Failures and dissent are kept, not cleaned.",
    }
    out = ROOT / "runs/quorum-chat/proof-portal.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proof, indent=2))
    print(f"wrote {out} portal answered "
          f"{proof['portal_votes_answered']}/{proof['portal_votes_total']}")
    return 0 if proof["portal_votes_answered"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
