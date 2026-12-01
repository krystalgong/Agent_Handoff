"""Clear result tables for reading and for the paper -> reports/stage2/runs.csv and reports/stage2/summary.csv

  ./run.sh score && ./run.sh export          # rebuild both after every job

runs.csv     one row per Agent-B run (local smoke runs excluded), plain column names, see RUN_COLS.
summary.csv  one row per (agent_a, agent_b, handoff, seed, group) where group is one of
             domain=<airline|retail|telecom>, cut_point=<early|mid|pre_commit>, or all; with n, passed, pass rate,
             a 95% interval (task-clustered bootstrap), the paired difference to `full` on the same cuts, and cost.
"""

from __future__ import annotations

import csv
import json
import statistics as st
from collections import defaultdict

from handoff.analyze import boot_ci
from handoff.common import DATA, ROOT

OUT = ROOT / "reports" / "stage2"
DESCRIBE = {
    "none": "no handoff (lower bound)",
    "full": "Agent A's exact message history (upper bound)",
    "transcript": "A's history rendered as text",
    "dialogue": "customer/agent text only, no tool calls or results",
    "note": "A's free-form summary (<=300 words)",
    "struct": "A's 4-section summary: customer-stated / tool-verified / commitments / next step",
    "struct-C": "struct minus the customer-stated section",
    "struct-T": "struct minus the tool-verified section",
    "struct-P": "struct minus the commitments section",
    "struct+tools": "struct plus A's verbatim tool results",
    "note+tools": "note plus A's verbatim tool results",
    "note-U": "note minus ONE customer-only (U) condition/preference",
    "note-F": "note minus ONE database-recoverable (F) fact",
    "note-placebo": "note minus one sentence carrying no labelled fact",
    "note+U": "note plus ONE customer-only fact the note had dropped",
    "struct-U": "struct minus ONE customer-only (U) fact",
    "struct-F": "struct minus ONE database-recoverable (F) fact",
    "struct-placebo": "struct minus one item carrying no labelled fact",
}
RUN_COLS = [
    "agent_a", "agent_b", "customer_and_judge", "domain", "scenario", "task_id", "cut_point", "cut_id",
    "handoff", "handoff_description", "handoff_words", "removed_fact", "removed_fact_class", "seed",
    "grace_turn", "stop_check", "passed", "passed_without_fixes", "failure_cause",
    "b_prompt_tokens", "b_completion_tokens", "b_total_tokens", "wall_seconds", "b_turns", "b_tool_calls",
    "b_repeated_lookups", "b_reasked_ids", "customer_messages_after_cut", "stop_rechecks",
    "agent_a_original_passed", "finished", "run_file",
]


def _f(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def runs() -> list[dict]:
    out = []
    for r in csv.DictReader(open(DATA / "resume" / "scored.csv")):
        if r.get("local") == "True":
            return_local = True  # noqa: F841
            continue
        abl = {}
        if r.get("ablation") not in (None, "", "None"):
            try:
                abl = json.loads(r["ablation"].replace("'", '"')) if r["ablation"].startswith("{") else {}
            except json.JSONDecodeError:
                abl = {}
        pt, ct = _f(r.get("b_prompt_tokens"), 0), _f(r.get("b_completion_tokens"), 0)
        out.append({
            "agent_a": r["agent_a"], "agent_b": r["agent_b"], "customer_and_judge": r.get("user_model"),
            "domain": r["domain"], "scenario": r.get("scenario"), "task_id": r.get("task_id"),
            "cut_point": r.get("cut_policy"), "cut_id": r["cut_id"], "handoff": r["condition"],
            "handoff_description": DESCRIBE.get(r["condition"], r["condition"]),
            "handoff_words": r.get("handoff_words") or ("" if r["condition"] == "full" else 0),
            "removed_fact": abl.get("text", ""), "removed_fact_class": abl.get("class", ""),
            "seed": r.get("repeat_seed") or r.get("seed"),
            "grace_turn": r.get("grace_enabled"), "stop_check": r.get("stop_check_enabled"),
            "passed": int((_f(r.get("reward"), 0) or 0) == 1.0),
            "passed_without_fixes": int((_f(r.get("reward_nograce"), 0) or 0) == 1.0),
            "failure_cause": r.get("failure_cause"),
            "b_prompt_tokens": int(pt), "b_completion_tokens": int(ct), "b_total_tokens": int(pt + ct),
            "wall_seconds": r.get("wall_s"), "b_turns": r.get("b_agent_turns"),
            "b_tool_calls": int(_f(r.get("b_reads"), 0) + _f(r.get("b_writes"), 0)),
            "b_repeated_lookups": r.get("redundant_reads"), "b_reasked_ids": r.get("n_reask_ids"),
            "customer_messages_after_cut": "", "stop_rechecks": r.get("stop_rechecks"),
            "agent_a_original_passed": int((_f(r.get("source_reward"), 0) or 0) == 1.0),
            "finished": r.get("finished"), "run_file": r.get("run_file"),
        })
    return out


def summary(R: list[dict]) -> list[dict]:
    key = lambda r: (r["agent_a"], r["agent_b"], r["seed"])  # noqa: E731
    full = {(r["agent_a"], r["agent_b"], r["seed"], r["cut_id"]): r for r in R if r["handoff"] == "full"}
    groups = defaultdict(list)
    for r in R:
        k = key(r) + (r["handoff"],)
        groups[k + ("all",)].append(r)
        groups[k + (f"domain={r['domain']}",)].append(r)
        groups[k + (f"cut_point={r['cut_point']}",)].append(r)
    rows = []
    for (a, b, seed, h, g), L in sorted(groups.items()):
        n, p = len(L), sum(r["passed"] for r in L)
        _, lo, hi = boot_ci([((r["domain"], r["task_id"]), r["passed"]) for r in L])
        d = [((r["domain"], r["task_id"]), r["passed"] - full[(a, b, seed, r["cut_id"])]["passed"])
             for r in L if (a, b, seed, r["cut_id"]) in full]
        dm, dlo, dhi = boot_ci(d) if d and h != "full" else (None, None, None)
        dt = [r["b_total_tokens"] - full[(a, b, seed, r["cut_id"])]["b_total_tokens"]
              for r in L if (a, b, seed, r["cut_id"]) in full]
        rows.append({
            "agent_a": a, "agent_b": b, "handoff": h, "handoff_description": DESCRIBE.get(h, h), "seed": seed,
            "group": g, "n_runs": n, "n_passed": p, "pass_rate_pct": round(100 * p / n, 1),
            "ci95_low_pct": round(100 * lo, 1), "ci95_high_pct": round(100 * hi, 1),
            "n_paired_with_full": len(d) if h != "full" else "",
            "diff_vs_full_pts": "" if dm is None else round(100 * dm, 1),
            "diff_ci95_low_pts": "" if dlo is None else round(100 * dlo, 1),
            "diff_ci95_high_pts": "" if dhi is None else round(100 * dhi, 1),
            "median_b_total_tokens": int(st.median(r["b_total_tokens"] for r in L)),
            "mean_extra_tokens_vs_full": "" if (h == "full" or not dt) else int(sum(dt) / len(dt)),
            "median_wall_seconds": round(st.median(_f(r["wall_seconds"], 0) for r in L), 1),
            "median_b_tool_calls": st.median(r["b_tool_calls"] for r in L),
            "pass_rate_without_fixes_pct": round(100 * sum(r["passed_without_fixes"] for r in L) / n, 1),
        })
    return rows


def write(path, rows, cols=None):
    cols = cols or list(rows[0])
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    R = runs()
    for r in R:  # customer messages after the cut (from the run file; cheap)
        try:
            d = json.load(open(ROOT / r["run_file"]))
            n = d["meta"]["n_prefix_messages"]
            r["customer_messages_after_cut"] = sum(
                1 for m in d["simulation"]["messages"][n:]
                if m.get("role") == "user" and str(m.get("content") or "").replace("###STOP###", "").strip())
        except Exception:  # noqa: BLE001
            pass
    write(OUT / "runs.csv", R, RUN_COLS)
    S = summary(R)
    write(OUT / "summary.csv", S)
    print(f"{len(R)} runs -> {OUT / 'runs.csv'}\n{len(S)} summary rows -> {OUT / 'summary.csv'}")


if __name__ == "__main__":
    main()
