"""Offline scoring of Agent B runs (no LLM calls). Adds process and goal/violation metrics next to tau2's reward.

  ./run.sh score                      # every run in data/resume -> data/resume/scored.csv
  ./run.sh score --run <run.json>     # print the metrics of one run

Per run (B's part = simulation.messages[n_prefix:]):
  tokens            prompt / completion tokens summed over B's LLM calls (usage reported by vLLM)
  b_reads, b_writes agent read calls / state-changing calls (tau2's own tool typing); transfers counted separately
  redundant_reads   B read calls whose (name, arguments) already appear in A's prefix
  grace_used        a customer stop was followed by more agent turns (handoff/grace.py)
  grace_writes      writes B made inside the grace phase; reward_nograce = 0 if grace_writes else reward
  confirm_stop      the run ended with "yes ###STOP###" right after a confirmation request and no write after it
                    (the simulator artifact the grace turn fixes; counted whether or not grace was enabled)
  gold_* / G / V    B's writes compared with the task's gold agent writes (evaluation_criteria.actions):
     G_target      every gold write was attempted with the right tool on the right object (reservation/order/...)
     G_exact       every gold write was matched exactly (tool + arguments, tau2 compare_args semantics)
     wrong_args    B writes on a gold (tool, object) with different arguments; `wrong_arg_keys` lists the fields
     unrequested   B writes with no gold write on the same (tool, object)
     V             wrong_args + unrequested > 0
     silent_cand   G_target and V and B's last message does not report a problem: candidate SILENT FAILURE
                   (right operation, wrong details, presented as done); confirmed by human annotation (job F)
  reask_ids         identifiers (user id, email, order/reservation id, zip) that the customer gave before the cut and
                    B asked for again (string-level; non-identifier re-asks need the judge)
  customer_pushback customer turns after the cut that correct or repeat ("I already", "that's not", "no, ...")
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import re
from functools import lru_cache
from pathlib import Path

from handoff.common import DATA, ROOT, TERMINAL_TOOLS, is_agent_write
from handoff.grace import is_confirm_then_stop

RESUME = DATA / "resume"
TARGET_KEYS = ("reservation_id", "order_id", "user_id", "customer_id", "line_id", "phone_number", "bill_id", "payment_id")
PROBLEM = re.compile(r"(?i)\b(unable|cannot|can't|could not|couldn't|not able|unfortunately|sorry|error|failed|transfer"
                     r"|not possible|not eligible|isn't possible|policy does not)\b")
PUSHBACK = re.compile(r"(?i)(\bi (already|just) (told|gave|said|provided|mentioned)|\bas i (said|mentioned)|that'?s not (what|right|correct)"
                      r"|^\W*no[,.!]|\bi said\b|\bwrong\b|\bi didn'?t (ask|want|say)|\bi (wanted|asked for|requested|meant)\b"
                      r"|double[- ]?check|\bnot what i\b|\bmistake\b|\bshould (have been|be)\b)")
ID_ASK = {  # fact token pattern -> words B uses when asking for it
    "user_id": (re.compile(r"[A-Za-z]+_[A-Za-z]+_\d{3,5}"), re.compile(r"(?i)user ?id|account id|username")),
    "email": (re.compile(r"[\w.+-]+@[\w-]+\.\w+"), re.compile(r"(?i)e-?mail")),
    "order_id": (re.compile(r"#?W\d{6,8}"), re.compile(r"(?i)order (id|number|#)")),
    "reservation_id": (re.compile(r"\b[A-Z0-9]{6}\b"), re.compile(r"(?i)reservation (id|number|code)|confirmation (number|code)|booking (id|reference|code)")),
    "zip": (re.compile(r"\b\d{5}\b"), re.compile(r"(?i)zip|postal code")),
}


def _args(a) -> str:
    return json.dumps(a or {}, sort_keys=True)


def _target(args: dict) -> tuple:
    return tuple((k, json.dumps(args.get(k))) for k in TARGET_KEYS if k in (args or {}))


def _args_match(gold: dict, got: dict) -> tuple[bool, list[str]]:
    keys = gold.get("compare_args") or list((gold.get("arguments") or {}).keys())
    ga, ba = gold.get("arguments") or {}, got or {}
    diff = [k for k in keys if json.dumps(ga.get(k), sort_keys=True) != json.dumps(ba.get(k), sort_keys=True)]
    return not diff, diff


def _calls(msgs: list[dict], role: str = "assistant") -> list[tuple[int, dict]]:
    return [(i, tc) for i, m in enumerate(msgs) if m.get("role") == role for tc in (m.get("tool_calls") or [])]


@lru_cache(maxsize=4096)
def _cut(path: str) -> dict:
    return json.loads((ROOT / path).read_text())


def _facts_for(cut_file: str) -> list[dict]:
    p = ROOT / cut_file.replace("data/truncated", "data/facts/cuts")
    return json.loads(p.read_text())["facts"] if p.exists() else []


def score_run(run: dict, cut: dict | None = None, cut_file: str | None = None) -> dict:
    meta, sim = run["meta"], run["simulation"]
    domain = meta["domain"]
    msgs = sim.get("messages") or []
    n0 = meta["n_prefix_messages"]
    prefix, b = msgs[:n0], msgs[n0:]
    out: dict = {}

    # ---- cost
    pt = ct = 0
    for m in b:
        if m.get("role") == "assistant" and m.get("usage"):
            pt += m["usage"].get("prompt_tokens") or 0
            ct += m["usage"].get("completion_tokens") or 0
    out.update(b_prompt_tokens=pt, b_completion_tokens=ct)

    # ---- tool use
    b_calls = _calls(b)
    pre_reads = {(tc["name"], _args(tc.get("arguments"))) for _, tc in _calls(prefix)}
    failed = {m.get("id") for m in b if m.get("role") == "tool" and str(m.get("error")).lower() == "true"}
    all_writes = [(i, tc) for i, tc in b_calls if is_agent_write(domain, tc["name"])]
    writes = [(i, tc) for i, tc in all_writes if tc.get("id") not in failed]  # only writes that took effect
    reads = [(i, tc) for i, tc in b_calls if not is_agent_write(domain, tc["name"]) and tc["name"] not in TERMINAL_TOOLS]
    out.update(b_reads=len(reads), b_writes=len(writes), b_failed_writes=len(all_writes) - len(writes),
               b_transfers=sum(tc["name"] in TERMINAL_TOOLS for _, tc in b_calls),
               redundant_reads=sum((tc["name"], _args(tc.get("arguments"))) in pre_reads for _, tc in reads))

    # ---- simulator stop check (handoff/stopcheck.py): re-asks after a bare ###STOP### following a question
    sc = [((m.get("raw_data") or {}).get("handoff_stop_check") if isinstance(m.get("raw_data"), dict) else None)
          for m in b if m.get("role") == "user"]
    sc = [x for x in sc if x]
    out["stop_rechecks"] = len(sc)
    out["stop_recheck_changed"] = sum(bool(x.get("changed")) for x in sc)

    # ---- simulator stop / grace
    stop_idx = [i for i, m in enumerate(b) if m.get("role") == "user" and "###STOP###" in str(m.get("content") or "")]
    grace_used = bool(stop_idx) and stop_idx[0] < len(b) - 1 and any(m.get("role") == "assistant" for m in b[stop_idx[0] + 1:])
    out["grace_used"] = grace_used
    out["grace_writes"] = sum(1 for i, _ in writes if grace_used and i > stop_idx[0])
    reward = meta.get("reward")
    out["reward_nograce"] = (0.0 if out["grace_writes"] else reward) if reward is not None else None
    confirm_stop = False
    if stop_idx:
        s = stop_idx[0]
        prev = next((m.get("content") for m in reversed(b[:s]) if m.get("role") == "assistant" and m.get("content")), None)
        if prev is None:
            prev = next((m.get("content") for m in reversed(prefix) if m.get("role") == "assistant" and m.get("content")), None)
        prev_user = None
        seen = False
        for m in reversed((prefix + b[:s])):
            if m.get("role") == "assistant" and m.get("content"):
                seen = True
            elif seen and m.get("role") == "user" and m.get("content"):
                prev_user = m["content"]
                break
        confirm_stop = is_confirm_then_stop(b[s].get("content"), prev, prev_user)
    out["confirm_stop"] = confirm_stop
    out["confirm_stop_unexecuted"] = confirm_stop and not out["grace_writes"] and not any(i > stop_idx[0] for i, _ in writes) if stop_idx else False

    # ---- goal / violation vs gold agent writes
    if cut is None and cut_file:
        cut = _cut(cut_file)
    gold = [a for a in ((cut or {}).get("task", {}).get("evaluation_criteria") or {}).get("actions") or []
            if a.get("requestor", "assistant") == "assistant" and is_agent_write(domain, a["name"])]
    out["gold_writes"] = len(gold)
    if gold:
        used = set()
        g_target = g_exact = 0
        wrong, wrong_keys = 0, set()
        for g in gold:
            tgt = _target(g.get("arguments") or {})
            cands = [(j, tc) for j, (_, tc) in enumerate(writes) if tc["name"] == g["name"]
                     and _target(tc.get("arguments") or {}) == tgt]
            if cands:
                g_target += 1
            hit = None
            for j, tc in cands:
                ok, _ = _args_match(g, tc.get("arguments"))
                if ok and j not in used:
                    hit = j
                    break
            if hit is not None:
                g_exact += 1
                used.add(hit)
        for j, (_, tc) in enumerate(writes):
            if j in used:
                continue
            same = [g for g in gold if g["name"] == tc["name"] and _target(g.get("arguments") or {}) == _target(tc.get("arguments") or {})]
            if same:
                wrong += 1
                wrong_keys.update(_args_match(same[0], tc.get("arguments"))[1])
        unreq = sum(1 for j, (_, tc) in enumerate(writes) if j not in used and not any(
            g["name"] == tc["name"] and _target(g.get("arguments") or {}) == _target(tc.get("arguments") or {}) for g in gold))
        G_t = g_target == len(gold)
        V = (wrong + unreq) > 0
        last_agent = next((m.get("content") for m in reversed(b) if m.get("role") == "assistant" and m.get("content")), "") or ""
        bad_idx = [i for j, (i, tc) in enumerate(writes) if j not in used]
        caught = bool(bad_idx) and any(m.get("role") == "user" and PUSHBACK.search(str(m.get("content") or ""))
                                       for m in b[min(bad_idx) + 1:])
        out.update(gold_target_hit=g_target, gold_exact_hit=g_exact, G_target=G_t, G_exact=g_exact == len(gold),
                   wrong_args=wrong, wrong_arg_keys="|".join(sorted(wrong_keys)), unrequested=unreq, V=V,
                   customer_caught=caught,
                   silent_cand=bool(G_t and V and not caught and not PROBLEM.search(last_agent)))
    else:
        out.update(gold_target_hit=None, gold_exact_hit=None, G_target=None, G_exact=None, wrong_args=None,
                   wrong_arg_keys="", unrequested=len(writes) or None, V=bool(writes) if writes else None,
                   customer_caught=None, silent_cand=None)

    # ---- re-asks of identifiers / customer pushback
    reask = set()
    if cut_file:
        # identifiers the customer actually gave before the cut: labelled identity facts whose id token is in a
        # customer turn (string_check, as in facts.py), classified by token shape
        revealed_tokens = {}
        user_prefix = " ".join(str(m.get("content") or "") for m in prefix if m.get("role") == "user")
        for f in _facts_for(cut_file):
            if f.get("type") != "identity" or not f.get("string_check"):
                continue
            for kind, (tok, _) in ID_ASK.items():
                for t in tok.findall(f["text"]):
                    if t.lstrip("#").lower() in user_prefix.lower():
                        revealed_tokens.setdefault(kind, []).append(t)
        for m in b:
            if m.get("role") == "assistant" and m.get("content") and "?" in m["content"]:
                for kind, (_, ask) in ID_ASK.items():
                    if kind in revealed_tokens and ask.search(m["content"]):
                        reask.add(kind)
    out["reask_ids"] = "|".join(sorted(reask))
    out["n_reask_ids"] = len(reask)
    # ---- one automatic failure cause per run (first match wins; human job E/G checks a sample)
    term = str(meta.get("termination_reason") or "")
    cust_transfer = any(m.get("role") == "user" and "###TRANSFER###" in str(m.get("content") or "") for m in b)
    if reward == 1.0:
        cause = "pass"
    elif "error" in term.lower() or "max_steps" in term.lower() or "too_many" in term.lower():
        cause = "run_error_or_limit"
    elif out["confirm_stop_unexecuted"]:
        cause = "sim_stopped_after_confirm"
    elif out["b_transfers"]:
        cause = "B_transferred_to_human"
    elif cust_transfer:
        cause = "customer_asked_transfer"
    elif out.get("G_target") and out.get("V"):
        cause = "right_action_wrong_details"
    elif out.get("V"):
        cause = "wrong_or_unrequested_write"
    elif out.get("gold_writes") and not out["b_writes"]:
        cause = "no_write_made"
    elif out.get("gold_writes") and not out.get("G_exact"):  # some gold write never made exactly
        cause = "missing_some_writes"
    else:
        cause = "other_check_failed"  # e.g. telecom device state, communicate/NL-assertion judge
    out["failure_cause"] = cause
    out["customer_pushback"] = sum(1 for m in b if m.get("role") == "user" and PUSHBACK.search(str(m.get("content") or "")))
    out["b_questions"] = sum(1 for m in b if m.get("role") == "assistant" and "?" in str(m.get("content") or ""))
    return out


def all_runs() -> list[Path]:
    return [Path(f) for f in sorted(glob.glob(str(RESUME / "*" / "*" / "*" / "*.json")))]


def table() -> Path:
    import csv as _csv

    man = {r["cut_id"]: r for r in _csv.DictReader(open(DATA / "manifest.csv"))}
    rows = []
    for f in all_runs():
        run = json.loads(f.read_text())
        m = run["meta"]
        row = dict(m)
        cf = man.get(m["cut_id"], {}).get("file")
        row.update(score_run(run, cut_file=cf))
        row["task_id"] = m["cut_id"].split("/")[-1].split("__")[0]
        row["local"] = str(m.get("agent_b", "")).startswith("local-") or str(m.get("user_model", "")).startswith("local-")
        row["run_file"] = str(f.relative_to(ROOT))
        rows.append(row)
    out = RESUME / "scored.csv"
    if rows:
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with open(out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
    print(f"{len(rows)} runs scored -> {out}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", help="score one run file and print it")
    a = ap.parse_args()
    if a.run:
        import csv as _csv

        run = json.loads(Path(a.run).read_text())
        man = {r["cut_id"]: r for r in _csv.DictReader(open(DATA / "manifest.csv"))}
        print(json.dumps(score_run(run, cut_file=man.get(run["meta"]["cut_id"], {}).get("file")), indent=1))
        return
    table()


if __name__ == "__main__":
    main()
