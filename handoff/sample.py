"""Fixed, reproducible cut samples for the Stage-2 experiments -> data/samples/<name>.csv (+ .md description).

  ./run.sh sample            # writes every sample below (seeded; re-running gives identical files)

validity      Is `full` (B = A, A's exact context) as good as Agent A itself?  Sampled from the WRITE set, NOT the
              main set: the main set is selected on A's success, so any re-run scores below 100% there even with a
              perfect pipeline (regression to the mean). Unit = conversation: for every (A model, domain) we draw
              up to 4 conversations where A PASSED and 4 where A FAILED and keep all of their write-set cuts
              (early/mid/pre_commit stay paired). v1 drew 8 at random: for GLM that gave 0 passes in airline and
              retail and 8/8 in telecom, so it could not test either direction. Column `weight` re-weights each
              (model, domain, A outcome) stratum to its share in the write set, for the overall rate.
arerun        The same conversations' tasks, for re-running Agent A from scratch with new seeds (A-vs-A agreement,
              i.e. the best agreement any replay can reach). Columns: domain, agent, task_id.
exp2          Cross-model study: per writer (= Agent A) model, up to 100 main-set cuts stratified by domain x cut
              position. gpt-oss-20b has only 18 main-set cuts: all 18 are taken and the rest is filled from its
              write-set cuts (`selected_by` says which), so its cell is selected differently and is reported apart.
cross         Cross-model table (writer x receiver), SUCCESS-ONLY (user decision 2026-11-24): the `main` rows of exp2,
              i.e. up to 100 main-set cuts per writer stratified by domain x cut position; gpt-oss-20b has only 18.
crosswrite    A writer-only design that removes the task-mix confound: 100 main-set cuts from ONE source model
              (qwen3.6-27b, the largest main set) for which every model writes its own note/struct
              (write_handoffs --crosswrite). Writer quality is then compared on identical prefixes.
u_candidates  Main-set airline/retail cuts with at least one revealed dialogue-only (U) constraint or preference:
              the population for the fact-level U/F ablation (handoff/ablate_facts.py).
"""

from __future__ import annotations

import csv
import json
import random
from collections import defaultdict

from handoff.common import DATA

SAMPLES = DATA / "samples"
MODELS = ["qwen3.5-122b-a10b", "qwen3.6-27b", "glm-4.7-flash", "gpt-oss-20b"]
DOMAINS = ["airline", "retail", "telecom"]


def _rows():
    return list(csv.DictReader(open(DATA / "manifest.csv")))


def _model(r):
    return r["run_id"].split("__")[0]


def _conv(r):
    return r["cut_id"].rsplit("__", 1)[0]


def _task(r):
    return r["cut_id"].split("/")[-1].split("__")[0]


def _write(name: str, rows: list[dict], cols: list[str], about: str) -> None:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    with open(SAMPLES / f"{name}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    (SAMPLES / f"{name}.md").write_text(f"# sample `{name}` ({len(rows)} rows)\n\n{about}\n")
    print(f"{name:13s} {len(rows):5d} rows -> data/samples/{name}.csv")


def _stratified(pool: list[dict], n: int, key, rng: random.Random) -> list[dict]:
    """Round-robin over strata so every stratum is represented before any gets a second item."""
    by = defaultdict(list)
    for r in pool:
        by[key(r)].append(r)
    for v in by.values():
        rng.shuffle(v)
    out, keys = [], sorted(by)
    while len(out) < n and any(by[k] for k in keys):
        for k in keys:
            if by[k] and len(out) < n:
                out.append(by[k].pop())
    return out


def build(seed: int = 0, conv_per_cell: int = 8, exp2_n: int = 100, crosswrite_n: int = 100) -> None:
    rows = _rows()
    write = [r for r in rows if r["usable"] == "True" and r["needs_write"] == "True"]
    main = [r for r in write if r["primary"] == "True"]
    cols = ["cut_id", "domain", "agent_a", "policy", "task_id", "scenario", "source_reward", "selected_by"]

    def enrich(r, how):
        return {**r, "agent_a": _model(r), "task_id": _task(r), "selected_by": how}

    # ---- validity: whole conversations from the write set, balanced by A's outcome
    rng = random.Random(seed)
    conv = defaultdict(list)
    for r in write:
        conv[(_model(r), r["domain"], _conv(r))].append(r)
    val, arerun = [], []
    half = conv_per_cell // 2
    for m in MODELS:
        for d in DOMAINS:
            for ok in (True, False):
                keys = sorted(k for k in conv if k[0] == m and k[1] == d
                              and (float(conv[k][0]["source_reward"]) == 1.0) == ok)
                pop = len(keys)
                rng.shuffle(keys)
                pick = keys[:half]
                for k in pick:  # weight = conversations in the stratum / conversations drawn from it
                    w = round(pop / len(pick), 4)
                    val += [{**enrich(r, "validity"), "a_outcome": "pass" if ok else "fail", "weight": w}
                            for r in sorted(conv[k], key=lambda r: r["cut_id"])]
                    arerun.append({"domain": d, "agent": m, "task_id": _task(conv[k][0]), "conversation": k[2],
                                   "a_outcome": "pass" if ok else "fail"})
    _write("validity", val, cols + ["a_outcome", "weight"], __doc__.split("validity")[1].split("arerun")[0].strip())
    _write("arerun", arerun, ["domain", "agent", "task_id", "conversation", "a_outcome"],
           "Tasks of the validity conversations; re-run Agent A from scratch with seeds 301 and 302 "
           "(`./run.sh generate --domain D --agent M --task-ids ... --seed 301 --tag seed301`).")

    # ---- exp2
    rng = random.Random(seed + 1)
    ex = []
    for m in MODELS:
        pool = [r for r in main if _model(r) == m]
        pick = _stratified(pool, exp2_n, lambda r: (r["domain"], r["policy"]), rng)
        ex += [enrich(r, "main") for r in pick]
        if len(pick) < exp2_n:
            extra = [r for r in write if _model(r) == m and r["primary"] != "True"]
            ex += [enrich(r, "write_topup") for r in _stratified(extra, exp2_n - len(pick),
                                                                 lambda r: (r["domain"], r["policy"]), rng)]
    _write("exp2", ex, cols, __doc__.split("exp2")[1].split("cross ")[0].strip())
    _write("cross", [r for r in ex if r["selected_by"] == "main"], cols,
           __doc__.split("cross         ")[1].split("crosswrite")[0].strip())

    # ---- crosswrite
    rng = random.Random(seed + 2)
    pool = [r for r in main if _model(r) == "qwen3.6-27b"]
    cw = [enrich(r, "crosswrite") for r in _stratified(pool, crosswrite_n, lambda r: (r["domain"], r["policy"]), rng)]
    _write("crosswrite", cw, cols, __doc__.split("crosswrite")[1].split("u_candidates")[0].strip())

    # ---- U candidates
    u = []
    for r in main:
        if r["domain"] not in ("airline", "retail"):
            continue
        fp = DATA.parent / r["file"].replace("data/truncated", "data/facts/cuts")
        facts = json.loads(fp.read_text())["facts"]
        rev = [f for f in facts if (f.get("revealed_final") if "revealed_final" in f else
                                    (f["string_check"] if f.get("string_check") is not None else f["revealed"]))]
        if any(f["type"] in ("constraint", "preference") and not f["db_recoverable"] for f in rev):
            u.append(enrich(r, "u_candidate"))
    _write("u_candidates", u, cols, __doc__.split("u_candidates")[1].strip())


if __name__ == "__main__":
    build()
