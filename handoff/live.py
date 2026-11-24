"""Live view of a running generation job: readable .txt transcripts + a status board.

Reads what tau2 writes while it runs (no extra LLM calls):
  * <sim_dir>/results.json                        completed conversations (checkpointed per sim)
  * <sim_dir>/artifacts/task_*/sim_*/llm_debug/   latest agent call of every RUNNING conversation
    (needs `tau2 run --verbose-logs`; each request holds the full history so far + the new reply)

Writes (refreshed every --interval seconds):
  <out>/LIVE_STATUS.md               progress, reward so far, running conversations, job-log tail
  <out>/running/<task>__<sim>.txt    conversation so far (turn by turn)
  <out>/done/<task>__trial<k>.txt    finished conversation, with reward + termination reason

  ./run.sh live --sim-dir external/tau2-bench/data/simulations/<save_to> --out data/live/<domain>/<run>
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from handoff.common import render_transcript, task_slug


def _short(x, n=500):
    x = "" if x is None else str(x)
    return x if len(x) <= n else x[:n] + " …[truncated]"


def render_openai(messages: list[dict], response: dict | None) -> str:
    """Agent-view request messages (OpenAI format) + newest response -> transcript."""
    lines = []
    for i, m in enumerate(messages):
        role = m.get("role")
        if role == "system":
            continue
        if role == "tool":
            lines.append(f"[{i:03d}] TOOL->AGENT: {_short(m.get('content'))}")
            continue
        who = {"assistant": "AGENT", "user": "USER"}.get(role, role.upper())
        if m.get("content"):
            c = m["content"] if isinstance(m["content"], str) else json.dumps(m["content"])
            lines.append(f"[{i:03d}] {who}: {c}")
        for tc in m.get("tool_calls") or []:
            f = tc.get("function", tc)
            lines.append(f"[{i:03d}] {who} CALLS {f.get('name')}({f.get('arguments')})")
    if response:
        k = len(messages)
        if response.get("content"):
            lines.append(f"[{k:03d}] AGENT: {response['content']}")
        for tc in response.get("tool_calls") or []:
            lines.append(f"[{k:03d}] AGENT CALLS {tc.get('name')}({json.dumps(tc.get('arguments'))})")
        lines.append(f"\n... live: last agent turn at {response.get('timestamp', '?')} "
                     f"({response.get('generation_time_seconds') or 0:.1f}s to generate)")
    return "\n".join(lines) + "\n"


def load_results(sim_dir: Path) -> dict | None:
    p = sim_dir / "results.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None  # mid-write; try again next tick


def tick(sim_dir: Path, out: Path, job_log: Path | None, started: float) -> bool:
    (out / "done").mkdir(parents=True, exist_ok=True)
    (out / "running").mkdir(parents=True, exist_ok=True)
    res = load_results(sim_dir) or {}
    sims = res.get("simulations") or []
    n_tasks = len(res.get("tasks") or [])
    n_trials = ((res.get("info") or {}).get("num_trials")) or 1
    total = n_tasks * n_trials
    done_ids = set()
    rows = []
    for s in sims:
        done_ids.add(s.get("id"))
        ri = s.get("reward_info") or {}
        name = f"{task_slug(s['task_id'])}__trial{s.get('trial', 0)}"
        f = out / "done" / f"{name}.txt"
        if not f.exists():
            hdr = (f"# task={s['task_id']} trial={s.get('trial')} reward={ri.get('reward')} "
                   f"end={s.get('termination_reason')} turns={len(s.get('messages') or [])}\n")
            f.write_text(render_transcript(s.get("messages") or [], hdr))
        rows.append((s["task_id"], s.get("trial"), ri.get("reward"), s.get("termination_reason"),
                     len(s.get("messages") or [])))

    running = []
    live_files = set()
    for d in sorted((sim_dir / "artifacts").glob("task_*/sim_*/llm_debug")):
        sim_id = d.parent.name[4:]
        if sim_id in done_ids:
            continue
        calls = sorted(d.glob("*_agent_response_*.json"))
        if not calls:
            continue
        try:
            call = json.loads(calls[-1].read_text())
        except Exception:
            continue
        msgs = call["request"].get("messages") or []
        task_id = d.parent.parent.name[5:]
        fname = f"{task_slug(task_id)}__{sim_id[:8]}.txt"
        live_files.add(fname)
        (out / "running" / fname).write_text(
            f"# RUNNING task={task_id} sim={sim_id}\n" + render_openai(msgs, call.get("response")))
        last = (call.get("response") or {})
        running.append((task_id, len(msgs) + 1, (last.get("content") or
                        ",".join(t.get("name", "") for t in last.get("tool_calls") or []))[:90].replace("\n", " ")))
    for f in (out / "running").glob("*.txt"):  # conversation finished -> drop its running view
        if f.name not in live_files:
            f.unlink()

    rewards = [r[2] for r in rows if r[2] is not None]
    el = time.time() - started
    md = [f"# Live generation status — {sim_dir.name}", "",
          f"_updated {datetime.now():%Y-%m-%d %H:%M:%S} · watcher uptime {el / 60:.0f} min_", "",
          f"**Progress: {len(sims)} / {total or '?'} conversations done** · running now: {len(running)} · "
          f"mean reward so far: {sum(rewards) / len(rewards):.3f}" if rewards else
          f"**Progress: {len(sims)} / {total or '?'} conversations done** · running now: {len(running)}", ""]
    if running:
        md += ["## Running (open `running/*.txt` to read them live)", "", "| task | messages so far | latest agent output |",
               "|---|---|---|"] + [f"| `{t}` | {n} | {c} |" for t, n, c in running] + [""]
    if rows:
        md += ["## Finished (transcripts in `done/`)", "", "| task | trial | reward | end | messages |",
               "|---|---|---|---|---|"] + [f"| `{t}` | {k} | {r} | {e} | {n} |" for t, k, r, e, n in rows] + [""]
    if job_log and job_log.exists():
        tail = [ln for ln in job_log.read_text(errors="ignore").splitlines()
                if ln.strip() and "isn't mapped" not in ln and "DEBUG" not in ln][-15:]
        md += ["## Job log (last lines)", "", "```", *tail, "```"]
    (out / "LIVE_STATUS.md").write_text("\n".join(md) + "\n")
    return bool(total) and len(sims) >= total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--job-log")
    ap.add_argument("--interval", type=int, default=20)
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    sim_dir, out = Path(a.sim_dir).resolve(), Path(a.out).resolve()
    started = time.time()
    while True:
        try:
            finished = tick(sim_dir, out, Path(a.job_log) if a.job_log else None, started)
        except Exception as e:  # never let the viewer kill anything
            print("live tick error:", e, flush=True)
            finished = False
        if a.once or finished:
            break
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
