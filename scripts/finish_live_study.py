"""Finish requested stages after the live generator publishes its complete bundle.

Run from project root with the tau2 virtual-environment Python. The generator
publishes manifest.json last. Each completed annotation/review is checkpointed.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
dataset = Path("outputs/airline_live_20")
started = time.monotonic()
while not (dataset / "manifest.json").exists():
    if time.monotonic() - started > 7200:
        raise TimeoutError("No complete live generation bundle after two hours")
    time.sleep(15)

env = dict(
    os.environ,
    OPENAI_API_KEY="ollama",
    LOGURU_LEVEL="CRITICAL",
    LITELLM_LOCAL_MODEL_COST_MAP="True",
)


def run(*args):
    subprocess.run([sys.executable, "-m", *args], check=True, env=env)


run("flight_data.validate", str(dataset), "--expected-count", "20", "--replay")
run(
    "flight_data.provenance",
    "--dataset",
    str(dataset),
    "--logs",
    "outputs/airline_live_20_run/v4",
)
run("flight_data.study", "annotate", "--dataset", str(dataset))
run(
    "flight_data.receiver",
    "--dataset",
    str(dataset),
    "--handoffs",
    str(dataset / "handoffs/handoffs.jsonl"),
    "--model",
    "openai/tau2-qwen3.5-9b",
    "--api-base",
    "http://127.0.0.1:11434/v1",
    "--condition",
    "complete_handoff",
    "--trials",
    "1",
    "--output",
    str(dataset / "receiver"),
)
run("flight_data.study", "review", "--dataset", str(dataset))
run("flight_data.report", "--dataset", str(dataset))
print(
    "Completed all 20 live conversations, customer annotations, complete handoffs, Agent B runs, and outcome reviews.",
    flush=True,
)
