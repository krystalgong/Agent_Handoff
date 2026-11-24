"""Fact labels for handoff points: which task facts has the customer revealed before the cut, and
could Agent B recover each one from the database, or does it exist only in the dialogue?

Two LLM stages (fixed judge = the user-simulator model, temperature 0):
  1. extract  (once per task)  customer script -> atomic facts with a type and a db_recoverable flag
  2. label    (once per cut)   facts x prefix  -> revealed? established_by_tool? evidence turn
Identifier facts get a deterministic string-match cross-check (reported as agreement).

  ./run.sh facts extract --model gpt-oss-120b [--domain airline] [--limit 5]
  ./run.sh facts label   --model gpt-oss-120b [--domain airline] [--limit 20]
  ./run.sh facts repair                                 # no LLM: consistent labels across cut points + F-id/F-db/U
  ./run.sh facts table                                  # -> data/facts/cut_facts.csv (one row per cut)

Outputs: data/facts/tasks/<domain>/<task>.json, data/facts/cuts/<cut path>.json, data/facts/cut_facts.csv
"""

from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from handoff.common import CONFIGS, DATA, TRUNC, load_yaml, task_slug, write_json

FACTS = DATA / "facts"
TYPES = ["identity", "request", "constraint", "preference", "claim", "situation", "behavior"]
HANDOFF_TYPES = [t for t in TYPES if t != "behavior"]  # behavior = how the simulator acts, not information

EXTRACT_SYS = """You analyse the private script of a SIMULATED CUSTOMER in a customer-service benchmark.
Split the script into ATOMIC facts that a service agent would have to learn from (or about) this customer to
serve them. Return JSON only: {"facts": [{"id": "f1", "text": "...", "type": "...", "db_recoverable": true/false}]}

type is exactly one of:
- identity: who the customer is or which record they mean (name, user id, email, phone, zip, order/reservation/
  flight number, item names).
- request: what the customer wants done (cancel, exchange, refund, compensation, fix data...).
- constraint: hard conditions on an acceptable outcome ("only if refunded", "flight must stay as is",
  "won't change plan", "refund to the original payment method", "willing to refuel 2 GB").
- preference: soft wishes or ranked fallbacks ("prefers voucher if not possible", "wants the cheapest").
- claim: something the customer asserts about their account/booking that may be checked or may be false
  ("I am a Gold member", "I was told I don't need insurance").
- situation: context that matters for the policy or the fix (abroad in France, no wifi, missing a meeting,
  booked more than 24 hours ago).
- behavior: instructions about HOW to act in the conversation (be insistent, reveal little, swear, don't ask for
  transfer, ground answers on tool results). These are not information to hand off.

db_recoverable = true only if an agent could obtain the fact with the service's read tools once the customer is
identified (identifiers, account/booking attributes, and claims that can be verified against records). Requests,
constraints, preferences and most situations live only in the dialogue -> false.

Rules: one fact per item; <= 25 words each; keep concrete values (ids, amounts, dates); at most 15 facts;
do not invent facts not in the script."""

LABEL_SYS = """You are annotating a customer-service conversation that was STOPPED midway (the prefix below).
For every fact from the customer's private script, decide from the PREFIX ONLY:
- "revealed": true if the customer has already conveyed this fact (explicitly or unambiguously implied) in a
  USER message of the prefix. Identifiers count only if the user actually stated them.
- "established_by_tool": true if a TOOL result in the prefix shows the fact (or verifies/refutes a claim).
- "evidence": the [index] of the first message supporting either, or null.
Return JSON only: {"labels": [{"id": "f1", "revealed": bool, "established_by_tool": bool, "evidence": int|null}]}"""


# --------------------------------------------------------------------------- llm
def _llm(model_key: str):
    import litellm

    m = load_yaml(os.environ.get("MODELS_YAML", CONFIGS / "models.yaml"))["models"][model_key]
    args = json.loads(os.path.expandvars(json.dumps(m.get("args", {}))))
    args["temperature"] = 0.0

    def call(system: str, user: str) -> dict:
        last = None
        for attempt in range(3):
            try:
                kw = dict(args)
                if attempt:  # gpt-oss Harmony parse failures: re-sample (logged in the output)
                    kw["temperature"] = 0.7
                r = litellm.completion(model=m["llm"], messages=[{"role": "system", "content": system},
                                                               {"role": "user", "content": user}], **kw)
                txt = r.choices[0].message.content or ""
                js = re.search(r"\{.*\}", txt, re.S)
                out = json.loads(js.group(0))
                out["_attempts"] = attempt + 1
                return out
            except Exception as e:  # noqa: BLE001
                last = e
        raise RuntimeError(f"llm failed: {last}")

    return call, m["llm"]


# --------------------------------------------------------------------------- stage 1: extract
def script_text(task: dict) -> str:
    ins = (task.get("user_scenario") or {}).get("instructions") or {}
    if isinstance(ins, str):
        return ins
    parts = []
    for k in ("reason_for_call", "known_info", "unknown_info", "task_instructions"):
        if ins.get(k):
            parts.append(f"## {k}\n{ins[k]}")
    return "\n\n".join(parts)


def tasks_in_data(domain: str | None) -> dict[tuple[str, str], dict]:
    out = {}
    for f in glob.glob(str(DATA / "full" / "*" / "*" / "*.json")):
        if "/_" in f:
            continue
        d = json.load(open(f))
        dom = d["meta"]["domain"]
        if domain and dom != domain:
            continue
        out[(dom, d["task"]["id"])] = d["task"]
    return out


def extract(model: str, domain: str | None, limit: int | None, workers: int):
    call, llm = _llm(model)
    todo = [(k, t) for k, t in sorted(tasks_in_data(domain).items())
            if not (FACTS / "tasks" / k[0] / f"{task_slug(k[1])}.json").exists()][: limit or None]
    print(f"extract: {len(todo)} tasks to do with {llm}")

    def one(item):
        (dom, tid), task = item
        res = call(EXTRACT_SYS, script_text(task))
        facts = [f for f in res.get("facts", []) if f.get("type") in TYPES and f.get("text")]
        for i, f in enumerate(facts, 1):
            f["id"] = f"f{i}"
            f["db_recoverable"] = bool(f.get("db_recoverable"))
        write_json(FACTS / "tasks" / dom / f"{task_slug(tid)}.json",
                   {"domain": dom, "task_id": tid, "judge": llm, "attempts": res.get("_attempts"),
                    "script": script_text(task), "facts": facts})
        return dom, tid, len(facts)

    with ThreadPoolExecutor(workers) as ex:
        for fut in as_completed([ex.submit(one, it) for it in todo]):
            try:
                print("  ", *fut.result())
            except Exception as e:  # noqa: BLE001
                print("   FAILED", e)


# --------------------------------------------------------------------------- stage 2: label
def render_prefix(msgs: list[dict]) -> str:
    lines = []
    for i, m in enumerate(msgs):
        role = {"assistant": "AGENT", "user": "USER", "tool": "TOOL"}.get(m.get("role"), m.get("role"))
        if m.get("content"):
            c = str(m["content"])
            lines.append(f"[{i}] {role}: {c[:1500]}")
        for tc in m.get("tool_calls") or []:
            lines.append(f"[{i}] {role} CALLS {tc['name']}({json.dumps(tc.get('arguments'))[:300]})")
    return "\n".join(lines)


ID_RX = re.compile(r"[A-Za-z]+_[A-Za-z]+_\d{3,5}|#?W\d{6,8}|\b[A-Z0-9]{6}\b|[\w.+-]+@[\w-]+\.\w+|\b\d{3}-\d{3}-\d{4}\b")


def string_check(fact: dict, prefix: list[dict]) -> bool | None:
    """Deterministic check for identity facts that contain an id-like token; None if not applicable."""
    if fact["type"] != "identity":
        return None
    toks = ID_RX.findall(fact["text"])
    if not toks:
        return None
    user = " ".join(str(m.get("content") or "") for m in prefix if m.get("role") == "user").lower()
    return any(t.lower().lstrip("#") in user for t in toks)


def label(model: str, domain: str | None, limit: int | None, workers: int):
    call, llm = _llm(model)
    cuts = sorted(glob.glob(str(TRUNC / (domain or "*") / "*" / "*" / "*.json")))
    todo = []
    for c in cuts:
        rel = Path(c).relative_to(TRUNC)
        out = FACTS / "cuts" / rel
        if out.exists():
            continue
        todo.append((Path(c), out))
    todo = todo[: limit or None]
    print(f"label: {len(todo)} cuts to do with {llm}")

    def one(item):
        cpath, out = item
        cut = json.loads(cpath.read_text())
        meta = cut["meta"]
        tf = FACTS / "tasks" / meta["domain"] / f"{task_slug(meta['task_id'])}.json"
        if not tf.exists():
            return str(cpath), "no task facts"
        facts = json.loads(tf.read_text())["facts"]
        prefix = cut["prefix_messages"]
        user = ("FACTS:\n" + "\n".join(f'{f["id"]} ({f["type"]}): {f["text"]}' for f in facts)
                + "\n\nPREFIX:\n" + render_prefix(prefix))
        res = call(LABEL_SYS, user)
        lab = {x.get("id"): x for x in res.get("labels", [])}
        rows = []
        for f in facts:
            x = lab.get(f["id"], {})
            rows.append({**f, "revealed": bool(x.get("revealed")),
                         "established_by_tool": bool(x.get("established_by_tool")),
                         "evidence": x.get("evidence"), "string_check": string_check(f, prefix)})
        write_json(out, {"cut_id": meta["cut_id"], "judge": llm, "attempts": res.get("_attempts"), "facts": rows})
        return str(cpath.name), sum(r["revealed"] for r in rows)

    with ThreadPoolExecutor(workers) as ex:
        for fut in as_completed([ex.submit(one, it) for it in todo]):
            try:
                print("  ", *fut.result())
            except Exception as e:  # noqa: BLE001
                print("   FAILED", e)


# --------------------------------------------------------------------------- repair (no LLM)
SELF_ID = re.compile(r"(?i)\b(user ?id|e-?mail|name|zip|postal|phone|date of birth|dob|address|customer id)\b")
SALIENT = re.compile(r"[A-Za-z]+_[A-Za-z]+_\d{3,5}|#?W\d{6,8}|\b[A-Z0-9]{6}\b|[\w.+-]+@[\w-]+\.\w+|\b\d{3}-\d{3}-\d{4}\b"
                     r"|\$?\d[\d,]*(?:\.\d+)?|\b\d{4}-\d{2}-\d{2}\b|\b[A-Z]{3}\b")


def recov_class(f: dict) -> str:
    """F-id: identifies the customer (a lookup key B must get from the customer before any tool works);
    F-db: recoverable with read tools once the customer is identified; U: lives only in the dialogue."""
    if not f.get("db_recoverable"):
        return "U"
    return "F-id" if f["type"] == "identity" and SELF_ID.search(f["text"]) else "F-db"


def _norm(t: str) -> str:
    return t.lower().lstrip("#$").replace(",", "")


def f_verified(f: dict, tool_text: str) -> bool | None:
    """Mechanical check that an F fact's concrete values appear in some tool result of the conversation
    (A's reads, prefix + held-out continuation). None when the fact has no concrete value to look for."""
    toks = [t for t in SALIENT.findall(f["text"]) if not t.isalpha() or len(t) == 3]
    if not toks:
        return None
    return all(_norm(t) in tool_text for t in toks)


def repair():
    """Labels that cannot contradict each other across cut points of one conversation.

    The judge labelled every cut independently, so 11% of facts flip from revealed at an earlier cut to not
    revealed at a later one. Every positive label carries an evidence index (99% point to a message of the right
    role). We take e* = the earliest valid evidence over all cuts of the conversation (or, without valid
    evidence, the last index of the cut that said yes) and set revealed(c) = e* < len(prefix_c). Same for
    established_by_tool. Identity facts with an id token keep the deterministic string match. Writes the
    repaired fields into every data/facts/cuts/... file (originals kept) and recov_class into the task files."""
    import collections

    man = {r["cut_id"]: r for r in csv.DictReader(open(DATA / "manifest.csv"))}
    by_conv = collections.defaultdict(list)
    for f in sorted(glob.glob(str(FACTS / "cuts" / "*" / "*" / "*" / "*.json"))):
        d = json.load(open(f))
        by_conv[d["cut_id"].rsplit("__", 1)[0]].append((f, d))
    stats = collections.Counter()
    for conv, items in by_conv.items():
        lens, prefixes = {}, {}
        for f, d in items:
            cut = json.loads((TRUNC / Path(f).relative_to(FACTS / "cuts")).read_text())
            lens[f] = len(cut["prefix_messages"])
            prefixes[f] = cut["prefix_messages"] + (cut.get("heldout_continuation") or [])
        longest = max(prefixes, key=lambda k: len(prefixes[k]))
        full = prefixes[longest]
        tool_text = " ".join(_norm(str(m.get("content") or "")) for m in full if m.get("role") == "tool")
        tool_text = tool_text.replace(",", "")
        ids = [x["id"] for x in items[0][1]["facts"]]
        for fid in ids:
            e_rev = e_tool = None
            for f, d in items:
                x = next(y for y in d["facts"] if y["id"] == fid)
                pre = json.loads((TRUNC / Path(f).relative_to(FACTS / "cuts")).read_text())["prefix_messages"]
                ev = x.get("evidence")
                ok_ev = isinstance(ev, int) and 0 <= ev < len(pre)
                if x["revealed"]:
                    e = ev if ok_ev and pre[ev].get("role") == "user" else lens[f] - 1
                    e_rev = e if e_rev is None else min(e_rev, e)
                if x["established_by_tool"]:
                    e = ev if ok_ev and pre[ev].get("role") == "tool" else lens[f] - 1
                    e_tool = e if e_tool is None else min(e_tool, e)
            for f, d in items:
                x = next(y for y in d["facts"] if y["id"] == fid)
                rr = e_rev is not None and e_rev < lens[f]
                tr = e_tool is not None and e_tool < lens[f]
                stats["revealed_changed"] += rr != x["revealed"]
                stats["tool_changed"] += tr != x["established_by_tool"]
                stats["labels"] += 1
                x["revealed_repaired"] = rr
                x["tool_repaired"] = tr
                x["revealed_final"] = x["string_check"] if x.get("string_check") is not None else rr
                x["recov_class"] = recov_class(x)
                x["f_verified"] = f_verified(x, tool_text) if x["recov_class"] != "U" else None
        for f, d in items:
            d["repair"] = {"method": "earliest-evidence, monotone across cut points (facts.py:repair)"}
            write_json(Path(f), d)
    for f in glob.glob(str(FACTS / "tasks" / "*" / "*.json")):
        d = json.load(open(f))
        for x in d["facts"]:
            x["recov_class"] = recov_class(x)
        write_json(Path(f), d)
    # consistency check after repair
    viol = 0
    for conv, items in by_conv.items():
        order = sorted(items, key=lambda t: man.get(t[1]["cut_id"], {}).get("prefix_len") and int(man[t[1]["cut_id"]]["prefix_len"]) or 0)
        for fid in [x["id"] for x in order[0][1]["facts"]]:
            seq = [next(y for y in json.load(open(f))["facts"] if y["id"] == fid)["revealed_final"] for f, _ in order]
            viol += any(a and not b for a, b in zip(seq, seq[1:]))
    res = {**stats, "monotonicity_violations_after": viol}
    write_json(FACTS / "repair_report.json", res)
    print("repair:", res)


# --------------------------------------------------------------------------- table
def table():
    rows, agree, n_chk = [], 0, 0
    for f in sorted(glob.glob(str(FACTS / "cuts" / "*" / "*" / "*" / "*.json"))):
        d = json.load(open(f))
        F = [x for x in d["facts"] if x["type"] in HANDOFF_TYPES]
        for x in F:
            if x.get("string_check") is not None:
                n_chk += 1
                agree += x["string_check"] == x["revealed"]
            # final label: identity facts that carry an explicit id token are decided by exact string match
            # (the judge missed verbatim emails/ids; see agreement.json); everything else keeps the judge label
            if "revealed_final" not in x:  # unrepaired file: string match, else the judge
                x["revealed_final"] = x["string_check"] if x.get("string_check") is not None else x["revealed"]
        rev = [x for x in F if x["revealed_final"]]
        rows.append({
            "cut_id": d["cut_id"], "n_facts": len(F), "n_revealed": len(rev),
            "n_revealed_dialogue_only": sum(not x["db_recoverable"] for x in rev),
            "n_revealed_db_recoverable": sum(x["db_recoverable"] for x in rev),
            "n_revealed_U": sum(x.get("recov_class", recov_class(x)) == "U" for x in rev),
            "n_revealed_F_id": sum(x.get("recov_class", recov_class(x)) == "F-id" for x in rev),
            "n_revealed_F_db": sum(x.get("recov_class", recov_class(x)) == "F-db" for x in rev),
            "n_established_by_tool": sum(x.get("tool_repaired", x["established_by_tool"]) for x in F),
            **{f"revealed_{t}": sum(x["type"] == t for x in rev) for t in HANDOFF_TYPES},
            "revealed_claim_unverified": sum(x["type"] == "claim" and not x["established_by_tool"] for x in rev),
        })
    out = FACTS / "cut_facts.csv"
    if rows:
        with open(out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"{len(rows)} cuts -> {out}; identity string-check agreement {agree}/{n_chk}"
          f" ({100 * agree / max(1, n_chk):.1f}%)")
    write_json(FACTS / "agreement.json", {"identity_string_check_agree": agree, "n": n_chk,
                                          "note": "identity facts with id tokens use the string label as final"})
    # human audit sheets now come from handoff/annotate.py (job B); the old 72-row audit_sheet() is retired
    render()


def audit_sheet(n_per_type: int = 12, seed: int = 0):
    """Stratified random sample of (cut, fact) judge labels for HUMAN validation of the judge.
    Fill the `human_revealed` column (1/0) and run `facts audit-score`."""
    import random

    rng = random.Random(seed)
    pool = {t: [] for t in HANDOFF_TYPES}
    for f in sorted(glob.glob(str(FACTS / "cuts" / "*" / "*" / "*" / "*.json"))):
        d = json.load(open(f))
        cut_txt = str(Path(f).relative_to(FACTS / "cuts")).replace(".json", ".txt")
        for x in d["facts"]:
            if x["type"] in pool:
                pool[x["type"]].append({"cut_id": d["cut_id"], "transcript": f"data/truncated/{cut_txt}",
                                        "fact_id": x["id"], "type": x["type"], "fact": x["text"],
                                        "judge_revealed": int(x["revealed"]), "human_revealed": ""})
    rows = []
    for t, L in pool.items():
        rows += rng.sample(L, min(n_per_type, len(L)))
    rng.shuffle(rows)
    out = FACTS / "audit_sheet.csv"
    if out.exists():
        print(f"{out} exists (keeping human labels)")
        return
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"audit sheet: {len(rows)} rows -> {out} (label only the text ABOVE the HANDOFF CUT line)")


def audit_score():
    rows = [r for r in csv.DictReader(open(FACTS / "audit_sheet.csv")) if r["human_revealed"].strip() in ("0", "1")]
    if not rows:
        print("no human labels yet")
        return
    acc = sum(int(r["human_revealed"]) == int(r["judge_revealed"]) for r in rows) / len(rows)
    by = {}
    for r in rows:
        by.setdefault(r["type"], []).append(int(r["human_revealed"]) == int(r["judge_revealed"]))
    res = {"n": len(rows), "accuracy": round(acc, 3), "by_type": {k: round(sum(v) / len(v), 3) for k, v in by.items()}}
    write_json(FACTS / "audit_score.json", res)
    print(res)


def _yn(v) -> str:
    return "-" if v is None else ("yes" if v else "no")


def render():
    """Readable .txt next to every facts JSON (task facts and per-cut labels). Deterministic, no LLM."""
    n_t = n_c = 0
    for f in sorted(glob.glob(str(FACTS / "tasks" / "*" / "*.json"))):
        d = json.load(open(f))
        L = [f"# task facts: {d['domain']} task {d['task_id']}  (extracted by {d.get('judge')})", "",
             "## customer script (hidden from the agent)", d.get("script", ""), "",
             "## atomic facts", f"{'id':<4} {'type':<11} {'db_recoverable':<15} {'class':<5} fact"]
        L += [f"{x['id']:<4} {x['type']:<11} {_yn(x['db_recoverable']):<15} {x.get('recov_class', recov_class(x)):<5} {x['text']}"
              for x in d["facts"]]
        Path(f).with_suffix(".txt").write_text("\n".join(L) + "\n")
        n_t += 1
    for f in sorted(glob.glob(str(FACTS / "cuts" / "*" / "*" / "*" / "*.json"))):
        d = json.load(open(f))
        rel = Path(f).relative_to(FACTS / "cuts")
        tpath = TRUNC / rel
        prefix = json.loads(tpath.read_text())["prefix_messages"] if tpath.exists() else []
        L = [f"# fact labels: {d['cut_id']}  (judge {d.get('judge')})",
             f"# transcript: data/truncated/{rel.with_suffix('.txt')}",
             "# revealed = the customer said it BEFORE the cut; tool = Agent A learned it from a tool result;",
             "# db = Agent B could look it up again; id_match = exact id string in the customer's turns (identity facts);",
             "# final = id_match when present, else the REPAIRED revealed label (consistent across cut points; facts.py repair)",
             "# class = F-id (customer identifier) / F-db (recoverable by read tools) / U (dialogue only); ev = judge's evidence",
             "", f"{'id':<4} {'type':<11} {'judge':<6} {'id_match':<9} {'final':<6} {'tool':<5} {'class':<5} {'ev':<4} fact"]
        for x in d["facts"]:
            sc = x.get("string_check")
            fin = x.get("revealed_final", sc if sc is not None else x["revealed"])
            ev = "-" if x.get("evidence") is None else str(x["evidence"])
            L.append(f"{x['id']:<4} {x['type']:<11} {_yn(x['revealed']):<6} {_yn(sc):<9} {_yn(fin):<6} "
                     f"{_yn(x.get('tool_repaired', x['established_by_tool'])):<5} {x.get('recov_class', recov_class(x)):<5} "
                     f"{ev:<4} {x['text']}")
        L += ["", "## customer turns before the cut"]
        L += [f"[{i:03d}] {str(m.get('content') or '').strip()}" for i, m in enumerate(prefix)
              if m.get("role") == "user" and (m.get("content") or "").strip()]
        Path(f).with_suffix(".txt").write_text("\n".join(L) + "\n")
        n_c += 1
    print(f"render: {n_t} task .txt + {n_c} cut .txt written under {FACTS}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["extract", "label", "repair", "table", "render", "audit-score"])
    ap.add_argument("--model", default="gpt-oss-120b")
    ap.add_argument("--domain")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args()
    if a.stage == "extract":
        extract(a.model, a.domain, a.limit, a.workers)
    elif a.stage == "label":
        label(a.model, a.domain, a.limit, a.workers)
    elif a.stage == "audit-score":
        audit_score()
    elif a.stage == "repair":
        repair()
    elif a.stage == "render":
        render()
    else:
        table()


if __name__ == "__main__":
    main()
