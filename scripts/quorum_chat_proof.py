#!/usr/bin/env python3
"""Live quorum and chat proof.

Classifies three sample issues through every router available in this
environment (Portal only when CORTENSOR_API_KEY is set; Groq and Gemini
through env keys or the local credential surrogate), records every
vote, dissent, failure and latency, then runs a grounded maintainer
chat transcript over the first verdict. Failures are recorded, never
hidden. No key material is written.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from repositter.chat import chat_reply
from repositter.portal import portal_key_present
from repositter.quorum import quorum_classify

ITEMS = [
    {"number": 1, "kind": "issue",
     "title": "Crash on startup with traceback after upgrade",
     "body_excerpt": "Since upgrading, the app crashes on startup with a traceback. Regression, worked in the previous release.",
     "labels": [], "author": "", "created_at": "", "comments": 0},
    {"number": 2, "kind": "issue",
     "title": "Docs: how to enable polling",
     "body_excerpt": "The documentation has no example for enabling polling. Please add a guide or clarify supported behaviour.",
     "labels": [], "author": "", "created_at": "", "comments": 0},
    {"number": 3, "kind": "issue",
     "title": "Add support for webhook retries",
     "body_excerpt": "Feature request: please add support for automatic webhook retries with backoff. New capability, not a bug.",
     "labels": [], "author": "", "created_at": "", "comments": 0},
]


def main():
    rows = []
    for item in ITEMS:
        result = quorum_classify(item, "example/example")
        rows.append({"item": {"number": item["number"], "title": item["title"]},
                     **result.public()})
        print(item["number"], result.consensus_category, result.agreement,
              [(v.router, v.category, v.seconds, v.error) for v in result.votes])
    history = [{"role": "assistant", "verdict": rows[0]}]
    transcript = []
    for message in ["Why that category?", "What does the benchmark say?",
                    "Can you apply the label now?",
                    "Which routes voted?"]:
        reply = chat_reply(message, history)
        transcript.append({"message": message, **reply})
        print(message, "->", reply["intent"])
    proof = {
        "portal_key_present": portal_key_present(),
        "routers_attempted": sorted({v["router"] for r in rows for v in r["votes"]}),
        "items": rows,
        "chat_transcript": transcript,
        "note": ("Portal votes only when CORTENSOR_API_KEY is set in the "
                 "environment; its absence is recorded, not simulated. "
                 "Dissent and router failures are preserved per item."),
    }
    out = Path(__file__).resolve().parents[1] / "runs/quorum-chat/proof.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(proof, indent=2))
    print("wrote", out)


if __name__ == "__main__":
    main()
