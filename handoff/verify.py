"""Verify every full conversation and every truncated prefix. Offline: no LLM calls.

FULL conversation checks
  F1 schema        messages parse as tau2 Message objects; history is structurally valid
  F2 termination   ended by user_stop / agent_stop (not max_steps / too_many_errors / error)
  F3 replay        replaying every tool call on a fresh environment reproduces recorded outputs
  F4 db_reward     DB check recomputed offline equals the stored db_match
  F5 tool_errors   number of tool calls that returned an error (warn if > 0)
  F6 user_sim      user simulator sanity (non-empty opening, no role confusion, no premature stop)
  F7 commit        if the task's gold needs agent writes, the agent executed at least one write
  F8 tool_health   agent tool-calling quality (small open models!): unknown tool names, tool calls
                   leaked as plain text instead of structured tool_calls, argument errors returned by
                   the env, and repeated identical calls (loops). Any occurrence -> warn

TRUNCATED prefix checks
  T1 is_prefix     prefix == source conversation messages[:cut_index], byte-for-byte
  T2 write_free    no agent WRITE / terminal tool call anywhere in the prefix
  T3 boundary      prefix ends on a user utterance or agent-tool result; next original turn is the agent's
  T4 replay        prefix replays on a fresh env (state Agent B inherits is reproducible)
  T5 resumable     tau2 Orchestrator.validate_message_history accepts it, no dangling tool calls
  T7 prefix_tools  the prefix itself has no tool-health problems (leaks / unknown tools / errors), so
                   Agent B does not inherit a corrupted state
  T6 work_left     the held-out continuation contains work for B (warn if no remaining agent write
                   while the gold needs one)

Status per item: pass | warn | fail.  "clean" = no fail and no warn.
Outputs: data/verification/{full,truncated}_report.csv, summary.json, SUMMARY.md, data/manifest.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import traceback
from collections import Counter, defaultdict
from pathlib import Path

from handoff.common import (DATA, FULL, TERMINAL_TOOLS, TRUNC, VERIFY, is_agent_write, msg_tool_calls, tool_types,
                            write_json)
from handoff.probe_tools import LEAK

GOOD_END = {"user_stop", "agent_stop"}
# Phrases that indicate the user simulator broke character (talks like the agent / about tools).
ROLE_CONFUSION = re.compile(
    r"(as an ai\b|i am an ai|how can i (help|assist) you today|the (tools|functions) (provided|available)"
    r"|i don't have access to (any )?(tools|functions)|<tool_call>|\bfunction call\b)", re.I)


def _parse(msgs: list[dict]):
    from pydantic import TypeAdapter
    from tau2.data_model.message import Message

    ta = TypeAdapter(Message)
    return [ta.validate_python(m) for m in msgs]


def _fresh_env(domain: str, task: dict):
    from tau2.data_model.tasks import Task
    from tau2.registry import registry

    t = Task.model_validate(task)
    env = registry.get_env_constructor(domain)()
    init = t.initial_state
    return env, t, (init.initialization_data if init else None), (init.initialization_actions if init else None)


def _replay(domain: str, task: dict, parsed) -> None:
    env, t, data, actions = _fresh_env(domain, task)
    hist = list(t.initial_state.message_history or []) if t.initial_state else []
    env.set_state(data, actions, hist + list(parsed), strict=True)


def tool_health(domain: str, msgs: list[dict]) -> dict:
    known = set(tool_types(domain)["agent"])
    calls = [(i, tc) for i, m in enumerate(msgs) if m.get("role") == "assistant" for tc in msg_tool_calls(m)]
    unknown = sum(tc["name"] not in known for _, tc in calls)
    leaks = sum(1 for m in msgs if m.get("role") == "assistant" and not msg_tool_calls(m)
                and LEAK.search(m.get("content") or ""))
    agent_tool_msgs = [m for m in msgs if m.get("role") == "tool" and m.get("requestor") == "assistant"]
    errors = sum(1 for m in agent_tool_msgs if m.get("error"))
    # loop = identical call (name+args) >=3 times in a row with no user utterance in between;
    # terminal tools (transfer) must occur at most once, whatever their (re-worded) arguments
    sig, run, loops = None, 0, 0
    for m in msgs:
        if m.get("role") == "user" and not msg_tool_calls(m):
            sig, run = None, 0
        for tc in (msg_tool_calls(m) if m.get("role") == "assistant" else []):
            key = (tc["name"], json.dumps(tc.get("arguments"), sort_keys=True))
            run = run + 1 if key == sig else 1
            sig = key
            loops += run == 3
    loops += max(0, sum(tc["name"] in TERMINAL_TOOLS for _, tc in calls) - 1) and 1
    empty = sum(1 for m in msgs if m.get("role") == "assistant" and not msg_tool_calls(m)
                and not (m.get("content") or "").strip())
    return {"n_agent_calls": len(calls), "unknown_tools": unknown, "text_leaks": leaks,
            "agent_tool_errors": errors, "call_loops": loops, "empty_agent_turns": empty}


def _res(checks: dict) -> str:
    v = list(checks.values())
    return "fail" if "fail" in v else ("warn" if "warn" in v else "pass")


def verify_full(path: Path) -> dict:
    conv = json.loads(path.read_text())
    meta, msgs, task, domain = conv["meta"], conv["messages"], conv["task"], conv["meta"]["domain"]
    c, notes = {}, []
    try:
        from tau2.orchestrator.orchestrator import Orchestrator

        parsed = _parse(msgs)
        Orchestrator.validate_message_history([m for m in parsed if m.role != "system"])
        c["F1_schema"] = "pass"
    except Exception as e:
        c["F1_schema"] = "fail"
        notes.append(f"schema: {e}")
        parsed = None
    c["F2_termination"] = "pass" if meta["termination_reason"] in GOOD_END else "fail"
    if c["F2_termination"] == "fail":
        notes.append(f"termination={meta['termination_reason']}")
    if parsed is not None:
        try:
            _replay(domain, task, parsed)
            c["F3_replay"] = "pass"
        except Exception as e:
            c["F3_replay"] = "fail"
            notes.append(f"replay: {str(e)[:200]}")
        try:
            from tau2.data_model.tasks import Task
            from tau2.evaluator.evaluator_env import EnvironmentEvaluator
            from tau2.registry import registry

            ri = EnvironmentEvaluator.calculate_reward(
                environment_constructor=registry.get_env_constructor(domain),
                task=Task.model_validate(task), full_trajectory=parsed, solo_mode=False, env_kwargs={},
                strict_replay=False)
            recomputed = (ri.db_check.db_match if ri.db_check else None)
            stored = meta.get("db_match")
            c["F4_db_reward"] = "pass" if (stored is None or recomputed == stored) else "fail"
            if c["F4_db_reward"] == "fail":
                notes.append(f"db_match stored={stored} recomputed={recomputed}")
        except Exception as e:
            c["F4_db_reward"] = "warn"
            notes.append(f"db_eval: {str(e)[:200]}")
    n_err = sum(1 for m in msgs if m.get("role") == "tool" and m.get("error"))
    c["F5_tool_errors"] = "pass" if n_err == 0 else "warn"
    users = [m for m in msgs if m.get("role") == "user" and not msg_tool_calls(m)]
    u_text = [(m.get("content") or "") for m in users]
    user_issue = None
    if not u_text or not u_text[0].strip():
        user_issue = "empty first user turn"
    elif any(ROLE_CONFUSION.search(t) for t in u_text):
        user_issue = "user-sim role confusion phrase"
    elif len(users) <= 1 and meta["termination_reason"] == "user_stop":
        user_issue = "user stopped after one turn"
    c["F6_user_sim"] = "warn" if user_issue else "pass"
    if user_issue:
        notes.append(user_issue)
    needs_write = (meta.get("n_gold_agent_writes") or 0) > 0
    did_write = any(is_agent_write(domain, w) for w in meta.get("agent_writes_executed", []))
    c["F7_commit"] = "pass" if (not needs_write or did_write) else "warn"
    if c["F7_commit"] == "warn":
        notes.append("gold needs a write; agent executed none")
    th = tool_health(domain, msgs)
    bad = {k: v for k, v in th.items() if k != "n_agent_calls" and v}
    c["F8_tool_health"] = "warn" if bad else "pass"
    if bad:
        notes.append(f"tool health: {bad}")
    return {"conversation_id": meta["conversation_id"], "domain": domain, "run_id": meta["run_id"],
            "task_id": meta["task_id"], "trial": meta["trial"], "scenario": meta["scenario"],
            "reward": meta["reward"], "n_tool_errors": n_err, **th, **c, "status": _res(c),
            "notes": " | ".join(notes), "file": str(path)}


def verify_trunc(path: Path) -> dict:
    cut = json.loads(path.read_text())
    meta, prefix, task = cut["meta"], cut["prefix_messages"], cut["task"]
    domain = meta["domain"]
    src = FULL / f"{meta['source_conversation_id']}.json"
    c, notes = {}, []
    if src.exists():
        smsgs = json.loads(src.read_text())["messages"]
        c["T1_is_prefix"] = "pass" if smsgs[: meta["cut_index"]] == prefix else "fail"
        nxt = smsgs[meta["cut_index"]] if meta["cut_index"] < len(smsgs) else None
    else:
        c["T1_is_prefix"] = "fail"
        notes.append("source missing")
        nxt = None
    bad = [t["name"] for m in prefix if m.get("role") == "assistant" for t in msg_tool_calls(m)
           if is_agent_write(domain, t["name"]) or t["name"] in TERMINAL_TOOLS]
    c["T2_write_free"] = "pass" if not bad else "fail"
    if bad:
        notes.append(f"writes in prefix: {bad}")
    last = prefix[-1] if prefix else {}
    ends_ok = (last.get("role") == "user" and not msg_tool_calls(last)) or \
              (last.get("role") == "tool" and last.get("requestor") == "assistant")
    c["T3_boundary"] = "pass" if ends_ok and (nxt is None or nxt.get("role") == "assistant") else "fail"
    try:
        parsed = _parse(prefix)
        _replay(domain, task, parsed)
        c["T4_replay"] = "pass"
    except Exception as e:
        c["T4_replay"] = "fail"
        notes.append(f"replay: {str(e)[:200]}")
        parsed = None
    try:
        from tau2.orchestrator.orchestrator import Orchestrator

        Orchestrator.validate_message_history([m for m in (parsed or _parse(prefix)) if m.role != "system"])
        pending = 0
        for m in prefix:
            if m.get("role") in ("assistant", "user") and msg_tool_calls(m):
                pending = len(msg_tool_calls(m))
            elif m.get("role") == "tool":
                pending -= 1
            else:
                pending = 0
        c["T5_resumable"] = "pass" if pending == 0 else "fail"
    except Exception as e:
        c["T5_resumable"] = "fail"
        notes.append(f"resume: {str(e)[:200]}")
    pth = tool_health(domain, prefix)
    pbad = {k: v for k, v in pth.items() if k != "n_agent_calls" and v}
    c["T7_prefix_tools"] = "warn" if pbad else "pass"
    if pbad:
        notes.append(f"prefix tool health: {pbad}")
    left = meta.get("heldout_agent_writes") or []
    c["T6_work_left"] = "pass" if (left or (meta.get("n_gold_agent_writes") or 0) == 0) else "warn"
    return {"cut_id": meta["cut_id"], "source": meta["source_conversation_id"], "domain": domain,
            "run_id": meta["run_id"], "policy": meta["policy"], "cut_index": meta["cut_index"],
            "scenario": meta["scenario"], "source_reward": meta["reward"], **c, "status": _res(c),
            "notes": " | ".join(notes), "file": str(path)}


def _write_csv(path: Path, rows: list[dict]):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain", action="append")
    a = ap.parse_args()
    doms = a.domain or sorted(p.name for p in FULL.iterdir() if p.is_dir())

    def _safe(fn, p):
        try:
            return fn(p)
        except Exception:
            return {"file": str(p), "status": "fail", "notes": "crash: " + traceback.format_exc()[-300:]}

    full = [_safe(verify_full, p) for d in doms for p in sorted((FULL / d).glob("*/*.json"))]
    trunc = [_safe(verify_trunc, p) for d in doms for p in sorted((TRUNC / d).glob("*/*/*.json"))]
    _write_csv(VERIFY / "full_report.csv", full)
    _write_csv(VERIFY / "truncated_report.csv", trunc)

    full_ok = {r["conversation_id"]: r for r in full if "conversation_id" in r}
    manifest = []
    for r in trunc:
        if "source" not in r:
            continue
        fr = full_ok.get(r["source"], {})
        cm = json.loads(Path(r["file"]).read_text())["meta"]
        integrity = all(fr.get(k) == "pass" for k in ("F1_schema", "F2_termination", "F3_replay", "F4_db_reward"))
        manifest.append({
            "cut_id": r["cut_id"], "domain": r["domain"], "run_id": r["run_id"], "policy": r["policy"],
            "scenario": r["scenario"], "source_reward": r["source_reward"],
            "needs_write": (cm.get("n_gold_agent_writes") or 0) > 0,
            "prefix_len": cm.get("prefix_len"), "prefix_user_turns": cm.get("prefix_user_turns"),
            "full_status": fr.get("status"), "cut_status": r["status"],
            # primary: source succeeded AND every check clean (conservative; biased to easier tasks)
            "primary": bool(fr.get("status") == "pass" and r["status"] == "pass" and r["source_reward"] == 1.0),
            # usable: valid Agent-B starting point regardless of whether Agent A went on to succeed.
            # The prefix is read-only, so the gold end state is still reachable; source_reward is a covariate.
            # integrity-only: T6 (work left) / F7 (commit) describe A's outcome, not prefix validity
            "usable": bool(integrity and all(r.get(k) == "pass" for k in
                                             ("T1_is_prefix", "T2_write_free", "T3_boundary", "T4_replay",
                                              "T5_resumable", "T7_prefix_tools"))),
            "file": str(Path(r["file"]).resolve().relative_to(DATA.parent)),
        })
    _write_csv(DATA / "manifest.csv", manifest)

    def agg(rows, key):
        out = defaultdict(Counter)
        for r in rows:
            out[r.get(key, "?")][r["status"]] += 1
        return {k: dict(v) for k, v in out.items()}

    check_fail = Counter()
    for r in full + trunc:
        for k, v in r.items():
            if re.match(r"[FT]\d_", k) and v != "pass":
                check_fail[f"{k}:{v}"] += 1
    for r in full:  # run names repeat across domains, so group by domain/run
        r["domain_run"] = f'{r.get("domain", "?")}/{r.get("run_id", "?")}'
    summary = {
        "full_by_run": agg(full, "domain_run"), "full_by_domain": agg(full, "domain"),
        "truncated_by_policy": agg(trunc, "policy"), "truncated_by_domain": agg(trunc, "domain"),
        "non_pass_checks": dict(check_fail.most_common()),
        "n_full": len(full), "n_truncated": len(trunc),
        "n_primary_cuts": sum(m["primary"] for m in manifest),
        "n_usable_cuts": sum(m["usable"] for m in manifest),
        "n_usable_cuts_needing_write": sum(m["usable"] and m["needs_write"] for m in manifest),
        "reward_by_run": {rid: round(sum((r.get("reward") or 0) for r in full if r["domain_run"] == rid) /
                                     max(1, sum(r["domain_run"] == rid for r in full)), 3)
                          for rid in {r["domain_run"] for r in full}},
    }
    th_keys = ["n_agent_calls", "unknown_tools", "text_leaks", "agent_tool_errors", "call_loops", "empty_agent_turns"]
    summary["tool_health_by_run"] = {
        rid: {k: sum(r.get(k) or 0 for r in full if r["domain_run"] == rid) for k in th_keys}
        for rid in {r["domain_run"] for r in full}}
    write_json(VERIFY / "summary.json", summary)
    md = ["# Verification summary", "",
          f"- full conversations: **{len(full)}**, truncated prefixes: **{len(trunc)}**, "
          f"primary (clean + source reward 1): **{summary['n_primary_cuts']}**, "
          f"usable (clean, any source outcome): **{summary['n_usable_cuts']}** "
          f"(of which the task still needs a DB write: **{summary['n_usable_cuts_needing_write']}**)", "",
          "| domain/run | pass | warn | fail | mean reward |", "|---|---|---|---|---|"]
    for rid, cnt in sorted(summary["full_by_run"].items()):
        md.append(f"| {rid} | {cnt.get('pass', 0)} | {cnt.get('warn', 0)} | {cnt.get('fail', 0)} | "
                  f"{summary['reward_by_run'].get(rid)} |")
    md += ["", "| cut policy | pass | warn | fail |", "|---|---|---|---|"]
    for pol, cnt in sorted(summary["truncated_by_policy"].items()):
        md.append(f"| {pol} | {cnt.get('pass', 0)} | {cnt.get('warn', 0)} | {cnt.get('fail', 0)} |")
    md += ["", "Agent tool-calling health (totals over all conversations of a run):", "",
           "| domain/run | calls | unknown tool | text leaks | env errors | loops | empty turns |",
           "|---|---|---|---|---|---|---|"]
    for rid, t in sorted(summary["tool_health_by_run"].items()):
        md.append(f"| {rid} | " + " | ".join(str(t[k]) for k in th_keys) + " |")
    md += ["", "Non-passing checks: " + (", ".join(f"`{k}` ×{v}" for k, v in check_fail.most_common()) or "none")]
    (VERIFY / "SUMMARY.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
