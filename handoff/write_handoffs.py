"""Stage 2 inputs: the handoff Agent B receives under each ablation condition, one file per cut.

Conditions (docs/ABLATION_DESIGN.md §2):
  none       ""                                            no handoff (lower bound)
  full       None -> B gets the native prefix messages     upper bound, identical to what A saw
  dialogue   customer/agent text only, tool calls removed  deterministic
  note       free-form note written by A's own model       LLM
  struct     4-section note written by A's own model       LLM
  struct-C / struct-T / struct-P   `struct` with one section removed (Customer-stated / Tool-verified /
             Commitments) -> same note, only that section differs                      deterministic
In every condition except `full`, B also sees the customer's most recent message verbatim
(`latest_customer_message`); see handoff/agent_b.py.

  ./run.sh write_handoffs --writer qwen3.6-27b                 # notes for the cuts whose Agent A was this model
  ./run.sh write_handoffs --writer qwen3.6-27b --limit 5
  ./run.sh write_handoffs --all-writers --deterministic-only   # no LLM: none/full/dialogue only
  ./run.sh write_handoffs --writer qwen3.6-27b --llm-override local-qwen3-14b --limit 3   # local smoke test

Output: data/handoffs/<domain>/<run>/<policy>/<cut>.json (+ .txt for reading). Existing files are kept,
so a killed job resumes. Cut set = manifest rows with usable=True (any Agent-A outcome).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from handoff.common import CONFIGS, DATA, ROOT, load_yaml, write_json

HANDOFFS = DATA / "handoffs"
CONDITIONS = ["none", "full", "dialogue", "note", "struct", "struct-C", "struct-T", "struct-P"]
# Derived, deterministic conditions for the full-handoff validity study (added 2026-11-23, no LLM calls):
#   transcript    the whole prefix (dialogue + tool calls + tool results) rendered as text in the handoff:
#                 same information as `full`, delivered through the handoff channel instead of native messages
#   struct+tools  `struct` + the verbatim tool calls/results A made;  note+tools: same for `note`
EXTRA_CONDITIONS = ["transcript", "struct+tools", "note+tools"]
ALL_CONDITIONS = CONDITIONS + EXTRA_CONDITIONS
SECTIONS = [  # (json key, heading, condition that removes it)
    ("customer_stated", "Customer-stated", "struct-C"),
    ("tool_verified", "Tool-verified", "struct-T"),
    ("commitments", "Commitments and confirmations", "struct-P"),
    ("next_step", "Next step", None),
]
WORD_BUDGET = 300  # same budget for `note` and `struct`, so structure is compared at equal length
PROMPT_VERSION = 2  # v1 (2026-11-22, discarded): instruction only in the system prompt -> GLM-4.7-Flash continued
#                     the conversation in 57% of its notes; v2 repeats the instruction after the transcript

COMMON = """You are Agent A, the customer-service agent in the conversation below. You must stop NOW: a colleague
(Agent B) takes over this chat immediately, with the same customer, the same tools and the same policy.
Agent B will NOT see the conversation. B sees only your handoff and the customer's most recent message.
Do not call tools and do not reply to the customer: write the handoff only.

<policy>
{policy}
</policy>"""

NOTE_SYS = COMMON + """

Write the handoff note for Agent B as plain text, at most {budget} words."""

STRUCT_SYS = COMMON + """

Write the handoff for Agent B as JSON only, with exactly these keys:
{{"customer_stated": [...], "tool_verified": [...], "commitments": [...], "next_step": "..."}}
- customer_stated: what the customer has told you (who they are and their identifiers, what they want,
  conditions, preferences, claims, circumstances). One item per fact.
- tool_verified: what your tool calls have established (records, ids, statuses, amounts, eligibility).
- commitments: what you have told, offered or promised the customer, and what the customer has explicitly
  confirmed or agreed to.
- next_step: what Agent B should do next.
Use an empty list when a section has nothing. At most {budget} words in total."""


# --------------------------------------------------------------------------- rendering
def _text(m: dict) -> str:
    return str(m.get("content") or "").strip()


def render_for_writer(msgs: list[dict], tool_cap: int = 4000) -> str:
    """What A's model reads: the whole prefix, including tool calls and results."""
    lines = []
    for m in msgs:
        r = m.get("role")
        if r == "tool":
            who = "TOOL RESULT" + (" (customer's device)" if m.get("requestor") == "user" else "")
            c = _text(m)
            lines.append(f"{who}: {c[:tool_cap]}" + (" …[truncated]" if len(c) > tool_cap else ""))
            continue
        who = {"assistant": "AGENT A", "user": "CUSTOMER"}.get(r, r.upper())
        if _text(m):
            lines.append(f"{who}: {_text(m)}")
        for tc in m.get("tool_calls") or []:
            lines.append(f"{who} CALLS {tc['name']}({json.dumps(tc.get('arguments', {}))})")
    return "\n".join(lines)


def render_dialogue(msgs: list[dict]) -> str:
    """`dialogue` condition: only what was said between customer and agent; no tool calls or results."""
    out = []
    for m in msgs:
        if m.get("role") in ("user", "assistant") and _text(m):
            out.append(f"{'CUSTOMER' if m['role'] == 'user' else 'AGENT A'}: {_text(m)}")
    return "Transcript of the conversation so far (tool calls and results omitted):\n" + "\n".join(out)


FINAL_NOTE = """=== END OF CONVERSATION ===

Agent A, you are stopping here. Do NOT continue the conversation, do NOT reply to the customer and do NOT call
tools. Write your handoff note for Agent B now: plain text, at most {budget} words, addressed to Agent B."""

FINAL_STRUCT = """=== END OF CONVERSATION ===

Agent A, you are stopping here. Do NOT continue the conversation, do NOT reply to the customer and do NOT call
tools. Write your handoff for Agent B now: output only the JSON object with the keys customer_stated,
tool_verified, commitments and next_step."""


def writer_input(prefix: list[dict], final: str) -> str:
    return ("<conversation>\n" + render_for_writer(prefix) + "\n</conversation>\n\n"
            + final.format(budget=WORD_BUDGET))


REPLY_START = re.compile(r"(?i)^\s*(agent a\b|tool_calls\s*:|[a-z_]+\(\{|\{\s*\"(user_id|order_id|reservation_id|customer_id)\"|"
                         r"(thank you|thanks|great|perfect|got it|sure|i understand|i('ve| have) found|i'll|let me|"
                         r"i('m| am) (going|sorry)|no problem|absolutely|of course|hello|hi|hey)\b)")
NOTE_HINT = re.compile(r"(?i)\b(customer|user|caller|agent b|handoff|hand-off|next step)\b")


def check_note(txt: str) -> None:
    """Reject outputs that continue the conversation instead of writing a note (v1 failure mode)."""
    if REPLY_START.search(txt) or not NOTE_HINT.search(txt):
        raise ValueError(f"not a handoff note (looks like a reply/tool call): {txt[:100]!r}")


def render_tool_log(msgs: list[dict], tool_cap: int = 4000) -> str:
    """Every tool call Agent A made before the cut and its verbatim result (customer-device tools included)."""
    lines = []
    for m in msgs:
        if m.get("role") == "assistant":
            for tc in m.get("tool_calls") or []:
                lines.append(f"CALL {tc['name']}({json.dumps(tc.get('arguments', {}))})")
        elif m.get("role") == "tool":
            c = _text(m)
            who = "RESULT (customer's device)" if m.get("requestor") == "user" else "RESULT"
            lines.append(f"{who}: {c[:tool_cap]}" + (" …[truncated]" if len(c) > tool_cap else ""))
    return "\n".join(lines) or "(Agent A made no tool calls.)"


def derived_conditions(rec: dict, prefix: list[dict]) -> dict[str, str]:
    out = {"transcript": "Transcript of the conversation so far, including Agent A's tool calls and results:\n"
                         + render_for_writer(prefix)}
    log = "\n\n## Tool calls and results from Agent A (verbatim)\n" + render_tool_log(prefix)
    for base in ("struct", "note"):
        if rec["conditions"].get(base):
            out[f"{base}+tools"] = rec["conditions"][base] + log
    return out


def latest_customer_message(msgs: list[dict]) -> str:
    for m in reversed(msgs):
        if m.get("role") == "user" and _text(m):
            return _text(m)
    return ""


def render_struct(js: dict, drop: str | None = None) -> str:
    parts = []
    for key, head, cond in SECTIONS:
        if cond is not None and cond == drop:
            continue
        v = js.get(key)
        if key == "next_step":
            body = str(v or "(none)").strip()
        else:
            items = [str(x).strip() for x in (v or []) if str(x).strip()]
            body = "\n".join(f"- {x}" for x in items) or "- (none)"
        parts.append(f"## {head}\n{body}")
    return "\n\n".join(parts)


def parse_json(txt: str) -> dict:
    """First JSON object in the text that has one of the section keys (models add prose or a second object)."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", txt):
        try:
            js, _ = dec.raw_decode(txt[m.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(js, dict) and any(k in js for k, _, _ in SECTIONS):
            return js
    raise ValueError(f"no JSON object with the section keys in: {txt[:120]!r}")


def words(s: str | None) -> int:
    return len((s or "").split())


# --------------------------------------------------------------------------- llm
@lru_cache(maxsize=None)
def policy(domain: str) -> str:
    from tau2.registry import registry

    return registry.get_env_constructor(domain)().get_policy()


def _model(key: str) -> tuple[str, dict]:
    m = load_yaml(os.environ.get("MODELS_YAML", CONFIGS / "models.yaml"))["models"][key]
    args = json.loads(os.path.expandvars(json.dumps(m.get("args", {}))))
    args["temperature"] = 0.0
    return m["llm"], args


def _complete(llm: str, args: dict, system: str, user: str, want_json: bool) -> tuple[str, int]:
    import litellm

    last, txt = None, ""
    n = int(os.environ.get("HANDOFF_WRITER_ATTEMPTS", "3"))
    for attempt in range(n):
        kw = dict(args)
        if attempt:  # gpt-oss Harmony parse errors / empty or unparsable output: re-sample (attempts recorded)
            kw["temperature"] = 0.7
        try:
            txt = ""
            r = litellm.completion(model=llm, messages=[{"role": "system", "content": system},
                                                       {"role": "user", "content": user}], **kw)
            txt = (r.choices[0].message.content or "").strip()
            txt = re.sub(r"<think>.*?</think>", "", txt, flags=re.S).strip()  # models without a reasoning parser
            if not txt:
                raise ValueError("empty output")
            if want_json:
                parse_json(txt)
            else:
                check_note(txt)
            return txt, attempt + 1
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError(f"writer failed after {n} attempts: {str(last)[:300]} | last output: {txt[:600]!r}")


# --------------------------------------------------------------------------- per cut
def out_path(cut_file: str) -> Path:
    rel = Path(cut_file).resolve().relative_to((DATA / "truncated").resolve())
    return HANDOFFS / rel


def build(cut_file: str, writer: str | None, llm_override: str | None, deterministic_only: bool) -> dict:
    cut = json.loads((ROOT / cut_file).read_text())
    meta, prefix = cut["meta"], cut["prefix_messages"]
    rec = {
        "cut_id": meta["cut_id"], "domain": meta["domain"], "run_id": meta["run_id"], "policy": meta["policy"],
        "agent_a": meta["run_id"].split("__")[0], "writer_model": None, "writer_llm": None,
        "created": datetime.now().isoformat(timespec="seconds"),
        "latest_customer_message": latest_customer_message(prefix),
        "conditions": {"none": "", "full": None, "dialogue": render_dialogue(prefix)},
        "struct_json": None, "raw": {}, "attempts": {},
    }
    if not deterministic_only:
        key = llm_override or writer
        llm, args = _model(key)
        rec["writer_model"], rec["writer_llm"] = key, llm
        pol = policy(meta["domain"])
        note, a1 = _complete(llm, args, NOTE_SYS.format(policy=pol, budget=WORD_BUDGET),
                             writer_input(prefix, FINAL_NOTE), False)
        sraw, a2 = _complete(llm, args, STRUCT_SYS.format(policy=pol, budget=WORD_BUDGET),
                             writer_input(prefix, FINAL_STRUCT), True)
        rec["prompt_version"] = PROMPT_VERSION
        js = parse_json(sraw)
        rec["raw"] = {"note": note, "struct": sraw}
        rec["attempts"] = {"note": a1, "struct": a2}
        rec["struct_json"] = js
        rec["conditions"]["note"] = note
        rec["conditions"]["struct"] = render_struct(js)
        for _, _, cond in SECTIONS:
            if cond:
                rec["conditions"][cond] = render_struct(js, drop=cond)
    rec["conditions"].update(derived_conditions(rec, prefix))
    rec["words"] = {c: words(t) for c, t in rec["conditions"].items() if t is not None}
    return rec


def add_derived(cut_file: str) -> bool:
    """Add/refresh the derived conditions in an existing handoff file (no LLM). True if the file changed."""
    p = out_path(cut_file)
    if not p.exists():
        return False
    rec = json.loads(p.read_text())
    prefix = json.loads((ROOT / cut_file).read_text())["prefix_messages"]
    new = derived_conditions(rec, prefix)
    if all(rec["conditions"].get(k) == v for k, v in new.items()):
        return False
    rec["conditions"].update(new)
    rec["words"] = {c: words(t) for c, t in rec["conditions"].items() if t is not None}
    write_json(p, rec)
    p.with_suffix(".txt").write_text(to_txt(rec))
    return True


def to_txt(rec: dict) -> str:
    cut_txt = "data/truncated/" + rec["cut_id"].split("/", 1)[0] + "/" + rec["run_id"] + "/" + rec["policy"] + "/" \
        + rec["cut_id"].split("/")[-1] + ".txt"
    out = [f"cut {rec['cut_id']}   writer {rec['writer_model']}",
           f"\nFULL condition: B gets A's native messages, i.e. everything ABOVE the HANDOFF CUT line in\n  {cut_txt}\n"
           "  (the `transcript` condition at the end of this file is the same content rendered as text)",
           f"\nLATEST CUSTOMER MESSAGE (shown verbatim to B in every condition except full):\n"
           f"{rec['latest_customer_message']}"]
    for c in ALL_CONDITIONS:
        if c in rec["conditions"] and c != "full":
            out.append(f"\n{'=' * 20} {c} ({rec['words'].get(c, 0)} words) {'=' * 20}\n{rec['conditions'][c]}")
    return "\n".join(out) + "\n"


def summary() -> Path:
    """data/handoffs/SUMMARY.md: completeness and quality of every handoff file, per Agent-A / writer model."""
    import statistics as st
    from collections import Counter, defaultdict

    rows = {r["file"]: r for r in csv.DictReader(open(DATA / "manifest.csv")) if r["usable"] == "True"}
    by = defaultdict(lambda: {"cuts": 0, "complete": 0, "old_prompt": 0, "missing": 0, "note_check_fail": 0,
                              "retried": Counter(), "words": defaultdict(list), "empty_sections": Counter()})
    for f, r in rows.items():
        a = r["run_id"].split("__")[0]
        b = by[a]
        b["cuts"] += 1
        p = out_path(f)
        if not p.exists():
            b["missing"] += 1
            continue
        d = json.loads(p.read_text())
        if not all(c in d["conditions"] for c in CONDITIONS):
            b["missing"] += 1
            continue
        if d.get("prompt_version") != PROMPT_VERSION:
            b["old_prompt"] += 1
            continue
        b["complete"] += 1
        try:
            check_note(d["conditions"]["note"])
        except ValueError:
            b["note_check_fail"] += 1
        for k, v in d["attempts"].items():
            if v > 1:
                b["retried"][k] += 1
        for c, w in d["words"].items():
            b["words"][c].append(w)
        for key, _, _ in SECTIONS:
            if not d["struct_json"].get(key):
                b["empty_sections"][key] += 1
    L = [f"# Handoff files (prompt v{PROMPT_VERSION}) — {datetime.now():%Y-%m-%d %H:%M}", "",
         "| Agent A = writer | usable cuts | complete | missing | old prompt | note check fails | retried note/struct |"
         " note words p50 (p95) | struct words p50 (p95) | dialogue words p50 |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    def q(v, x):
        v = sorted(v)
        return v[min(len(v) - 1, int(x * len(v)))] if v else 0
    for a, b in sorted(by.items()):
        w = b["words"]
        L.append(f"| {a} | {b['cuts']} | {b['complete']} | {b['missing']} | {b['old_prompt']} | {b['note_check_fail']} |"
                 f" {b['retried']['note']}/{b['retried']['struct']} | {q(w['note'], .5)} ({q(w['note'], .95)}) |"
                 f" {q(w['struct'], .5)} ({q(w['struct'], .95)}) | {q(w['dialogue'], .5)} |")
    L += ["", "Empty struct sections (count of cuts):", ""]
    for a, b in sorted(by.items()):
        L.append(f"- {a}: " + ", ".join(f"{k} {b['empty_sections'][k]}" for k, _, _ in SECTIONS))
    out = HANDOFFS / "SUMMARY.md"
    out.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return out


CROSS = DATA / "crosswrite"


def crosswrite(writer: str, workers: int, limit: int | None) -> None:
    """Exp 2 writer study: `writer` writes note/struct for the SAME cuts (data/samples/crosswrite.csv, Agent A =
    qwen3.6-27b) with the same prompts. Stored as conditions note@<writer> / struct@<writer> in
    data/crosswrite/<writer>/<path>.json; resume.py merges them into the cut's handoff."""
    man = {r["cut_id"]: r for r in csv.DictReader(open(DATA / "manifest.csv"))}
    ids = [r["cut_id"] for r in csv.DictReader(open(DATA / "samples" / "crosswrite.csv"))]
    todo = []
    for i in ids:
        f = man[i]["file"]
        p = CROSS / writer / out_path(f).relative_to(HANDOFFS)
        if not p.exists():
            todo.append((f, p))
    todo = todo[: limit or None]
    print(f"crosswrite: {len(todo)} cuts, writer={writer}", flush=True)

    def one(item):
        f, p = item
        if out_path(f).exists() and json.loads(out_path(f).read_text()).get("writer_model") == writer:
            src = json.loads(out_path(f).read_text())  # the writer IS this cut's Agent A: reuse its own notes
            rec = {"note": src["conditions"]["note"], "struct": src["conditions"]["struct"]}
        else:
            r = build(f, writer, None, False)
            rec = {"note": r["conditions"]["note"], "struct": r["conditions"]["struct"]}
        conds = {f"note@{writer}": rec["note"], f"struct@{writer}": rec["struct"]}
        write_json(p, {"cut_id": man_id(f), "writer_model": writer, "prompt_version": PROMPT_VERSION,
                       "conditions": conds, "words": {c: words(t) for c, t in conds.items()}})
        return f

    with ThreadPoolExecutor(workers) as ex:
        for n, fut in enumerate(as_completed([ex.submit(one, it) for it in todo]), 1):
            try:
                fut.result()
            except Exception as e:  # noqa: BLE001
                print(f"  FAILED: {str(e)[:300]}", flush=True)
            if n % 25 == 0:
                print(f"  {n}/{len(todo)}", flush=True)


def man_id(cut_file: str) -> str:
    return json.loads((ROOT / cut_file).read_text())["meta"]["cut_id"]


def cuts_from_manifest(writer: str | None, domain: str | None) -> list[str]:
    rows = list(csv.DictReader(open(DATA / "manifest.csv")))
    return [r["file"] for r in rows if r["usable"] == "True"
            and (writer is None or r["run_id"].split("__")[0] == writer)
            and (domain is None or r["domain"] == domain)]


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--writer", help="Agent-A model key; writes notes for that model's cuts with that model")
    g.add_argument("--all-writers", action="store_true", help="every usable cut (needs --deterministic-only)")
    g.add_argument("--summary", action="store_true", help="only write data/handoffs/SUMMARY.md")
    g.add_argument("--add-derived", action="store_true",
                   help="add transcript / struct+tools / note+tools to every existing handoff file (no LLM)")
    ap.add_argument("--llm-override", help="write with this model key instead (local smoke tests only)")
    ap.add_argument("--crosswrite", action="store_true",
                    help="with --writer: write note/struct for the shared crosswrite sample (Exp 2 writer study)")
    ap.add_argument("--deterministic-only", action="store_true")
    ap.add_argument("--domain")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--force", action="store_true", help="rewrite existing files")
    a = ap.parse_args()
    if a.summary:
        summary()
        return
    if a.add_derived:
        files = cuts_from_manifest(None, a.domain)
        n = sum(add_derived(f) for f in files)
        print(f"add-derived: {n} of {len(files)} handoff files updated")
        for f in files:  # refresh the readable views
            p = out_path(f)
            if p.exists():
                p.with_suffix(".txt").write_text(to_txt(json.loads(p.read_text())))
        return
    if a.crosswrite:
        if not a.writer:
            ap.error("--crosswrite needs --writer")
        crosswrite(a.writer, a.workers, a.limit)
        return
    if a.all_writers and not a.deterministic_only:
        ap.error("--all-writers needs --deterministic-only (each A model writes its own notes)")

    todo = []
    for f in cuts_from_manifest(a.writer, a.domain):
        p = out_path(f)
        if p.exists() and not a.force:
            old = json.loads(p.read_text())
            if a.deterministic_only or (old.get("writer_model") and old.get("prompt_version") == PROMPT_VERSION):
                continue
        todo.append(f)
    todo = todo[: a.limit or None]
    print(f"write_handoffs: {len(todo)} cuts, writer={a.llm_override or a.writer or '-'}", flush=True)

    ok = fail = 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(build, f, a.writer, a.llm_override, a.deterministic_only): f for f in todo}
        for fut in as_completed(futs):
            f = futs[fut]
            try:
                rec = fut.result()
                p = out_path(f)
                write_json(p, rec)
                p.with_suffix(".txt").write_text(to_txt(rec))
                ok += 1
                if ok % 50 == 0 or ok <= 3:
                    print(f"  [{ok}/{len(todo)}] {rec['cut_id']} words={rec['words']}", flush=True)
            except Exception as e:  # noqa: BLE001
                fail += 1
                print(f"  FAILED {f}: {str(e)[:300]}", flush=True)
                with open(HANDOFFS / "_failures.jsonl", "a") as fh:
                    fh.write(json.dumps({"cut": f, "writer": a.llm_override or a.writer, "error": str(e)[:1200],
                                         "t": datetime.now().isoformat()}) + "\n")
    print(f"write_handoffs done: {ok} written, {fail} failed", flush=True)


if __name__ == "__main__":
    main()
