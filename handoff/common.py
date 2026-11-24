"""Shared paths, tool-type lookups and message helpers for the handoff pipeline.

Everything here reads tau2-bench (external/tau2-bench, unmodified) through its
public Python API, so tool classification always matches the benchmark code.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
TAU2_DIR = ROOT / "external" / "tau2-bench"
DATA = ROOT / "data"
RAW = DATA / "raw"  # one tau2 results.json per (domain, agent, user, trial-set)
FULL = DATA / "full"  # one file per complete conversation
TRUNC = DATA / "truncated"  # one file per (conversation, cut policy)
VERIFY = DATA / "verification"
CONFIGS = ROOT / "configs"

# Agent tools that end the conversation; never allowed inside a prefix either.
TERMINAL_TOOLS = {"transfer_to_human_agents"}


def load_yaml(path: Path | str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def slug(name: str) -> str:
    """Filesystem-safe model / task name."""
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", name.split("/")[-1] if "/" in name else name)
    return s.strip("-")[:80]


def task_slug(task_id: str) -> str:
    """tau2 telecom ids look like '[mms_issue]a|b|c[PERSONA:Easy]' -> keep it readable but short."""
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", task_id).strip("_")
    if len(s) > 90:
        import hashlib

        s = s[:70] + "_" + hashlib.sha1(task_id.encode()).hexdigest()[:10]
    return s


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=str, ensure_ascii=False)
    tmp.replace(path)


# --------------------------------------------------------------------------- #
# Tool classification (from tau2's @is_tool decorators)
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=None)
def tool_types(domain: str) -> dict[str, dict[str, tuple[str, bool]]]:
    """{'agent': {tool: (type, mutates_state)}, 'user': {...}} for a domain."""
    from tau2.environment.toolkit import MUTATES_STATE_ATTR, TOOL_TYPE_ATTR
    from tau2.registry import registry

    env = registry.get_env_constructor(domain)()

    def _types(tk):
        if tk is None:
            return {}
        return {
            n: (getattr(f, TOOL_TYPE_ATTR).value, bool(getattr(f, MUTATES_STATE_ATTR)))
            for n, f in tk.tools.items()
        }

    return {"agent": _types(env.tools), "user": _types(getattr(env, "user_tools", None))}


def is_agent_write(domain: str, tool_name: str) -> bool:
    t = tool_types(domain)["agent"].get(tool_name)
    return t is not None and (t[0] == "write" or t[1])


# --------------------------------------------------------------------------- #
# Message helpers on plain dicts (the on-disk format)
# --------------------------------------------------------------------------- #
def msg_tool_calls(m: dict) -> list[dict]:
    return m.get("tool_calls") or []


def is_agent_msg(m: dict) -> bool:
    return m.get("role") == "assistant"


def agent_writes_in(domain: str, msgs: list[dict]) -> list[str]:
    out = []
    for m in msgs:
        if is_agent_msg(m):
            for tc in msg_tool_calls(m):
                if is_agent_write(domain, tc["name"]) or tc["name"] in TERMINAL_TOOLS:
                    out.append(tc["name"])
    return out


def render_transcript(msgs: list[dict], header: str = "", mark_at: int | None = None) -> str:
    """Human-readable transcript; `mark_at` draws the handoff line before that index."""
    lines = [header] if header else []
    for i, m in enumerate(msgs):
        if mark_at is not None and i == mark_at:
            lines.append("\n" + "=" * 30 + " HANDOFF CUT (Agent A stops here) " + "=" * 30 + "\n")
        role = m.get("role", "?").upper()
        if role == "TOOL":
            who = "TOOL->" + ("AGENT" if m.get("requestor") == "assistant" else "USER")
            content = str(m.get("content", ""))
            if len(content) > 600:
                content = content[:600] + " …[truncated]"
            lines.append(f"[{i:03d}] {who}: {content}")
            continue
        role = {"ASSISTANT": "AGENT"}.get(role, role)
        if m.get("content"):
            lines.append(f"[{i:03d}] {role}: {m['content']}")
        for tc in msg_tool_calls(m):
            lines.append(f"[{i:03d}] {role} CALLS {tc['name']}({json.dumps(tc.get('arguments', {}))})")
    return "\n".join(lines) + "\n"
