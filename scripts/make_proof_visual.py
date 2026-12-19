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
    ("646", TEAL, "collected tests passing",
     ["from 372 test functions, tests/",
      "no network, model or GitHub write"]),
    ("28 / 28", TEAL, "offline evidence verifier",
     ["headline claims checked offline",
      "scripts/verify_all.py"]),
    ("108 / 108", AMBER, "live probes, 9 clusters",
     ["scan, classify, quorum, chat,",
      "endpoint security, recorded verifier"]),
    ("71.753s", AMBER, "hosted Portal completion",
     ["chatcmpl-889, winner portal-gemma",
      "Gemini not started, fallback false"]),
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

    d.rounded_rectangle([72, 180, 1528, 252], radius=16,
                        fill=(8, 47, 46), outline=TEAL, width=2)
    d.text((104, 198), "Current proof: 1 real write",
           font=font(BOLD, 36), fill=TEAL)
    d.text((650, 207),
           "bug label, scratch issue 1, 19 Dec; Nov proof separate",
           font=font(REGULAR, 25), fill=WHITE)

    positions = [(72, 282), (832, 282), (72, 536), (832, 536)]
    for (x, y), (big, accent, label, lines) in zip(positions, CARDS):
        d.rounded_rectangle([x, y, x + 696, y + 218], radius=18,
                            fill=CARD, outline=BORDER, width=2)
        d.rectangle([x, y + 18, x + 9, y + 200], fill=accent)
        d.text((x + 36, y + 22), big, font=font(BOLD, 72), fill=WHITE)
        d.text((x + 36, y + 112), label, font=font(BOLD, 29), fill=accent)
        for i, line in enumerate(lines):
            d.text((x + 36, y + 148 + i * 32), line,
                   font=font(REGULAR, 25), fill=MUTED)

    d.text((72, 812),
           "RepoSitter  ·  Cortensor Hackathon #5  ·  "
           "figures as recorded 2026-12-19, see JUDGE.md",
           font=font(REGULAR, 24), fill=MUTED)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, "PNG")
    hedge = Image.new("RGB", (1600, 900), BG)
    hd = ImageDraw.Draw(hedge)
    hd.rectangle([0, 0, 1600, 14], fill=TEAL)
    hd.text((72, 58), "Earlier hosted classify: Gemini carried the verdict", font=font(BOLD, 50), fill=WHITE)
    hd.text((72, 132), "Portal Gemma configured first. Hosted completion landed 19 Dec: chatcmpl-889 in 71.753s.", font=font(REGULAR, 28), fill=MUTED)
    hd.text((72, 190), "Dated smoke 2026-12-18: HTTP 200 in 9.965s, verdict bug.", font=font(REGULAR, 27), fill=WHITE)
    hd.line([120, 470, 1480, 470], fill=BORDER, width=6)
    for x, t, label, sub, color in [(120,"0s","Portal Gemma","configured first, starts",TEAL),(760,"5s","Gemini","hedged in",AMBER),(1380,"9.965s","HTTP 200","Gemini verdict: bug",TEAL)]:
        hd.text((x-40, 350), t, font=font(BOLD, 44), fill=WHITE)
        hd.ellipse([x-24,446,x+24,494], fill=color)
        hd.text((x-40, 540), label, font=font(BOLD, 32), fill=color)
        hd.text((x-40, 585), sub, font=font(REGULAR, 25), fill=MUTED)
    hd.rounded_rectangle([72, 680, 1528, 790], radius=16, fill=CARD, outline=BORDER, width=2)
    hd.text((104, 705), "Pending Portal attempt recorded as hedged out, not Portal success.", font=font(REGULAR, 29), fill=WHITE)
    hd.text((104, 745), "Portal wait quorum grace exceeded after 70.848s; Portal not counted.", font=font(REGULAR, 27), fill=MUTED)
    hd.text((72, 832), "RepoSitter · Cortensor Hackathon #5 · attribution stays explicit", font=font(REGULAR, 24), fill=MUTED)
    hedge_out = ROOT / "docs" / "assets" / "hosted-classify-hedge.png"
    hedge.save(hedge_out, "PNG")
    print(f"wrote {hedge_out} {hedge.size[0]}x{hedge.size[1]}")
    loop = Image.new("RGB", (1600, 900), BG)
    ld = ImageDraw.Draw(loop)
    ld.rectangle([0,0,1600,14], fill=TEAL)
    ld.text((72,58),"The closed loop",font=font(BOLD,54),fill=WHITE)
    ld.text((72,132),"Every write waits for a human. Nothing lands on GitHub without approval.",font=font(REGULAR,28),fill=MUTED)
    stages=[("1  SCAN",["open issues and PRs","diffed against memory"]),("2  CLASSIFY",["Portal configured first","Gemini hosted fallback"]),("3  RECORD",["one memory record","per triaged item"]),("4  PROPOSE",["approval gate holds","zero writes at hold"]),("5  VERIFY",["approved write lands","read back from the API"])]
    for i,(title,lines) in enumerate(stages):
        x=72+i*296
        ld.rounded_rectangle([x,300,x+260,560],radius=18,fill=CARD,outline=AMBER if i==3 else BORDER,width=3 if i==3 else 2)
        ld.text((x+24,330),title,font=font(BOLD,28),fill=AMBER if i==3 else TEAL)
        for j,line in enumerate(lines): ld.text((x+24,430+j*38),line,font=font(REGULAR,23),fill=WHITE if j==0 else MUTED)
        if i<4: ld.text((x+262,415),">",font=font(BOLD,34),fill=MUTED)
    ld.text((72,650),"Hosted Portal completion landed: chatcmpl-889, Gemini not started.",font=font(REGULAR,28),fill=WHITE)
    ld.text((72,700),"Silent failures are caught by read back and retried, never reported as success.",font=font(REGULAR,27),fill=MUTED)
    ld.text((72,832),"RepoSitter · Cortensor Hackathon #5 · figures as recorded 2026-12-19, see JUDGE.md",font=font(REGULAR,24),fill=MUTED)
    loop_out=ROOT/"docs"/"assets"/"closed-loop.png"; loop.save(loop_out,"PNG"); print(f"wrote {loop_out} {loop.size[0]}x{loop.size[1]}")
    print(f"wrote {OUT} {img.size[0]}x{img.size[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
