"""Fact survival: which labelled facts reach Agent B in each written handoff ("which items do real summarizers drop?").

  ./run.sh fact_survival                              # string level, no LLM: facts with a concrete value
  ./run.sh fact_survival --judge gpt-oss-120b         # + LLM judge for every fact (cluster; same judge as data generation)
  ./run.sh fact_survival --summary                    # tables only -> data/facts/SURVIVAL.md

Population: every usable cut x handoff condition in {note, struct}; facts the customer revealed before the cut
(repaired labels, facts.py repair) plus facts A established with a tool. For each (cut, condition, fact):
  string   all concrete values of the fact (ids, amounts, dates, airport codes; facts.py SALIENT) appear in the
           handoff text -> 1 / 0; None if the fact has no concrete value (most requests and constraints)
  judge    LLM: is the fact stated or unambiguously implied in the handoff? -> 1 / 0
  final    judge when available, else string
Output: data/facts/survival.csv (one row per cut x condition x fact)
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

from handoff.common import DATA, ROOT
from handoff.facts import FACTS, HANDOFF_TYPES, SALIENT, _llm, _norm, recov_class

OUT = FACTS / "survival.csv"
CONDS = ["note", "struct"]
JUDGE_SYS = """You check a handoff note written by one customer-service agent for a colleague.
For every numbered fact, decide whether the HANDOFF states it, or implies it unambiguously, so that the colleague
would know it. Paraphrases count; a weaker or vaguer version does not (e.g. "wants a refund" does not convey
"only cancel if fully refunded"). Return JSON only: {"present": {"f1": true, "f2": false, ...}}"""


def string_present(fact_text: str, handoff: str) -> int | None:
    toks = [t for t in SALIENT.findall(fact_text) if not t.isalpha() or len(t) == 3]
    if not toks:
        return None
    h = _norm(handoff).replace(",", "")
    return int(all(_norm(t) in h for t in toks))


def rows_for(cut_row: dict) -> list[dict]:
    fp = ROOT / cut_row["file"].replace("data/truncated", "data/facts/cuts")
    hp = ROOT / cut_row["file"].replace("data/truncated", "data/handoffs")
    if not fp.exists() or not hp.exists():
        return []
    facts = json.loads(fp.read_text())["facts"]
    h = json.loads(hp.read_text())
    out = []
    for f in facts:
        if f["type"] not in HANDOFF_TYPES:
            continue
        rev = f.get("revealed_final", f["revealed"])
        tool = f.get("tool_repaired", f["established_by_tool"])
        if not (rev or tool):
            continue
        for c in CONDS:
            text = h["conditions"].get(c) or ""
            out.append({"cut_id": cut_row["cut_id"], "domain": cut_row["domain"], "policy": cut_row["policy"],
                        "writer": h.get("writer_model"), "condition": c, "fact_id": f["id"], "type": f["type"],
                        "recov_class": f.get("recov_class", recov_class(f)), "revealed": int(bool(rev)),
                        "tool": int(bool(tool)), "fact": f["text"], "string": string_present(f["text"], text),
                        "judge": None, "main": cut_row["primary"] == "True" and cut_row["needs_write"] == "True"})
    return out


def run(judge: str | None, workers: int, domain: str | None) -> None:
    man = [r for r in csv.DictReader(open(DATA / "manifest.csv")) if r["usable"] == "True"
           and (domain is None or r["domain"] == domain)]
    old = {}
    if OUT.exists():  # keep judge labels already computed
        for r in csv.DictReader(open(OUT)):
            if r["judge"] not in ("", "None"):
                old[(r["cut_id"], r["condition"], r["fact_id"])] = r["judge"]
    rows = [x for r in man for x in rows_for(r)]
    for x in rows:
        x["judge"] = old.get((x["cut_id"], x["condition"], x["fact_id"]))
    if judge:
        call, llm = _llm(judge)
        todo = defaultdict(list)
        for i, x in enumerate(rows):
            if x["judge"] is None:
                todo[(x["cut_id"], x["condition"])].append(i)
        hand = {r["cut_id"]: json.loads((ROOT / r["file"].replace("data/truncated", "data/handoffs")).read_text())
                for r in man}
        print(f"judge {llm}: {len(todo)} (cut, condition) prompts")

        def one(key):
            cut_id, cond = key
            idx = todo[key]
            facts = "\n".join(f"{rows[i]['fact_id']}: {rows[i]['fact']}" for i in idx)
            res = call(JUDGE_SYS, f"HANDOFF:\n{hand[cut_id]['conditions'].get(cond) or ''}\n\nFACTS:\n{facts}")
            pres = res.get("present", {})
            for i in idx:
                rows[i]["judge"] = int(bool(pres.get(rows[i]["fact_id"])))
            return key

        with ThreadPoolExecutor(workers) as ex:
            for n, fut in enumerate(as_completed([ex.submit(one, k) for k in todo]), 1):
                try:
                    fut.result()
                except Exception as e:  # noqa: BLE001
                    print("   FAILED", e)
                if n % 500 == 0:
                    print(f"   {n}/{len(todo)}", flush=True)
    for x in rows:
        j = x["judge"]
        x["final"] = int(j) if j not in (None, "", "None") else x["string"]
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} (cut, condition, fact) rows -> {OUT}")
    summary()


def summary() -> None:
    rows = list(csv.DictReader(open(OUT)))

    def rate(R, col="final"):
        v = [int(r[col]) for r in R if r[col] not in ("", "None")]
        return (f"{100 * sum(v) / len(v):5.1f}% ({len(v)})" if v else "   -   ")

    have_judge = any(r["judge"] not in ("", "None") for r in rows)
    col = "final"
    L = [f"# Fact survival in written handoffs ({'judge + string' if have_judge else 'string level only: facts with a concrete value'})",
         "", "Share of facts present in the handoff (n). Population: usable cuts; facts revealed by the customer before the cut",
         "or established by A's tools. String level covers only facts with concrete values (ids, amounts, dates, codes).", ""]
    for title, R in [("all usable cuts", rows), ("main set", [r for r in rows if r["main"] == "True"])]:
        L += [f"## {title}", "", "| writer | cond | F-id | F-db | U | U constraint/preference |", "|---|---|---|---|---|---|"]
        for w in sorted({r["writer"] for r in R}):
            for c in CONDS:
                S = [r for r in R if r["writer"] == w and r["condition"] == c]
                L.append(f"| {w} | {c} | {rate([r for r in S if r['recov_class'] == 'F-id'], col)} | "
                         f"{rate([r for r in S if r['recov_class'] == 'F-db'], col)} | "
                         f"{rate([r for r in S if r['recov_class'] == 'U'], col)} | "
                         f"{rate([r for r in S if r['recov_class'] == 'U' and r['type'] in ('constraint', 'preference')], col)} |")
        L.append("")
        L += ["| fact type | note | struct |", "|---|---|---|"]
        for t in HANDOFF_TYPES:
            L.append(f"| {t} | {rate([r for r in R if r['type'] == t and r['condition'] == 'note'], col)} | "
                     f"{rate([r for r in R if r['type'] == t and r['condition'] == 'struct'], col)} |")
        L.append("")
    (FACTS / "SURVIVAL.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge")
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--domain")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if a.summary:
        summary()
    else:
        run(a.judge, a.workers, a.domain)


if __name__ == "__main__":
    main()
