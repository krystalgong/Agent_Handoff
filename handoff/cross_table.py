"""Cross-model tables: Agent-A writer x Agent-B receiver, for every handoff condition -> reports/stage2/CROSS.md

  ./run.sh score && ./run.sh cross_table [--seed 311] [--sample cross]

Population: the success-only `cross` sample (data/samples/cross.csv): up to 100 main-set cuts per writer
(gpt-oss-20b: 18). Every cell uses the same cuts for all receivers, so columns are comparable within a row.
Tables:
  1. success rate per (writer, receiver) for each condition, with n
  2. section-removal effect: struct-X minus struct, paired on the same cut (only cuts where section X was
     non-empty, i.e. the run exists), mean difference in percentage points [95% CI clustered by task]
  3. handoff vs full: note - full and struct - full, paired
  4. cost: median Agent-B total tokens per run, and mean paired token difference vs full
"""

from __future__ import annotations

import argparse
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

from handoff.analyze import boot_ci
from handoff.common import DATA, ROOT

MODELS = ["qwen3.5-122b-a10b", "qwen3.6-27b", "glm-4.7-flash", "gpt-oss-20b"]
SHORT = {"qwen3.5-122b-a10b": "Qwen3.5-122B", "qwen3.6-27b": "Qwen3.6-27B", "glm-4.7-flash": "GLM-4.7-Flash",
         "gpt-oss-20b": "gpt-oss-20b"}
CONDS = ["none", "full", "transcript", "dialogue", "note", "struct", "struct-C", "struct-T", "struct-P"]
OUT = ROOT / "reports" / "stage2" / "CROSS.md"


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(seed: str, sample: str) -> dict:
    cuts = {r["cut_id"] for r in csv.DictReader(open(DATA / "samples" / f"{sample}.csv"))}
    idx = {}
    for r in csv.DictReader(open(DATA / "resume" / "scored.csv")):
        if r.get("local") == "True" or r["cut_id"] not in cuts or str(r.get("repeat_seed")) != seed:
            continue
        r["tok"] = (_f(r.get("b_prompt_tokens")) or 0) + (_f(r.get("b_completion_tokens")) or 0)
        idx[(r["agent_a"], r["agent_b"], r["condition"], r["cut_id"])] = r
    return idx


def cell(idx, a, b, c):
    return [r for (aa, bb, cc, _), r in idx.items() if aa == a and bb == b and cc == c]


def paired(idx, a, b, c1, c2, metric="reward"):
    out = []
    for (aa, bb, cc, cut), r in idx.items():
        if aa == a and bb == b and cc == c1 and (a, b, c2, cut) in idx:
            v1, v2 = _f(r[metric] if metric != "tok" else r["tok"]), _f(idx[(a, b, c2, cut)][metric]
                                                                         if metric != "tok" else idx[(a, b, c2, cut)]["tok"])
            if v1 is not None and v2 is not None:
                out.append(((r["domain"], r["task_id"]), v1 - v2))
    return out


def grid(title: str, fn) -> list[str]:
    L = [f"### {title}", "", "| writer (A) \\ receiver (B) | " + " | ".join(SHORT[m] for m in MODELS) + " |",
         "|---|" + "---|" * len(MODELS)]
    for a in MODELS:
        L.append(f"| **{SHORT[a]}** | " + " | ".join(fn(a, b) for b in MODELS) + " |")
    return L + [""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", default="311")
    ap.add_argument("--sample", default="cross")
    a = ap.parse_args()
    idx = load(a.seed, a.sample)
    L = [f"# Cross-model tables (sample `{a.sample}`, seed {a.seed}; {len(idx)} runs)", "",
         "Rows = Agent A (wrote the conversation and its handoff); columns = Agent B (took over). Success-only cuts.",
         "Empty cell = not run yet.", ""]

    L += ["## 1. Success rate by condition", ""]
    for c in CONDS:
        def rate(x, y, c=c):
            R = cell(idx, x, y, c)
            if not R:
                return ""
            return f"{100 * sum(_f(r['reward']) or 0 for r in R) / len(R):.0f}% ({len(R)})"
        if any(cell(idx, x, y, c) for x in MODELS for y in MODELS):
            L += grid(f"`{c}`", rate)

    L += ["## 2. Section removal: struct-X minus struct (points, paired; [95% CI])", "",
          "C = customer-stated, T = tool-verified, P = commitments. Only cuts where the section was non-empty.", ""]
    for c in ("struct-C", "struct-T", "struct-P"):
        def eff(x, y, c=c):
            d = paired(idx, x, y, c, "struct")
            if len(d) < 5:
                return f"n={len(d)}" if d else ""
            m, lo, hi = boot_ci(d)
            return f"{100 * m:+.0f} [{100 * lo:+.0f},{100 * hi:+.0f}] n={len(d)}"
        L += grid(f"`{c}` - `struct`", eff)

    L += ["## 3. Realistic handoffs vs full (points, paired)", ""]
    for c in ("note", "struct", "none"):
        def eff(x, y, c=c):
            d = paired(idx, x, y, c, "full")
            if len(d) < 5:
                return ""
            m, lo, hi = boot_ci(d)
            return f"{100 * m:+.0f} [{100 * lo:+.0f},{100 * hi:+.0f}]"
        L += grid(f"`{c}` - `full`", eff)

    L += ["## 4. Cost: Agent-B tokens per run", ""]
    for c in ("full", "note", "struct"):
        def tok(x, y, c=c):
            R = cell(idx, x, y, c)
            return f"{st.median(r['tok'] for r in R) / 1000:.0f}k" if R else ""
        L += grid(f"median B tokens, `{c}`", tok)
    for c in ("note", "struct", "none"):
        def dtok(x, y, c=c):
            d = paired(idx, x, y, c, "full", "tok")
            if len(d) < 5:
                return ""
            m, lo, hi = boot_ci(d)
            return f"{m / 1000:+.1f}k [{lo / 1000:+.1f},{hi / 1000:+.1f}]"
        L += grid(f"extra B tokens, `{c}` - `full`", dtok)

    # 5. single-fact ablations on the u_candidates sample (edit minus the unedited handoff, same cut)
    sf = load(a.seed, "u_candidates")
    L += ["## 5. Single-fact edits: edit minus unedited handoff (points, paired; [95% CI] n)", "",
          "Sample `u_candidates` (240 success-only cuts with a customer-only fact). U = customer-only fact,",
          "F = database-recoverable fact, placebo = a sentence/item with no labelled fact (noise control).", ""]
    for c, base in (("note-U", "note"), ("note-F", "note"), ("note-placebo", "note"), ("note+U", "note"),
                    ("struct-U", "struct"), ("struct-F", "struct"), ("struct-placebo", "struct")):
        if not any(k[2] == c for k in sf):
            continue

        def eff(x, y, c=c, base=base):
            d = paired(sf, x, y, c, base)
            if len(d) < 5:
                return f"n={len(d)}" if d else ""
            m, lo, hi = boot_ci(d)
            return f"{100 * m:+.0f} [{100 * lo:+.0f},{100 * hi:+.0f}] n={len(d)}"
        L += grid(f"`{c}` - `{base}`", eff)
        pooled = [p for x in MODELS for y in MODELS for p in paired(sf, x, y, c, base)]
        tk = [p for x in MODELS for y in MODELS for p in paired(sf, x, y, c, base, "tok")]
        if len(pooled) >= 5:
            m, lo, hi = boot_ci(pooled)
            tm, tlo, thi = boot_ci(tk)
            L += [f"Pooled over all cells: {100 * m:+.1f} pts [{100 * lo:+.1f},{100 * hi:+.1f}], n={len(pooled)}; "
                  f"extra B tokens {tm / 1000:+.1f}k [{tlo / 1000:+.1f},{thi / 1000:+.1f}]", ""]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
