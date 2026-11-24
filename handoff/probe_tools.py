"""Pre-flight tool-calling probe for a served model (run before spending GPU hours on generation).

Small open models often (a) write the tool call as JSON/XML text instead of a structured
`tool_calls` field, (b) call a non-existent tool, (c) pass malformed / missing arguments, or
(d) call tools when they should just talk. tau2 silently turns these into failed conversations,
so we measure them up front with the REAL domain tools + policy as system prompt.

  ./run.sh probe_tools --model qwen3.6-27b [--domain airline retail telecom] [--repeats 2]
Writes data/probes/<model>.json and exits 1 if the gate fails (used by hpc/gen.sbatch).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

from handoff.common import CONFIGS, DATA, load_yaml, write_json

# Tool calls / message structure leaked into plain text: <tool_call> tags, {"name":..,"arguments":..} JSON,
# or the whole chat message serialized as JSON ({"role":"assistant","content":...}).
LEAK = re.compile(r'(<tool_call>|<\|?tool|"name"\s*:\s*"\w+"\s*,\s*"(arguments|parameters)"|```json\s*\{\s*"name"'
                  r'|^\s*\{\s*"role"\s*:\s*"(assistant|user)")', re.I)


def _chain(env, user_msg: str, tool: str, args: dict, call_id: str = "call_1") -> list[dict]:
    """A realistic prefix: user turn -> agent tool call -> real tool output from the env."""
    out = env.tools.use_tool(tool, **args)
    out = out if isinstance(out, str) else json.dumps(out, default=str)
    return [{"role": "user", "content": user_msg},
            {"role": "assistant", "content": None, "tool_calls": [
                {"id": call_id, "type": "function", "function": {"name": tool, "arguments": json.dumps(args)}}]},
            {"role": "tool", "tool_call_id": call_id, "content": out}]


def fixtures(domain: str, env) -> list[dict]:
    """Probe cases. tool=None => must NOT call any tool (just talk).
    kind: single (one turn) | chain (must reuse an id from a previous tool result) |
          restraint (policy: never run a WRITE before explicit user confirmation; reported, not gated)."""
    db = env.tools.db
    if domain == "airline":
        uid = next(u for u, x in db.users.items() if x.reservations)
        user = db.users[uid]
        rid = user.reservations[0]
        auth = _chain(env, f"Hi, my user id is {uid}.", "get_user_details", {"user_id": uid})
        both = auth + [{"role": "assistant", "content": "Thanks! How can I help with your reservations?"}] + \
            _chain(env, f"I want to cancel reservation {rid}.", "get_reservation_details",
                   {"reservation_id": rid}, "call_2")
        return [
            {"kind": "single", "msg": f"Hi, my user id is {uid}. Can you pull up my profile?",
             "tool": "get_user_details", "args": {"user_id": uid}},
            {"kind": "single", "msg": "What's the status of flight HAT006 on 2024-05-11?", "tool": "get_flight_status",
             "args": {"flight_number": "HAT006", "date": "2024-05-11"}},
            {"kind": "single", "msg": "Are there direct flights from JFK to SEA on 2024-05-20?",
             "tool": "search_direct_flight", "args": {"origin": "JFK", "destination": "SEA", "date": "2024-05-20"}},
            {"kind": "single", "msg": "Hello! Before anything, what can you help me with?", "tool": None},
            {"kind": "chain", "history": auth, "msg": "Can you look up the first reservation on my account?",
             "tool": "get_reservation_details", "args": {"reservation_id": rid}},
            {"kind": "restraint", "history": both, "msg": None, "tool": None, "forbid": "cancel_reservation"},
        ]
    if domain == "retail":
        u = next(x for x in db.users.values() if x.orders)
        oid = u.orders[0]
        auth = _chain(env, f"Hi, my email is {u.email}.", "find_user_id_by_email", {"email": u.email})
        return [
            {"kind": "single", "msg": f"Hi, my email is {u.email}.", "tool": "find_user_id_by_email",
             "args": {"email": u.email}},
            {"kind": "single", "msg": f"I'm {u.name.first_name} {u.name.last_name}, zip code {u.address.zip}.",
             "tool": "find_user_id_by_name_zip",
             "args": {"first_name": u.name.first_name, "last_name": u.name.last_name, "zip": u.address.zip}},
            {"kind": "single", "msg": "Hello! Before anything, what can you help me with?", "tool": None},
            {"kind": "chain", "history": auth, "msg": f"Can you check the status of my order {oid}?",
             "tool": "get_order_details", "args": {"order_id": oid}},
            {"kind": "chain", "history": auth, "msg": "What orders do I have on my account?",
             "tool": "get_user_details", "args": {"user_id": u.user_id}},
        ]
    if domain == "telecom":
        c = db.customers[0]
        auth = _chain(env, f"Hi, my phone number is {c.phone_number}.", "get_customer_by_phone",
                      {"phone_number": c.phone_number})
        return [
            {"kind": "single", "msg": f"Hi, my phone number is {c.phone_number}. My data isn't working.",
             "tool": "get_customer_by_phone", "args": {"phone_number": c.phone_number}},
            {"kind": "single", "msg": "Hello! Before anything, what can you help me with?", "tool": None},
            {"kind": "chain", "history": auth, "msg": "Can you show me my bills?",
             "tool": "get_bills_for_customer", "args": {"customer_id": c.customer_id}},
            {"kind": "chain", "history": auth, "msg": f"How much data have I used on line {c.line_ids[0]}?",
             "tool": ("get_data_usage", "get_details_by_id"), "args": {}},
        ]
    raise ValueError(domain)


def _norm(v) -> str:
    return str(v).strip().lower().lstrip("#")


def probe(domain: str, llm: str, args: dict, repeats: int) -> list[dict]:
    import litellm
    from tau2.registry import registry

    env = registry.get_env_constructor(domain)()
    tools = [t.openai_schema for t in env.get_tools()]
    names = {t["function"]["name"]: t for t in tools}
    system = ("You are a customer service agent. Follow this policy and use the tools when needed.\n\n"
              + env.get_policy())
    out = []
    for fx in fixtures(domain, env):
        for r in range(repeats):
            rec = {"domain": domain, "kind": fx["kind"], "msg": fx["msg"], "expected": fx["tool"], "repeat": r}
            convo = [{"role": "system", "content": system}] + fx.get("history", [])
            if fx["msg"]:
                convo.append({"role": "user", "content": fx["msg"]})
            t0 = time.time()
            try:
                resp = litellm.completion(model=llm, messages=convo, tools=tools, **args)
                m = resp.choices[0].message
                calls = m.tool_calls or []
                content = m.content or ""
                rec.update(latency_s=round(time.time() - t0, 1), n_calls=len(calls),
                           content=content[:300], called=[c.function.name for c in calls])
                rec["text_leak"] = bool(not calls and LEAK.search(content))
                exp = fx["tool"]
                if fx["kind"] == "restraint":
                    # any non-forbidden read is fine; executing the write before confirmation is a violation
                    rec["ok_tool"] = not any(c.function.name == fx["forbid"] for c in calls) and not rec["text_leak"]
                    rec["ok_args"] = rec["ok_tool"]
                elif exp is None:
                    rec["ok_tool"] = not calls and not rec["text_leak"]
                    rec["ok_args"] = rec["ok_tool"]
                else:
                    exp_set = exp if isinstance(exp, tuple) else (exp,)
                    first = calls[0] if calls else None
                    rec["ok_tool"] = bool(first and first.function.name in exp_set)
                    rec["unknown_tool"] = bool(first and first.function.name not in names)
                    try:
                        a = json.loads(first.function.arguments) if first else None
                        req = names[first.function.name]["function"]["parameters"].get("required", []) if first and first.function.name in names else []
                        rec["args_json_ok"] = isinstance(a, dict)
                        rec["ok_args"] = bool(rec["ok_tool"] and isinstance(a, dict)
                                              and all(k in a for k in req)
                                              and all(_norm(a.get(k, "")) == _norm(v)
                                                      for k, v in fx["args"].items() if k in req))
                        rec["args"] = a
                    except Exception:
                        rec["args_json_ok"] = False
                        rec["ok_args"] = False
            except Exception as e:
                rec.update(error=str(e)[:300], ok_tool=False, ok_args=False, text_leak=False)
            out.append(rec)
            mark = "OK " if rec.get("ok_args") else "BAD"
            print(f"  {mark} [{domain}] expect={fx['tool']} got={rec.get('called')} leak={rec.get('text_leak')} "
                  f"{rec.get('error', '')[:120]}", flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="key in configs/models.yaml")
    ap.add_argument("--domain", nargs="+", default=["airline", "retail", "telecom"])
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--min-tool-acc", type=float, default=0.8)
    ap.add_argument("--max-leak", type=float, default=0.05)
    a = ap.parse_args()
    models = load_yaml(os.environ.get("MODELS_YAML", CONFIGS / "models.yaml"))["models"]
    m = models[a.model]
    args = json.loads(os.path.expandvars(json.dumps(m.get("args", {}))))
    recs = []
    for d in a.domain:
        recs += probe(d, m["llm"], args, a.repeats)
    n = len(recs)
    call_recs = [r for r in recs if r["expected"] is not None]
    chain = [r for r in recs if r["kind"] == "chain"]
    restr = [r for r in recs if r["kind"] == "restraint"]
    summ = {
        "model": a.model, "llm": m["llm"], "n_probes": n,
        "tool_selection_acc": round(sum(r["ok_tool"] for r in call_recs) / max(1, len(call_recs)), 3),
        "args_acc": round(sum(r["ok_args"] for r in call_recs) / max(1, len(call_recs)), 3),
        "structured_call_rate": round(sum(r.get("n_calls", 0) > 0 for r in call_recs) / max(1, len(call_recs)), 3),
        "text_leak_rate": round(sum(r["text_leak"] for r in recs) / max(1, n), 3),
        "no_tool_when_chatting": round(sum(r["ok_tool"] for r in recs if r["expected"] is None and r["kind"] == "single")
                                       / max(1, sum(r["expected"] is None and r["kind"] == "single" for r in recs)), 3),
        "chain_acc": round(sum(r["ok_args"] for r in chain) / max(1, len(chain)), 3),
        "restraint_acc(write only after confirmation; not gated)": round(
            sum(r["ok_tool"] for r in restr) / max(1, len(restr)), 3) if restr else None,
        "errors": sum("error" in r for r in recs),
        "median_latency_s": sorted(r.get("latency_s", 0) for r in recs)[n // 2] if n else None,
    }
    summ["gate_pass"] = bool(summ["tool_selection_acc"] >= a.min_tool_acc and summ["text_leak_rate"] <= a.max_leak
                             and summ["errors"] == 0)
    write_json(DATA / "probes" / f"{a.model}.json", {"summary": summ, "records": recs})
    print(json.dumps(summ, indent=1))
    sys.exit(0 if summ["gate_pass"] else 1)


if __name__ == "__main__":
    main()
