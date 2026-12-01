"""Which ablation causes which kind of information loss? -> reports/stage2/LOSS.md and reports/stage2/loss.csv

  ./run.sh score && ./run.sh loss_table [--seed 311]

Every ablated run is paired with its base run on the same cut, writer (A), receiver (B) and seed:
  single-fact edits (sample u_candidates):  note-U/-F/-placebo/+U vs note,  struct-U/-F/-placebo vs struct
  section removal  (sample cross):          struct-C/-T/-P vs struct
  handoff type     (sample cross):          none/dialogue/transcript/note/struct vs full

For each pair we compare what Agent B did after the cut (all from data/resume/scored.csv, no LLM calls):

  recovery          asked_customer   B asked the customer questions (b_questions > 0, count compared)
                    reasked_ids      B asked again for an identifier the customer had already given
                    relookups        B repeated a lookup A had already made
                    cust_msgs        customer messages after the cut
  loss              wrong_details    B made the right write on the right object with a wrong argument
                    unrequested      B made a write the gold solution does not contain
                    silent           wrong/unrequested write, presented as done, customer did not object (candidate;
                                     confirmed by annotation job F)
                    caught           the customer objected to a wrong action
                    transfer         B transferred to a human
                    no_write         B never made the required write
  outcome           passed, tokens
  link (single-fact only) wrong_on_removed_fact: B got wrong exactly the argument the removed fact controls.
                    Uses the human `gold_arg` from annotation job A when it exists; otherwise an automatic keyword
                    match between the removed fact's text and the wrong argument's name/gold value (marked `auto`).

Differences are ablated minus base, in points (rates) or counts, with 95% intervals clustered by task.
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from handoff.analyze import boot_ci
from handoff.common import DATA, ROOT

OUT = ROOT / "reports" / "stage2"
SINGLE = [("note-U", "note"), ("note-F", "note"), ("note-placebo", "note"), ("note+U", "note"),
          ("struct-U", "struct"), ("struct-F", "struct"), ("struct-placebo", "struct")]
SECTION = [("struct-C", "struct"), ("struct-T", "struct"), ("struct-P", "struct")]
TYPES = [("none", "full"), ("dialogue", "full"), ("transcript", "full"), ("note", "full"), ("struct", "full")]
SHORT = {"qwen3.5-122b-a10b": "Qwen3.5", "qwen3.6-27b": "Qwen3.6", "glm-4.7-flash": "GLM", "gpt-oss-20b": "gpt-oss"}

# (column, label, kind) kind: rate = share of runs with x > 0 / True ; count = mean
METRICS = [
    ("passed", "passed", "rate"),
    ("b_questions", "questions to customer", "count"),
    ("n_reask_ids", "re-asked ids", "rate"),
    ("redundant_reads", "repeated lookups", "count"),
    ("cust_msgs", "customer msgs after cut", "count"),
    ("wrong_args", "wrong details", "rate"),
    ("unrequested", "unrequested write", "rate"),
    ("silent_cand", "silent (cand.)", "rate"),
    ("customer_caught", "customer caught", "rate"),
    ("b_transfers", "transfer", "rate"),
    ("no_write", "no write", "rate"),
    ("tok", "B tokens (k)", "count"),
]
STOP = {"the", "and", "for", "with", "customer", "wants", "want", "his", "her", "their", "that", "this", "not", "from",
        "only", "item", "items", "order", "reservation", "id", "ids", "user", "new", "list", "true", "false", "none"}


def _f(x, d=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def _val(r: dict, col: str) -> float:
    if col == "passed":
        return float(_f(r.get("reward")) == 1.0)
    if col == "tok":
        return (_f(r.get("b_prompt_tokens")) + _f(r.get("b_completion_tokens"))) / 1000
    if col == "no_write":
        return float(r.get("failure_cause") == "no_write_made")
    if col in ("silent_cand", "customer_caught"):
        return float(r.get(col) == "True")
    return _f(r.get(col))


def _cust_msgs() -> dict:
    p = OUT / "runs.csv"
    if not p.exists():
        return {}
    return {r["run_file"]: r["customer_messages_after_cut"] for r in csv.DictReader(open(p))}


def _ablation_targets() -> dict:
    """(cut_id, condition) -> removed/added fact {id, text, class}."""
    out = {}
    for f in glob.glob(str(DATA / "ablations" / "*" / "*" / "*" / "*.json")):
        d = json.loads(Path(f).read_text())
        for c in d["conditions"]:
            m = d["meta"].get(c) or {}
            if "target" in m:
                out[(d["cut_id"], c)] = {"id": m["target"], "text": m.get("text", ""), "class": m.get("class", "")}
    return out


def _human_gold_args() -> dict:
    """(domain, task_id, fact_id) -> set of argument names, from annotation job A (adjudicated or agreeing pairs)."""
    d = DATA / "annotation" / "A_fact_inventory"
    if not (d / "items.csv").exists():
        return {}
    items = {r["item"]: r for r in csv.DictReader(open(d / "items.csv"))}
    votes = defaultdict(list)
    for p in ("P1", "P2", "P3"):
        s = d / f"sheet_{p}.csv"
        if s.exists():
            for r in csv.DictReader(open(s)):
                if r.get("gold_arg", "").strip():
                    votes[r["item"]].append(r["gold_arg"].strip())
    adj = {}
    if (d / "adjudicate.csv").exists():
        adj = {r["item"]: r["decision"] for r in csv.DictReader(open(d / "adjudicate.csv"))
               if r["field"] == "gold_arg" and r["decision"].strip()}
    out = {}
    for it, v in votes.items():
        val = adj.get(it) or (v[0] if len(v) >= 2 and len(set(v)) == 1 else None)
        if val and it in items:
            i = items[it]
            out[(i["domain"], i["task_id"], i["fact_id"])] = {
                a.split(".")[-1].strip() for a in val.split(";") if a.strip() and a.strip() != "none"}
    return out


_GOLD = {}


def _gold_values(cut_id: str) -> dict:
    """argument name -> gold value(s) as text, from the cut's task."""
    if cut_id not in _GOLD:
        man = getattr(_gold_values, "man", None)
        if man is None:
            man = _gold_values.man = {r["cut_id"]: r for r in csv.DictReader(open(DATA / "manifest.csv"))}
        vals = defaultdict(str)
        try:
            task = json.loads((ROOT / man[cut_id]["file"]).read_text())["task"]
            for a in (task.get("evaluation_criteria") or {}).get("actions") or []:
                for k, v in (a.get("arguments") or {}).items():
                    vals[k] += " " + json.dumps(v)
        except Exception:  # noqa: BLE001
            pass
        _GOLD[cut_id] = vals
    return _GOLD[cut_id]


def _toks(s: str) -> set:
    return {t for t in re.split(r"[^a-z0-9]+", s.lower()) if len(t) >= 3 and t not in STOP}


def wrong_on_fact(r: dict, fact: dict, human: dict) -> tuple[float | None, str]:
    keys = {k for k in (r.get("wrong_arg_keys") or "").split("|") if k}
    hk = human.get((r["domain"], r["task_id"], fact["id"]))
    if hk is not None:
        return float(bool(keys & hk)), "human"
    if not keys:
        return 0.0, "auto"
    ft = _toks(fact["text"])
    gold = _gold_values(r["cut_id"])
    for k in keys:
        if _toks(k.replace("_", " ")) & ft or _toks(gold.get(k, "")) & ft:
            return 1.0, "auto"
    return 0.0, "auto"


def load(seed: str) -> dict:
    cm = _cust_msgs()
    idx = {}
    for r in csv.DictReader(open(DATA / "resume" / "scored.csv")):
        if r.get("local") == "True" or str(r.get("repeat_seed")) != seed:
            continue
        r["cust_msgs"] = cm.get(r["run_file"], "")
        idx[(r["agent_a"], r["agent_b"], r["condition"], r["cut_id"])] = r
    return idx


def pairs(idx, cuts, abl, base):
    out = []
    for (a, b, c, cut), r in idx.items():
        if c == abl and cut in cuts and (a, b, base, cut) in idx:
            out.append((r, idx[(a, b, base, cut)]))
    return out


def summarise(P, targets=None, human=None) -> dict:
    row = {"n": len(P)}
    for col, lab, kind in METRICS:
        x = [(((r["domain"], r["task_id"])), _val(r, col)) for r, _ in P]
        y = [(((s["domain"], s["task_id"])), _val(s, col)) for _, s in P]
        if kind == "rate":
            x = [(k, float(v > 0)) for k, v in x]
            y = [(k, float(v > 0)) for k, v in y]
        d = [(k, v - w) for (k, v), (_, w) in zip(x, y)]
        m, lo, hi = boot_ci(d)
        sc = 100 if kind == "rate" else 1
        row[col] = {"base": sc * sum(w for _, w in y) / len(y), "abl": sc * sum(v for _, v in x) / len(x),
                    "diff": sc * m, "lo": sc * lo, "hi": sc * hi, "kind": kind, "label": lab}
    if targets is not None:
        link, src = [], Counter()
        for r, s in P:
            fact = targets.get((r["cut_id"], r["condition"]))
            if not fact:
                continue
            v, how = wrong_on_fact(r, fact, human)
            w, _ = wrong_on_fact(s, fact, human)
            link.append(((r["domain"], r["task_id"]), v - w))
            src[how] += 1
            row.setdefault("_abs", []).append(v)
            row.setdefault("_base_abs", []).append(w)
        if link:
            m, lo, hi = boot_ci(link)
            row["link"] = {"base": 100 * sum(row["_base_abs"]) / len(link), "abl": 100 * sum(row["_abs"]) / len(link),
                           "diff": 100 * m, "lo": 100 * lo, "hi": 100 * hi, "kind": "rate",
                           "label": "wrong on removed fact", "source": "+".join(f"{k}:{n}" for k, n in src.items())}
        row.pop("_abs", None)
        row.pop("_base_abs", None)
    # failure causes of runs that passed with the base but failed after the ablation
    flips = Counter(r["failure_cause"] for r, s in P if _val(s, "passed") == 1 and _val(r, "passed") == 0)
    rescues = sum(1 for r, s in P if _val(s, "passed") == 0 and _val(r, "passed") == 1)
    row["flips"], row["n_flip"], row["n_rescue"] = flips, sum(flips.values()), rescues
    return row


def fmt(c: dict) -> str:
    unit = "" if c["kind"] == "rate" else ""
    sig = "**" if (c["lo"] > 0 or c["hi"] < 0) else ""
    return f"{sig}{c['diff']:+.1f}{unit}{sig} [{c['lo']:+.1f},{c['hi']:+.1f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", default="311")
    a = ap.parse_args()
    idx = load(a.seed)
    samp = {s: {r["cut_id"] for r in csv.DictReader(open(DATA / "samples" / f"{s}.csv"))}
            for s in ("u_candidates", "cross")}
    targets, human = _ablation_targets(), _human_gold_args()
    receivers = sorted({k[1] for k in idx})
    blocks = [("Single-fact edits (sample u_candidates)", SINGLE, "u_candidates", True),
              ("Section removal (sample cross)", SECTION, "cross", False),
              ("Handoff type vs full (sample cross)", TYPES, "cross", False)]
    csv_rows, L = [], [f"# Information loss by ablation (seed {a.seed})", "",
                       "Each ablated run is paired with its base run on the same cut, writer (A), receiver (B), seed.",
                       "Cells: ablated minus base, percentage points for rates (share of runs) and plain units for "
                       "counts; [95% CI clustered by task]; **bold** = interval excludes 0. All writers and receivers "
                       "pooled; per-receiver numbers are in `loss.csv`.", ""]
    show = ["passed", "b_questions", "n_reask_ids", "redundant_reads", "cust_msgs", "wrong_args", "unrequested",
            "silent_cand", "customer_caught", "b_transfers", "no_write", "tok"]
    for title, comps, s, single in blocks:
        L += [f"## {title}", ""]
        hdr = ["ablation", "n"] + [m[1] for m in METRICS if m[0] in show] + (["wrong on removed fact"] if single else [])
        L += ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
        base_lines, cause_lines = [], []
        for abl, base in comps:
            for grp in ["all"] + receivers:
                P = pairs(idx, samp[s], abl, base)
                if grp != "all":
                    P = [p for p in P if p[0]["agent_b"] == grp]
                if len(P) < 5:
                    continue
                row = summarise(P, targets if single else None, human)
                for col in [m[0] for m in METRICS] + (["link"] if single and "link" in row else []):
                    c = row[col]
                    csv_rows.append({"block": title.split(" (")[0], "ablation": abl, "base": base,
                                     "receiver": grp, "n_pairs": row["n"], "metric": c["label"], "kind": c["kind"],
                                     "base_value": round(c["base"], 2), "ablated_value": round(c["abl"], 2),
                                     "diff": round(c["diff"], 2), "ci95_low": round(c["lo"], 2),
                                     "ci95_high": round(c["hi"], 2), "link_source": c.get("source", "")})
                if grp != "all":
                    continue
                cells = [fmt(row[c]) for c in show]
                if single:
                    cells.append(f"{fmt(row['link'])} ({row['link']['source']})" if "link" in row else "")
                L.append(f"| `{abl}` vs `{base}` | {row['n']} | " + " | ".join(cells) + " |")
                base_lines.append(f"| `{base}` (paired with `{abl}`) | " + " | ".join(
                    f"{row[c]['base']:.1f}" for c in show) + " |")
                top = ", ".join(f"{k} {v}" for k, v in row["flips"].most_common(4))
                cause_lines.append(f"| `{abl}` | {row['n_flip']} | {row['n_rescue']} | {top} |")
        L += ["", "Base levels (rates in %, counts per run):", "",
              "| base | " + " | ".join(m[1] for m in METRICS if m[0] in show) + " |",
              "|" + "---|" * (len(show) + 1)] + base_lines
        L += ["", "Pass -> fail flips (base passed, ablated failed) and what the failed run looks like:", "",
              "| ablation | flips | rescues (fail -> pass) | failure cause of flipped runs |", "|---|---|---|---|"]
        L += cause_lines + [""]
    L += ["## How to read", "",
          "- Recovery columns (questions, re-asked ids, repeated lookups, customer messages) show B *working to get the "
          "information back*: higher = B noticed the gap and asked or looked it up again.",
          "- Loss columns (wrong details, unrequested, silent, caught, transfer, no write) show information that was "
          "*not* recovered.",
          "- Prediction of the U thesis: removing a U fact raises loss columns (especially `wrong on removed fact` and "
          "`silent`) more than removing an F fact or a placebo sentence; removing an F fact mostly raises repeated "
          "lookups and tokens without hurting success. U-removal = placebo on every loss column falsifies it.",
          "- `silent (cand.)` and `wrong on removed fact` (auto) are automatic; annotation jobs F and A confirm them."]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "LOSS.md").write_text("\n".join(L) + "\n")
    with open(OUT / "loss.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(csv_rows[0]))
        w.writeheader()
        w.writerows(csv_rows)
    print("\n".join(L))
    print(f"-> {OUT / 'LOSS.md'}, {OUT / 'loss.csv'} ({len(csv_rows)} rows)")


if __name__ == "__main__":
    main()
