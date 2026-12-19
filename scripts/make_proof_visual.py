#!/usr/bin/env python3
"""Regenerate docs/assets/proof-at-a-glance.png from scratch.

The card is drawn on a fresh canvas every run, never patched over the
previous image, so stale figures cannot ghost through under new ones.
Figures are the recorded proof state; keep them in step with README.md,
JUDGE.md and docs/VISUALS.md in the same publish.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "assets" / "proof-at-a-glance.png"

BG = (11, 17, 32)
CARD = (22, 34, 56)
BORDER = (51, 71, 102)
WHITE = (241, 245, 249)
MUTED = (148, 163, 184)
TEAL = (45, 212, 191)
AMBER = (251, 191, 36)

BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


CARDS = [
    ("634", TEAL, "collected tests passing",
     ["from 353 test functions, tests/",
      "no network, model or GitHub write"]),
    ("28 / 28", TEAL, "offline evidence verifier",
     ["headline claims checked offline",
      "scripts/verify_all.py"]),
    ("108 / 108", AMBER, "live probes, 9 clusters",
     ["scan, classify, quorum, chat,",
      "endpoint security, recorded verifier"]),
    ("9.965s", AMBER, "hosted classify, HTTP 200",
     ["Portal Gemma first, Gemini",
      "hedged in after 5s and won: bug"]),
]


def main() -> int:
    img = Image.new("RGB", (1600, 900), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1600, 14], fill=TEAL)
    d.text((72, 58), "RepoSitter: proof at a glance",
           font=font(BOLD, 54), fill=WHITE)
    d.text((72, 132),
           "Dashboard style summary of the recorded proof state. "
           "Not a live screenshot.",
           font=font(REGULAR, 27), fill=MUTED)

    positions = [(72, 210), (832, 210), (72, 492), (832, 492)]
    for (x, y), (big, accent, label, lines) in zip(positions, CARDS):
        d.rounded_rectangle([x, y, x + 696, y + 238], radius=18,
                            fill=CARD, outline=BORDER, width=2)
        d.rectangle([x, y + 18, x + 9, y + 220], fill=accent)
        d.text((x + 36, y + 30), big, font=font(BOLD, 72), fill=WHITE)
        d.text((x + 36, y + 128), label, font=font(BOLD, 29), fill=accent)
        for i, line in enumerate(lines):
            d.text((x + 36, y + 166 + i * 32), line,
                   font=font(REGULAR, 25), fill=MUTED)

    d.text((72, 812),
           "RepoSitter  ·  Cortensor Hackathon #5  ·  "
           "figures as recorded 2026-12-18, see JUDGE.md",
           font=font(REGULAR, 24), fill=MUTED)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, "PNG")
    print(f"wrote {OUT} {img.size[0]}x{img.size[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
