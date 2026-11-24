#!/bin/bash
# Run any pipeline module inside tau2's environment:  ./run.sh generate --domain airline --agent ...
# Uses uv (cluster setup) when available, otherwise the local .venv (python -m venv .venv && pip install -e external/tau2-bench).
cd "$(dirname "$0")"
export UV_FROZEN=1   # tau2 AGENTS.md: plain `uv run` may rewrite uv.lock
if command -v uv >/dev/null 2>&1 && [ -d external/tau2-bench/.venv ]; then
  exec uv run --project external/tau2-bench python -m "handoff.$1" "${@:2}"
fi
exec .venv/bin/python -m "handoff.$1" "${@:2}"
