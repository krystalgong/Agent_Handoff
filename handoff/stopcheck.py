"""Stop check: re-ask the simulated customer once when it ends the chat with a bare ###STOP### right after a question.

Root cause found in Zaratan job 24246735: gpt-oss-120b (the customer simulator, reasoning_effort=low) sometimes
emits a bare "###STOP###" although its own reasoning says it is answering the agent ("So say all three",
"just confirm", "We need to confirm"). 21 of 30 bare stops in the first cluster runs had reasoning that intended
to confirm or answer. The conversation then ends before the agent can act. This hits Agent A and Agent B alike
(data generation: ~16-20% of A's airline/retail failures end with a confirmation followed by a stop).

With the check on: if the customer's ENTIRE reply is "###STOP###" AND the agent's message it answers asks a
question (contains "?" or a confirmation request), the simulator is called once more, at temperature 0, with this
reminder appended to its system prompt (the conversation itself is unchanged):
    REMINDER
The second reply replaces the first, whatever it is (a second "###STOP###" is accepted as a real stop). Every
re-ask is recorded in the reply's raw_data["handoff_stop_check"] and in $HANDOFF_STOPCHECK_LOG (jsonl).
A legitimate stop ("anything else?" -> "###STOP###" when the task is done) is normally repeated on the re-ask,
so it is kept. Enable with `resume.py --stop-check` (Agent B) or HANDOFF_STOP_CHECK=1 (Agent A via tau2_launch).
tau2 stays unmodified: UserSimulator._generate_next_message is wrapped in this process only.
"""

from __future__ import annotations

import json
import os
import re
import time

from tau2.data_model.message import AssistantMessage, SystemMessage, UserMessage
from tau2.user.user_simulator import UserSimulator

REMINDER = ("Note: your draft reply was only ###STOP###, which ends the conversation immediately. Use ###STOP### "
            "only if everything you wanted is already done. If the agent has just asked you a question or asked you "
            "to confirm something you want, answer the agent instead (for example, confirm), following your "
            "instructions.")
__doc__ = __doc__.replace("    REMINDER", "    " + REMINDER)

ASKS = re.compile(r"\?|(?i:\bconfirm\b|\bshall i\b|\bwould you like\b|\bdo you want\b|\bplease (reply|respond|let me know)\b)")
_ORIG = UserSimulator._generate_next_message


def bare_stop(text: str | None) -> bool:
    return (text or "").strip() == "###STOP###"


def asks_something(msg) -> bool:
    return isinstance(msg, AssistantMessage) and bool(msg.content) and bool(ASKS.search(msg.content))


def _wrapped(self: UserSimulator, message, state) -> UserMessage:
    n_before = len(state.messages)
    out = _ORIG(self, message, state)
    if not (bare_stop(out.content) and not out.tool_calls and asks_something(message)):
        return out
    # _ORIG appended the incoming agent message to state.messages; keep it, re-generate with the reminder
    orig_sys = state.system_messages
    try:
        sys_msgs = list(orig_sys)
        if sys_msgs and isinstance(sys_msgs[0], SystemMessage):
            sys_msgs[0] = SystemMessage(role="system", content=(sys_msgs[0].content or "") + "\n\n" + REMINDER)
        state.system_messages = sys_msgs
        # _ORIG appends the incoming message again: drop what the first call appended so history stays identical
        del state.messages[n_before:]
        retry = _ORIG(self, message, state)
    finally:
        state.system_messages = orig_sys
    rec = {"first": out.content, "second": retry.content, "changed": not bare_stop(retry.content), "t": time.time()}
    raw = retry.raw_data if isinstance(retry.raw_data, dict) else {}
    retry.raw_data = {**raw, "handoff_stop_check": rec}
    log = os.environ.get("HANDOFF_STOPCHECK_LOG")
    if log:
        with open(log, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
    return retry


def enable() -> None:
    if UserSimulator._generate_next_message is not _wrapped:
        UserSimulator._generate_next_message = _wrapped


def disable() -> None:
    UserSimulator._generate_next_message = _ORIG
