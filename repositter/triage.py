"""RepoSitter orchestration.

One triage run is four stages sharing one OpenMinion runtime and one
session:

1. scan     - a parent agent loads the triage-rubric skill, fetches the
              repo's open items with the read-only fetch tool, searches
              agent memory for earlier triage records, and returns a typed
              ScanReport saying which items are new.
2. classify - each new item is delegated to a bounded classifier subagent
              that returns a typed TriageReport (delegation block).
3. record   - the parent agent writes one memory record per report, so the
              next run's scan can skip those items (memory block).
4. propose  - optionally, the parent asks to apply the top report's label
              through the dangerous write tool. With no approval callback
              the runtime action policy holds the run at a confirmation
              prompt (permissions block). With --approve-write the
              operator answers "yes" on the held thread and the write
              executes, then is verified by reading the issue back.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from openminion import Agent, subagent
from openminion.api.runtime import APIRuntime

from . import github_api, tools as triage_tools
from .portal import PortalClassifyError, PortalGemmaClassifier, portal_key_present
from .relay import start_relay
from .schemas import ScanReport, TriageReport

RUBRIC_PATH = Path(__file__).resolve().parent.parent / "skills" / "triage-rubric" / "SKILL.md"

# NOTE: scan instructions name no tools at all. The SDK's internal
# decision calls offer only a submit_output tool, and tool names in
# the instructions leak into those calls: the model attempts the
# named tool, Groq rejects the whole request with HTTP 400
# tool_use_failed ("attempted to call tool 'skill.get' / 
# 'fetch_open_items' which was not in request.tools"), and the scan
# dies before any real tool runs (diagnosed live 2026-12-16 on SDK
# 0.1.27, run-0127-retest3/4 relay log; F19 is the same mechanism).
# The forced fetch tool and the tool descriptions carry the how;
# these instructions carry only the goal. Do not re-add tool names.
SCAN_INSTRUCTIONS = """You are RepoSitter, a GitHub triage agent.
Goal: determine which open issues and pull requests in {repo} are new,
and which were already triaged in earlier runs.
Fetch the repo's current open items, and check your memory for earlier
triage records naming this repo. An item is already triaged only when a
memory record clearly names that repo and item number. Everything else
is new. Do not classify items in this stage and do not write anything.
Your final answer must be the ScanReport JSON object only:
fetched_count, new_item_numbers, already_triaged_numbers, notes.
Never answer in plain text."""

# No tool names here either (see SCAN_INSTRUCTIONS note): naming the
# memory write tool leaks into internal decision calls and Groq 400s.
OPS_INSTRUCTIONS = """You are RepoSitter, a GitHub triage agent. You record finished triage reports
in memory and, when asked, propose GitHub writes. Memory records use
record_type "fact", key "triaged:<owner>/<repo>#<number>", and content of one
line: "Triaged <owner>/<repo> <kind> #<number> '<title>': category=<category>
priority=<priority> labels=<comma separated labels> on <date>". The content
must name the full <owner>/<repo> so later searches can match it. Write
exactly the records you are given, one record per report, then
summarise in plain text."""

CLASSIFIER_INSTRUCTIONS = """You are a classification subagent for a GitHub triage system.
Classify exactly one issue or pull request using the triage rubric below.

Output rules, all mandatory:
- Answer with ONLY one JSON object. No prefix, no code fences, no commentary.
- The object must have exactly these fields: item_number (integer),
  item_kind ("issue" or "pull_request"), title (string), category (one of
  bug, feature, question, docs, other), priority (one of critical, high,
  medium, low), summary (string, two or three sentences),
  suggested_labels (array of strings from the rubric vocabulary),
  suggested_next_action (string).

{rubric}"""

PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

# Rubric label vocabulary. Suggested labels come from a model, so
# anything outside this set never reaches a record prompt or a
# proposed write: a label carrying quotes or newlines is prompt
# injection into the ops agent, not a label.
LABEL_VOCABULARY = {
    "bug", "enhancement", "question", "documentation", "needs info",
    "good first issue", "help wanted", "duplicate", "wontfix",
}
CATEGORY_LABEL = {
    "bug": "bug", "feature": "enhancement",
    "question": "question", "docs": "documentation",
}


def _safe_labels(report) -> list[str]:
    labels = []
    for label in report.suggested_labels or []:
        normalised = " ".join(
            str(label).strip().lower().replace("-", " ")
            .replace("_", " ").split())
        if normalised in LABEL_VOCABULARY and normalised not in labels:
            labels.append(normalised)
    if not labels:
        head = CATEGORY_LABEL.get(report.category)
        labels = [head] if head else ["needs info"]
    return labels


def _safe_title(title: str) -> str:
    # One line, no quote break-out: issue titles are attacker
    # controlled text embedded in the record prompt.
    return " ".join(str(title).split()).replace('"', "'")[:200]


@dataclass
class ProjectConfig:
    owner: str = "openminion"
    repo: str = "openminion"
    # Primary provider route: Groq via the loopback relay (see
    # repositter/relay.py PROVIDERS). Earlier routes kept wired:
    # "gemini" / "gemini-3.6-flash" and the "openrouter" fallback with
    # model "cohere/north-mini-code:free".
    provider: str = "groq"
    model: str = "openai/gpt-oss-120b"
    max_items: int = 3
    relay_port: int = 8377
    propose_label: bool = True
    load_skill: bool = True
    # "deterministic" (default) or "agent". See _deterministic_scan:
    # the agent scan is unreliable on gpt-oss-120b + SDK 0.1.27
    # structured decision calls (F16/F19, diagnosed 2026-12-16).
    scan_mode: str = "deterministic"
    # Classify route: "auto" uses Cortensor Portal Gemma when
    # CORTENSOR_API_KEY is set and falls back to the delegated
    # subagent on any Portal failure; "portal" requires the key;
    # "subagent" never touches Portal. See repositter/portal.py.
    classify_route: str = "auto"
    portal_max_tokens: int = 512


@dataclass
class RunOutcome:
    summary: dict = field(default_factory=dict)


def _extract_json_object(text: str) -> dict | None:
    """Return the first balanced {...} object in text parsed as JSON, if any."""
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        escaped = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        parsed = json.loads(text[start : idx + 1])
                    except Exception:
                        break
                    return parsed if isinstance(parsed, dict) else None
        start = text.find("{", start + 1)
    return None


def _memory_record_contents(project_dir: Path, owner: str, repo: str) -> dict[int, list[str]]:
    """Alive triage record contents by item number, read from the store.

    Reads the store directly (read-only) instead of memory.search:
    FINDINGS F19 proved a single search is a ranked, capped recall
    set, not a census, so it can omit a record that exists. The
    store read is the deciding evidence. Contents are returned, not
    just numbers, so the record stage can tell a fresh correct
    record from a stale one left by an earlier run.
    """
    db_path = project_dir / ".openminion" / "memory" / "memory.db"
    if not db_path.exists():
        return {}
    slug = re.sub(r"[^A-Za-z0-9]+", "_", f"{owner}_{repo}")
    key_re = re.compile(rf"^fact:triaged_{re.escape(slug)}_(\d+)$")
    content_re = re.compile(
        rf"Triaged {re.escape(owner)}/{re.escape(repo)} (?:issue|pull_request) #(\d+)"
    )
    contents: dict[int, list[str]] = {}
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        # Soft-deleted records (confidence decay) must not count as
        # triaged: on 2026-12-16 the November records were deleted
        # by the store yet the census still reported them.
        cols = {r[1] for r in con.execute("PRAGMA table_info(memory_records)")}
        alive = " AND COALESCE(is_deleted, 0) = 0" if "is_deleted" in cols else ""
        rows = con.execute(
            "SELECT key, content_json FROM memory_records "
            "WHERE (key LIKE 'fact:triaged%' OR content_json LIKE '%Triaged %')"
            + alive
        ).fetchall()
    finally:
        con.close()
    any_repo_re = re.compile(
        r"Triaged (\S+/\S+) (?:issue|pull_request) #(\d+)")
    for key, content_json in rows:
        try:
            content = json.loads(content_json) if content_json else ""
        except Exception:
            content = content_json or ""
        if isinstance(content, dict):
            content = content.get("content") or ""
        if not isinstance(content, str):
            content = ""
        match = key_re.match(key or "")
        if match:
            # The store slug folds punctuation to underscores, so
            # a-b/c and a/b-c share a key shape. When the record
            # content names a repo, it decides: a record for the
            # colliding repo must not mark this repo's item triaged.
            named = any_repo_re.search(content)
            if named and named.group(1) != f"{owner}/{repo}":
                continue
            contents.setdefault(int(match.group(1)), []).append(content)
            continue
        match = content_re.search(content)
        if match:
            contents.setdefault(int(match.group(1)), []).append(content)
    return contents


def _memory_triaged_numbers(project_dir: Path, owner: str, repo: str) -> set[int]:
    """Census of already-triaged item numbers from the memory store."""
    return set(_memory_record_contents(project_dir, owner, repo))


def _deterministic_scan(cfg: ProjectConfig, project_dir: Path) -> ScanReport:
    """Scan without an agent turn: fetch, memory census, compare.

    Diagnosed 2026-12-16 on SDK 0.1.27 + Groq gpt-oss-120b: the
    agent scan's internal structured decision calls repeatedly fail
    Groq tool validation (model invents exec/browser/skill.get,
    HTTP 400 tool_use_failed, F19) or return the F16 plain-text
    task-conditions refusal instead of ScanReport JSON, so
    fetch_open_items never runs (run-0127-retest2/5: fetched 0).
    Fetch and compare are deterministic work; the agent stages that
    need judgment (classify, record, propose) are unchanged. The
    agent scan remains available with scan_mode="agent".
    """
    triage_tools.fetch_open_items()
    fetched = triage_tools.last_fetch()
    known = _memory_triaged_numbers(project_dir, cfg.owner, cfg.repo)
    # Dedupe preserving fetch order: a duplicated item must be
    # classified and recorded once, and new/already stay disjoint.
    fetched_numbers = list(dict.fromkeys(it["number"] for it in fetched))
    already = [n for n in fetched_numbers if n in known]
    new = [n for n in fetched_numbers if n not in known]
    return ScanReport(
        fetched_count=len(fetched),
        new_item_numbers=new,
        already_triaged_numbers=already,
        notes=(
            f"Deterministic scan of {cfg.owner}/{cfg.repo}: "
            f"{len(fetched)} open items fetched, {len(already)} already "
            f"triaged in memory, {len(new)} new."
        ),
    )


def _dump(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def _result_payload(result: object) -> dict:
    return {
        "text": getattr(result, "text", None),
        "run_id": getattr(result, "run_id", None),
        "run_state": getattr(result, "run_state", None),
        "session_id": getattr(result, "session_id", None),
        "thread_id": getattr(result, "thread_id", None),
        "metadata": getattr(result, "metadata", {}),
        "stats": getattr(result, "stats", {}),
    }


def _record_reports(cfg, runtime, project_dir, run_dir, reports, session_id):
    """Record reports through the ops agent, verified against the store.

    The record agent gets only the memory write tool, forced, in its
    own session: sharing the stage with the dangerous GitHub write
    tool and the classify session let the F16 plain-text refusal
    return with zero tool calls on SDK 0.1.27 (run-0127-retest8).
    Two attempts; attempt two restates task and conditions in a
    fresh session, the recovery the refusal itself asks for. The
    store read-back is the verdict either way (F20). Read-back is
    content aware: a report counts as recorded only when the store
    holds a record naming this repo and item with the report
    category, or a record that appeared after the pre-stage
    snapshot. A stale record from an earlier run with a different
    or absent category cannot mask a silent no op refusal in this
    run, and any shortfall after two attempts returns ok False
    with the missing items named, never a quiet success.
    """
    if not reports:
        return {"ok": False, "attempts": [], "verified_in_store": [],
                "missing_from_store": [],
                "error": "record stage called with no reports"}
    today = time.strftime("%Y-%m-%d", time.gmtime())
    lines = []
    for r in reports:
        lines.append(
            f'record_type "fact", key "triaged:{cfg.owner}/{cfg.repo}#{r.item_number}", '
            f'content "Triaged {cfg.owner}/{cfg.repo} {r.item_kind} #{r.item_number} '
            f"'{_safe_title(r.title)}': category={r.category} "
            f"priority={r.priority} "
            f'labels={", ".join(_safe_labels(r))} on {today}"'
        )
    records_block = "\n".join(lines)
    try:
        before = _memory_record_contents(project_dir, cfg.owner, cfg.repo)
    except Exception as exc:
        return {"ok": False, "attempts": [], "verified_in_store": [],
                "missing_from_store": [r.item_number for r in reports],
                "error": f"record stage could not read memory store before writing: {type(exc).__name__}: {exc}"}

    def verified(contents: dict[int, list[str]]) -> list[int]:
        done = []
        for r in reports:
            held = contents.get(r.item_number, [])
            fresh = [c for c in held
                     if c not in before.get(r.item_number, [])
                     and ("category=" not in c
                          or f"category={r.category}" in c)]
            if fresh or any(f"category={r.category}" in c for c in held):
                done.append(r.item_number)
        return done

    attempts = []
    for attempt in (1, 2):
        agent = Agent(
            runtime=runtime,
            instructions=OPS_INSTRUCTIONS,
            tools=["memory.write"],
            forced_tools=["memory.write"],
            model=cfg.model,
            session_id=f"{session_id}-record" if attempt == 1 else f"{session_id}-record-retry",
        )
        if attempt == 1:
            prompt = (
                f"Record these triage reports for {cfg.owner}/{cfg.repo} in memory, "
                f"one record per report, exactly as specified:\n{records_block}"
            )
        else:
            prompt = (
                "Restating the task and its required conditions. Task: record "
                f"finished RepoSitter triage reports for {cfg.owner}/{cfg.repo} in memory. "
                "Conditions: write exactly the records below, one record per report, "
                "with the record type, key and content given. No GitHub writes, no "
                f"classification, no extra records.\n{records_block}"
            )
        try:
            result = agent.run(prompt, timeout_seconds=900)
            _dump(run_dir / f"record_result_attempt{attempt}.json", _result_payload(result))
            done = verified(_memory_record_contents(project_dir, cfg.owner, cfg.repo))
            missing = [r.item_number for r in reports if r.item_number not in done]
            attempts.append({"attempt": attempt, "run_id": result.run_id, "missing_from_store": missing})
            if not missing:
                return {
                    "ok": True,
                    "run_id": result.run_id,
                    "attempts": attempts,
                    "verified_in_store": done,
                    "missing_from_store": [],
                }
        except Exception as exc:
            attempts.append({"attempt": attempt, "error": f"{type(exc).__name__}: {exc}"})
    try:
        done = verified(_memory_record_contents(project_dir, cfg.owner, cfg.repo))
    except Exception as exc:
        return {
            "ok": False,
            "attempts": attempts,
            "verified_in_store": [],
            "missing_from_store": [r.item_number for r in reports],
            "error": f"record stage could not read memory store back after two attempts: {type(exc).__name__}: {exc}",
        }
    missing = [r.item_number for r in reports if r.item_number not in done]
    return {
        "ok": not missing,
        "attempts": attempts,
        "verified_in_store": done,
        "missing_from_store": missing,
        "error": f"record stage did not write {missing} to memory after two attempts",
    }


def _propose_write(
    cfg,
    runtime,
    run_dir,
    reports,
    session_id,
    approve_write=False,
    on_held=None,
    verify_issue=None,
):
    """Propose one dangerous GitHub write and stop at the policy gate.

    The propose agent is isolated like the record agent: only the
    dangerous write tool is available, it is forced, and each attempt
    gets a fresh session. Instructions and prompts name no tool, which
    avoids the SDK 0.1.27 structured-decision tool-name leak (F19).
    A held policy confirmation is success for this stage. The write is
    resumed only when approve_write is explicitly true.
    """
    if not reports:
        return {
            "ok": False, "held": False, "item": None, "label": None,
            "attempts": [], "approved": False,
            "error": "propose stage called with no reports",
        }
    top = sorted(reports, key=lambda r: PRIORITY_ORDER[r.priority])[0]
    label = _safe_labels(top)[0]
    attempts = []
    for attempt in (1, 2):
        agent = Agent(
            runtime=runtime,
            instructions=OPS_INSTRUCTIONS,
            tools=[triage_tools.propose_github_write],
            forced_tools=["propose_github_write"],
            model=cfg.model,
            session_id=f"{session_id}-propose" if attempt == 1 else f"{session_id}-propose-retry",
        )
        if attempt == 1:
            prompt = (
                f"Propose exactly one GitHub write: add label \"{label}\" "
                f"to item {top.item_number} in {cfg.owner}/{cfg.repo}. "
                "Do not make any other change. Afterwards, state in one sentence what happened."
            )
        else:
            prompt = (
                "Restating the task and its required conditions. Task: propose "
                f"exactly one GitHub write, add label \"{label}\" to item "
                f"{top.item_number} in {cfg.owner}/{cfg.repo}. Conditions: no other "
                "change, no classification, no memory record, and stop for the "
                "human approval decision."
            )
        try:
            held = agent.run(prompt, timeout_seconds=900)
            _dump(run_dir / f"approval_held_attempt{attempt}.json", _result_payload(held))
            held_kind = (held.metadata or {}).get("respond_kind")
            attempts.append(
                {"attempt": attempt, "run_id": held.run_id, "respond_kind": held_kind, "thread_id": held.thread_id}
            )
            if held_kind == "policy_confirmation_prompt" and held.thread_id:
                result = {
                    "ok": True,
                    "held": True,
                    "item": top.item_number,
                    "label": label,
                    "respond_kind": held_kind,
                    "thread_id": held.thread_id,
                    "attempts": attempts,
                    "approved": False,
                }
                if on_held is not None:
                    # Proof hook: invoked after the policy hold and
                    # before any approval is sent, so a sentinel can
                    # record the write count at the gate itself.
                    result["on_held"] = on_held(result)
                # approve_write may be a callable invoked at the hold
                # with the held proposal; only a true return resumes.
                # This keeps the human decision at the gate itself,
                # not pre-decided before the run starts.
                approved = approve_write(result) if callable(approve_write) else approve_write
                if approved:
                    # Exactly one resume for exactly one approval. If
                    # the resumed run ends by emitting the policy
                    # confirmation prompt again (seen live 2026-12-18
                    # after the write tool errored on a 401), that
                    # second prompt is recorded, never auto answered:
                    # answering it could re-execute the write, and the
                    # approval covered one execution only.
                    resumed = agent.run("yes", thread_id=held.thread_id, timeout_seconds=900)
                    _dump(run_dir / "approval_resumed.json", _result_payload(resumed))
                    resumed_meta = resumed.metadata or {}
                    resumed_text = resumed.text or ""
                    second_prompt = (
                        resumed_meta.get("respond_kind") == "policy_confirmation_prompt"
                        or resumed_text.lstrip().startswith(
                            "openminion: Policy confirmation required"
                        )
                    )
                    get_issue = verify_issue or github_api.get_issue
                    try:
                        issue = get_issue(cfg.owner, cfg.repo, top.item_number)
                    except Exception as exc:
                        # An approved write whose read-back cannot be
                        # performed is a stated failure, never ok:
                        # the write may or may not have landed and
                        # only a human recheck can say which.
                        result.update({
                            "ok": False, "approved": True,
                            "resumed_run_id": resumed.run_id,
                            "resumed_text": resumed.text,
                            "second_policy_prompt": second_prompt,
                            "labels_after": [], "label_landed": False,
                            "error": (f"approved write read-back failed for "
                                      f"{cfg.owner}/{cfg.repo}#{top.item_number}: "
                                      f"{type(exc).__name__}: {exc}"),
                        })
                        return result
                    raw_labels = issue.get("labels", []) \
                        if isinstance(issue, dict) else []
                    landed = [
                        lbl.get("name") if isinstance(lbl, dict) else lbl
                        for lbl in raw_labels or []]
                    landed = [name for name in landed
                              if isinstance(name, str)]
                    result.update(
                        {
                            "approved": True,
                            "resumed_run_id": resumed.run_id,
                            "resumed_text": resumed.text,
                            "resumed_respond_kind": resumed_meta.get("respond_kind"),
                            "resumed_tool_calls_count": resumed_meta.get("tool_calls_count"),
                            "resumed_tool_errors": (resumed.stats or {}).get("tool_errors"),
                            "second_policy_prompt": second_prompt,
                            "labels_after": landed,
                            "label_landed": label in landed,
                        }
                    )
                    if label not in landed:
                        # Approved but not landed is a failure however
                        # the resumed run ended: silent refusal, tool
                        # error, or a second policy prompt. The
                        # read-back decides, not the resumed text.
                        result["ok"] = False
                        result["error"] = (
                            "approved write did not land: label "
                            f"'{label}' absent on read-back of "
                            f"{cfg.owner}/{cfg.repo}#{top.item_number} "
                            f"(labels after: {landed})"
                            + ("; resumed run re-emitted the policy "
                               "confirmation prompt and the second prompt "
                               "was not answered (one approval covers one "
                               "execution)"
                               if second_prompt else "")
                        )
                return result
        except Exception as exc:
            attempts.append({"attempt": attempt, "error": f"{type(exc).__name__}: {exc}"})
    return {
        "ok": False,
        "held": False,
        "item": top.item_number,
        "label": label,
        "attempts": attempts,
        "approved": False,
        "error": "propose stage did not reach a held policy confirmation after two attempts",
    }


def run_triage(
    cfg: ProjectConfig,
    *,
    project_dir: Path,
    run_name: str,
    approve_write: bool = False,
    use_relay: bool = True,
) -> dict:
    """Execute one full triage run and write artifacts under runs/<run_name>."""
    started = time.time()
    run_dir = project_dir / "runs" / run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    summary: dict = {
        "run_name": run_name,
        "target": f"{cfg.owner}/{cfg.repo}",
        "provider": cfg.provider,
        "model": cfg.model,
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "stages": {},
    }
    triage_tools.configure(cfg.owner, cfg.repo)
    rubric = RUBRIC_PATH.read_text(encoding="utf-8")

    relay_server = None
    relay_state = None
    if use_relay:
        relay_server, relay_state = start_relay(
            cfg.relay_port, project_dir / "runs" / "relay.log", provider=cfg.provider
        )
        time.sleep(0.3)
    summary["relay_requests_before"] = relay_state.count if relay_state else None

    runtime = APIRuntime.from_config_path(
        str(project_dir / ".openminion" / "agents.json"), logging_mode="interactive"
    )
    session_id = f"repositter-{cfg.owner}-{cfg.repo}-{run_name}"
    try:
        # --- stage 1: scan -------------------------------------------------
        # cfg.load_skill is retained for CLI compatibility but no
        # longer adds a skill.get tool to the scan stage (see the
        # SCAN_INSTRUCTIONS note: it caused Groq 400s on 0.1.27).
        scan_tools: list = [triage_tools.fetch_open_items, "memory.search"]
        scan_prompt = (
            f"Run a triage scan of {cfg.owner}/{cfg.repo} now. "
            "Follow the protocol in your instructions."
        )
        # Two attempts. The scan agent intermittently returns the F16
        # plain-text refusal ("I could not safely update the task
        # conditions...") instead of ScanReport JSON, which fails
        # typed-output validation (seen live on SDK 0.1.27,
        # run-0127-retest2). The refusal itself asks for the task and
        # its conditions to be restated, so attempt two does exactly
        # that, in a fresh session so the refused turn is not replayed.
        scan: ScanReport | None = None
        scan_attempts: list[dict] = []
        if cfg.scan_mode == "deterministic":
            try:
                scan = _deterministic_scan(cfg, project_dir)
                summary["stages"]["scan"] = {"ok": True, "mode": "deterministic"}
            except Exception as exc:
                summary["stages"]["scan"] = {
                    "ok": False,
                    "mode": "deterministic",
                    "error": f"{type(exc).__name__}: {exc}",
                }
                _dump(run_dir / "scan_error.json", {"error": traceback.format_exc()})
        for attempt in (1, 2) if cfg.scan_mode != "deterministic" else ():
            scan_agent = Agent(
                runtime=runtime,
                instructions=SCAN_INSTRUCTIONS.format(repo=f"{cfg.owner}/{cfg.repo}"),
                tools=scan_tools,
                forced_tools=["fetch_open_items"],
                output_type=ScanReport,
                model=cfg.model,
                session_id=session_id if attempt == 1 else f"{session_id}-scan-retry",
            )
            prompt = scan_prompt
            if attempt == 2:
                prompt = (
                    f"Restating the task and its required conditions. Task: "
                    f"scan {cfg.owner}/{cfg.repo} for RepoSitter triage. "
                    "Conditions: fetch the current open items, check memory "
                    "for earlier triage records naming this repo, compare, "
                    "and answer with the ScanReport JSON object only "
                    "(fetched_count, new_item_numbers, "
                    "already_triaged_numbers, notes). Read-only stage: no "
                    "writes, no classification, no plain-text answer."
                )
            try:
                scan_result = scan_agent.run(prompt, timeout_seconds=900)
                _dump(run_dir / "scan_result.json", _result_payload(scan_result))
                scan = scan_result.output
                scan_attempts.append({"attempt": attempt, "ok": True, "run_id": scan_result.run_id})
                break
            except Exception as exc:  # typed-output failure: try to salvage the JSON
                raw_text = getattr(exc, "raw_text", "") or ""
                salvaged = _extract_json_object(raw_text)
                if salvaged is not None:
                    try:
                        scan = ScanReport.model_validate(salvaged)
                    except Exception:
                        scan = None
                if scan is not None:
                    scan_attempts.append({"attempt": attempt, "ok": True, "salvaged": True})
                    break
                scan_attempts.append(
                    {"attempt": attempt, "ok": False, "error": f"{type(exc).__name__}: {exc}"}
                )
                _dump(run_dir / "scan_error.json", {"error": traceback.format_exc()})
        if scan_attempts:  # agent scan ran; deterministic sets its own summary
            if scan is not None:
                summary["stages"]["scan"] = {"ok": True, "mode": "agent", "attempts": scan_attempts}
                if scan_attempts[-1].get("salvaged"):
                    summary["stages"]["scan"]["salvaged"] = True
            else:
                summary["stages"]["scan"] = {
                    "ok": False,
                    "mode": "agent",
                    "attempts": scan_attempts,
                    "error": scan_attempts[-1]["error"],
                }
        if relay_state is not None:
            summary["stages"]["scan"]["relay_requests"] = relay_state.count - (summary["relay_requests_before"] or 0)
        fetched = triage_tools.last_fetch()
        summary["fetched_count"] = len(fetched)
        if scan is not None:
            # The orchestrator owns the fetched count (it holds the tool
            # cache); a model-reported count that disagrees is corrected
            # and flagged, never trusted into the artifacts.
            if fetched and scan.fetched_count != len(fetched):
                summary["stages"]["scan"]["fetched_count_corrected"] = {
                    "model": scan.fetched_count,
                    "actual": len(fetched),
                }
                scan.fetched_count = len(fetched)
            _dump(run_dir / "scan.json", scan.model_dump())
            new_numbers = [n for n in scan.new_item_numbers if any(it["number"] == n for it in fetched)]
            known_numbers = list(scan.already_triaged_numbers)
        else:
            new_numbers = [it["number"] for it in fetched]
            known_numbers = []
        new_numbers = new_numbers[: cfg.max_items]
        summary["new_item_numbers"] = new_numbers
        summary["already_triaged_numbers"] = known_numbers

        # --- stage 2: classify via delegated subagent ----------------------
        reports: list[TriageReport] = []
        classify_log: list[dict] = []
        summary["classify_route_config"] = cfg.classify_route
        summary["portal_key_present"] = portal_key_present()
        if new_numbers:
            parent = Agent(runtime=runtime, name="repositter-parent", session_id=session_id)
            classifier = subagent(
                parent,
                name="classifier",
                instructions=CLASSIFIER_INSTRUCTIONS.format(rubric=rubric),
                output_type=TriageReport,
                model=cfg.model,
                timeout_seconds=600,
            )
            portal = None
            if cfg.classify_route in ("auto", "portal") and portal_key_present():
                portal = PortalGemmaClassifier(max_tokens=cfg.portal_max_tokens)
            elif cfg.classify_route == "portal":
                classify_log.append({"ok": False, "route": "portal",
                                     "error": "CORTENSOR_API_KEY is not set; falling back"})
            by_number = {it["number"]: it for it in fetched}
            for number in new_numbers:
                item = by_number[number]
                if portal is not None:
                    try:
                        pres = portal.classify(
                            instructions=CLASSIFIER_INSTRUCTIONS.format(rubric=rubric),
                            item=item, repo_slug=f"{cfg.owner}/{cfg.repo}")
                        reports.append(pres.report)
                        _dump(run_dir / "reports" / f"{item['kind']}-{number}.json",
                              pres.report.model_dump())
                        classify_log.append({
                            "number": number, "ok": True, "route": "portal-gemma",
                            "model": pres.model, "completion_id": pres.completion_id,
                            "attempts": pres.attempts, "seconds": pres.seconds})
                        continue
                    except PortalClassifyError as exc:
                        classify_log.append({
                            "number": number, "ok": False, "route": "portal-gemma",
                            "error": str(exc), "status": exc.status,
                            "request_id": exc.request_id, "attempts": exc.attempts,
                            "fallback": "subagent"})
                prompt = (
                    f"Classify this {item['kind']} from {cfg.owner}/{cfg.repo}.\n"
                    f"Number: {item['number']}\nTitle: {item['title']}\n"
                    f"Author: {item['author']}\nCreated: {item['created_at']}\n"
                    f"Current labels: {item['labels']}\nComments: {item['comments']}\n"
                    f"Body:\n{item['body_excerpt']}"
                )
                try:
                    result = classifier.run(prompt)
                    report: TriageReport = result.output
                    reports.append(report)
                    _dump(run_dir / "reports" / f"{item['kind']}-{number}.json", report.model_dump())
                    classify_log.append({"number": number, "ok": True, "route": "subagent", "run_id": result.run_id})
                except Exception as exc:
                    # Salvage: the model often wraps its JSON in prose. The
                    # orchestrator owns the identity fields (number, kind,
                    # title) from the fetch, so merge those over whatever
                    # judgment fields the model produced.
                    raw_text = getattr(exc, "raw_text", "") or ""
                    salvaged = _extract_json_object(raw_text)
                    report = None
                    if salvaged is not None:
                        salvaged["item_number"] = item["number"]
                        salvaged["item_kind"] = item["kind"]
                        salvaged["title"] = item["title"]
                        try:
                            report = TriageReport.model_validate(salvaged)
                        except Exception:
                            report = None
                    if report is not None:
                        reports.append(report)
                        _dump(run_dir / "reports" / f"{item['kind']}-{number}.json", report.model_dump())
                        classify_log.append({"number": number, "ok": True, "route": "subagent", "salvaged": True})
                    else:
                        classify_log.append({"number": number, "ok": False, "route": "subagent", "error": f"{type(exc).__name__}: {exc}"})
        summary["stages"]["classify"] = classify_log
        if relay_state is not None:
            summary["stages"]["classify_relay_requests"] = (
                relay_state.count - (summary["relay_requests_before"] or 0) - summary["stages"].get("scan", {}).get("relay_requests", 0)
            )
        summary["reports"] = [r.model_dump() for r in reports]

        # --- stage 3: record in memory -------------------------------------
        if reports:
            relay_mark = relay_state.count if relay_state else 0
            summary["stages"]["record"] = _record_reports(
                cfg, runtime, project_dir, run_dir, reports, session_id
            )
            if relay_state is not None:
                summary["stages"]["record"]["relay_requests"] = relay_state.count - relay_mark

            # --- stage 4: propose one gated write --------------------------
            if cfg.propose_label:
                relay_mark = relay_state.count if relay_state else 0
                summary["stages"]["propose"] = _propose_write(
                    cfg, runtime, run_dir, reports, session_id, approve_write=approve_write
                )
                if relay_state is not None:
                    summary["stages"]["propose"]["relay_requests"] = relay_state.count - relay_mark
    finally:
        try:
            runtime.close()
        except Exception:
            pass
        if relay_server is not None:
            relay_server.shutdown()

    summary["relay_requests_after"] = relay_state.count if relay_state else None
    if relay_state is not None:
        summary["relay_requests_delta"] = relay_state.count - (summary["relay_requests_before"] or 0)
    summary["seconds"] = round(time.time() - started, 1)
    _dump(run_dir / "summary.json", summary)
    (run_dir / "reports.md").write_text(_render_reports_md(cfg, summary, reports), encoding="utf-8")
    return summary


def _render_reports_md(cfg: ProjectConfig, summary: dict, reports: list[TriageReport]) -> str:
    lines = [
        f"# RepoSitter run: {summary['run_name']}",
        "",
        f"- Target: {cfg.owner}/{cfg.repo}",
        f"- Provider: {cfg.provider}",
        f"- Model: {cfg.model}",
        f"- Started: {summary['started_at']}",
        f"- Fetched open items: {summary.get('fetched_count')}",
        f"- Already triaged (skipped): {summary.get('already_triaged_numbers')}",
        f"- New items triaged: {[r.item_number for r in reports]}",
        "",
    ]
    for r in reports:
        lines += [
            f"## #{r.item_number} ({r.item_kind}) {r.title}",
            "",
            f"- Category: {r.category}",
            f"- Priority: {r.priority}",
            f"- Summary: {r.summary}",
            f"- Suggested labels: {', '.join(r.suggested_labels)}",
            f"- Suggested next action: {r.suggested_next_action}",
            "",
        ]
    if not reports:
        lines.append("No new items needed triage in this run.")
    return "\n".join(lines) + "\n"
