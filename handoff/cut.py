"""Stop each full conversation midway and save the prefix Agent B will inherit.

Rule (project spec): Agent A may use any READ / GENERIC tools before the cut,
but NO agent WRITE (state-changing) or terminal tool (transfer_to_human_agents).
User-side device tools (telecom) are allowed — they are the customer's actions.

A cut index i means: prefix = messages[:i], and messages[i] is the agent's next
turn in the original run (the held-out continuation starts there). Valid cuts
sit where the *agent* speaks next, right after a user utterance or an agent-tool
result, so tau2's orchestrator resumes with Agent B taking the very next turn.

  data/truncated/<domain>/<run_id>/<policy>/<task>__trial<k>__<policy>.json
  data/truncated/<domain>/<run_id>/<policy>/<task>__trial<k>__<policy>.txt
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from handoff.common import (CONFIGS, FULL, TERMINAL_TOOLS, TRUNC, is_agent_write, load_yaml, msg_tool_calls,
                            render_transcript, write_json)

STOP_TOKENS = ("###STOP###", "###TRANSFER###", "###OUT-OF-SCOPE###")


def is_user_utterance(m: dict) -> bool:
    return m.get("role") == "user" and not msg_tool_calls(m) and bool((m.get("content") or "").strip())


def first_commit_index(domain: str, msgs: list[dict]) -> tuple[int, str]:
    """Index of the first agent message that writes / terminates; else the agent's final message."""
    for i, m in enumerate(msgs):
        if m.get("role") == "assistant":
            for tc in msg_tool_calls(m):
                if is_agent_write(domain, tc["name"]):
                    return i, f"write:{tc['name']}"
                if tc["name"] in TERMINAL_TOOLS:
                    return i, f"terminal:{tc['name']}"
    last_agent = max((i for i, m in enumerate(msgs) if m.get("role") == "assistant"), default=0)
    return last_agent, "final_agent_message"


def valid_boundaries(domain: str, msgs: list[dict], min_user_turns: int) -> tuple[list[int], int, str]:
    end, anchor = first_commit_index(domain, msgs)
    out, user_turns = [], 0
    for i in range(1, end + 1):
        prev = msgs[i - 1]
        if is_user_utterance(prev):
            user_turns += 1
        if msgs[i].get("role") != "assistant":
            continue
        ok_prev = is_user_utterance(prev) or (prev.get("role") == "tool" and prev.get("requestor") == "assistant")
        if not ok_prev or user_turns < min_user_turns:
            continue
        if is_user_utterance(prev) and any(t in prev["content"] for t in STOP_TOKENS):
            continue
        out.append(i)
    return out, end, anchor


def summarize_action(m: dict) -> dict:
    return {"content": m.get("content"),
            "tool_calls": [{"name": t["name"], "arguments": t.get("arguments")} for t in msg_tool_calls(m)]}


def cut_conversation(path: Path, cuts_cfg: dict, min_user_turns: int) -> list[dict]:
    conv = json.loads(path.read_text())
    meta, msgs, domain = conv["meta"], conv["messages"], conv["meta"]["domain"]
    bounds, end, anchor = valid_boundaries(domain, msgs, min_user_turns)
    rows = []
    if not bounds:
        return [{"source": meta["conversation_id"], "policy": "-", "status": "no_valid_boundary",
                 "anchor": anchor}]
    chosen: dict[int, list[str]] = {}
    for pol, c in cuts_cfg.items():
        k = max(1, math.ceil(c["fraction"] * len(bounds)))
        chosen.setdefault(bounds[k - 1], []).append(pol)
    run_dir = path.parent.relative_to(FULL)
    for idx, pols in sorted(chosen.items()):
        pol = pols[-1]  # name by the latest policy that maps here (pre_commit wins ties)
        prefix, cont = msgs[:idx], msgs[idx:]
        rem_writes = [t["name"] for m in cont if m.get("role") == "assistant"
                      for t in msg_tool_calls(m) if is_agent_write(domain, t["name"])]
        cmeta = {
            "cut_id": f"{meta['conversation_id']}__{pol}",
            "source_conversation_id": meta["conversation_id"],
            "policy": pol, "policy_aliases": pols,
            "cut_index": idx, "prefix_len": idx, "n_heldout": len(cont),
            "boundary_rank": f"{bounds.index(idx) + 1}/{len(bounds)}",
            "commit_anchor": anchor, "commit_index": end,
            "prefix_user_turns": sum(is_user_utterance(m) for m in prefix),
            "prefix_agent_read_calls": sum(len(msg_tool_calls(m)) for m in prefix if m.get("role") == "assistant"),
            "prefix_ends_with": prefix[-1].get("role") + ("(tool->agent)" if prefix[-1].get("role") == "tool" else ""),
            "original_next_agent_turn": summarize_action(msgs[idx]),
            "heldout_agent_writes": rem_writes,
            **{k: meta[k] for k in ("domain", "run_id", "agent_llm", "user_llm", "task_id", "trial", "reward",
                                    "termination_reason", "scenario", "n_gold_agent_writes")},
        }
        out = {"meta": cmeta, "task": conv["task"], "prefix_messages": prefix, "heldout_continuation": cont}
        stem = f"{path.stem}__{pol}"
        odir = TRUNC / run_dir / pol
        write_json(odir / f"{stem}.json", out)
        hdr = (f"# {cmeta['cut_id']}\n# policy={pol} (aliases {pols}) cut_index={idx} anchor={anchor}\n"
               f"# everything ABOVE the cut line is what Agent A saw; BELOW is held out (original continuation)\n")
        (odir / f"{stem}.txt").write_text(render_transcript(msgs, hdr, mark_at=idx))
        rows.append({"source": meta["conversation_id"], "policy": pol, "status": "ok", "cut_index": idx,
                     "n_boundaries": len(bounds), "anchor": anchor, "reward": meta["reward"],
                     "scenario": meta["scenario"], "file": str(odir / f"{stem}.json")})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(CONFIGS / "generation.yaml"))
    ap.add_argument("full_dirs", nargs="*", help="dirs under data/full (default: all)")
    a = ap.parse_args()
    gen = load_yaml(a.config)
    dirs = [Path(d).resolve() for d in a.full_dirs] or sorted({p.parent for p in FULL.glob("*/*/*.json")})
    for d in dirs:
        rows = []
        for p in sorted(d.glob("*.json")):
            rows += cut_conversation(p, gen["cuts"], gen.get("min_prefix_user_turns", 1))
        odir = TRUNC / d.relative_to(FULL)
        odir.mkdir(parents=True, exist_ok=True)
        keys = sorted({k for r in rows for k in r})
        with open(odir / "index.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
        ok = sum(r["status"] == "ok" for r in rows)
        print(f"{d} -> {odir}: {ok} cuts, {len(rows) - ok} conversations without a valid cut")


if __name__ == "__main__":
    main()
