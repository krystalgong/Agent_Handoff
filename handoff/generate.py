"""Data generation: run full Agent-A ↔ user-simulator conversations with the stock tau2 CLI.

Open-weights only: agent, user simulator AND evaluation judges are open models
(served by vLLM on Zaratan, or Ollama locally). See handoff/tau2_launch.py.

Usage (from the project root):
  ./run.sh generate --domain airline --agent qwen3.6-27b [--user gpt-oss-120b] [--num-tasks 5]
  ./run.sh generate --all            # every domain × agent in configs/generation.yaml

Raw tau2 output is copied to data/raw/<domain>/<agent>__user-<user>.json.
tau2's --auto-resume makes re-running a crashed/killed job continue where it stopped.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime

from handoff.common import CONFIGS, RAW, ROOT, TAU2_DIR, load_yaml, write_json


def resolve_model(name: str, models: dict) -> tuple[str, dict]:
    m = models[name]
    args = json.loads(os.path.expandvars(json.dumps(m.get("args", {}))))
    return m["llm"], args


def run_id(agent: str, user: str, tag: str | None = None) -> str:
    """tag separates later trial batches (e.g. --tag seed301 --seed 301) from the first run."""
    return f"{agent}__user-{user}" + (f"__{tag}" if tag else "")


def run_one(domain: str, agent: str, user: str, judge: str, gen: dict, models: dict, num_tasks=None,
            task_ids=None, dry=False, tag=None) -> int:
    agent_llm, agent_args = resolve_model(agent, models)
    user_llm, user_args = resolve_model(user, models)
    judge_llm, judge_args = resolve_model(judge, models)
    judge_args.pop("temperature", None)
    judge_args["temperature"] = 0.0
    dcfg = gen["domains"][domain]
    save_to = f"handoff__{domain}__{run_id(agent, user, tag)}"
    scorer = gen.get("communicate_scorer", "semantic")
    cmd = [
        "uv", "run", "python", str(ROOT / "handoff" / "tau2_launch.py"), "run", "--benchmark", "none",
        "--domain", domain,
        "--task-split-name", dcfg.get("split", "base"),
        "--agent-llm", agent_llm, "--agent-llm-args", json.dumps(agent_args),
        "--user-llm", user_llm, "--user-llm-args", json.dumps(user_args),
        "--num-trials", str(gen["num_trials"]),
        "--seed", str(gen["seed"]),
        "--max-steps", str(gen["max_steps"]),
        "--max-concurrency", str(gen["max_concurrency"]),
        "--communicate-scorer", scorer,
        "--save-to", save_to, "--auto-resume",
    ]
    if gen.get("live_logs", True):  # per-conversation LLM logs -> handoff.live shows running conversations
        cmd += ["--verbose-logs", "--llm-log-mode", "latest"]
    if scorer == "semantic":
        cmd += ["--communicate-judge", json.dumps({"model": judge_llm, "model_args": judge_args})]
    n = num_tasks if num_tasks is not None else dcfg.get("num_tasks")
    if n:
        cmd += ["--num-tasks", str(n)]
    if task_ids:
        cmd += ["--task-ids", *task_ids]
    resample_log = RAW / domain / f"{run_id(agent, user, tag)}.resample.jsonl"
    resample_log.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, HANDOFF_JUDGE_LLM=judge_llm, HANDOFF_JUDGE_ARGS=json.dumps(judge_args),
               HANDOFF_RESAMPLE_LOG=str(resample_log))
    print(f"[{datetime.now():%H:%M:%S}] RUN {domain} agent={agent} user={user} judge={judge}\n  "
          + " ".join(cmd), flush=True)
    if dry:
        return 0
    rc = subprocess.call(cmd, cwd=TAU2_DIR, env=env)
    src = TAU2_DIR / "data" / "simulations" / save_to / "results.json"
    if src.exists():
        dst = RAW / domain / f"{run_id(agent, user, tag)}.json"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        write_json(dst.with_suffix(".provenance.json"), {
            "domain": domain, "agent": agent, "agent_llm": agent_llm, "agent_args": agent_args,
            "user": user, "user_llm": user_llm, "user_args": user_args,
            "judge": judge, "judge_llm": judge_llm, "judge_args": judge_args,
            "cmd": cmd, "return_code": rc, "copied_at": datetime.now().isoformat(),
            "harmony_resamples": sum(1 for _ in open(resample_log)) if resample_log.exists() else 0,
            "tau2_results": str(src),
        })
        print(f"  -> {dst}")
    else:
        print(f"  !! no results at {src} (rc={rc})", file=sys.stderr)
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(CONFIGS / "generation.yaml"))
    ap.add_argument("--domain", action="append")
    ap.add_argument("--agent", action="append")
    ap.add_argument("--user")
    ap.add_argument("--judge", help="evaluation judge model key (default: generation.yaml judge_model)")
    ap.add_argument("--num-tasks", type=int)
    ap.add_argument("--task-ids", nargs="+")
    ap.add_argument("--num-trials", type=int)
    ap.add_argument("--communicate-scorer", choices=["semantic", "substring"])
    ap.add_argument("--max-concurrency", type=int)
    ap.add_argument("--seed", type=int, help="override generation.yaml seed (use with --tag for extra trial batches)")
    ap.add_argument("--tag", help="suffix for run id / output folders, e.g. seed301")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    gen = load_yaml(a.config)
    models = load_yaml(os.environ.get("MODELS_YAML", CONFIGS / "models.yaml"))["models"]
    for k in ("num_trials", "communicate_scorer", "max_concurrency", "seed"):
        if getattr(a, k) is not None:
            gen[k] = getattr(a, k)
    domains = a.domain or ([d for d in gen["domains"] if d != "mock"] if a.all else None)
    agents = a.agent or (gen["agent_models"] if a.all else None)
    if not domains or not agents:
        ap.error("give --domain and --agent, or --all")
    user = a.user or gen["user_model"]
    judge = a.judge or gen.get("judge_model") or user
    rcs = [run_one(d, ag, user, judge, gen, models, a.num_tasks, a.task_ids, a.dry_run, a.tag)
           for d in domains for ag in agents]
    sys.exit(max(rcs) if rcs else 0)


if __name__ == "__main__":
    main()
