"""Fact-level ablations of the realistic handoffs: remove ONE dialogue-only (U) fact, ONE database-recoverable (F)
fact, or a matched-length placebo from A's own `note` and `struct`; and put back a U fact a note dropped.

  ./run.sh ablate_facts --editor gpt-oss-120b [--sample u_candidates] [--limit 5]
  ./run.sh ablate_facts --summary

Conditions written to data/ablations/<same path as data/handoffs>.json (merged into the handoff by resume.py):
  note-U / struct-U        one revealed U constraint or preference that IS in the handoff, removed
  note-F / struct-F        one revealed or tool-established F-db fact that IS in the handoff, removed
                           (F-id, the customer's identifiers, are kept: removing them only forces a re-ask)
  note-placebo / struct-placebo  placebo: remove a sentence/item that carries none of the labelled facts, of similar length
  note+U                   the note DROPPED a revealed U constraint/preference: append it back (deterministic)
Targets are chosen deterministically (constraint before preference; first in task order) so every B model sees
the same edits. The same U and F target is used for note and struct of a cut.

Every LLM edit is verified, else rejected (re-sampled up to 3 times, then the condition is not built):
  (1) the judge says the target fact is no longer conveyed;
  (2) every other labelled fact the original handoff conveyed is still conveyed;
  (3) the edit only deletes: <= 5 words added, removed words <= max(40, 3 x the fact's length).
`struct` edits are done on struct_json items (drop items that only carry the target; rewrite an item that carries
the target and something else), then rendered with the same renderer as `struct`.
Hypotheses (pre-registered in docs/STAGE2_PLAN.md): H1 note-U raises violations vs note-placebo; H2 note-F raises reads,
not violations; H3 real notes drop U more often than F (fact_survival).
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from handoff.common import DATA, ROOT, write_json
from handoff.facts import HANDOFF_TYPES, _llm
from handoff.write_handoffs import HANDOFFS, SECTIONS, render_struct, words

ABL = DATA / "ablations"

PRESENT_SYS = """You check a handoff note written by one customer-service agent for a colleague.
For every numbered fact, decide whether the HANDOFF states it, or implies it unambiguously, so that the colleague
would know it. Paraphrases count; a weaker or vaguer version does not. Return JSON only: {"present": {"f1": true, ...}}"""

EDIT_SYS = """You edit a handoff note. Delete every statement that conveys the TARGET FACT, including paraphrases and
hints, and change NOTHING else: keep every other sentence word for word, keep the formatting. If a sentence also
carries other information, rewrite only that sentence minimally so that the other information stays and the
target fact is gone. Return the edited note only."""

PLACEBO_SYS = """You edit a handoff note. Delete ONE sentence or bullet that conveys NONE of the listed facts (for
example a generic reminder, a policy remark or a pleasantry), of roughly {n} words, and change nothing else.
Return JSON only: {{"removed": "<the exact sentence you deleted>", "note": "<the edited note>"}}.
If no such sentence exists, return {{"removed": null, "note": null}}."""

ITEM_SYS = """For each numbered handoff ITEM, list the ids of the FACTS it conveys (stated or unambiguously implied).
Return JSON only: {"items": {"0": ["f1"], "1": [], ...}}"""


# --------------------------------------------------------------------------- helpers
def _files(cut_file: str) -> tuple[Path, Path, Path]:
    rel = Path(cut_file).relative_to("data/truncated")
    return ROOT / cut_file, HANDOFFS / rel, ABL / rel


def _facts(cut_file: str) -> list[dict]:
    p = ROOT / cut_file.replace("data/truncated", "data/facts/cuts")
    return [f for f in json.loads(p.read_text())["facts"] if f["type"] in HANDOFF_TYPES]


def _known(f: dict) -> bool:
    return bool(f.get("revealed_final", f.get("revealed")) or f.get("tool_repaired", f.get("established_by_tool")))


def edit_ok(before: str, after: str, fact: str) -> tuple[bool, str]:
    a, b = before.split(), after.split()
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    removed = sum(i2 - i1 for op, i1, i2, _, _ in sm.get_opcodes() if op in ("delete", "replace"))
    added = sum(j2 - j1 for op, _, _, j1, j2 in sm.get_opcodes() if op in ("insert", "replace"))
    lim = max(40, 3 * len(fact.split()))
    if added > 5:
        return False, f"added {added} words"
    if removed == 0:
        return False, "nothing removed"
    if removed > lim:
        return False, f"removed {removed} > {lim} words"
    return True, f"removed {removed}, added {added}"


def present(call, text: str, facts: list[dict]) -> dict[str, bool]:
    if not facts:
        return {}
    res = call(PRESENT_SYS, "HANDOFF:\n" + text + "\n\nFACTS:\n" + "\n".join(f"{f['id']}: {f['text']}" for f in facts))
    return {k: bool(v) for k, v in (res.get("present") or {}).items()}


def choose_targets(facts: list[dict], pres_note: dict, pres_struct: dict) -> dict:
    """Deterministic targets, present in BOTH note and struct when possible (same target for both formats)."""
    def ok(f, d):
        return d.get(f["id"], False)
    known = [f for f in facts if _known(f)]
    u = [f for f in known if f.get("recov_class") == "U" and f["type"] in ("constraint", "preference")]
    u.sort(key=lambda f: (f["type"] != "constraint", int(f["id"][1:])))
    fdb = [f for f in known if f.get("recov_class") == "F-db"]
    fdb.sort(key=lambda f: int(f["id"][1:]))
    pick = lambda L: next((f for f in L if ok(f, pres_note) and ok(f, pres_struct)), None) or \
        next((f for f in L if ok(f, pres_note) or ok(f, pres_struct)), None)
    dropped_u = [f for f in u if f.get("revealed_final") and not ok(f, pres_note)]
    return {"U": pick(u), "F": pick(fdb), "U_dropped_by_note": dropped_u[0] if dropped_u else None}


# --------------------------------------------------------------------------- edits
def remove_from_note(call, note: str, target: dict, others: list[dict], pres: dict, tries: int = 3):
    keep = [f for f in others if pres.get(f["id"]) and f["id"] != target["id"]]
    last = ""
    for t in range(tries):
        new = call(EDIT_SYS, f"TARGET FACT: {target['text']}\n\nNOTE:\n{note}", raw=True, temperature=0.0 if t == 0 else 0.7)
        ok, why = edit_ok(note, new, target["text"])
        if not ok:
            last = why
            continue
        chk = present(call, new, [target] + keep)
        if chk.get(target["id"]):
            last = "target still conveyed"
            continue
        lost = [f["id"] for f in keep if not chk.get(f["id"], False)]
        if lost:
            last = f"collateral loss {lost}"
            continue
        return new, {"attempts": t + 1, "check": why}
    return None, {"attempts": tries, "rejected": last}


def placebo_note(call, note: str, facts: list[dict], pres: dict, n_words: int, tries: int = 3):
    keep = [f for f in facts if pres.get(f["id"])]
    last = ""
    for t in range(tries):
        res = call(PLACEBO_SYS.format(n=n_words), "FACTS:\n" + "\n".join(f"- {f['text']}" for f in keep)
                   + f"\n\nNOTE:\n{note}", temperature=0.0 if t == 0 else 0.7)
        new = res.get("note")
        if not new:
            return None, {"attempts": t + 1, "rejected": "no fact-free sentence"}
        ok, why = edit_ok(note, new, res.get("removed") or "x " * n_words)
        if not ok:
            last = why
            continue
        chk = present(call, new, keep)
        lost = [f["id"] for f in keep if not chk.get(f["id"], False)]
        if lost:
            last = f"collateral loss {lost}"
            continue
        return new, {"attempts": t + 1, "check": why, "removed": res.get("removed")}
    return None, {"attempts": tries, "rejected": last}


def struct_items(js: dict) -> list[tuple[str, int, str]]:
    out = []
    for key, _, cond in SECTIONS:
        if key == "next_step":
            continue
        for i, x in enumerate(js.get(key) or []):
            out.append((key, i, str(x)))
    return out


def remove_from_struct(call, js: dict, target: dict | None, facts: list[dict], placebo_words: int | None = None):
    items = struct_items(js)
    if not items:
        return None, {"rejected": "empty struct"}
    res = call(ITEM_SYS, "FACTS:\n" + "\n".join(f"{f['id']}: {f['text']}" for f in facts)
               + "\n\nITEMS:\n" + "\n".join(f"{n}: {t}" for n, (_, _, t) in enumerate(items)))
    m = {int(k): set(v or []) for k, v in (res.get("items") or {}).items() if str(k).isdigit()}
    new = json.loads(json.dumps(js))
    drop, rewrite = set(), []
    if target is None:  # placebo: the fact-free item closest in length
        free = [n for n in range(len(items)) if not m.get(n)]
        if not free:
            return None, {"rejected": "no fact-free item"}
        n = min(free, key=lambda n: abs(len(items[n][2].split()) - (placebo_words or 10)))
        drop.add(n)
    else:
        hits = [n for n, ids in m.items() if target["id"] in ids]
        if not hits:
            return None, {"rejected": "target not found in any item"}
        for n in hits:
            if m[n] == {target["id"]}:
                drop.add(n)  # the item carries only the target
            else:
                rewrite.append(n)  # the item also carries other facts: rewrite it minimally
    for n in rewrite:
        key, i, text = items[n]
        r = call(EDIT_SYS, f"TARGET FACT: {target['text']}\n\nNOTE:\n{text}", raw=True)
        new[key][i] = r.strip() or None
    for n in drop:
        key, i, _ = items[n]
        new[key][i] = None
    for key, _, _ in SECTIONS:
        if isinstance(new.get(key), list):
            new[key] = [x for x in new[key] if x not in (None, "")]
    return new, {"dropped_items": sorted(drop), "rewritten_items": sorted(rewrite)}


# --------------------------------------------------------------------------- per cut
def build(cut_file: str, call) -> dict | None:
    _, hpath, apath = _files(cut_file)
    h = json.loads(hpath.read_text())
    facts = _facts(cut_file)
    known = [f for f in facts if _known(f)]
    note, js = h["conditions"].get("note") or "", h.get("struct_json") or {}
    struct = h["conditions"].get("struct") or ""
    pn, ps = present(call, note, known), present(call, struct, known)
    tg = choose_targets(facts, pn, ps)
    conds, meta = {}, {"_presence": {"note": pn, "struct": ps}}
    for cls in ("U", "F"):
        f = tg[cls]
        if f is None:
            continue
        info = {"target": f["id"], "text": f["text"], "type": f["type"], "class": f.get("recov_class")}
        if pn.get(f["id"]):
            new, m = remove_from_note(call, note, f, known, pn)
            meta[f"note-{cls}"] = {**info, **m}
            if new:
                conds[f"note-{cls}"] = new
        if ps.get(f["id"]):
            nj, m = remove_from_struct(call, js, f, known)
            if nj is not None:
                txt = render_struct(nj)
                chk = present(call, txt, [f])
                if chk.get(f["id"]):
                    m["rejected"] = "target still conveyed"
                else:
                    conds[f"struct-{cls}"] = txt
            meta[f"struct-{cls}"] = {**info, **m}
    # placebos, matched to the U target's length when there is one
    n = len((tg["U"] or tg["F"] or {"text": "x " * 10})["text"].split())
    new, m = placebo_note(call, note, known, pn, n)
    meta["note-placebo"] = m
    if new:
        conds["note-placebo"] = new
    nj, m = remove_from_struct(call, js, None, known, placebo_words=n)
    meta["struct-placebo"] = m
    if nj is not None:
        conds["struct-placebo"] = render_struct(nj)
    d = tg["U_dropped_by_note"]
    if d is not None:
        conds["note+U"] = note.rstrip() + f"\n\nAdditional detail the customer stated: {d['text']}"
        meta["note+U"] = {"target": d["id"], "text": d["text"], "type": d["type"], "class": "U", "added": True}
    rec = {"cut_id": h["cut_id"], "conditions": conds, "words": {c: words(t) for c, t in conds.items()},
           "meta": meta}
    write_json(apath, rec)
    return rec


def summary() -> None:
    import glob
    from collections import Counter

    built, tried, rej = Counter(), Counter(), Counter()
    for f in glob.glob(str(ABL / "*" / "*" / "*" / "*.json")):
        d = json.loads(Path(f).read_text())
        for c, m in d["meta"].items():
            if c.startswith("_"):
                continue
            tried[c] += 1
            built[c] += c in d["conditions"]
            if m.get("rejected"):
                rej[(c, m["rejected"].split(" [")[0])] += 1
    L = ["# Fact-level ablations", "", "| condition | attempted | built |", "|---|---|---|"]
    L += [f"| {c} | {tried[c]} | {built[c]} |" for c in sorted(tried)]
    L += ["", "Rejections:", ""] + [f"- {c}: {why} x{n}" for (c, why), n in rej.most_common()]
    (ABL / "SUMMARY.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--editor", default="gpt-oss-120b")
    ap.add_argument("--sample", default="u_candidates")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if a.summary:
        summary()
        return
    base, llm = _llm(a.editor)

    def call(system, user, raw=False, temperature=0.0):
        if raw:
            import litellm
            from handoff.facts import CONFIGS, load_yaml  # noqa: F401
            import os

            m = load_yaml(os.environ.get("MODELS_YAML", CONFIGS / "models.yaml"))["models"][a.editor]
            args = json.loads(os.path.expandvars(json.dumps(m.get("args", {}))))
            args["temperature"] = temperature
            r = litellm.completion(model=m["llm"], messages=[{"role": "system", "content": system},
                                                           {"role": "user", "content": user}], **args)
            return (r.choices[0].message.content or "").strip()
        return base(system, user)

    man = {r["cut_id"]: r for r in csv.DictReader(open(DATA / "manifest.csv"))}
    ids = [r["cut_id"] for r in csv.DictReader(open(DATA / "samples" / f"{a.sample}.csv"))]
    todo = [man[i]["file"] for i in ids if a.force or not _files(man[i]["file"])[2].exists()][: a.limit or None]
    print(f"ablate_facts: {len(todo)} cuts with editor {llm}")
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(build, f, call): f for f in todo}
        for n, fut in enumerate(as_completed(futs), 1):
            try:
                rec = fut.result()
                print(f"  [{n}/{len(todo)}] {rec['cut_id']}: {sorted(rec['conditions'])}", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"  FAILED {futs[fut]}: {str(e)[:200]}", flush=True)
    summary()


if __name__ == "__main__":
    main()
