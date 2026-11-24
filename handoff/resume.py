"""Stage 2 runner: resume a cut with Agent B under one handoff condition and score it with tau2.

  ./run.sh resume --b-model qwen3.6-27b --set main --conditions all
  ./run.sh resume --b-model qwen3.6-27b --a-model qwen3.6-27b --set main --limit 20 --conditions full note
  ./run.sh resume --b-model local-qwen3-14b --user local-gpt-oss-20b --cuts airline/qwen3.6-27b__user-gpt-oss-120b/10__trial0__early

Cut sets (from data/manifest.csv):
  main     primary & needs_write   (A succeeded, every check passed, a DB write is still left)   589
  write    usable  & needs_write                                                                1,915
  usable   usable                                                                               2,703
Handoffs come from data/handoffs/ (handoff/write_handoffs.py). Each run: tau2 replays the prefix into the
environment and the user simulator, B (handoff/agent_b.py) continues, tau2 evaluates the final state with the
open judge (same as Stage 1). Output (skipped if it exists, so jobs resume):
  data/resume/<domain>/<A>__to__<B>/<condition>/<cut>.json     {"meta": ..., "simulation": tau2 SimulationRun}
  data/resume/<domain>/<A>__to__<B>/<condition>/<cut>.txt      readable transcript, cut marked
  data/resume/results.csv                                      one row per run (rebuilt with --table)
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from handoff.common import CONFIGS, DATA, ROOT, load_yaml, render_transcript, write_json
from handoff.write_handoffs import ALL_CONDITIONS, HANDOFFS, SECTIONS, out_path

RESUME = DATA / "resume"
BASE_SEED = 300  # files of this seed carry no suffix (Stage-2 smoke-test names); any other seed adds __s<seed>
SAMPLES = DATA / "samples"
ABLATIONS = DATA / "ablations"  # fact-level ablated handoffs (handoff/ablate_facts.py), same relative layout


def load_handoff(cut_file: str) -> dict:
    """The cut's handoff file, with any fact-level ablation conditions merged in."""
    h = json.loads(out_path(cut_file).read_text())
    rel = out_path(cut_file).relative_to(HANDOFFS)
    overlays = [ABLATIONS / rel] + sorted((DATA / "crosswrite").glob(f"*/{rel}"))
    for ab in overlays:
        if ab.exists():
            extra = json.loads(ab.read_text())
            h["conditions"] = {**h["conditions"], **extra.get("conditions", {})}
            h["words"] = {**h.get("words", {}), **extra.get("words", {})}
            h.setdefault("ablation_meta", {}).update(extra.get("meta", {}))
    return h


def known_conditions(cut_file: str | None = None) -> list[str]:
    if cut_file is None:
        return ALL_CONDITIONS
    return list(load_handoff(cut_file)["conditions"])


def _model(key: str) -> tuple[str, dict]:
    m = load_yaml(os.environ.get("MODELS_YAML", CONFIGS / "models.yaml"))["models"][key]
    return m["llm"], json.loads(os.path.expandvars(json.dumps(m.get("args", {}))))


def select_cuts(which: str, a_model: str | None, domain: str | None, cut_ids: list[str] | None,
                sample: str | None = None) -> list[dict]:
    rows = list(csv.DictReader(open(DATA / "manifest.csv")))
    if sample:  # data/samples/<name>.csv with a cut_id column (handoff/sample.py)
        cut_ids = [r["cut_id"] for r in csv.DictReader(open(SAMPLES / f"{sample}.csv"))]
    if cut_ids:
        want = set(cut_ids)
        return [r for r in rows if r["cut_id"] in want
                and (a_model is None or r["run_id"].split("__")[0] == a_model) and (domain is None or r["domain"] == domain)]
    ok = {"main": lambda r: r["primary"] == "True" and r["needs_write"] == "True",
          "write": lambda r: r["usable"] == "True" and r["needs_write"] == "True",
          "usable": lambda r: r["usable"] == "True"}[which]
    return [r for r in rows if ok(r) and (a_model is None or r["run_id"].split("__")[0] == a_model)
            and (domain is None or r["domain"] == domain)]


def is_noop(handoff: dict, condition: str) -> bool:
    """struct-C/T/P is identical to struct when A left that section empty: the ablation removes nothing."""
    sec = {cond: key for key, _, cond in SECTIONS if cond}
    return condition in sec and not (handoff.get("struct_json") or {}).get(sec[condition])


def run_dir(row: dict, b_model: str, condition: str) -> Path:
    return RESUME / row["domain"] / f"{row['run_id'].split('__')[0]}__to__{b_model}" / condition


def run_file(row: dict, b_model: str, condition: str, seed: int, base_seed: int = BASE_SEED) -> Path:
    """Repeats with another seed get a suffix, so the first repeat keeps the Stage-2 smoke-test file names."""
    name = Path(row["file"]).stem + ("" if seed == base_seed else f"__s{seed}") + ".json"
    return run_dir(row, b_model, condition) / name


def run_one(row: dict, condition: str, b_model: str, user: str, judge: str, seed: int, max_steps: int,
            grace: bool = False, base_seed: int = 300, stop_check: bool = False) -> dict:
    from pydantic import TypeAdapter
    from tau2.data_model.message import Message
    from tau2.data_model.semantic_communication import CommunicateScoring, SemanticCommunicateSettings
    from tau2.data_model.simulation import TextRunConfig
    from tau2.data_model.tasks import InitialState, Task
    from tau2.runner.batch import run_single_task

    from handoff.agent_b import HANDOFF_REGISTRY, register_handoff

    cut = json.loads((ROOT / row["file"]).read_text())
    hpath = out_path(row["file"])
    h = load_handoff(row["file"])
    if condition not in h["conditions"]:
        raise RuntimeError(f"handoff {condition} missing in {hpath} (run write_handoffs for {h['agent_a']})")
    key = f"{row['cut_id']}|{condition}|{b_model}|{seed}"
    register_handoff(key, condition, h["conditions"][condition], h["latest_customer_message"])

    task = Task.model_validate(cut["task"])
    ta = TypeAdapter(Message)
    prefix = [ta.validate_python(m) for m in cut["prefix_messages"]]
    init = task.initial_state or InitialState()
    task = task.model_copy(update={"initial_state": init.model_copy(
        update={"message_history": list(init.message_history or []) + prefix})})

    b_llm, b_args = _model(b_model)
    u_llm, u_args = _model(user)
    j_llm, j_args = _model(judge)
    j_args["temperature"] = 0.0
    cfg = TextRunConfig(
        domain=row["domain"], agent="handoff_agent", user="user_simulator",
        llm_agent=b_llm, llm_args_agent={**b_args, "_handoff_key": key},
        llm_user=u_llm, llm_args_user=u_args, max_steps=max_steps, seed=seed,
        communicate_scoring=CommunicateScoring(judge=SemanticCommunicateSettings(model=j_llm, model_args=j_args)),
    )
    t0 = time.time()
    sim = run_single_task(cfg, task, seed=seed)
    simd = sim.model_dump(mode="json")
    msgs = simd.get("messages") or []
    n_prefix = len(init.message_history or []) + len(prefix)
    b_msgs = msgs[n_prefix:]
    meta = {
        "cut_id": row["cut_id"], "domain": row["domain"], "cut_policy": row["policy"], "scenario": row["scenario"],
        "agent_a": row["run_id"].split("__")[0], "agent_b": b_model, "agent_b_llm": b_llm,
        "user_model": user, "judge_model": judge, "condition": condition, "seed": seed,
        "handoff_file": str(hpath.relative_to(ROOT)), "handoff_words": h["words"].get(condition),
        "writer_model": h.get("writer_model"), "prompt_version": h.get("prompt_version"),
        "ablation_noop": is_noop(h, condition), "source_reward": row["source_reward"],
        "set_primary": row["primary"] == "True", "needs_write": row["needs_write"] == "True",
        "reward": sim.reward_info.reward if sim.reward_info else None,
        "termination_reason": str(simd.get("termination_reason")), "n_prefix_messages": n_prefix,
        "n_b_messages": len(b_msgs),
        "b_agent_turns": sum(1 for m in b_msgs if m.get("role") == "assistant"),
        "b_tool_calls": sum(len(m.get("tool_calls") or []) for m in b_msgs if m.get("role") == "assistant"),
        "b_empty_resamples": getattr(HANDOFF_REGISTRY.pop(key, {}).get("agent"), "empty_resamples", None),
        "grace_enabled": grace, "stop_check_enabled": stop_check, "repeat_seed": seed,
        "ablation": (h.get("ablation_meta") or {}).get(condition),
        "wall_s": round(time.time() - t0, 1), "finished": datetime.now().isoformat(timespec="seconds"),
    }
    from handoff.score import score_run

    meta.update(score_run({"meta": meta, "simulation": simd}, cut=cut, cut_file=row["file"]))
    out = run_file(row, b_model, condition, seed, base_seed)
    write_json(out, {"meta": meta, "simulation": simd})
    head = (f"cut {row['cut_id']}  condition={condition}  A={meta['agent_a']}  B={b_model}  "
            f"reward={meta['reward']}  end={meta['termination_reason']}\n"
            f"--- HANDOFF shown to B ({meta['handoff_words']} words) ---\n"
            f"{'(native prefix messages)' if condition == 'full' else h['conditions'][condition]}\n---\n")
    if meta.get("grace_used"):
        head += "NOTE: grace turn used (customer confirmed and stopped; B was allowed to finish the confirmed write)\n"
    out.with_suffix(".txt").write_text(render_transcript(msgs, header=head, mark_at=n_prefix)
                                       .replace("HANDOFF CUT (Agent A stops here)", "HANDOFF CUT (Agent B starts here)"))
    return meta


def table() -> Path:
    rows = [json.load(open(f))["meta"] for f in sorted(glob.glob(str(RESUME / "*" / "*" / "*" / "*.json")))]
    out = RESUME / "results.csv"
    if rows:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with open(out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
    print(f"{len(rows)} runs -> {out}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--b-model")
    ap.add_argument("--a-model", help="only cuts whose Agent A was this model")
    ap.add_argument("--set", default="main", choices=["main", "write", "usable"])
    ap.add_argument("--cuts", nargs="+", help="explicit cut ids (overrides --set)")
    ap.add_argument("--sample", help="named cut sample data/samples/<name>.csv (handoff/sample.py; overrides --set)")
    ap.add_argument("--repeats", type=int, default=1, help="runs per (cut, condition) with seeds seed, seed+1, ...")
    ap.add_argument("--stop-check", action="store_true",
                    help="re-ask the customer once after a bare ###STOP### that follows a question (handoff/stopcheck.py)")
    ap.add_argument("--grace", action="store_true",
                    help="grace turn after 'yes ###STOP###' (handoff/grace.py); recorded per run")
    ap.add_argument("--domain")
    ap.add_argument("--conditions", nargs="+", default=["all"])
    ap.add_argument("--user", default=None, help="user simulator (default: generation.yaml user_model)")
    ap.add_argument("--judge", default=None)
    ap.add_argument("--limit", type=int, help="first N cuts (after sorting), per condition")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--seed", type=int, default=300)
    ap.add_argument("--max-steps", type=int, default=100)
    ap.add_argument("--skip-noop", action="store_true",
                    help="skip struct-C/T/P runs whose removed section is empty (identical to struct)")
    ap.add_argument("--table", action="store_true", help="only rebuild data/resume/results.csv")
    ap.add_argument("--check-args", action="store_true",
                    help="only validate the arguments and exit (hpc/llm.sbatch runs this before starting any GPU server)")
    a = ap.parse_args()
    if a.check_args:
        print("resume arguments OK")
        return
    if a.table:
        table()
        return
    if not a.b_model:
        ap.error("--b-model is required")

    sys.path.insert(0, str(ROOT))
    from handoff.agent_b import register
    from handoff.tau2_launch import patch_harmony_retry, patch_judges

    gen = load_yaml(CONFIGS / "generation.yaml")
    user = a.user or gen["user_model"]
    judge = a.judge or gen.get("judge_model") or user
    j_llm, j_args = _model(judge)
    j_args.pop("temperature", None)
    os.environ.setdefault("HANDOFF_JUDGE_LLM", j_llm)
    os.environ.setdefault("HANDOFF_JUDGE_ARGS", json.dumps({**j_args, "temperature": 0.0}))
    os.environ.setdefault("HANDOFF_RESAMPLE_LOG", str(RESUME / "_resample.jsonl"))
    RESUME.mkdir(parents=True, exist_ok=True)
    patch_judges()
    patch_harmony_retry()
    register()
    if a.grace:
        from handoff import grace

        grace.enable()
    if a.stop_check:
        from handoff import stopcheck

        os.environ.setdefault("HANDOFF_STOPCHECK_LOG", str(RESUME / "_stopcheck.jsonl"))
        stopcheck.enable()

    conds = ["none", "full", "dialogue", "note", "struct", "struct-C", "struct-T", "struct-P"] \
        if a.conditions == ["all"] else a.conditions
    cuts = sorted(select_cuts(a.set, a.a_model, a.domain, a.cuts, a.sample), key=lambda r: r["cut_id"])[: a.limit or None]
    seeds = [a.seed + k for k in range(a.repeats)]
    jobs, missing = [], 0
    for c in conds:
        for r in cuts:
            if c not in ALL_CONDITIONS and c not in known_conditions(r["file"]):
                missing += 1  # fact-level ablation not built for this cut (not every cut has a U/F fact to remove)
                continue
            for sd in seeds:
                if not run_file(r, a.b_model, c, sd).exists():
                    jobs.append((r, c, sd))
    if missing:
        print(f"{missing} (cut, condition) pairs skipped: condition not built for that cut")
    if a.skip_noop:
        n0 = len(jobs)
        jobs = [(r, c, sd) for r, c, sd in jobs if not is_noop(json.loads(out_path(r["file"]).read_text()), c)]
        print(f"--skip-noop: {n0 - len(jobs)} runs skipped (removed section empty)")
    print(f"resume: B={a.b_model} user={user} judge={judge} grace={a.grace} stop_check={a.stop_check}: {len(cuts)} cuts x {len(conds)} conditions"
          f" x {len(seeds)} seeds, {len(jobs)} runs to do", flush=True)
    done = fail = 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(run_one, r, c, a.b_model, user, judge, sd, a.max_steps, a.grace, 300, a.stop_check): (r, c)
                for r, c, sd in jobs}
        for fut in as_completed(futs):
            r, c = futs[fut]
            try:
                m = fut.result()
                done += 1
                print(f"  [{done}/{len(jobs)}] {c:9s} {r['cut_id']} reward={m['reward']} "
                      f"B-turns={m['b_agent_turns']} {m['wall_s']}s", flush=True)
            except Exception as e:  # noqa: BLE001
                fail += 1
                print(f"  FAILED {c} {r['cut_id']}: {type(e).__name__}: {str(e)[:300]}", flush=True)
                with open(RESUME / "_failures.jsonl", "a") as fh:
                    fh.write(json.dumps({"cut_id": r["cut_id"], "condition": c, "b_model": a.b_model,
                                         "error": f"{type(e).__name__}: {str(e)[:800]}",
                                         "traceback": traceback.format_exception(e)[-12:],
                                         "t": datetime.now().isoformat()}) + "\n")
    print(f"resume done: {done} ok, {fail} failed", flush=True)
    table()


if __name__ == "__main__":
    main()
