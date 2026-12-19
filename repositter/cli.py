"""RepoSitter command line: offline triage classification.

Examples:
    repositter classify --title "Crash on save" --body "Traceback ..."
    repositter classify-file issues.json
    echo '[{"title": "How do I export?"}]' | repositter classify-file -

No network, no credentials, no writes. Output is JSON.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .core import classify_issue, classify_items


def _load_items(path):
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    data = json.loads(text)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise ValueError("expected a JSON list of {title, body} objects")
    return data


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="repositter",
        description="Offline GitHub issue triage classification. "
                    "No network, no credentials, no writes.")
    parser.add_argument("--version", action="version",
                        version="repositter " + __version__)
    sub = parser.add_subparsers(dest="command", required=True)

    one = sub.add_parser("classify", help="classify one issue")
    one.add_argument("--title", required=True, help="issue title text")
    one.add_argument("--body", default="", help="issue body text")

    many = sub.add_parser(
        "classify-file",
        help="classify a JSON list of {title, body} objects ('-' for stdin)")
    many.add_argument("path")

    args = parser.parse_args(argv)
    if args.command == "classify":
        print(json.dumps(classify_issue(args.title, args.body), indent=2))
        return 0
    try:
        items = _load_items(args.path)
    except (OSError, ValueError) as exc:
        print("repositter: cannot read items: %s" % exc, file=sys.stderr)
        return 2
    print(json.dumps(classify_items(items), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
