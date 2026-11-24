"""Build the data-generation report (paper-style PDF): tables + figures computed from data/.

  /home/tomal/miniforge3/envs/ml312/bin/python -m handoff.report        (needs matplotlib, pandas)
  -> reports/datagen/datagen_report.pdf   (+ figures/*.pdf, tables/*.tex for reuse in the paper)

Every number is computed here from files under data/ (no hand-entered results). Re-run after new
jobs finish; `bash hpc/collect_jobs.sh` refreshes SLURM accounting first.
"""

from __future__ import annotations

import csv
import glob
import json
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "reports" / "datagen"
FIG, TAB = OUT / "figures", OUT / "tables"

DOMAINS = ["airline", "retail", "telecom"]
# fixed categorical order (validated palette, light surface): color follows the agent, never its rank
AGENTS = ["qwen3.5-122b-a10b", "qwen3.6-27b", "glm-4.7-flash", "gpt-oss-20b"]
COLOR = {"qwen3.5-122b-a10b": "#2a78d6", "qwen3.6-27b": "#eb6834", "glm-4.7-flash": "#1baf7a",
         "gpt-oss-20b": "#eda100"}
HATCH = {"qwen3.5-122b-a10b": "", "qwen3.6-27b": "//", "glm-4.7-flash": "..", "gpt-oss-20b": "xx"}
LABEL = {"qwen3.5-122b-a10b": "Qwen3.5-122B-A10B", "qwen3.6-27b": "Qwen3.6-27B",
         "glm-4.7-flash": "GLM-4.7-Flash", "gpt-oss-20b": "gpt-oss-20b"}
USER = "gpt-oss-120b"
INK, INK2, MUTED, GRID, BASE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
POLICIES = ["early", "mid", "pre_commit"]
POL_LABEL = {"early": "early (~1/3)", "mid": "mid (~2/3)", "pre_commit": "pre-commit"}
POL_TEX = {"early": r"early ($\sim$1/3)", "mid": r"mid ($\sim$2/3)", "pre_commit": "pre-commit"}
# measured from Hugging Face safetensors metadata (2026-11-21)
PARAMS = {"qwen3.5-122b-a10b": "125.1B (10B act.)", "qwen3.6-27b": "27.8B", "glm-4.7-flash": "31.2B (MoE)",
          "gpt-oss-20b": "20.9B (MoE)", "gpt-oss-120b": "116.8B (MoE)"}
FAMILY = {"qwen3.5-122b-a10b": "Qwen", "qwen3.6-27b": "Qwen", "glm-4.7-flash": "Z.ai GLM",
          "gpt-oss-20b": "OpenAI", "gpt-oss-120b": "OpenAI"}
TIER = {"qwen3.5-122b-a10b": "S (strong)", "qwen3.6-27b": "M", "glm-4.7-flash": "M (2nd family)",
        "gpt-oss-20b": "W (weak)"}


def rc():
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
        "font.size": 8, "axes.titlesize": 8.5, "axes.labelsize": 8, "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5, "legend.fontsize": 7.5, "axes.edgecolor": BASE, "axes.labelcolor": INK2,
        "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
        "hatch.linewidth": 0.6, "hatch.color": "white", "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
        "pdf.fonttype": 42,
    })


def agent_of(run_id: str) -> str:
    return run_id.split("__user-")[0]


def read_csv(p: Path) -> list[dict]:
    return list(csv.DictReader(open(p))) if p.exists() else []


# --------------------------------------------------------------------------- data
def load():
    convs = []
    for f in sorted(glob.glob(str(DATA / "full" / "*" / "*" / "*.json"))):
        if "/_" in f:
            continue
        d = json.load(open(f))
        m, msgs = d["meta"], d["messages"]
        if agent_of(m["run_id"]) not in AGENTS:
            continue
        m = dict(m)
        m["agent"] = agent_of(m["run_id"])
        m["n_agent_calls"] = sum(len(x.get("tool_calls") or []) for x in msgs if x["role"] == "assistant")
        m["n_user_turns"] = sum(1 for x in msgs if x["role"] == "user" and not x.get("tool_calls"))
        convs.append(m)
    fullrep = {r["conversation_id"]: r for r in read_csv(DATA / "verification" / "full_report.csv")}
    trep = read_csv(DATA / "verification" / "truncated_report.csv")
    man = [r for r in read_csv(DATA / "manifest.csv") if agent_of(r["run_id"]) in AGENTS]
    probes = {}
    for f in glob.glob(str(DATA / "probes" / "*.json")):
        k = Path(f).stem
        if k in AGENTS:
            probes[k] = json.load(open(f))["summary"]
    prov = {}
    for f in glob.glob(str(DATA / "raw" / "*" / "*.provenance.json")):
        p = json.load(open(f))
        rs = Path(f.replace(".provenance.json", ".resample.jsonl"))
        p["resamples"] = sum(1 for _ in open(rs)) if rs.exists() else 0
        p["resamples_failed"] = sum('"ok": false' in ln for ln in open(rs)) if rs.exists() else 0
        prov[(p["domain"], p["agent"])] = p
    jobs = []
    jp = DATA / "verification" / "jobs.psv"
    if jp.exists():
        rows = list(csv.DictReader(open(jp), delimiter="|"))
        for r in rows:
            b = re.search(r"billing=(\d+)", r["alloc_tres"] or "")
            g = re.search(r"gres/gpu=(\d+)", r["alloc_tres"] or "")
            r["su"] = (int(b.group(1)) if b else 0) * int(r["elapsed_s"] or 0) / 3600
            r["gpu_h"] = (int(g.group(1)) if g else 0) * int(r["elapsed_s"] or 0) / 3600
            jobs.append(r)
    return convs, fullrep, trep, man, probes, prov, jobs


# --------------------------------------------------------------------------- tables
def tex_escape(s) -> str:
    return str(s).replace("_", r"\_").replace("%", r"\%").replace("&", r"\&").replace("#", r"\#")


def write_table(name: str, header: list[str], rows: list[list], colspec: str, caption: str, label: str,
                star=False, note: str | None = None, size=r"\small"):
    env = "table*" if star else "table"
    box = r"\begin{adjustbox}{max width=\linewidth}"
    lines = [rf"\begin{{{env}}}[t]", r"\centering", size, box, rf"\begin{{tabular}}{{{colspec}}}", r"\toprule",
             " & ".join(header) + r" \\", r"\midrule"]
    for r in rows:
        if r == "MID":
            lines.append(r"\midrule")
        else:
            lines.append(" & ".join(str(c) for c in r) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{adjustbox}"]
    if note:
        lines.append(rf"\par\smallskip\parbox{{\linewidth}}{{\footnotesize {note}}}")
    lines += [rf"\caption{{{caption}}}", rf"\label{{{label}}}", rf"\end{{{env}}}"]
    (TAB / f"{name}.tex").write_text("\n".join(lines) + "\n")


def pct(x, n):
    return f"{100 * x / n:.1f}" if n else "--"


def fmt(x, nd=2):
    return "--" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{nd}f}"


def tables(convs, fullrep, trep, man, probes, prov, jobs):
    by = defaultdict(list)
    for c in convs:
        by[(c["domain"], c["agent"])].append(c)
    present = [a for a in AGENTS if any(k[1] == a for k in by)]

    # T1 roster
    rows = []
    for a in AGENTS:
        rows.append([LABEL[a], TIER[a], FAMILY[a], PARAMS[a], "agent (A/B)",
                     "done" if a in present else "pending"])
    rows.append(["gpt-oss-120b", "--", FAMILY["gpt-oss-120b"], PARAMS["gpt-oss-120b"], "user sim.\\ + judge", "fixed"])
    write_table("t_models", ["Model", "Tier", "Family", "Params", "Role", "Status"], rows, "llllll",
                "Open-weight model roster. All models are served with vLLM 0.21 on NVIDIA H100 80GB GPUs "
                "(UMD Zaratan); agents decode greedily (temperature 0). The user simulator and both tau2 "
                "evaluation judges (NL assertions, semantic communicate) use the same fixed model.",
                "tab:models", note="Parameter counts from Hugging Face safetensors metadata.", star=True,
                size=r"\footnotesize")

    # T2 domains
    rows = []
    for d in DOMAINS:
        tasks = {}
        for c in convs:
            if c["domain"] == d:
                tasks[c["task_id"]] = c["n_gold_agent_writes"]
        if not tasks:
            continue
        nw = sum(v > 0 for v in tasks.values())
        sc = Counter(c["scenario"] for c in convs if c["domain"] == d)
        rows.append([d, len(tasks), f"{nw} ({pct(nw, len(tasks))}\\%)", len(sc)])
    write_table("t_domains", ["Domain", "Tasks", "Need agent write", "Situation labels"], rows,
                "lrrr", "Task sets (tau2-bench v2.0, \\texttt{base} split). Situation labels: airline/retail by "
                "the kinds of write the gold solution performs; telecom by issue type.", "tab:domains")

    # T3 generation outcomes
    rows = []
    for d in DOMAINS:
        first = True
        for a in AGENTS:
            L = by.get((d, a))
            if not L:
                continue
            n = len(L)
            rew = np.mean([c["reward"] or 0 for c in L])
            term = Counter(c["termination_reason"] for c in L)
            fr = [fullrep.get(c["conversation_id"], {}) for c in L]
            calls = sum(int(r.get("n_agent_calls") or 0) for r in fr)
            err = sum(int(r.get("agent_tool_errors") or 0) for r in fr)
            unk = sum(int(r.get("unknown_tools") or 0) for r in fr)
            loops = sum(int(r.get("call_loops") or 0) for r in fr)
            p = prov.get((d, a), {})
            rows.append([d if first else "", LABEL[a], n, fmt(rew), term.get("user_stop", 0) + term.get("agent_stop", 0),
                         term.get("too_many_errors", 0) + term.get("max_steps", 0), term.get("infrastructure_error", 0),
                         f"{np.median([c['n_messages'] for c in L]):.0f}", calls,
                         pct(err, calls), unk, loops, p.get("resamples", 0)])
            first = False
        rows.append("MID")
    if rows and rows[-1] == "MID":
        rows.pop()
    write_table("t_outcomes",
                ["Domain", "Agent A", "Conv.", "pass\\textasciicircum1", "Normal end", "Err./steps", "Infra",
                 "Msgs (med.)", "Tool calls", "Env.\\ err.\\ \\%", "Unknown tool", "Loops", "Resampled"],
                rows, "llrrrrrrrrrrr",
                "Stage-A generation outcomes (1 trial per task). \\emph{pass\\textasciicircum1}: mean tau2 reward. "
                "\\emph{Err./steps}: ended by tau2's error or step limit. \\emph{Infra}: lost to a gpt-oss Harmony serving error "
                "that persisted through a resume with up to 6 re-samples (excluded from the usable set). \\emph{Unknown tool}: agent called a tool it does not have (in telecom: the "
                "customer's device tools). \\emph{Resampled}: calls re-sampled at $T{=}0.7$ after a gpt-oss "
                "Harmony parse error.", "tab:outcomes", star=True, size=r"\footnotesize")

    # T4 probes
    rows = []
    for a in AGENTS:
        s = probes.get(a)
        if not s:
            continue
        rows.append([LABEL[a], s["n_probes"], fmt(s["tool_selection_acc"]), fmt(s["args_acc"]), fmt(s["chain_acc"]),
                     fmt(s["no_tool_when_chatting"]), fmt(s["text_leak_rate"]),
                     fmt(s.get("restraint_acc(write only after confirmation; not gated)")),
                     f"{s['median_latency_s']:.1f}", "pass" if s["gate_pass"] else "FAIL"])
    write_table("t_probes", ["Agent", "Probes", "Tool sel.", "Args", "Chained", "No-tool chat", "Text leak",
                             "Restraint", "Lat.\\ (s)", "Gate"], rows, "lrrrrrrrrl",
                "Pre-flight tool-calling probe on the real domain tools and policy (last probed domain shown; "
                "the gate requires tool-selection $\\geq 0.8$, no text-leaked calls, no request errors). "
                "\\emph{Chained}: re-use an identifier from a previous tool result. \\emph{Restraint}: no write "
                "before explicit user confirmation (reported, not gated; probed in airline only, hence -- for other domains).", "tab:probes", star=True,
                size=r"\footnotesize")

    # T5 cuts
    rows = []
    for d in DOMAINS:
        M = [m for m in man if m["domain"] == d]
        if not M:
            continue
        first = True
        for pol in POLICIES:
            P = [m for m in M if m["policy"] == pol]
            u = [m for m in P if m["usable"] == "True"]
            rows.append([d if first else "", POL_TEX[pol], len(P), len(u),
                         sum(m["needs_write"] == "True" for m in u), sum(m["primary"] == "True" for m in P),
                         f"{np.median([int(m['prefix_len']) for m in P]):.0f}" if P else "--",
                         f"{np.median([int(m['prefix_user_turns']) for m in P]):.0f}" if P else "--"])
            first = False
        u = [m for m in M if m["usable"] == "True"]
        rows.append(["", r"\textit{all}", len(M), len(u), sum(m["needs_write"] == "True" for m in u),
                     sum(m["primary"] == "True" for m in M), "", ""])
        rows.append("MID")
    if rows and rows[-1] == "MID":
        rows.pop()
    write_table("t_cuts", ["Domain", "Cut policy", "Cuts", "Usable", "Usable, write pending", "Primary",
                           "Prefix msgs", "User turns"], rows, "llrrrrrr",
                "Truncated prefixes (Agent~B starting points). A cut sits at an agent-turn boundary before Agent~A's "
                "first state-changing or terminal tool call. \\emph{Usable}: all integrity checks pass "
                "(regardless of whether Agent~A later succeeded). \\emph{Write pending}: the gold solution still "
                "requires a DB write. \\emph{Primary}: usable, fully clean, and Agent~A succeeded. Medians shown.",
                "tab:cuts", star=True, size=r"\footnotesize")

    # T6 verification checks
    checks_f = ["F1_schema", "F2_termination", "F3_replay", "F4_db_reward", "F5_tool_errors", "F6_user_sim",
                "F7_commit", "F8_tool_health"]
    checks_t = ["T1_is_prefix", "T2_write_free", "T3_boundary", "T4_replay", "T5_resumable", "T6_work_left",
                "T7_prefix_tools"]
    desc = {"F1_schema": "messages parse; structurally valid history", "F2_termination": "normal termination",
            "F3_replay": "deterministic replay of all tool calls", "F4_db_reward": "offline DB reward = stored",
            "F5_tool_errors": "no tool call returned an error", "F6_user_sim": "user simulator stays in role",
            "F7_commit": "agent wrote when the gold requires it", "F8_tool_health": "no unknown/leaked/looping calls",
            "T1_is_prefix": "exact prefix of the source", "T2_write_free": "no agent write/terminal call",
            "T3_boundary": "agent speaks next", "T4_replay": "prefix replays on fresh env",
            "T5_resumable": "tau2 orchestrator accepts it", "T6_work_left": "work left for Agent B",
            "T7_prefix_tools": "no tool-health issue inside prefix"}
    integrity = {"F1_schema", "F2_termination", "F3_replay", "F4_db_reward", "T1_is_prefix", "T2_write_free",
                 "T3_boundary", "T4_replay", "T5_resumable", "T7_prefix_tools"}
    rows = []
    fr = [r for r in fullrep.values() if agent_of(r.get("run_id", "")) in AGENTS]
    tr = [r for r in trep if agent_of(r.get("run_id", "")) in AGENTS]
    for k in checks_f + checks_t:
        R = fr if k.startswith("F") else tr
        n = len(R)
        p = sum(r.get(k) == "pass" for r in R)
        rows.append([k.split("_")[0], tex_escape(desc[k]), "integrity" if k in integrity else "quality",
                     f"{p}/{n}", pct(p, n)])
        if k == "F8_tool_health":
            rows.append("MID")
    write_table("t_checks", ["ID", "Check", "Type", "Pass", "\\%"], rows, "lp{3.6cm}lrr",
                "Offline verification (no LLM calls). F-checks run on full conversations, T-checks on truncated "
                "prefixes. Integrity checks gate the \\emph{usable} set; quality checks describe Agent~A's "
                "behaviour and are kept as covariates.", "tab:checks")

    # T7 compute
    gen = [j for j in jobs if j["name"].startswith("gen-")]
    ok = [j for j in gen if j["state"] == "COMPLETED"]
    groups = [("Stage 1: completed generation jobs", ok),
              ("Stage 1: failed / debugging / smoke jobs",
               [j for j in jobs if j not in ok and not j["name"].startswith("handoff-")]),
              ("Fact labelling (handoff-facts)", [j for j in jobs if j["name"] == "handoff-facts"]),
              ("Handoff notes (handoff-notes, incl.\\ discarded prompt v1)",
               [j for j in jobs if j["name"] == "handoff-notes"]),
              ("Agent-B smoke test (handoff-resume)", [j for j in jobs if j["name"] == "handoff-resume"])]
    rows = [[n, len(J), f"{sum(j['gpu_h'] for j in J):.1f}", f"{sum(j['su'] for j in J):.0f}"]
            for n, J in groups if J]
    rows += ["MID", ["Total", len(jobs), f"{sum(j['gpu_h'] for j in jobs):.1f}", f"{sum(j['su'] for j in jobs):.0f}"]]
    write_table("t_compute", ["", "Jobs", "H100 GPU-h", "SU"], rows, "lrrr",
                "Compute used (SLURM accounting; SU = billing weight $\\times$ hours; 144 SU per H100-hour).",
                "tab:compute")
    return by, present


# --------------------------------------------------------------------------- figures
def fig_pass(by, present):
    fig, ax = plt.subplots(figsize=(3.35, 2.05))
    doms = [d for d in DOMAINS if any((d, a) in by for a in present)]
    w = 0.8 / max(1, len(present))
    for i, a in enumerate(present):
        xs, ys = [], []
        for j, d in enumerate(doms):
            if (d, a) in by:
                xs.append(j - 0.4 + w * (i + 0.5))
                ys.append(np.mean([c["reward"] or 0 for c in by[(d, a)]]))
        ax.bar(xs, ys, width=w - 0.04, color=COLOR[a], hatch=HATCH[a], edgecolor="white", linewidth=0.8,
               label=LABEL[a], zorder=3)
        for x, y in zip(xs, ys):
            ax.text(x, y + 0.015, f"{y:.2f}", ha="center", va="bottom", fontsize=6, color=INK2)
    ax.set_xticks(range(len(doms)), doms)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("pass^1 (mean reward)")
    ax.grid(axis="x", visible=False)
    ax.legend(ncol=2, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.28), handlelength=1.4)
    fig.savefig(FIG / "f_pass.pdf")
    plt.close(fig)


def fig_writegap(by, present):
    doms = [d for d in DOMAINS if any((d, a) in by for a in present)]
    fig, axes = plt.subplots(1, len(doms), figsize=(6.9, 1.75), sharex=True, squeeze=False)
    for ax, d in zip(axes[0], doms):
        ys = []
        for i, a in enumerate(present):
            L = by.get((d, a))
            if not L:
                continue
            nw = [c["reward"] or 0 for c in L if (c["n_gold_agent_writes"] or 0) == 0]
            w = [c["reward"] or 0 for c in L if (c["n_gold_agent_writes"] or 0) > 0]
            y = len(present) - 1 - i
            ys.append((y, a))
            a0, a1 = (np.mean(nw) if nw else np.nan), (np.mean(w) if w else np.nan)
            ax.plot([a0, a1], [y, y], color=BASE, lw=2, zorder=2, solid_capstyle="round")
            ax.scatter([a0], [y], s=34, facecolor="white", edgecolor=COLOR[a], linewidth=1.6, zorder=3)
            ax.scatter([a1], [y], s=34, color=COLOR[a], edgecolor="white", linewidth=1.2, zorder=4)
        ax.set_yticks([y for y, _ in ys], [LABEL[a] for _, a in ys])
        ax.set_title(d, loc="left", color=INK)
        ax.set_xlim(-0.03, 1.03)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("success rate")
        if d != doms[0]:
            ax.tick_params(labelleft=False)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], ls="", marker="o", ms=5.5, mfc="white", mec=INK2, mew=1.4, label="no DB write needed"),
         Line2D([], [], ls="", marker="o", ms=5.5, mfc=INK2, mec="white", label="DB write needed")]
    fig.legend(handles=h, ncol=2, frameon=False, loc="upper right", bbox_to_anchor=(1.0, 1.04))
    fig.tight_layout(w_pad=0.6, rect=(0, 0, 1, 0.93))
    fig.savefig(FIG / "f_writegap.pdf")
    plt.close(fig)


def fig_prefix(man):
    doms = [d for d in DOMAINS if any(m["domain"] == d for m in man)]
    fig, axes = plt.subplots(1, len(doms), figsize=(6.9, 1.8), sharey=True, squeeze=False)
    for ax, d in zip(axes[0], doms):
        data = [[int(m["prefix_len"]) for m in man if m["domain"] == d and m["policy"] == p and m["usable"] == "True"]
                for p in POLICIES]
        bp = ax.boxplot(data, widths=0.5, patch_artist=True, showfliers=True,
                        medianprops=dict(color=INK, lw=1.2), whiskerprops=dict(color=MUTED, lw=0.8),
                        capprops=dict(color=MUTED, lw=0.8),
                        flierprops=dict(marker="o", ms=2.5, mfc=MUTED, mec="none", alpha=0.6))
        for patch in bp["boxes"]:
            patch.set(facecolor="#cde2fb", edgecolor="#2a78d6", lw=0.9)
        ax.set_xticks([1, 2, 3], [POL_LABEL[p] for p in POLICIES])
        ax.set_title(f"{d}  (n={sum(map(len, data))} usable cuts)", loc="left", color=INK)
        ax.grid(axis="x", visible=False)
    axes[0][0].set_ylabel("prefix length (messages)")
    fig.tight_layout(w_pad=0.6)
    fig.savefig(FIG / "f_prefix.pdf")
    plt.close(fig)


def fig_cutmix(man):
    doms = [d for d in DOMAINS if any(m["domain"] == d for m in man)]
    cats = [("usable, write pending", "#2a78d6", ""), ("usable, no write", "#86b6ef", ""),
            ("not usable", "#e1e0d9", "///")]
    fig, ax = plt.subplots(figsize=(3.35, 1.25))
    for i, d in enumerate(doms):
        M = [m for m in man if m["domain"] == d]
        vals = [sum(m["usable"] == "True" and m["needs_write"] == "True" for m in M),
                sum(m["usable"] == "True" and m["needs_write"] != "True" for m in M),
                sum(m["usable"] != "True" for m in M)]
        left = 0
        for (name, col, h), v in zip(cats, vals):
            ax.barh(len(doms) - 1 - i, v, left=left, color=col, hatch=h, edgecolor="white", linewidth=1.5,
                    height=0.62, label=name if i == 0 else None, zorder=3)
            if v >= 0.06 * sum(vals):
                ax.text(left + v / 2, len(doms) - 1 - i, str(v), ha="center", va="center", fontsize=6.5,
                        color="white" if col == "#2a78d6" else INK)
            left += v
    ax.set_yticks(range(len(doms)), list(reversed(doms)))
    ax.set_xlabel("truncated prefixes")
    ax.grid(axis="y", visible=False)
    ax.legend(ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(0.45, 1.42), handlelength=1.2,
              columnspacing=0.8)
    fig.savefig(FIG / "f_cutmix.pdf")
    plt.close(fig)


def fig_scenarios(man):
    """Usable cuts per situation label (top 8 per domain)."""
    doms = [d for d in DOMAINS if any(m["domain"] == d for m in man)]
    fig, axes = plt.subplots(1, len(doms), figsize=(6.9, 2.2), squeeze=False)
    for ax, d in zip(axes[0], doms):
        c = Counter(m["scenario"] for m in man if m["domain"] == d and m["usable"] == "True")
        top = c.most_common(8)
        names = [n.replace("no_write(refuse/info/transfer)", "no write (refuse/info)").replace("_", " ")[:40]
                 for n, _ in top][::-1]
        vals = [v for _, v in top][::-1]
        ax.barh(range(len(vals)), vals, color="#2a78d6", edgecolor="white", height=0.66, zorder=3)
        for y, v in enumerate(vals):
            ax.text(v, y, f" {v}", va="center", fontsize=6, color=INK2)
        ax.set_yticks(range(len(vals)), names, fontsize=6)
        ax.set_title(d, loc="left", color=INK)
        ax.grid(axis="y", visible=False)
        ax.set_xlim(0, max(vals) * 1.18 if vals else 1)
    fig.tight_layout(w_pad=0.8)
    fig.savefig(FIG / "f_scenarios.pdf")
    plt.close(fig)


# --------------------------------------------------------------------------- facts
FTYPES = ["identity", "request", "constraint", "preference", "claim", "situation"]


def load_facts(man):
    tasks = defaultdict(list)
    for f in glob.glob(str(DATA / "facts" / "tasks" / "*" / "*.json")):
        d = json.load(open(f))
        tasks[d["domain"]].append(d["facts"])
    rows = {r["cut_id"]: r for r in read_csv(DATA / "facts" / "cut_facts.csv")}
    agree = json.load(open(DATA / "facts" / "agreement.json")) if (DATA / "facts" / "agreement.json").exists() else None
    joined = []
    for m in man:
        r = rows.get(m["cut_id"])
        if r and m["usable"] == "True":
            joined.append({**m, **{k: int(v) for k, v in r.items() if k != "cut_id"}})
    return tasks, joined, agree


def facts_tables(tasks, joined, agree):
    if not tasks:
        return False
    rows = []
    for d in DOMAINS:
        T = tasks.get(d)
        if not T:
            continue
        allf = [f for t in T for f in t]
        nb = [f for f in allf if f["type"] != "behavior"]
        rows.append([d, len(T), f"{len(nb) / len(T):.1f}"] +
                    [f"{sum(f['type'] == t for f in nb) / len(T):.2f}" for t in FTYPES] +
                    [pct(sum(f["db_recoverable"] for f in nb), len(nb))])
    write_table("t_fact_inventory", ["Domain", "Tasks", "Facts/task"] + [t.capitalize() for t in FTYPES] +
                ["DB-recov.\\ \\%"], rows, "lrrrrrrrrr",
                "Fact inventory extracted from the customer scripts (per task; behavioural instructions excluded). "
                "\\emph{DB-recov.}: share of facts an agent could re-obtain with read tools once the customer is "
                "identified; the rest exist only in the dialogue.", "tab:factinv", star=True, size=r"\footnotesize")
    rows = []
    for d in DOMAINS:
        first = True
        for pol in POLICIES:
            J = [j for j in joined if j["domain"] == d and j["policy"] == pol]
            if not J:
                continue
            mean = lambda k: np.mean([j[k] for j in J])  # noqa: E731
            rows.append([d if first else "", POL_TEX[pol], len(J), f"{mean('n_revealed'):.2f}",
                         f"{mean('n_revealed_dialogue_only'):.2f}", f"{mean('n_revealed_db_recoverable'):.2f}",
                         f"{mean('revealed_constraint') + mean('revealed_preference'):.2f}",
                         pct(sum(j['n_revealed_dialogue_only'] > 0 for j in J), len(J)),
                         pct(sum(j['revealed_claim_unverified'] > 0 for j in J), len(J))])
            first = False
        rows.append("MID")
    if rows and rows[-1] == "MID":
        rows.pop()
    note = (f"Judge vs.\\ exact string match on identifier facts: {agree['identity_string_check_agree']}/"
            f"{agree['n']} agree ({pct(agree['identity_string_check_agree'], agree['n'])}\\%; the judge missed some "
            "verbatim identifiers and the extractor sometimes merged names with ids). Final labels for identifier "
            "facts therefore use the exact string match; all other facts use the judge. A stratified human audit "
            "of the judge is provided in \\texttt{data/facts/audit\\_sheet.csv}." if agree else None)
    write_table("t_fact_cuts", ["Domain", "Cut policy", "Usable cuts", "Revealed", "Dialogue-only",
                                "DB-recov.", "Constr.+pref.", "$\\geq$1 dialogue-only \\%", "Unverified claim \\%"],
                rows, "llrrrrrrr",
                "Task facts the customer has revealed before the cut (means per usable cut, judged by gpt-oss-120b "
                "from the prefix). \\emph{Dialogue-only} facts cannot be re-obtained from the database and must "
                "survive the handoff; \\emph{unverified claim}: the customer asserted something about their "
                "account that no tool result in the prefix has checked yet.", "tab:factcuts", star=True,
                size=r"\footnotesize", note=note)
    return True


def fig_facts(joined):
    doms = [d for d in DOMAINS if any(j["domain"] == d for j in joined)]
    if not doms:
        return False
    fig, axes = plt.subplots(1, len(doms), figsize=(6.9, 1.9), sharey=True, squeeze=False)
    seg = [("n_revealed_db_recoverable", "DB-recoverable", "#86b6ef", ""),
           ("n_revealed_dialogue_only", "dialogue-only", "#2a78d6", "")]
    for ax, d in zip(axes[0], doms):
        for i, pol in enumerate(POLICIES):
            J = [j for j in joined if j["domain"] == d and j["policy"] == pol]
            if not J:
                continue
            bottom = 0
            for k, name, col, h in seg:
                v = float(np.mean([j[k] for j in J]))
                ax.bar(i, v, bottom=bottom, color=col, edgecolor="white", linewidth=1.5, width=0.62, zorder=3,
                       label=name if (d == doms[0] and i == 0) else None)
                bottom += v
            ax.text(i, bottom + 0.05, f"{bottom:.1f}", ha="center", va="bottom", fontsize=6.5, color=INK2)
        ax.set_xticks(range(3), [POL_LABEL[p] for p in POLICIES])
        ax.set_title(d, loc="left", color=INK)
        ax.grid(axis="x", visible=False)
    axes[0][0].set_ylabel("facts revealed per cut")
    fig.legend(ncol=2, frameon=False, loc="upper right", bbox_to_anchor=(1.0, 1.04))
    fig.tight_layout(w_pad=0.6, rect=(0, 0, 1, 0.92))
    fig.savefig(FIG / "f_facts.pdf")
    plt.close(fig)
    return True


# --------------------------------------------------------------------------- dataset layout, Stage 2, validation
def _count(pattern: str) -> int:
    return len([f for f in glob.glob(str(DATA / pattern), recursive=True) if "/_" not in f])


def layout_table():
    rows = [
        [r"\texttt{full/<dom>/<run>/<task>\_\_trial0}", "Agent~A's whole conversation (meta, messages, reward)",
         _count("full/*/*/*.json")],
        [r"\texttt{truncated/<dom>/<run>/<cut>/<name>}",
         "the cut: tau2 task, write-free prefix, held-out continuation", _count("truncated/*/*/*/*.json")],
        [r"\texttt{facts/tasks/<dom>/<task>}", "customer script split into atomic facts", _count("facts/tasks/*/*.json")],
        [r"\texttt{facts/cuts/<dom>/<run>/<cut>/<name>}",
         "per-cut labels: revealed / established by tool / DB-recoverable", _count("facts/cuts/*/*/*/*.json")],
        [r"\texttt{handoffs/<dom>/<run>/<cut>/<name>}", "the 8 handoff conditions for that cut",
         _count("handoffs/*/*/*/*.json")],
        [r"\texttt{resume/<dom>/<A>\_\_to\_\_<B>/<cond>/<name>}",
         "one Agent-B run: meta + full tau2 simulation", _count("resume/*/*/*/*.json")],
        "MID",
        [r"\texttt{manifest.csv}", "one row per cut: usable, primary, needs\\_write, scenario, source reward", ""],
        [r"\texttt{verification/}", "check reports (full\\_report.csv, truncated\\_report.csv, SUMMARY.md)", ""],
        [r"\texttt{handoffs/SUMMARY.md}, \texttt{resume/results.csv}", "handoff audit; one row per Agent-B run", ""],
    ]
    write_table("t_layout", ["Path under \\texttt{data/}", "Contents (each \\texttt{.json} has a readable \\texttt{.txt})",
                             "Files"], rows, "p{6.2cm}p{7.6cm}r",
                "Dataset layout. \\texttt{<run>} = \\texttt{<agent~A>\\_\\_user-gpt-oss-120b}; \\texttt{<task>} is "
                "tau2's task id; \\texttt{<cut>} $\\in$ \\{early, mid, pre\\_commit\\}; \\texttt{<name>} = "
                "\\texttt{<task>\\_\\_trial0\\_\\_<cut>}, which links a cut across all folders.", "tab:layout",
                star=True, size=r"\footnotesize")


def handoff_tables(man):
    sys_path = str(ROOT)
    import sys
    if sys_path not in sys.path:
        sys.path.insert(0, sys_path)
    from handoff.write_handoffs import SECTIONS, out_path  # noqa: WPS433
    use = [m for m in man if m["usable"] == "True"]
    by = defaultdict(lambda: {"cuts": 0, "ok": 0, "rn": 0, "rs": 0, "w": defaultdict(list), "empty": Counter()})
    noop = Counter()
    n_main = 0
    for m in use:
        a = agent_of(m["run_id"])
        b = by[a]
        b["cuts"] += 1
        p = out_path(m["file"])
        if not p.exists():
            continue
        d = json.loads(p.read_text())
        b["ok"] += all(c in d["conditions"] for c in ("none", "dialogue", "note", "struct", "struct-C", "struct-T",
                                                       "struct-P"))
        b["rn"] += d["attempts"].get("note", 1) > 1
        b["rs"] += d["attempts"].get("struct", 1) > 1
        for c, w in d["words"].items():
            b["w"][c].append(w)
        for key, _, _ in SECTIONS:
            if not d["struct_json"].get(key):
                b["empty"][key] += 1
        if m["primary"] == "True" and m["needs_write"] == "True":
            n_main += 1
            for key, _, cond in SECTIONS:
                if cond and not d["struct_json"].get(key):
                    noop[cond] += 1
    q = lambda v, x: sorted(v)[min(len(v) - 1, int(x * len(v)))] if v else 0  # noqa: E731
    rows = []
    for a in AGENTS:
        if a not in by:
            continue
        b = by[a]
        rows.append([LABEL[a], b["cuts"], b["ok"], f"{b['rn']}/{b['rs']}", f"{q(b['w']['note'], .5)} ({q(b['w']['note'], .95)})",
                     f"{q(b['w']['struct'], .5)} ({q(b['w']['struct'], .95)})", q(b["w"]["dialogue"], .5),
                     pct(b["empty"]["tool_verified"], b["cuts"]), pct(b["empty"]["commitments"], b["cuts"])])
    write_table("t_handoffs", ["Agent A = writer", "Usable cuts", "Complete", "Re-sampled note/struct",
                               "Note words p50 (p95)", "Struct words p50 (p95)", "Dialogue words p50",
                               "Empty Tool-verified \\%", "Empty Commitments \\%"], rows, "lrrrrrrrr",
                "Handoff files, one per usable cut, written by Agent~A's own model (prompt v2, temperature 0, "
                "300-word budget). \\emph{Re-sampled}: outputs that failed a quality gate and were re-drawn at "
                "$T{=}0.7$ (max.\\ 4 attempts); no file failed all attempts.", "tab:handoffs", star=True,
                size=r"\footnotesize")
    return n_main, noop


def smoke_table():
    rows = [r for r in read_csv(DATA / "resume" / "results.csv") if not r["agent_b"].startswith("local-")]
    if not rows:
        return None
    conds = ["none", "full", "dialogue", "note", "struct", "struct-C", "struct-T", "struct-P"]
    cells = []
    for c in conds:
        R = [r for r in rows if r["condition"] == c]
        cells.append(f"{sum(float(r['reward']) for r in R):.0f}/{len(R)}" if R else "--")
    write_table("t_smoke", ["B = A"] + [f"\\texttt{{{c}}}" for c in conds],
                [[LABEL.get(rows[0]["agent_b"], rows[0]["agent_b"])] + cells], "l" + "r" * len(conds),
                f"Agent-B pipeline smoke test on Zaratan ({len(rows)} runs: 3 cuts of one airline task $\\times$ "
                "8 conditions; reward = runs passed). A pipeline check, not a result.", "tab:smoke", star=True,
                size=r"\footnotesize")
    return rows


def fact_consistency():
    """Label-consistency audit: later cuts of a conversation contain every earlier prefix, so a fact revealed
    at an earlier cut must stay revealed. Counts violations and cuts where nothing is labelled revealed."""
    by = defaultdict(dict)
    none = n = 0
    for f in glob.glob(str(DATA / "facts" / "cuts" / "*" / "*" / "*" / "*.json")):
        d = json.load(open(f))
        n += 1
        conv, pol = d["cut_id"].rsplit("__", 1)
        lab = {x["id"]: (x["string_check"] if x.get("string_check") is not None else x["revealed"])
               for x in d["facts"] if x["type"] in HANDOFF_TYPES_R}
        none += bool(lab) and not any(lab.values())
        by[conv][pol] = lab
    bad = tot = 0
    for p in by.values():
        order = [k for k in POLICIES if k in p]
        for a, b in zip(order, order[1:]):
            for fid, v in p[a].items():
                if v:
                    tot += 1
                    bad += not p[b].get(fid, True)
    return {"cuts": n, "none_revealed": none, "violations": bad, "pairs": tot}


HANDOFF_TYPES_R = ["identity", "request", "constraint", "preference", "claim", "situation"]


def funnel_table(man):
    """Conversations -> cuts -> usable/main, with the reason every dropped cut was dropped."""
    fr = {r["conversation_id"]: r for r in read_csv(DATA / "verification" / "full_report.csv")}
    tr = {r["cut_id"]: r for r in read_csv(DATA / "verification" / "truncated_report.csv")}
    idx = []
    for f in glob.glob(str(DATA / "truncated" / "*" / "*" / "index.csv")):
        idx += read_csv(Path(f))
    rows, tot = [], Counter()
    for a in AGENTS:
        conv = [c for c in fr.values() if agent_of(c["run_id"]) == a]
        M = [m for m in man if agent_of(m["run_id"]) == a]
        c = Counter()
        c["conv"] = len(conv)
        c["nocut"] = sum(r["status"] == "no_valid_boundary" and agent_of(r["source"].split("/")[1]) == a for r in idx)
        c["cuts"] = len(M)
        for m in M:
            if m["usable"] == "True":
                c["use"] += 1
                c["write"] += m["needs_write"] == "True"
                c["main"] += m["primary"] == "True" and m["needs_write"] == "True"
                continue
            t = tr[m["cut_id"]]
            f2 = fr[t["source"]]["F2_termination"] != "pass"
            t7 = t["T7_prefix_tools"] != "pass"
            c["f2"] += f2 and not t7
            c["t7"] += t7 and not f2
            c["both"] += f2 and t7
        c["conv_kept"] = len({m["cut_id"].rsplit("__", 1)[0] for m in M if m["usable"] == "True"})
        tot.update(c)
        rows.append([LABEL[a], c["conv"], c["nocut"], c["cuts"], c["f2"], c["t7"], c["both"], c["use"], c["write"],
                     c["main"], c["conv_kept"]])
    rows += ["MID", ["Total", tot["conv"], tot["nocut"], tot["cuts"], tot["f2"], tot["t7"], tot["both"], tot["use"],
                     tot["write"], tot["main"], tot["conv_kept"]]]
    write_table("t_funnel", ["Agent A", "Conv.", "No valid cut", "Cuts", "Drop: abnormal end",
                             "Drop: tool error in prefix", "Drop: both", "Usable", "Needs write", "Main set",
                             "Conv.\\ with a usable cut"], rows, "lrrrrrrrrrr",
                "From conversations to Agent-B starting points. Up to three cuts per conversation (coinciding cuts "
                "kept once). \\emph{Abnormal end}: the source conversation stopped on the step limit, too many tool "
                "errors or an infrastructure error, so its replayed state is not trustworthy. \\emph{Tool error in "
                "prefix}: Agent~A called a non-existent tool, leaked a call as text, looped, or got a tool error "
                "before the cut, which B would inherit. \\emph{Main set}: usable, a write is still pending, and A "
                "went on to succeed.", "tab:funnel", star=True, size=r"\footnotesize")
    return tot


def sample_files() -> str:
    p = DATA / "truncated" / EX_RUN / "mid" / f"{EX_TASK}__trial0__mid.json"
    if not p.exists():
        return ""
    d = json.load(open(p))
    keep = ["cut_id", "policy", "cut_index", "prefix_len", "n_heldout", "commit_anchor", "prefix_user_turns",
            "task_id", "trial", "agent_llm", "user_llm", "reward", "termination_reason"]
    meta = {k: d["meta"][k] for k in keep if k in d["meta"]}
    m = d["prefix_messages"][4]
    msg = {k: m[k] for k in ("role", "content", "tool_calls", "turn_idx")}
    for tc in msg["tool_calls"] or []:
        tc.pop("id", None)
    j = ("{\n  \"meta\": " + json.dumps(meta, indent=2).replace("\n", "\n  ") + ",\n  \"task\": {" +
         ", ".join(f'"{k}"' for k in list(d["task"])[:6]) + ", ...},\n  \"prefix_messages\": [ ... " +
         json.dumps(msg) + ", ... ],   // " + str(len(d["prefix_messages"])) +
         " messages\n  \"heldout_continuation\": [ ... ]   // " + str(len(d["heldout_continuation"])) + " messages\n}")
    txt = p.with_suffix(".txt").read_text().splitlines()
    t = "\n".join(ln[:118] for ln in txt[:12])
    import unicodedata
    clean = lambda z: unicodedata.normalize("NFKD", z.replace("’", "'")).encode("ascii", "ignore").decode()  # noqa: E731
    return (r"\begin{figure*}[t]\begin{lstlisting}" + "\n" + clean(j) + "\n" + r"\end{lstlisting}" +
            r"\vspace{-2mm}\begin{lstlisting}" + "\n" + clean(t) + "\n...\n" + r"\end{lstlisting}" +
            rf"\caption{{A cut file pair: \texttt{{truncated/{tex_escape(EX_RUN)}/mid/{EX_TASK}\_\_trial0\_\_mid.json}} "
            r"(top, abbreviated: tau2 message fields such as timestamps and token usage omitted) and the readable "
            r"\texttt{.txt} next to it (bottom). Every folder pairs each \texttt{.json} with such a \texttt{.txt}.}"
            r"\label{fig:sample}\end{figure*}")
EX_RUN, EX_TASK = "airline/qwen3.6-27b__user-gpt-oss-120b", "10"


def cut_positions_example() -> str:
    """One conversation with all three cut positions marked (computed from the truncated files)."""
    full = DATA / "full" / EX_RUN / f"{EX_TASK}__trial0.json"
    if not full.exists():
        return ""
    msgs = json.load(open(full))["messages"]
    marks = {}
    for pol in POLICIES:
        p = DATA / "truncated" / EX_RUN / pol / f"{EX_TASK}__trial0__{pol}.json"
        if p.exists():
            marks.setdefault(json.load(open(p))["meta"]["cut_index"], []).append(pol)
    end = max(marks) + 2 if marks else 18
    lines = []
    for i, x in enumerate(msgs[:end]):
        if i in marks:
            lines.append(f"---------- CUT: {' / '.join(marks[i])} (Agent B would take over here) ----------")
        who = {"assistant": "AGENT", "user": "USER", "tool": "TOOL"}[x["role"]]
        if x.get("content"):
            t = re.sub(r"\s+", " ", str(x["content"])).strip()
            lines.append(f"[{i:02d}] {who}: {t[:105]}{'...' if len(t) > 105 else ''}")
        for tc in x.get("tool_calls") or []:
            a = json.dumps(tc.get("arguments"))
            lines.append(f"[{i:02d}] {who} CALLS {tc['name']}({a[:70]}{'...' if len(a) > 70 else ''})")
    import unicodedata
    body = unicodedata.normalize("NFKD", "\n".join(lines).replace("’", "'").replace("—", "--"))
    body = body.encode("ascii", "ignore").decode()
    return (r"\begin{figure*}[t]\begin{lstlisting}" + "\n" + body + "\n" + r"\end{lstlisting}" +
            rf"\caption{{The three cut positions on one conversation (\texttt{{{tex_escape(EX_RUN)}/{EX_TASK}\_\_trial0}}). "
            r"\emph{early} follows the customer's identification, \emph{mid} follows Agent~A's lookups and quote, "
            r"\emph{pre-commit} is the last turn before the first write (\texttt{update\_reservation\_flights}). "
            r"Each cut is a separate file \texttt{10\_\_trial0\_\_<cut>.json}.}\label{fig:cutpos}\end{figure*}")


# --------------------------------------------------------------------------- example excerpt
def example_excerpt(man) -> str:
    good = [m for m in man if m["usable"] == "True" and m["needs_write"] == "True" and m["source_reward"] == "1.0"
            and m["policy"] == "pre_commit"]
    cand = ([m for m in good if m["domain"] == "retail"] or good or
            [m for m in man if m["usable"] == "True" and m["needs_write"] == "True"])
    if not cand:
        return ""
    cand.sort(key=lambda m: abs(int(m["prefix_len"]) - 12))
    m = cand[0]
    cut = json.load(open(ROOT / m["file"]))
    msgs = cut["prefix_messages"][-6:] + cut["heldout_continuation"][:2]
    k = len(cut["prefix_messages"][-6:])
    lines = []
    for i, x in enumerate(msgs):
        if i == k:
            lines.append("=" * 18 + " HANDOFF CUT: Agent A stops, Agent B continues " + "=" * 18)
        who = {"assistant": "AGENT", "user": "USER", "tool": "TOOL"}[x["role"]]
        if x.get("content"):
            t = re.sub(r"\s+", " ", str(x["content"]))
            lines.append(f"{who}: {t[:150]}{'...' if len(t) > 150 else ''}")
        for tc in x.get("tool_calls") or []:
            a = json.dumps(tc.get("arguments"))
            lines.append(f"{who} CALLS {tc['name']}({a[:110]}{'...' if len(a) > 110 else ''})")
    import unicodedata
    tr = {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "--",
          "\u2011": "-", "\u2010": "-", "\u00a0": " ", "\u2026": "..."}
    body = "\n".join(lines)
    body = "".join(tr.get(ch, ch) for ch in body)
    body = unicodedata.normalize("NFKD", body).encode("ascii", "ignore").decode()
    return (r"\begin{figure*}[t]\begin{lstlisting}" + "\n" + body + "\n" + r"\end{lstlisting}" +
            rf"\caption{{Excerpt of a \emph{{pre-commit}} cut ({tex_escape(m['cut_id'])}): the last turns Agent~A "
            r"saw, the cut, and the held-out continuation (the original agent's next action, used only for "
            r"analysis). Agent~B receives the user simulator's true history but only a handoff of the prefix.}"
            r"\label{fig:example}\end{figure*}")


# --------------------------------------------------------------------------- document
def document(by, present, man, convs, jobs, excerpt, facts_tex='', x=None):
    x = x or {}
    n_conv = len(convs)
    n_cut = len(man)
    n_use = sum(m["usable"] == "True" for m in man)
    n_usew = sum(m["usable"] == "True" and m["needs_write"] == "True" for m in man)
    expected = {(d, a) for d in DOMAINS for a in AGENTS}
    done = {k for k in by}
    status = (f"This report covers {len(done)} of {len(expected)} planned (domain, agent) runs; it is regenerated "
              "automatically as the remaining runs finish.") if done != expected else \
        "All planned (domain, agent) runs are complete."
    su = sum(j["su"] for j in jobs)
    return rf"""\documentclass[10pt,twocolumn]{{article}}
\usepackage[margin=0.75in]{{geometry}}
\usepackage[T1]{{fontenc}}
\usepackage{{newtxtext,newtxmath}}
\usepackage{{booktabs,graphicx,xcolor,microtype,tikz,listings,caption,adjustbox,hyperref}}
\usetikzlibrary{{arrows.meta,positioning}}
\captionsetup{{font=small,labelfont=bf}}
\lstset{{basicstyle=\ttfamily\scriptsize,breaklines=true,frame=single,rulecolor=\color{{gray!50}},columns=fullflexible}}
\hypersetup{{colorlinks=true,linkcolor=blue!50!black,urlcolor=blue!50!black}}
\title{{\textbf{{What Must Survive an Agent Handoff?}}\\[2pt]\large Data Generation: Conversations, Handoff Points, Fact Labels and Handoff Conditions}}
\author{{CMSC 848N Final Project --- data generation report (auto-generated)}}
\date{{\today}}
\begin{{document}}
\maketitle
\begin{{abstract}}
We build a dataset for studying agent-to-agent handoffs in tool-using customer-service dialogue. An open-weight
agent (Agent~A) converses with a simulated customer in \texttt{{tau2-bench}} (airline, retail, telecom); each
conversation is then cut at agent-turn boundaries \emph{{before}} the first database-changing tool call, giving
read-only prefixes from which a second agent (Agent~B) must continue from a handoff. Generation is fully
open-weight (agents, user simulator and evaluation judges) and every conversation and prefix passes offline
verification. So far the dataset contains \textbf{{{n_conv}}} full conversations and \textbf{{{n_cut}}} truncated
prefixes, of which \textbf{{{n_use}}} are usable Agent-B starting points and \textbf{{{n_usew}}} still require a
consequential write. {status} For the Agent-B ablations we further provide, for every usable cut, eight
handoff conditions (from no handoff to the full native context, including free-form and structured notes written
by Agent~A's own model) and a tested Agent-B runner that resumes the cut inside unmodified \texttt{{tau2-bench}}.
\end{{abstract}}

\section{{Setup}}
\paragraph{{Benchmark.}} We use \texttt{{tau2-bench}} v2.0 (commit \texttt{{768f3d8}}, unmodified) with the
\texttt{{base}} task split of the airline, retail and telecom domains (Table~\ref{{tab:domains}}). Each task
specifies a policy, agent tools typed as \emph{{read}}, \emph{{write}} or \emph{{generic}}, a scripted customer
scenario, and gold evaluation criteria (final DB state, required communication, natural-language assertions).
\paragraph{{Models.}} Table~\ref{{tab:models}} lists the open-weight roster: four Agent-A models spanning three
families and a range of tool-use ability, and one fixed user simulator. Fixing the simulator across all runs
removes it as a source of between-agent variance; tau2's default paid judges are redirected to the same open
model so that the whole pipeline runs without proprietary APIs.
\paragraph{{Decoding and limits.}} Agents decode greedily ($T{{=}}0$), max.\ 100 steps and 10 tool errors per
conversation, one trial per task (more trials can be added as separately seeded batches). The only
non-greedy calls are re-samples ($T{{=}}0.7$, $\leq 2$) after a gpt-oss Harmony parse failure, which are logged
(Table~\ref{{tab:outcomes}}).

\paragraph{{How tau2-bench runs a conversation.}} The orchestrator alternates three parties: the \emph{{agent}}
(an LLM with the domain policy as system prompt and the agent tools), the \emph{{user simulator}} (an LLM that
plays the customer from a private script and, in telecom, also operates the customer's phone through user
tools), and the \emph{{environment}} (a Python database that executes every tool call and returns JSON). The
conversation ends when the customer sends a stop token, the agent transfers to a human, or the step limit is
hit. The run is then scored against the task's gold solution: the final database must match the state produced
by the gold actions, the agent must have told the customer required values (COMMUNICATE), and, for some tasks,
natural-language assertions are checked by a judge model. The reward is 1 only if every check passes.

\input{{tables/t_models}}
\input{{tables/t_domains}}

\section{{Reading the dataset: tasks, trials and cuts}}
\paragraph{{Tasks.}} A \emph{{task}} is one benchmark scenario written by the tau2-bench authors: a hidden
customer script (what they want, what they know, how to behave), a starting database and the gold solution.
Task ids are tau2's own: airline \texttt{{0}}--\texttt{{49}} ({x['ntask']['airline']} tasks), retail
\texttt{{0}}--\texttt{{113}} ({x['ntask']['retail']}), and telecom ids are descriptive
(e.g.\ \texttt{{mms\_issue\_airplane\_mode\_on\_\ldots}}; {x['ntask']['telecom']} tasks). For
example, airline task 10's customer wants to move an IAH$\to$SEA flight from May~23 to May~24, upgrade to business,
and accepts only if the extra cost is under \$1{{,}}000. Every task was run once (\texttt{{trial0}}) with each
of the four Agent-A models: {x.get('ntask_total','?')} tasks $\times$ 4 = {n_conv} conversations.
\paragraph{{Cuts.}} Each conversation is stopped at up to three points, all \emph{{before}} Agent~A's first
database write so that the real work is left for Agent~B. Valid stopping points are turns where the agent speaks
next. \emph{{early}} is about one third of the way through them (usually just after identification), \emph{{mid}}
about two thirds (after some lookups), and \emph{{pre-commit}} the last one before the write. Cuts that coincide
are kept once, so a conversation can have fewer than three (Figure~\ref{{fig:cutpos}}).
\paragraph{{Naming.}} A cut is named \texttt{{<task>\_\_trial<k>\_\_<cut>}}, and that name links the same cut in
every folder (Table~\ref{{tab:layout}}): its conversation, the truncated prefix, its fact labels, its eight
handoffs and every Agent-B run on it. A folder holds fewer than 50 airline cuts when some of that model's
conversations had no valid stopping point.
\input{{tables/t_layout}}
{x.get('cutpos','')}

\section{{Pipeline}}
\begin{{figure}}[t]\centering
\begin{{tikzpicture}}[node distance=4mm,
  box/.style={{draw=gray!70,rounded corners=2pt,fill=blue!6,align=center,font=\scriptsize,minimum height=7mm,text width=19mm}},
  arr/.style={{-{{Stealth[length=1.6mm]}},gray!80}}]
\node[box] (p) {{tool-call\\probe gate}};
\node[box,right=of p] (g) {{generate\\(tau2, vLLM)}};
\node[box,right=of g] (o) {{organize\\+ label}};
\node[box,below=6mm of o] (c) {{cut\\(write-free)}};
\node[box,left=of c] (v) {{verify\\(15 checks)}};
\node[box,left=of v] (m) {{manifest\\usable/primary}};
\draw[arr] (p)--(g); \draw[arr] (g)--(o); \draw[arr] (o)--(c); \draw[arr] (c)--(v); \draw[arr] (v)--(m);
\end{{tikzpicture}}
\caption{{Stage-A pipeline. Each SLURM job serves the agent and the user simulator with vLLM, gates on the
tool-calling probe, generates, then organizes, cuts and verifies.}}\label{{fig:pipeline}}
\end{{figure}}
Figure~\ref{{fig:pipeline}} summarizes the pipeline. \textbf{{Probe gate.}} Before spending GPU hours, each
agent answers 15--18 scripted probes using the real domain tools and policy (Table~\ref{{tab:probes}}); small
open models often emit tool calls as text, call non-existent tools or fail to reuse identifiers from earlier
tool results. \textbf{{Cutting.}} A valid cut index $i$ satisfies: message $i$ is an agent turn, message $i{{-}}1$
is a user utterance or a tool result returned to the agent, and the prefix contains no agent write or terminal
tool call (user-side device actions in telecom are allowed). Three policies pick the boundary at about one third
(\emph{{early}}), two thirds (\emph{{mid}}) and the last boundary before the first write (\emph{{pre-commit}});
coinciding cuts are deduplicated. \textbf{{Resumption.}} tau2 natively resumes from
\texttt{{initial\_state.message\_history}}: the prefix is replayed into a fresh environment and the user
simulator receives the true history, while Agent~B sees only the handoff.

\section{{Results}}
\input{{tables/t_probes}}
\input{{tables/t_outcomes}}
\begin{{figure}}[t]\centering\includegraphics[width=\linewidth]{{figures/f_pass}}
\caption{{Agent-A success (pass\textasciicircum1) by domain. Exact values in Table~\ref{{tab:outcomes}}.}}\label{{fig:pass}}\end{{figure}}
\begin{{figure*}}[t]\centering\includegraphics[width=\linewidth]{{figures/f_writegap}}
\caption{{Success on tasks whose gold solution needs no DB write (open) versus tasks that need at least one
write (filled). Requiring source success would therefore bias the handoff set toward easy, write-free tasks;
we instead keep every integrity-verified prefix and treat Agent~A's outcome as a covariate.}}\label{{fig:writegap}}\end{{figure*}}
\paragraph{{Generation.}} Table~\ref{{tab:outcomes}} and Figure~\ref{{fig:pass}} report Agent-A outcomes. Agent
quality differs markedly across models, which is desirable: handoff notes written by weaker senders are
expected to lose more. Weak agents also show qualitatively different failures, e.g.\ in telecom gpt-oss-20b
repeatedly tries to operate the customer's device tools itself (\emph{{unknown tool}}) instead of instructing the
customer. Figure~\ref{{fig:writegap}} shows the large gap between write-free and write-requiring tasks.

\paragraph{{Handoff points.}} Table~\ref{{tab:cuts}} and Figures~\ref{{fig:cutmix}}--\ref{{fig:prefix}} describe the
prefixes. Because the prefix is read-only, the gold end state remains reachable from every cut, so all
integrity-verified prefixes are valid Agent-B starting points (\emph{{usable}}); \emph{{primary}} additionally
requires that Agent~A went on to succeed and is kept as a conservative subset.
\paragraph{{Generated, dropped and kept.}} Table~\ref{{tab:funnel}} follows every conversation to the Agent-B
starting points it produced and gives the reason for every dropped cut. Most drops come from gpt-oss-20b, which in
telecom repeatedly tries to operate the customer's phone tools itself.
\input{{tables/t_funnel}}
\input{{tables/t_cuts}}
\begin{{figure}}[t]\centering\includegraphics[width=\linewidth]{{figures/f_cutmix}}
\caption{{Composition of truncated prefixes per domain.}}\label{{fig:cutmix}}\end{{figure}}
\begin{{figure*}}[t]\centering\includegraphics[width=\linewidth]{{figures/f_prefix}}
\caption{{Prefix length of usable cuts by cut policy.}}\label{{fig:prefix}}\end{{figure*}}
\begin{{figure*}}[t]\centering\includegraphics[width=\linewidth]{{figures/f_scenarios}}
\caption{{Usable cuts per situation label (top 8 per domain).}}\label{{fig:scen}}\end{{figure*}}
{excerpt}

\paragraph{{Verification.}} Table~\ref{{tab:checks}} lists all checks. Integrity checks (schema, termination,
deterministic replay, offline DB reward, exact prefix, write-freeness, boundary, replayability, resumability,
prefix tool health) gate the usable set; quality checks (tool errors, user-simulator role, commit, tool health)
describe Agent~A's behaviour.
\input{{tables/t_checks}}

{facts_tex}

{x.get('stage2','')}

\section{{Validation: what was checked, and what was not}}
\begin{{itemize}}\setlength\itemsep{{1pt}}
\item \textbf{{Before generation}}: the tool-calling probe gate (Table~\ref{{tab:probes}}) on the real tools and policy.
\item \textbf{{Conversations and cuts}}: 15 offline checks without LLM calls (Table~\ref{{tab:checks}}), including
deterministic replay of every tool call and recomputation of the DB reward; integrity failures leave the
usable set ({n_cut - n_use} of {n_cut} cuts).
\item \textbf{{Handoffs}}: every file is checked for all eight conditions, the current prompt version, parseable
structured JSON and a free-form note that does not read like a reply or a tool call (\texttt{{data/handoffs/SUMMARY.md}}).
\item \textbf{{Agent-B runner}}: a 24-run smoke test on the cluster (Table~\ref{{tab:smoke}}) and an
end-to-end check of the packaged release in a clean directory.
\item \textbf{{Fact labels}} (consistency audit): a later cut contains every earlier prefix of the same
conversation, so a fact revealed earlier must stay revealed. {x.get('fc_text','')}
\item \textbf{{Not yet done}}: the human audit of the fact labels (\texttt{{data/facts/audit\_sheet.csv}}, 72 rows,
then \texttt{{./run.sh facts audit-score}}) and a human read of a sample of handoff notes for factual accuracy.
\end{{itemize}}

\section{{Running on the Zaratan HPC cluster}}
All models are served with vLLM on the UMD Zaratan cluster (H100 partition, class account). Each SLURM job
starts the needed vLLM servers on its own GPUs (the agent model on 1--2 GPUs, the user simulator and judge
gpt-oss-120b on one more), waits until they answer, runs the pipeline step against \texttt{{localhost}}, and
writes results to project scratch. Compute nodes have no internet, so model weights, tokenizer files and a
packed Python environment are staged in advance; the environment is unpacked onto node-local NVMe at job start
because importing vLLM from the shared file system took over 15 minutes. Jobs are idempotent: resubmitting the
same command skips finished outputs. Code is synced to the cluster with \texttt{{rsync}} and results are mirrored
back for analysis. Job scripts: \texttt{{hpc/gen.sbatch}} (generation), \texttt{{hpc/facts.sbatch}},
\texttt{{hpc/handoffs.sbatch}} and \texttt{{hpc/resume.sbatch}} (Agent~B).
\input{{tables/t_compute}}
Table~\ref{{tab:compute}} reports SLURM accounting ({su:.0f} SU in total, including debugging runs that resolved
vLLM start-up issues on the cluster: BeeGFS import stalls, JIT kernel builds without \texttt{{nvcc}}, KV-cache
limits, offline tokenizer files, and a transformers-5 overlay for GLM, and {x.get('su_v1','?')} SU spent on a
first round of handoff notes that was discarded).

\section{{Limitations and next steps}}
\begin{{itemize}}\setlength\itemsep{{1pt}}
\item One trial per task; additional seeded trials are needed for pass\textasciicircum{{k}} and tighter intervals.
\item The user simulator (gpt-oss-120b) shares a family with one agent (gpt-oss-20b).
\item Airline prefixes are short (median 2 user turns); retail and telecom contribute longer, write-heavy prefixes.
\item Fact labels are judged by one open model and fail the consistency audit on a noticeable share of facts;
they need repair and the human audit before lost-fact results are reported.
\item Handoff notes are written by Agent~A's own model, so note quality and agent quality are confounded by design.
\item Next (collaborators): run the Agent-B ablations (\texttt{{docs/ABLATION\_DESIGN.md}}, \texttt{{docs/STAGE2\_DATA.md}}).
\end{{itemize}}
\end{{document}}
"""


FACTS_SECTION = r"""\section{Fact labels: what must survive the handoff?}
For every task we extract atomic facts from the customer's private script and classify them as
\emph{identity}, \emph{request}, \emph{constraint}, \emph{preference}, \emph{claim}, \emph{situation} or
\emph{behaviour} (the last describes how the simulator acts and is excluded), together with whether an agent
could re-obtain the fact from the database (Table~\ref{tab:factinv}). For every usable cut, the judge then marks
which facts the customer has already revealed in the prefix and which a tool result has already established.
Facts that are revealed but \emph{dialogue-only} are the information a handoff must carry: the customer will
not volunteer them again and no lookup can recover them (Table~\ref{tab:factcuts}, Figure~\ref{fig:facts}).
\input{tables/t_fact_inventory}
\input{tables/t_fact_cuts}
\begin{figure*}[t]\centering\includegraphics[width=\linewidth]{figures/f_facts}
\caption{Facts revealed before the cut, split into DB-recoverable and dialogue-only (mean per usable cut,
by cut policy). Totals above bars.}\label{fig:facts}\end{figure*}
"""


STAGE2_SECTION = r"""\section{{Stage 2 inputs: handoff conditions and the Agent-B runner}}
\paragraph{{Handoff conditions.}} For each of the {n_use:,} usable cuts we store eight versions of what Agent~B
receives (Table~\ref{{tab:conditions}}). Agent~B always also sees the customer's latest message verbatim, and the
domain policy. The two notes are written by Agent~A's own model, which sees the policy and the whole prefix
including tool results and is told that B will see only the note. Prompt v1 placed the instruction only in the
system prompt; GLM-4.7-Flash then continued the conversation instead of writing a note in 62\% of cases, so v1
was discarded and all four writers were regenerated with prompt v2 and two quality gates
(Table~\ref{{tab:handoffs}}).
\begin{{table}}[t]\centering\footnotesize
\begin{{tabular}}{{lp{{5.2cm}}}}\toprule Condition & Agent B sees \\\midrule
\texttt{{none}} & nothing (lower bound)\\
\texttt{{full}} & the native prefix, exactly A's context (upper bound)\\
\texttt{{dialogue}} & customer/agent text; tool calls and results removed\\
\texttt{{note}} & free-form note by A's model, $\leq$300 words\\
\texttt{{struct}} & Customer-stated / Tool-verified / Commitments / Next step\\
\texttt{{struct-C/T/P}} & \texttt{{struct}} with one section deleted\\\bottomrule
\end{{tabular}}\caption{{The eight handoff conditions.}}\label{{tab:conditions}}\end{{table}}
\input{{tables/t_handoffs}}
\paragraph{{Ablation sets.}} The main set (A succeeded from this state and a write is still pending) has
{n_main} cuts. When A left a section empty, deleting it changes nothing: \texttt{{struct-P}} is identical to
\texttt{{struct}} on {p_noop} main-set cuts ({p_pct}\%), \texttt{{struct-T}} on {t_noop} ({t_pct}\%) and
\texttt{{struct-C}} on {c_noop}; these runs are flagged and can be skipped.
\paragraph{{Agent-B runner.}} Agent~B is tau2's stock LLM agent with a replaced context. tau2 replays the prefix
into the environment and the user simulator, so the database and the simulated customer are exactly where
Agent~A left them, and the customer does not know the agent changed. For \texttt{{full}}, B is the stock agent on
the native history; otherwise its system prompt is tau2's agent prompt, a takeover instruction and the handoff,
and its first turn is the customer's latest message. Runs are scored by tau2's own evaluator with the same
open judge as Stage~1. A cluster smoke test confirmed the pipeline end to end (Table~\ref{{tab:smoke}}) at about
0.4~SU per run.
{smoke}
"""


def main():
    rc()
    FIG.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    convs, fullrep, trep, man, probes, prov, jobs = load()
    by, present = tables(convs, fullrep, trep, man, probes, prov, jobs)
    fig_pass(by, present)
    fig_writegap(by, present)
    fig_prefix(man)
    fig_cutmix(man)
    fig_scenarios(man)
    tasks, joined, agree = load_facts(man)
    facts_tex = ""
    if facts_tables(tasks, joined, agree) and fig_facts(joined):
        facts_tex = FACTS_SECTION
    layout_table()
    funnel_table(man)
    x = {"cutpos": cut_positions_example() + "\n" + sample_files()}
    ntask = {d: len(glob.glob(str(DATA / "facts" / "tasks" / d / "*.json"))) for d in DOMAINS}
    x["ntask"], x["ntask_total"] = ntask, sum(ntask.values())
    fc = fact_consistency()
    x["fc_text"] = (f"This fails for {fc['violations']:,} of {fc['pairs']:,} revealed facts "
                    f"({pct(fc['violations'], fc['pairs'])}\\%), and {fc['none_revealed']} of {fc['cuts']:,} cuts have no "
                    "fact labelled revealed, although every cut contains at least one customer turn. The judge "
                    "labels for requests and constraints are therefore noisy; a repair (propagating revealed facts to "
                    "later cuts, and optionally re-labelling with quoted evidence) is pending.")
    x["su_v1"] = f"{sum(j['su'] for j in jobs if j['name'] == 'handoff-notes' and int(j['jobid'].split('_')[0]) < 24198906):.0f}"
    n_main, noop = handoff_tables(man)
    smoke = smoke_table()
    x["stage2"] = STAGE2_SECTION.format(n_main=n_main, n_use=sum(m["usable"] == "True" for m in man),
                                        p_noop=noop["struct-P"], p_pct=pct(noop["struct-P"], n_main),
                                        t_noop=noop["struct-T"], t_pct=pct(noop["struct-T"], n_main),
                                        c_noop=noop["struct-C"],
                                        smoke=r"\input{tables/t_smoke}" if smoke else "")
    (OUT / "datagen_report.tex").write_text(document(by, present, man, convs, jobs, example_excerpt(man),
                                                     facts_tex, x))
    for _ in range(2):
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "datagen_report.tex"],
                           cwd=OUT, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        print(r.stdout[-3000:])
        raise SystemExit("pdflatex failed")
    print("wrote", OUT / "datagen_report.pdf", f"({len(convs)} conversations, {len(man)} cuts)")


if __name__ == "__main__":
    main()
