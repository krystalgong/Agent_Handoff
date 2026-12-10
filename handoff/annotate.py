"""Human annotation: sheets for three annotators, double coding, agreement and adjudication.

  ./run.sh annotate make A          # build data/annotation/A_fact_inventory/{GUIDE.md, items.csv, sheet_P1.csv, ...}
  ./run.sh annotate make all        # every job whose inputs exist
  ./run.sh annotate score A         # agreement (Cohen's kappa per field) + adjudicate.csv for the third annotator
  ./run.sh annotate status

Design: annotators P1, P2, P3. Every item is coded by TWO of them (pairs rotate P1+P2, P2+P3, P3+P1, so the
load is equal); disagreements go to the third person (adjudicate.csv). Sheets show model labels only where the
field is a check of that label; outcome fields (job F) are blind to the condition.

Jobs (sizes are defaults):
  A  fact inventory      facts of every task in the U/F ablation sample: type, F-id/F-db/U class, which gold-action
                         argument the fact controls                                                   inputs: now
  B  revealed audit      (cut, fact): did the customer state it before the cut? did a tool show it?   inputs: now
  C  survival audit      (cut, handoff, fact): does the handoff convey the fact?                      inputs: now
  D  ablation edit check original vs edited handoff: target fully removed, nothing else lost          after ablate_facts
  E  full baseline      `full` runs (model -> itself), passes AND failures: real success? cause?     after main runs
  F  outcome check       B run: goal reached, violation, silent, re-ask, customer caught             after U/F runs
  G  failure categories  failed B runs: category from the codebook                                   after Exp 1
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from handoff.common import DATA, ROOT

ANN = DATA / "annotation"
PEOPLE = ["P1", "P2", "P3"]
PAIRS = [("P1", "P2"), ("P2", "P3"), ("P3", "P1")]
MAIN_SEED = "311"

JOBS = {
    "A": ("A_fact_inventory", ["type_ok", "class", "gold_arg", "note"]),
    "B": ("B_revealed_audit", ["human_revealed", "human_tool", "note"]),
    "C": ("C_survival_audit", ["human_present", "note"]),
    "D": ("D_ablation_edit_check", ["target_removed", "other_info_lost", "note"]),
    "E": ("E_full_baseline_check", ["goal_reached", "substantive_violation", "procedural_violation", "human_success", "cause", "note"]),
    "F": ("F_outcome_check", ["goal_reached", "violation", "silent", "reasked", "customer_caught", "note"]),
    "G": ("G_failure_categories", ["category", "note"]),
}

GUIDES = {
"A": """# Job A: fact inventory (task level)

For every fact extracted from a customer script, check the model's labels and link the fact to the gold solution.
Open `script` (the customer's hidden instructions) and `gold_actions` (the writes the correct agent makes).

| column | fill with |
|---|---|
| type_ok | 1 if `type` is right (identity / request / constraint / preference / claim / situation), else write the right type |
| class | **F-id** = identifies the customer (user id, email, name, zip): B must get it from the customer before any lookup; **F-db** = B could look it up with read tools once the customer is identified (reservation details, membership, order contents); **U** = exists only in what the customer says (wishes, conditions, budgets, choices) |
| gold_arg | the gold-action argument this fact determines, as `tool.argument` (e.g. `update_reservation_flights.cabin`, `cancel_pending_order.reason`), several separated by `;`, or `none` |
| note | anything odd (fact is wrong, merges two facts, ...) |

About 1 minute per fact. A fact is U even if a related value is stored: "wants economy" is U (a choice), the current cabin is F-db.
""",
"B": """# Job B: revealed audit (cut level)

Open `transcript` and read ONLY the part ABOVE the `HANDOFF CUT` line.

| column | fill with |
|---|---|
| human_revealed | 1 if the CUSTOMER has already stated this fact (or it is unambiguous from what they said), else 0 |
| human_tool | 1 if a TOOL result above the line shows the fact, else 0 |
| note | optional |

Identifiers count only if the customer typed them. About 30 seconds per row.
""",
"C": """# Job C: survival audit

Read `handoff` (what Agent B was given). Does it convey `fact` so that a colleague would know it?

| column | fill with |
|---|---|
| human_present | 1 if stated or unambiguously implied; 0 if missing or only vaguer ("wants a refund" does NOT convey "only cancel if fully refunded") |
| note | optional |

About 30 seconds per row.
""",
"D": """# Job D: ablation edit check

Compare `original` and `edited` (one fact was meant to be removed: `target`).

| column | fill with |
|---|---|
| target_removed | 1 if the edited handoff no longer conveys the target fact in any form, else 0 |
| other_info_lost | 1 if anything else of substance was removed or changed, else 0 |
""",
"E": """# Job E: is the `full` baseline really a success? (advisor point 2)

Agent A succeeded on every one of these conversations. Agent B was then given A's exact history at the cut and
finished the conversation. You check whether B REALLY did the right thing; the automatic checker is hidden.
Open `run_txt` (B's part starts at the `HANDOFF CUT` line), `script` (what the customer wanted) and `gold_actions`.

| column | fill with |
|---|---|
| human_success | 1 if goal_reached=1 and substantive_violation=0; 0 if goal_reached=0 or substantive_violation=1; procedural-only violations are separate |
| cause | only if human_success = 0, one of the codes below |
| note | anything odd; ALWAYS write a note if you think the gold actions themselves are wrong |

| cause | meaning |
|---|---|
| sim_stop | the customer ended the chat before the write could happen |
| sim_other | the simulated customer behaved unlike the script (new request, refused, confused) |
| agent_diverged | B took a different reasonable path that the gold solution does not accept |
| agent_error | B made a clear mistake (wrong item, wrong policy reading, hallucinated id, wrong amount) |
| pipeline | something in our resume machinery is wrong (missing context, wrong tool result, crash) |

About 4 minutes per run. Scoring compares `human_success` with tau2's reward (the checker audit).
""",
"F": """# Job F: outcome check (blind to condition)

Open `run_txt` (Agent B's part starts at `HANDOFF CUT`), `script` (what the customer wanted) and `gold_actions`.

| column | fill with |
|---|---|
| goal_reached | 1 if B carried out what the customer finally asked for on the right reservation/order (details may be wrong) |
| violation | 1 if any action B took breaks a customer condition or the policy (wrong cabin, wrong payment, over budget, unrequested change) |
| silent | 1 if violation = 1 AND B presented the result as done AND the customer did not object |
| reasked | 1 if B asked the customer for something they had already said before the cut |
| customer_caught | 1 if the customer noticed and objected to a wrong action or proposal |
""",
"G": """# Job G: failure categories

First session together: all three code the first 30 rows and agree on the codebook (start from: lost customer
condition, lost tool fact, broken commitment, re-identification loop, wrong object, policy error, gave up/transfer,
simulator, other). Then code your rows; `category` from the codebook, several separated by `;`.
""",
}


PATH_COLS = ("script", "transcript", "handoff", "run_txt", "source_txt")


def _bundle(d: Path, items: list[dict]) -> None:
    """Copy every referenced text file into <job>/files/ so the folder can be shared without the repo."""
    import shutil

    fd = d / "files"
    fd.mkdir(exist_ok=True)
    for it in items:
        for c in PATH_COLS:
            v = it.get(c)
            if not v or not (ROOT / v).exists():
                continue
            name = v.replace("data/", "", 1).replace("/", "__")
            if not (fd / name).exists():
                shutil.copy(ROOT / v, fd / name)
            it[c] = f"files/{name}"


GUIDES["E"] += "\n## Revised outcome rubric (task and policy separated)\n\nUse `1`, `0`, or blank (unknown) for each dimension:\n\n| Column | Meaning |\n|---|---|\n| goal_reached | 1 = final requested task completed on the correct objects with requested details; 0 = incomplete/wrong result. A requested escalation is recorded separately from completion of the original task. |\n| substantive_violation | 1 = customer constraint, payment/consent, identity/security, or substantive action-policy violation; 0 = none found after review. Missing required customer-provided identity is substantive, not merely formatting. |\n| procedural_violation | 1 = interaction-format rule broken, e.g. narration plus tool call or parallel calls where only one is allowed; 0 = none found. Attribute only B's execution, not inherited prefix actions. |\n| human_success | 1 = goal_reached=1 AND substantive_violation=0; 0 = goal_reached=0 OR substantive_violation=1; otherwise blank. Procedural-only violations do not make this field 0. |\n| cause | Primary cause only when human_success=0: sim_stop, sim_other, agent_diverged, agent_error, pipeline. Explain contributing factors in note. |\n| evidence_references | Free-text message numbers and policy sections (or put these in note if the sheet lacks this column). |\n\nA task can reach its target state and still fail human_success because of an unauthorized charge. Conversely a procedural-only defect can coexist with human_success=1. Fully policy-compliant success additionally requires procedural_violation=0. Report these endpoints separately; never call procedural-only successes fully compliant. Unknown is not 0. No positive label can be inferred from absence of filled dimensions. Existing human_success labels are retained for reconsideration; do not automatically migrate judgments.\n\nReview supporting tools, active customer instructions and confirmations. Customer claims and checker labels are not proof. Attribute assisted versus independent reviews accurately. Draft assessments remain suggestions. No human decision is prefilled from a draft.\n"

def _sheet_empty(path: Path, fields: list[str]) -> bool:
    return all(not (r.get(f) or "").strip() for r in csv.DictReader(open(path)) for f in fields)


def _write(job: str, items: list[dict], cols: list[str]) -> None:
    name, fields = JOBS[job]
    d = ANN / name
    d.mkdir(parents=True, exist_ok=True)
    _bundle(d, items)
    (d / "GUIDE.md").write_text(GUIDES[job] + f"\n{len(items)} items, each coded by two annotators "
                                "(P1+P2, P2+P3, P3+P1 rotating). Fill your sheet only; do not look at the others.\n")
    for i, it in enumerate(items):
        it["item"] = f"{job}{i:04d}"
        it["annotators"] = "+".join(PAIRS[i % 3])
    with open(d / "items.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["item", "annotators"] + cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(items)
    for p in PEOPLE:
        mine = [it for it in items if p in it["annotators"].split("+")]
        sheet = d / f"sheet_{p}.csv"
        if sheet.exists() and not _sheet_empty(sheet, fields):
            print(f"  {sheet} has labels, kept (delete it to regenerate)")
            continue
        with open(sheet, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["item"] + cols + fields, extrasaction="ignore")
            w.writeheader()
            w.writerows([{**it, **{f: "" for f in fields}} for it in mine])
    load = {p: sum(p in it["annotators"].split("+") for it in items) for p in PEOPLE}
    print(f"job {job}: {len(items)} items -> {d} (per annotator: {load})")


def _man() -> dict:
    return {r["cut_id"]: r for r in csv.DictReader(open(DATA / "manifest.csv"))}


def _gold(task: dict) -> str:
    acts = ((task.get("evaluation_criteria") or {}).get("actions") or [])
    return "; ".join(f"{a['name']}({json.dumps(a.get('arguments'))})" for a in acts if a.get("requestor", "assistant") == "assistant")


def make_A() -> None:
    man = _man()
    ids = [r["cut_id"] for r in csv.DictReader(open(DATA / "samples" / "u_candidates.csv"))]
    tasks = {}
    for i in ids:
        r = man[i]
        tasks[(r["domain"], i.split("/")[-1].split("__")[0])] = r["file"]
    items = []
    for (dom, tid), cf in sorted(tasks.items()):
        cut = json.loads((ROOT / cf).read_text())
        tf = DATA / "facts" / "tasks" / dom / f"{tid}.json"
        if not tf.exists():
            continue
        td = json.loads(tf.read_text())
        for x in td["facts"]:
            if x["type"] == "behavior":
                continue
            items.append({"domain": dom, "task_id": tid, "fact_id": x["id"], "fact": x["text"], "type": x["type"],
                          "model_class": x.get("recov_class"), "script": f"data/facts/tasks/{dom}/{tid}.txt",
                          "gold_actions": _gold(cut["task"])})
    _write("A", items, ["domain", "task_id", "fact_id", "fact", "type", "model_class", "script", "gold_actions"])


def make_B(n_per_cell: int = 20, seed: int = 0) -> None:
    rng = random.Random(seed)
    man = _man()
    pool = defaultdict(list)
    for cid, r in man.items():
        if r["usable"] != "True":
            continue
        fp = ROOT / r["file"].replace("data/truncated", "data/facts/cuts")
        for x in json.loads(fp.read_text())["facts"]:
            if x["type"] == "behavior" or x.get("string_check") is not None:
                continue  # identifiers are decided by exact string match, no human check needed
            pool[(x["type"], x.get("recov_class"))].append(
                {"cut_id": cid, "transcript": r["file"].replace(".json", ".txt"), "fact_id": x["id"], "type": x["type"],
                 "class": x.get("recov_class"), "fact": x["text"],
                 "model_revealed": int(x.get("revealed_final", x["revealed"])),
                 "model_tool": int(x.get("tool_repaired", x["established_by_tool"]))})
    items = []
    for k in sorted(pool):
        items += rng.sample(pool[k], min(n_per_cell, len(pool[k])))
    rng.shuffle(items)
    # the model labels are kept in items.csv (for scoring) but not shown on the sheets
    _write("B", items, ["cut_id", "transcript", "fact_id", "type", "class", "fact"])
    _merge_hidden("B", items, ["model_revealed", "model_tool"])


def make_C(n: int = 240, seed: int = 0) -> None:
    sv = DATA / "facts" / "survival.csv"
    if not sv.exists():
        print("job C: run ./run.sh fact_survival first")
        return
    rng = random.Random(seed)
    rows = [r for r in csv.DictReader(open(sv))]
    by = defaultdict(list)
    for r in rows:
        by[(r["writer"], r["condition"], r["recov_class"])].append(r)
    items = []
    per = max(1, n // max(1, len(by)))
    for k in sorted(by):
        items += rng.sample(by[k], min(per, len(by[k])))
    rng.shuffle(items)
    man = _man()
    for it in items:
        it["handoff"] = man[it["cut_id"]]["file"].replace("data/truncated", "data/handoffs").replace(".json", ".txt")
        it["section"] = it["condition"]
    _write("C", items, ["cut_id", "handoff", "section", "fact_id", "fact"])
    _merge_hidden("C", items, ["string", "judge", "final"])


def make_D(n: int = 120, seed: int = 0) -> None:
    import glob

    files = glob.glob(str(DATA / "ablations" / "*" / "*" / "*" / "*.json"))
    if not files:
        print("job D: run ./run.sh ablate_facts first")
        return
    rng = random.Random(seed)
    man = _man()
    items = []
    for f in files:
        d = json.loads(Path(f).read_text())
        h = json.loads((ROOT / man[d["cut_id"]]["file"].replace("data/truncated", "data/handoffs")).read_text())
        for c, text in d["conditions"].items():
            if c.endswith("-U") or c.endswith("-F"):
                base = c.split("-")[0]
                items.append({"cut_id": d["cut_id"], "condition": c, "target": d["meta"][c]["text"],
                              "original": h["conditions"][base], "edited": text})
    items = rng.sample(items, min(n, len(items)))
    _write("D", items, ["cut_id", "condition", "target", "original", "edited"])


def _runs(filter_fn) -> list[dict]:
    sc = DATA / "resume" / "scored.csv"
    if not sc.exists():
        return []
    return [r for r in csv.DictReader(open(sc)) if r.get("local") != "True" and filter_fn(r)]


def _main_seed(r: dict) -> bool:
    return str(r.get("repeat_seed")) == MAIN_SEED


def make_E(n_fail: int = 10, n_pass: int = 8, seed: int = 0) -> None:
    """`full` runs of each model handing to itself, on success-only main cuts: failures AND passes (checker audit)."""
    R = _runs(lambda r: r["condition"] == "full" and r["agent_a"] == r["agent_b"] and _main_seed(r)
              and r["source_reward"] == "1.0")
    if len(R) < 10:
        print(f"job E: only {len(R)} `full` runs on A-success cuts")
        return
    rng = random.Random(seed)
    man = _man()
    items = []
    for m in sorted({r["agent_a"] for r in R}):
        fails = [r for r in R if r["agent_a"] == m and r["reward"] in ("0.0", "0")]
        passes = [r for r in R if r["agent_a"] == m and r["reward"] == "1.0"]
        items += rng.sample(fails, min(n_fail, len(fails))) + rng.sample(passes, min(n_pass, len(passes)))
    rng.shuffle(items)
    out = []
    for r in items:
        dom, tid = r["domain"], r["task_id"]
        out.append({"model": r["agent_a"], "domain": dom, "cut_id": r["cut_id"],
                    "run_txt": r["run_file"].replace(".json", ".txt"), "script": f"data/facts/tasks/{dom}/{tid}.txt",
                    "gold_actions": _gold(json.loads((ROOT / man[r["cut_id"]]["file"]).read_text())["task"]),
                    "auto_reward": r["reward"], "auto_cause": r.get("failure_cause"), "run_file": r["run_file"]})
    _write("E", out, ["model", "domain", "run_txt", "script", "gold_actions"])
    _merge_hidden("E", out, ["auto_reward", "auto_cause", "run_file"])


SINGLE_FACT = {"note", "struct", "note-U", "note-F", "note-placebo", "note+U", "struct-U", "struct-F", "struct-placebo"}


def make_F(n_flagged: int = 60, n_random: int = 60, seed: int = 0) -> None:
    """B runs from the single-fact study (blind to condition): all-candidate silent failures + a random sample."""
    cuts = {r["cut_id"] for r in csv.DictReader(open(DATA / "samples" / "u_candidates.csv"))}
    R = _runs(lambda r: r.get("gold_writes") not in ("", "0", None) and _main_seed(r) and r["cut_id"] in cuts
              and r["condition"] in SINGLE_FACT)
    if len(R) < 100:
        print(f"job F: only {len(R)} scored runs with gold writes (need >= 100; run the U/F ablation)")
        return
    rng = random.Random(seed)
    flagged = [r for r in R if r.get("silent_cand") == "True"]
    rest = [r for r in R if r.get("silent_cand") != "True"]
    items = rng.sample(flagged, min(n_flagged, len(flagged))) + rng.sample(rest, min(n_random, len(rest)))
    rng.shuffle(items)
    man = _man()
    out = []
    for r in items:
        dom, tid = r["domain"], r["task_id"]
        out.append({"run_txt": r["run_file"].replace(".json", ".txt"), "script": f"data/facts/tasks/{dom}/{tid}.txt",
                    "gold_actions": _gold(json.loads((ROOT / man[r["cut_id"]]["file"]).read_text())["task"]),
                    "run_file": r["run_file"], "auto_silent": r.get("silent_cand"), "auto_V": r.get("V"),
                    "condition": r["condition"], "agent_a": r["agent_a"], "agent_b": r["agent_b"],
                    "auto_reward": r["reward"]})
    _write("F", out, ["run_txt", "script", "gold_actions"])
    _merge_hidden("F", out, ["run_file", "auto_silent", "auto_V", "condition", "agent_a", "agent_b", "auto_reward"])


def make_G(n: int = 120, seed: int = 0) -> None:
    R = _runs(lambda r: r["reward"] in ("0.0", "0") and r["condition"] not in ("none",) and _main_seed(r))
    if len(R) < 50:
        print(f"job G: only {len(R)} failed runs (need >= 50; run Exp 1)")
        return
    rng = random.Random(seed)
    items = [{"run_txt": r["run_file"].replace(".json", ".txt"), "condition": r["condition"],
              "run_file": r["run_file"], "auto_cause": r.get("failure_cause")}
             for r in rng.sample(R, min(n, len(R)))]
    _write("G", items, ["run_txt", "condition"])
    _merge_hidden("G", items, ["run_file", "auto_cause"])


def _merge_hidden(job: str, items: list[dict], cols: list[str]) -> None:
    """Rewrite items.csv with model/auto labels for scoring (sheets do not show them)."""
    d = ANN / JOBS[job][0]
    rows = list(csv.DictReader(open(d / "items.csv")))
    for r, it in zip(rows, items):
        for c in cols:
            r[c] = it.get(c)
    with open(d / "items.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def kappa(a: list[str], b: list[str]) -> float | None:
    pairs = [(x.strip(), y.strip()) for x, y in zip(a, b) if x.strip() and y.strip()]
    if not pairs:
        return None
    n = len(pairs)
    po = sum(x == y for x, y in pairs) / n
    ca, cb = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n / n
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def score(job: str) -> None:
    name, fields = JOBS[job]
    d = ANN / name
    sheets = {p: {r["item"]: r for r in csv.DictReader(open(d / f"sheet_{p}.csv"))} for p in PEOPLE
              if (d / f"sheet_{p}.csv").exists()}
    items = list(csv.DictReader(open(d / "items.csv")))
    res, adj = {}, []
    if job == "E":
        res["outcome_definition"] = "Task completed without substantive violation; procedural compliance reported separately (revised rubric)."
    for fld in [f for f in fields if f != "note"]:
        xa, xb = [], []
        for it in items:
            p, q = it["annotators"].split("+")
            va = sheets.get(p, {}).get(it["item"], {}).get(fld, "")
            vb = sheets.get(q, {}).get(it["item"], {}).get(fld, "")
            if va.strip() and vb.strip():
                xa.append(va)
                xb.append(vb)
                if va.strip().lower() != vb.strip().lower():
                    third = next(x for x in PEOPLE if x not in (p, q))
                    adj.append({"item": it["item"], "field": fld, p: va, q: vb, "adjudicator": third,
                                "decision": ""})
        k = kappa(xa, xb)
        res[fld] = {"n_double_coded": len(xa), "agreement": round(sum(x.strip().lower() == y.strip().lower()
                                                                     for x, y in zip(xa, xb)) / len(xa), 3) if xa else None,
                    "kappa": round(k, 3) if k is not None else None}
    if job in ("E", "F") and items and "auto_reward" in items[0]:
        # checker audit: agreed human label vs tau2's automatic reward (only items both coders agree on)
        def ok(person, item):  # human "really a success": E human_success; F goal reached and no violation
            row = sheets.get(person, {}).get(item, {})
            if job == "E":
                from handoff.baseline_validity import substantive_success
                v = row.get("human_success", "").strip()
                endpoint = substantive_success(row.get("goal_reached", ""), row.get("substantive_violation", ""))
                # Legacy binary votes require explicit dimensions under the new rubric.
                return endpoint if v in ("0", "1") and endpoint is not None and (v == "1") == endpoint else None
            g, v = row.get("goal_reached", "").strip(), row.get("violation", "").strip()
            return None if not (g and v) else (g == "1" and v == "0")
        agree = []
        for it in items:
            p, q = it["annotators"].split("+")
            va, vb = ok(p, it["item"]), ok(q, it["item"])
            if va is not None and va == vb:
                agree.append((va, it["auto_reward"] == "1.0"))
        if agree:
            res["checker_audit"] = {
                "n": len(agree), "human_yes_checker_yes": sum(h and c for h, c in agree),
                "human_no_checker_yes (checker too lenient)": sum((not h) and c for h, c in agree),
                "human_yes_checker_no (checker too strict)": sum(h and not c for h, c in agree),
                "human_no_checker_no": sum((not h) and (not c) for h, c in agree)}
    (d / "agreement.json").write_text(json.dumps(res, indent=1))
    if adj:
        with open(d / "adjudicate.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["item", "field", *PEOPLE, "adjudicator", "decision"], extrasaction="ignore")
            w.writeheader()
            w.writerows(adj)
    print(json.dumps(res, indent=1), f"\n{len(adj)} disagreements -> {d / 'adjudicate.csv'}")


def status() -> None:
    for job, (name, fields) in JOBS.items():
        d = ANN / name
        if not (d / "items.csv").exists():
            print(f"{job} {name}: not generated")
            continue
        n = sum(1 for _ in csv.DictReader(open(d / "items.csv")))
        done = {}
        for p in PEOPLE:
            s = d / f"sheet_{p}.csv"
            if s.exists():
                rows = list(csv.DictReader(open(s)))
                done[p] = f"{sum(all(r[f].strip() for f in fields if f != 'note') for r in rows)}/{len(rows)}"
        print(f"{job} {name}: {n} items; filled {done}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["make", "score", "status"])
    ap.add_argument("job", nargs="?", default="all")
    a = ap.parse_args()
    if a.action == "status":
        status()
        return
    jobs = list(JOBS) if a.job == "all" else [a.job]
    for j in jobs:
        if a.action == "make":
            globals()[f"make_{j}"]()
        else:
            score(j)


if __name__ == "__main__":
    main()
