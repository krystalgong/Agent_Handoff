"""Check real local inference and tool calling without using benchmark data."""

import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:11434"
MODEL = "qwen3.5:9b"


def request(path: str, data: dict | None = None) -> dict:
    """Call the local server; model loading may take a few minutes on first use."""
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(
        BASE + path, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=240) as response:
        return json.load(response)


def main() -> None:
    """Require an actual structured tool call and a grounded follow-up reply."""
    version = request("/api/version")
    tools = [
        {
            "type": "function",
            "function": {
                "name": "lookup_booking",
                "description": "Return the status of a booking by its booking ID.",
                "parameters": {
                    "type": "object",
                    "properties": {"booking_id": {"type": "string"}},
                    "required": ["booking_id"],
                },
            },
        }
    ]
    messages = [
        {
            "role": "system",
            "content": "Use lookup_booking to answer booking-status requests. Do not invent booking facts. After a tool result, report its booking status in one sentence.",
        },
        {"role": "user", "content": "Please look up the status of booking TEST123."},
    ]
    options = {
        "model": MODEL,
        "temperature": 0,
        "max_tokens": 256,
        "reasoning_effort": "none",
        "stream": False,
        "tools": tools,
    }
    print(
        "Checking real local model inference and structured tool calling...", flush=True
    )
    first = request("/v1/chat/completions", {**options, "messages": messages})
    message = first["choices"][0]["message"]
    calls = message.get("tool_calls") or []
    if len(calls) != 1:
        raise ValueError("Model did not emit exactly one structured tool call")
    call = calls[0]
    arguments = json.loads(call["function"]["arguments"])
    if call["function"]["name"] != "lookup_booking" or arguments != {
        "booking_id": "TEST123"
    }:
        raise ValueError("Incorrect tool name or booking ID")
    messages.append(message)
    messages.append(
        {
            "role": "tool",
            "tool_call_id": call["id"],
            "content": json.dumps({"booking_id": "TEST123", "status": "confirmed"}),
        }
    )
    second = request("/v1/chat/completions", {**options, "messages": messages})
    answer = second["choices"][0]["message"]
    if (
        answer.get("tool_calls")
        or "confirmed" not in (answer.get("content") or "").lower()
    ):
        raise ValueError("Model did not use the provided tool result correctly")
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "status": "passed",
        "model": MODEL,
        "runtime": version,
        "endpoint": BASE + "/v1",
        "structured_tool_call": call,
        "tool_result_followup": answer["content"],
        "test_scope": "Synthetic connectivity/tool-format check, not a tau benchmark episode or performance score",
        "model_inventory": request("/api/tags"),
        "loaded_models": request("/api/ps"),
    }
    (ROOT / "outputs/local_model_check.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print("Passed: local inference, tool name/arguments, and tool-result follow-up.")
    print(answer["content"])


if __name__ == "__main__":
    main()
