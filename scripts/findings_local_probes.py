#!/usr/bin/env python3
"""Offline probes for findings that need no model, network or credential.

Run with the pinned SDK: .venv/bin/python scripts/findings_local_probes.py

F1  Bracketed IPv6 NO_PROXY entry breaks httpx client construction with
    "Invalid port: ':1]'", naming neither NO_PROXY nor the entry. The
    SDK provider transport constructs httpx.Client(trust_env=True)
    outside its error translation, so this raw error is what a builder
    sees. Probe only constructs a client; it sends nothing.
F7  memory.write silently canonicalizes a nonconforming key. The tool
    result does return the canonical key in data.key on 0.1.27, so the
    remaining gap is that the argument description never says a
    nonconforming key is rewritten rather than stored as given.
F10 Default timeouts on 0.1.27: chat turn cap 90 seconds, provider
    request timeout 60 seconds. Values only; whether they are hostile
    depends on the model route, which is why this is a defaults and
    documentation proposal, not a defect claim.
F6  memory.write tool spec on 0.1.27: WRITE_SAFE, not dangerous, not
    idempotent. That combination is what the default require_confirm
    policy pauses on. Probe reads the registered spec only.
F5  Typed output recovery on 0.1.27: a prose prefix before a complete
    JSON object is recovered; a prose prefix before an incomplete
    object still raises AgentOutputValidationError. The remaining
    fragility is missing fields and retry cost, not the prefix alone.
F4  Telemetry content policy on 0.1.27 preserves structural fields
    such as finish reason, tool calls, usage and byte count while
    omitting bodies. The gap is at the producer: the llm.response
    emit carries usage only, so shape facts never reach the policy.
"""
from __future__ import annotations

import json
import os


def probe_f1() -> dict:
    os.environ["NO_PROXY"] = "localhost,127.0.0.1,[::1]"
    os.environ["no_proxy"] = "localhost,127.0.0.1,[::1]"
    os.environ["HTTPS_PROXY"] = "http://127.0.0.1:9"
    os.environ["https_proxy"] = "http://127.0.0.1:9"
    import httpx

    try:
        httpx.Client(trust_env=True).close()
        return {"reproduced": False, "error": None}
    except Exception as exc:  # httpx.InvalidURL on 0.1.27
        message = str(exc)
        return {
            "reproduced": "Invalid port" in message,
            "error_type": type(exc).__name__,
            "error": message,
            "names_no_proxy": "NO_PROXY" in message,
        }


def probe_f7() -> dict:
    from openminion.tools.memory.plugin import MemoryWriteArgs

    requested = "triaged:openminion/openminion#759"
    args = MemoryWriteArgs(
        record_type="fact", key=requested, title="t", content="c"
    )
    description = MemoryWriteArgs.model_fields["key"].description or ""
    return {
        "requested_key": requested,
        "stored_key": args.key,
        "rewritten": args.key != requested,
        "description_says_rewritten": "rewrit" in description.lower()
        or "canonical" in description.lower(),
        "key_description": description,
    }


def probe_f10() -> dict:
    from openminion.base.config.runtime import RuntimeConfig

    fields = RuntimeConfig.__dataclass_fields__
    return {
        "chat_turn_timeout_seconds": fields[
            "chat_turn_timeout_seconds"
        ].default,
        "brain_turn_timeout_seconds": fields[
            "brain_turn_timeout_seconds"
        ].default,
    }


def probe_f6() -> dict:
    from openminion.modules.tool.registry import ToolRegistry
    from openminion.tools.memory.plugin import register

    registry = ToolRegistry()
    register(registry)
    spec = registry.get("memory.write")
    return {
        "min_scope": str(getattr(spec, "min_scope", "")),
        "dangerous": bool(getattr(spec, "dangerous", False)),
        "idempotent": bool(getattr(spec, "idempotent", False)),
    }


def probe_f5() -> dict:
    from pydantic import BaseModel

    from openminion.api.agent import Agent

    class Out(BaseModel):
        category: str
        priority: str

    agent = Agent.__new__(Agent)
    agent.output_type = Out
    cases = {}
    for label, text in [
        ("prose_complete", 'openminion: {"category":"bug","priority":"high"}'),
        ("prose_incomplete", 'openminion: {"category":"bug"}'),
        ("clean", '{"category":"bug","priority":"high"}'),
    ]:
        try:
            cases[label] = {"ok": True, "value": agent._coerce_output(text).model_dump()}
        except Exception as exc:
            cases[label] = {"ok": False, "error_type": type(exc).__name__}
    return cases


def probe_f4() -> dict:
    from openminion.modules.telemetry.service import apply_content_policy

    data = {
        "finish_reason": "stop",
        "tool_calls": [{"name": "x"}],
        "content": "secret body",
        "usage": {"total_tokens": 3},
        "byte_count": 123,
    }
    filtered = apply_content_policy(data, allow_sensitive_content=False)
    return {
        "body_omitted": "content" not in filtered,
        "structural_fields_kept": sorted(
            k for k in filtered if not k.startswith("_")
        ),
        "policy": filtered.get("_telemetry_policy"),
    }


def main() -> int:
    import openminion

    result = {
        "sdk_version": getattr(openminion, "__version__", "unknown"),
        "F1_no_proxy_ipv6": probe_f1(),
        "F7_memory_key_rewrite": probe_f7(),
        "F10_timeout_defaults": probe_f10(),
        "F6_memory_write_spec": probe_f6(),
        "F5_typed_output_recovery": probe_f5(),
        "F4_telemetry_policy": probe_f4(),
    }
    print(json.dumps(result, indent=2))
    ok = (
        result["F1_no_proxy_ipv6"]["reproduced"]
        and result["F7_memory_key_rewrite"]["rewritten"]
        and result["F10_timeout_defaults"]["chat_turn_timeout_seconds"] == 90.0
        and result["F5_typed_output_recovery"]["prose_complete"]["ok"]
        and not result["F5_typed_output_recovery"]["prose_incomplete"]["ok"]
        and result["F4_telemetry_policy"]["body_omitted"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
