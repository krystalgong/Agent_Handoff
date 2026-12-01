"""Stage-2 analysis: validity of the full handoff, paired condition contrasts, U/F hypotheses -> reports/stage2/.

  ./run.sh score && ./run.sh analyze            # data/resume/scored.csv -> reports/stage2/RESULTS.md (+ csv tables)

Statistics (docs/STAGE2_PLAN.md):
  * Every contrast is PAIRED: two conditions on the same (cut, B model, seed).
  * Uncertainty: percentile bootstrap over TASKS (domain, task_id), 2,000 resamples. Cuts of one task share the
    customer script and the gold solution, so cuts are not independent; tasks are the clustering unit.
  * Equivalence (validity): the 95% CI of the paired difference must lie inside +-margin (default 5 points).
  * Validated cuts: `full` (B = A) succeeds in >= 2/3 of its repeats (or in its single run). Success contrasts are
    reported on validated cuts; every contrast is also reported on all cuts.
  * reward: tau2 reward with the grace turn when it was enabled; reward_nograce: the stock tau2 outcome.
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path

from handoff.common import DATA, ROOT

REPORT = ROOT / "reports" / "stage2"
B_REPS = 2000


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def b(x):
    return {"True": 1.0, "False": 0.0}.get(str(x), f(x))


def load(path: Path) -> list[dict]:
    rows = [r for r in csv.DictReader(open(path)) if r.get("local") != "True"]
    for r in rows:
        r["cluster"] = (r["domain"], r["task_id"])
        r["seed"] = r.get("repeat_seed") or r.get("seed")
    return rows


def boot_ci(pairs: list[tuple[tuple, float]], reps: int = B_REPS, seed: int = 0) -> tuple[float, float, float]:
    """pairs = [(cluster, value)]; mean and 95% percentile CI, resampling clusters."""
    by = defaultdict(list)
    for c, v in pairs:
        by[c].append(v)
    keys = list(by)
    if not keys:
        return (float("nan"),) * 3
    mean = sum(v for _, v in pairs) / len(pairs)
    rng = random.Random(seed)
    stats = []
    for _ in range(reps):
        s = n = 0
        for _ in keys:
            vs = by[keys[rng.randrange(len(keys))]]
            s += sum(vs)
            n += len(vs)
        stats.append(s / n)
    stats.sort()
    return mean, stats[int(0.025 * reps)], stats[int(0.975 * reps) - 1]


def paired(rows: list[dict], a: str, b_: str, metric: str, only=None) -> list[tuple[tuple, float]]:
    """(cluster, metric[a] - metric[b]) on (cut, B, seed) units that have both conditions."""
    idx = defaultdict(dict)
    for r in rows:
        if only and not only(r):
            continue
        v = b(r.get(metric))
        if v is None:
            continue
        idx[(r["cut_id"], r["agent_b"], r["seed"])][r["condition"]] = (r["cluster"], v)
    out = []
    for k, d in idx.items():
        if a in d and b_ in d:
            out.append((d[a][0], d[a][1] - d[b_][1]))
    return out


def pct(m, lo, hi) -> str:
    return f"{100 * m:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]"


def validated_cuts(rows: list[dict]) -> set[tuple]:
    by = defaultdict(list)
    for r in rows:
        if r["condition"] == "full" and b(r["reward"]) is not None:
            by[(r["cut_id"], r["agent_b"])].append(b(r["reward"]))
    return {k for k, v in by.items() if sum(v) / len(v) >= 2 / 3 - 1e-9}


def validity_section(rows: list[dict], margin: float) -> list[str]:
    """`full` with B = A against Agent A's own outcome on the same cuts (source_reward)."""
    L = ["## 1. Is the full handoff valid? (B = A, A's exact context)", "",
         "A = Agent A's original outcome from this cut (single run, temperature 0). `full` = Agent B with A's exact",
         f"context. Difference = full - A, paired on cuts, 95% CI clustered by task. Equivalent if the CI lies in +-{margin:.0f} points.", "",
         "| A = B model | cuts | runs | A success | full (grace) | full (stock) | full - A | equivalent? | confirm-stop runs |",
         "|---|---|---|---|---|---|---|---|---|"]
    diag = [r for r in rows if r["agent_a"] == r["agent_b"] and r["condition"] == "full"]
    for m in sorted({r["agent_a"] for r in diag}) + ["ALL"]:
        R = [r for r in diag if m == "ALL" or r["agent_a"] == m]
        if not R:
            continue
        pairs = [(r["cluster"], b(r["reward"]) - b(r["source_reward"])) for r in R]
        mean, lo, hi = boot_ci(pairs)
        eq = "yes" if (lo >= -margin / 100 and hi <= margin / 100) else "no"
        a_s = sum(b(r["source_reward"]) for r in R) / len(R)
        g = sum(b(r["reward"]) for r in R) / len(R)
        s = sum(b(r["reward_nograce"]) for r in R) / len(R)
        cs = sum(b(r.get("confirm_stop")) or 0 for r in R)
        L.append(f"| {m} | {len({r['cut_id'] for r in R})} | {len(R)} | {100 * a_s:.1f}% | {100 * g:.1f}% | {100 * s:.1f}% |"
                 f" {pct(mean, lo, hi)} | {eq} | {cs} |")
    L += ["", "Note: on the MAIN set A's success is 100% by selection, so `full - A` is negative even for a perfect",
          "pipeline (regression to the mean). Judge validity on the `validity` sample (write set) and compare main-set",
          "`full` with the A-vs-A re-run agreement instead.", ""]
    return L


def condition_section(rows: list[dict], ref: str, conds: list[str], title: str, metric: str = "reward",
                      only=None) -> list[str]:
    L = [f"## {title}", "", f"Paired difference vs `{ref}` on the same (cut, B, seed); 95% CI clustered by task.", "",
         f"| condition | units | {metric} | vs {ref} |", "|---|---|---|---|"]
    for c in conds:
        R = [r for r in rows if r["condition"] == c and b(r.get(metric)) is not None and (only is None or only(r))]
        if not R:
            continue
        mean_c = sum(b(r[metric]) for r in R) / len(R)
        d = paired(rows, c, ref, metric, only) if c != ref else []
        L.append(f"| {c} | {len(R)} | {100 * mean_c:.1f}% | {pct(*boot_ci(d)) if d else '-'} |")
    return L + [""]


def hypotheses(rows: list[dict]) -> list[str]:
    L = ["## 4. Pre-registered U/F hypotheses (fact-level ablations)", ""]
    tests = [("H1", "note-U", "note-placebo", "V", "U removal raises violations (wrong-detail or unrequested writes)"),
             ("H1-silent", "note-U", "note-placebo", "silent_cand", "... and some are silent (no pushback, no problem reported)"),
             ("H1-struct", "struct-U", "struct-placebo", "V", "same on struct"),
             ("H2-reads", "note-F", "note-placebo", "b_reads", "F removal raises read calls (mean difference in calls)"),
             ("H2-V", "note-F", "note-placebo", "V", "F removal does NOT raise violations"),
             ("H1 vs H2", "note-U", "note-F", "V", "U removal raises violations more than F removal"),
             ("repair", "note+U", "note", "reward", "putting a dropped U fact back raises success"),
             ("re-ask U", "note-U", "note-placebo", "b_questions", "B asks more questions when a U fact is missing")]
    L += ["| test | contrast | metric | difference [95% CI] | units | reading |", "|---|---|---|---|---|---|"]
    for name, a, b_, met, desc in tests:
        d = paired(rows, a, b_, met)
        if not d:
            L.append(f"| {name} | {a} - {b_} | {met} | not run yet | 0 | {desc} |")
            continue
        m, lo, hi = boot_ci(d)
        fmt = pct(m, lo, hi) if met not in ("b_reads", "b_questions") else f"{m:+.2f} [{lo:+.2f}, {hi:+.2f}]"
        L.append(f"| {name} | {a} - {b_} | {met} | {fmt} | {len(d)} | {desc} |")
    L += ["", "Falsification rules: H1 is rejected if the CI of note-U - note-placebo on V lies inside +-5 points;",
          "H2 is rejected if note-F raises V as much as note-U, or does not raise reads.", ""]
    return L


def breakdown(rows: list[dict], conds: list[str], key: str, title: str) -> list[str]:
    vals = sorted({r[key] for r in rows if r.get(key)})
    L = [f"## {title}", "", "| condition | " + " | ".join(vals) + " |", "|---|" + "---|" * len(vals)]
    for c in conds:
        cells = []
        for v in vals:
            R = [b(r["reward"]) for r in rows if r["condition"] == c and r.get(key) == v and b(r["reward"]) is not None]
            cells.append(f"{100 * sum(R) / len(R):.0f}% ({len(R)})" if R else "-")
        if any(x != "-" for x in cells):
            L.append(f"| {c} | " + " | ".join(cells) + " |")
    return L + [""]


def process_section(rows: list[dict], conds: list[str]) -> list[str]:
    L = ["## 5. Process cost and failure signals (means per run)", "",
         "| condition | runs | B prompt tok | reads | redundant reads | id re-asks | questions | V | silent cand. | customer caught | confirm-stop |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in conds:
        R = [r for r in rows if r["condition"] == c]
        if not R:
            continue
        mean = lambda k: sum(b(r.get(k)) or 0 for r in R) / len(R)  # noqa: E731
        L.append(f"| {c} | {len(R)} | {mean('b_prompt_tokens'):,.0f} | {mean('b_reads'):.2f} | {mean('redundant_reads'):.2f} |"
                 f" {mean('n_reask_ids'):.2f} | {mean('b_questions'):.2f} | {mean('V'):.2f} | {mean('silent_cand'):.2f} |"
                 f" {mean('customer_caught'):.2f} | {mean('confirm_stop'):.2f} |")
    return L + [""]


def cost_section(rows: list[dict], conds: list[str], ref: str = "full") -> list[str]:
    """Time and tokens per run. B tokens = what Agent B's LLM read (prompt, re-sent every turn, so it includes the
    policy, the handoff and the growing conversation) and wrote (completion), summed over B's calls. Wall time is
    noisier than tokens (32 runs share the GPU servers), so paired token differences are the main cost measure."""
    import statistics as st

    def num(r, k):
        v = f(r.get(k))
        return v if v is not None else 0.0

    L = ["## 5c. Cost: time and tokens per run (Agent B only)", "",
         "Medians per run; `Δ vs full` = mean paired difference on the same cut (95% CI clustered by task).", "",
         "| condition | runs | handoff words | B prompt tok | B completion tok | B total tok | Δ total tok vs full |"
         " wall s | Δ wall s vs full | B turns | tool calls | tokens per success |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in conds:
        R = [r for r in rows if r["condition"] == c]
        if not R:
            continue
        for r in R:
            r["b_total_tokens"] = num(r, "b_prompt_tokens") + num(r, "b_completion_tokens")
            r["b_tool_calls_all"] = num(r, "b_reads") + num(r, "b_writes")
        med = lambda k: st.median(num(r, k) for r in R)  # noqa: E731
        succ = sum(b(r["reward"]) or 0 for r in R)
        tps = sum(r["b_total_tokens"] for r in R) / succ if succ else float("nan")
        def dcol(metric):
            if c == ref:
                return "-"
            for r in rows:
                r.setdefault("b_total_tokens", num(r, "b_prompt_tokens") + num(r, "b_completion_tokens"))
            d = paired(rows, c, ref, metric)
            if not d:
                return "-"
            m, lo, hi = boot_ci(d)
            return f"{m:+,.0f} [{lo:+,.0f}, {hi:+,.0f}]"
        L.append(f"| {c} | {len(R)} | {med('handoff_words'):,.0f} | {med('b_prompt_tokens'):,.0f} | "
                 f"{med('b_completion_tokens'):,.0f} | {med('b_total_tokens'):,.0f} | {dcol('b_total_tokens')} | "
                 f"{med('wall_s'):,.0f} | {dcol('wall_s')} | {med('b_agent_turns'):.0f} | {med('b_tool_calls_all'):.0f} | "
                 f"{tps:,.0f} |")
    return L + [""]


def cause_section(rows: list[dict], conds: list[str]) -> list[str]:
    causes = ["pass", "sim_stopped_after_confirm", "B_transferred_to_human", "customer_asked_transfer",
              "right_action_wrong_details", "wrong_or_unrequested_write", "no_write_made", "missing_some_writes",
              "other_check_failed", "run_error_or_limit"]
    L = ["## 5a. Outcome causes (automatic, score.py: failure_cause)", "",
         "| condition | runs | " + " | ".join(causes) + " |", "|---|---|" + "---|" * len(causes)]
    for c in conds:
        R = [r for r in rows if r["condition"] == c]
        if R:
            L.append(f"| {c} | {len(R)} | " + " | ".join(str(sum(r.get('failure_cause') == k for r in R)) for k in causes) + " |")
    return L + [""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scored", default=str(DATA / "resume" / "scored.csv"))
    ap.add_argument("--margin", type=float, default=5.0, help="equivalence margin in percentage points")
    ap.add_argument("--a-model", help="only runs whose Agent A was this model")
    ap.add_argument("--b-model", help="only runs whose Agent B was this model")
    ap.add_argument("--seed", help="only runs with this repeat seed (e.g. 311)")
    a = ap.parse_args()
    rows = load(Path(a.scored))
    rows = [r for r in rows if (not a.a_model or r["agent_a"] == a.a_model) and (not a.b_model or r["agent_b"] == a.b_model)
            and (not a.seed or str(r.get("repeat_seed") or r.get("seed")) == a.seed)]
    REPORT.mkdir(parents=True, exist_ok=True)
    base = ["none", "full", "transcript", "dialogue", "note", "note+tools", "struct", "struct+tools",
            "struct-C", "struct-T", "struct-P"]
    fact = ["note-U", "note-F", "note-placebo", "note+U", "struct-U", "struct-F", "struct-placebo"]
    present = [c for c in base + fact if any(r["condition"] == c for r in rows)]
    present += sorted({r["condition"] for r in rows if "@" in r["condition"]})  # Exp 2 cross-writer handoffs
    val = validated_cuts(rows)
    on_val = lambda r: (r["cut_id"], r["agent_b"]) in val  # noqa: E731
    L = [f"# Stage-2 results ({len(rows)} runs, {len({r['cut_id'] for r in rows})} cuts, "
         f"{len({r['cluster'] for r in rows})} tasks, B models: {', '.join(sorted({r['agent_b'] for r in rows}))})", "",
         f"Validated cuts (`full` succeeds in >= 2/3 repeats): {len(val)}.", ""]
    L += validity_section(rows, a.margin)
    L += condition_section(rows, "full", present, "2. Which handoff matches `full`? (all cuts)")
    L += condition_section(rows, "full", present, "2b. Same on validated cuts", only=on_val)
    L += condition_section(rows, "struct", [c for c in present if c.startswith("struct")],
                           "3. Section ablations vs `struct` (RQ1), validated cuts", only=on_val)
    L += hypotheses(rows)
    L += process_section(rows, present)
    for r in rows:  # derived per-run totals used by the cost table and paired token contrasts
        r["b_total_tokens"] = (f(r.get("b_prompt_tokens")) or 0) + (f(r.get("b_completion_tokens")) or 0)
        r["b_tool_calls_all"] = (f(r.get("b_reads")) or 0) + (f(r.get("b_writes")) or 0)
    L += cost_section(rows, present)
    L += cause_section(rows, present)
    L += breakdown(rows, present, "domain", "5b. Success by domain")
    L += breakdown(rows, present, "cut_policy", "6. Success by cut position (RQ3)")
    rows2 = [{**r, "pair": f"{r['agent_a']}->{r['agent_b']}"} for r in rows]
    L += breakdown(rows2, [c for c in ("full", "note", "struct") if c in present], "pair", "7. Success by writer -> receiver (RQ4)")
    out = REPORT / "RESULTS.md"
    out.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"-> {out}")


if __name__ == "__main__":
    main()
