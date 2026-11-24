"""Split raw tau2 results into one self-contained file per full conversation.

  data/full/<domain>/<agent>__user-<user>/<task>__trial<k>.json   (meta + task + messages)
  data/full/<domain>/<agent>__user-<user>/<task>__trial<k>.txt    (readable transcript)
  data/full/<domain>/<agent>__user-<user>/index.csv

Each file carries scenario labels so downstream analysis can slice by situation.
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from handoff.common import FULL, RAW, agent_writes_in, is_agent_write, render_transcript, task_slug, write_json

AIRLINE_SHORT = {
    "book_reservation": "book", "cancel_reservation": "cancel", "send_certificate": "compensate",
    "update_reservation_baggages": "baggage", "update_reservation_flights": "change_flight",
    "update_reservation_passengers": "passengers",
}
RETAIL_SHORT = {
    "cancel_pending_order": "cancel", "exchange_delivered_order_items": "exchange",
    "modify_pending_order_address": "order_address", "modify_pending_order_items": "modify_items",
    "modify_pending_order_payment": "payment", "modify_user_address": "user_address",
    "return_delivered_order_items": "return",
}


def scenario_labels(domain: str, task: dict) -> dict:
    """Situation labels derived only from the task spec (independent of the agent's behaviour)."""
    gold = [a["name"] for a in (task.get("evaluation_criteria") or {}).get("actions") or []]
    gold_agent_writes = [g for g in gold if is_agent_write(domain, g)]
    lab = {
        "n_gold_actions": len(gold),
        "n_gold_agent_writes": len(gold_agent_writes),
        "reward_basis": (task.get("evaluation_criteria") or {}).get("reward_basis"),
    }
    if domain == "telecom":
        m = re.match(r"\[(\w+)\](.*?)(\[PERSONA:(\w+)\])?$", task["id"])
        lab["scenario"] = m.group(1) if m else "unknown"
        lab["n_faults"] = len(m.group(2).split("|")) if m and m.group(2) else 0
        lab["persona"] = m.group(4) if m and m.group(4) else "None"
    else:
        short = AIRLINE_SHORT if domain == "airline" else RETAIL_SHORT
        kinds = sorted({short.get(g, g) for g in gold_agent_writes})
        lab["scenario"] = "+".join(kinds) if kinds else "no_write(refuse/info/transfer)"
        lab["multi_write"] = len(gold_agent_writes) > 1
    return lab


def clean_message(m: dict) -> dict:
    m = dict(m)
    m.pop("raw_data", None)  # full provider response; large and not needed downstream
    return m


def organize_file(raw_path: Path) -> list[dict]:
    from tau2.data_model.simulation import Results

    domain = raw_path.parent.name
    rid = raw_path.stem
    res = Results.load(raw_path)
    tasks = {t.id: t.model_dump(mode="json") for t in res.tasks}
    outdir = FULL / domain / rid
    rows = []
    for sim in res.simulations:
        s = sim.model_dump(mode="json")
        task = tasks[s["task_id"]]
        msgs = [clean_message(m) for m in s["messages"]]
        ri = s.get("reward_info") or {}
        name = f"{task_slug(s['task_id'])}__trial{s['trial']}"
        meta = {
            "conversation_id": f"{domain}/{rid}/{name}",
            "domain": domain, "run_id": rid,
            "agent_llm": res.info.agent_info.llm, "user_llm": res.info.user_info.llm,
            "task_id": s["task_id"], "trial": s["trial"], "seed": s.get("seed"),
            "termination_reason": s.get("termination_reason"),
            "reward": ri.get("reward"),
            "db_match": (ri.get("db_check") or {}).get("db_match"),
            "n_messages": len(msgs),
            "agent_writes_executed": agent_writes_in(domain, msgs),
            "agent_cost": s.get("agent_cost"), "user_cost": s.get("user_cost"),
            "duration_s": s.get("duration"),
            **scenario_labels(domain, task),
        }
        out = {"meta": meta, "task": task, "reward_info": ri, "messages": msgs,
               "simulation_id": s.get("id"), "tau2_info": res.info.model_dump(mode="json")}
        write_json(outdir / f"{name}.json", out)
        hdr = (f"# {meta['conversation_id']}\n# agent={meta['agent_llm']} user={meta['user_llm']}\n"
               f"# scenario={meta['scenario']} reward={meta['reward']} end={meta['termination_reason']}\n")
        (outdir / f"{name}.txt").write_text(render_transcript(msgs, hdr))
        rows.append({k: meta[k] for k in ("conversation_id", "task_id", "trial", "scenario", "reward",
                                          "termination_reason", "n_messages", "n_gold_agent_writes")})
    if rows:
        with open(outdir / "index.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"{raw_path} -> {outdir} ({len(rows)} conversations)")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", nargs="*", help="raw result files (default: all of data/raw)")
    a = ap.parse_args()
    paths = [Path(p).resolve() for p in a.raw] or sorted(p for p in RAW.glob("*/*.json") if not p.name.endswith(".provenance.json"))
    for p in paths:
        organize_file(p)


if __name__ == "__main__":
    main()
