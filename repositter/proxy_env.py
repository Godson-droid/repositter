"""Proxy bypass normalization for finding F1.

Some environments export bracketed IPv6 entries such as ``[::1]`` in
``NO_PROXY``. curl accepts that shape, while the httpx version used by
the SDK raises an invalid port error during client construction. The
safe local guard removes only bracketed entries, preserves every other
operator supplied bypass entry, and guarantees loopback entries for the
local relay.
"""

from __future__ import annotations

import os


def normalize_no_proxy(value: str | None) -> str:
    entries: list[str] = []
    for raw in str(value or "").split(","):
        entry = raw.strip()
        if not entry:
            continue
        if entry.startswith("[") and "]" in entry:
            continue
        if entry not in entries:
            entries.append(entry)
    prefix = [required for required in ("localhost", "127.0.0.1")
              if required not in entries]
    entries = prefix + entries
    return ",".join(entries)


def normalize_proxy_environment(env: dict | None = None) -> dict:
    """Normalize both spellings in ``env`` and return the values used."""
    target = os.environ if env is None else env
    combined = target.get("NO_PROXY") or target.get("no_proxy") or ""
    normalized = normalize_no_proxy(combined)
    target["NO_PROXY"] = normalized
    target["no_proxy"] = normalized
    return {"NO_PROXY": normalized, "no_proxy": normalized}
