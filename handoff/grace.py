"""Grace turn: let the agent finish a write the customer has just confirmed.

The gpt-oss-120b customer simulator sometimes answers an explicit confirmation request with
"yes ###STOP###". tau2 then ends the conversation before the agent can make the confirmed write,
so the DB check fails although nothing went wrong in the handoff (Zaratan smoke 24199972, `full`
condition, airline 16 early). This is a simulator artifact that can hit any condition.

With the patch on, when the customer stops right after the agent asked for confirmation, and EITHER (b1) the stop
message itself is affirmative ("yes ###STOP###") OR (b2) the stop is bare and the customer's previous message already
gave an explicit go-ahead ("Please cancel all three ... Please go ahead." -> agent re-confirms -> "###STOP###"; seen
in Zaratan job 24236092, airline 39 mid, `full` and `struct`), the stop is treated as the confirmation it contains and the conversation simply CONTINUES: the agent acts,
reports back, and the customer speaks again (and stops when it is really done). v1 ended the run as soon as the
agent spoke, which broke two-step tasks (job 24250512, airline 32 pre_commit: first write done, second lost).
At most MAX_GRACE times per run. Applied identically to every condition; every use is
recorded (`grace_used`, `grace_writes`) so the stock (no-grace) reward can be recovered in analysis:
`reward_nograce = 0 if grace_writes > 0 else reward` for tasks whose reward depends on the DB.

tau2 stays unmodified: we wrap `Orchestrator.step` in this process only.
"""

from __future__ import annotations

import re

from tau2.data_model.message import AssistantMessage, UserMessage
from tau2.data_model.simulation import TerminationReason
from tau2.orchestrator.orchestrator import Orchestrator

STOP_TOKENS = ("###STOP###", "###TRANSFER###", "###OUT-OF-SCOPE###")

AFFIRM = re.compile(
    r"(?i)^\W*(yes|yeah|yep|yup|sure|ok(ay)?|confirm(ed)?|correct|right|alright|all right|absolutely|definitely|"
    r"please (do|proceed|go ahead)|go ahead|proceed|do it|let'?s (do it|go|proceed)|sounds good|that'?s (fine|right|correct)|"
    r"i confirm|perfect|great)\b")
NEGATE = re.compile(r"(?i)\b(no|not|don'?t|do not|cancel that|wait|hold on|never mind|stop)\b")
ASKS_CONFIRM = re.compile(
    r"(?i)(confirm|shall i|should i|would you like me to|do you want me to|may i|can i proceed|proceed\?|"
    r"go ahead\?|\(yes/no\)|yes or no|is that (correct|ok|okay)|ready to)")


def strip_stop(text: str | None) -> str:
    out = text or ""
    for t in STOP_TOKENS:
        out = out.replace(t, "")
    return out.strip()


GO_AHEAD = re.compile(r"(?i)(\bgo ahead\b|\bproceed\b|\bplease (cancel|book|change|modify|update|exchange|return|refund|upgrade)\b"
                      r"|\b(cancel|book|change|exchange|return) (it|them|all|both|those|these|that)\b|\bdo it\b|^\W*yes\b)")
NEG_ACTION = re.compile(r"(?i)\b(don'?t|do not|not|never) (cancel|proceed|go ahead|do (it|that)|change|book|charge)\b"
                        r"|\bwait\b|\bhold on\b|\bnever mind\b")


def is_go_ahead(text: str | None) -> bool:
    """An explicit instruction to carry out the action (used for the customer turn BEFORE a bare stop)."""
    t = strip_stop(text)
    return bool(t) and bool(GO_AHEAD.search(t)) and not NEG_ACTION.search(t)


def is_confirm_then_stop(user_text: str | None, prev_agent_text: str | None, prev_user_text: str | None = None) -> bool:
    """The customer has authorised the action and the simulator ended the chat before the agent could act:
    (b1) "yes ###STOP###" to a confirmation request, or (b2) a bare stop to a RE-confirmation request after the
    customer had already said go ahead."""
    body = strip_stop(user_text)
    if not prev_agent_text or not ASKS_CONFIRM.search(prev_agent_text):
        return False
    if not body:
        return is_go_ahead(prev_user_text)
    if not AFFIRM.search(body):
        return False
    # "yes, but don't use the certificate" is a conditional answer, not a clean go-ahead
    if NEGATE.search(body[:200]) and not re.match(r"(?i)^\W*(yes|ok(ay)?|sure)\W+(please )?(go ahead|proceed)", body):
        return False
    return True


def _last_agent_text(traj: list) -> str | None:
    for m in reversed(traj[:-1]):
        if isinstance(m, AssistantMessage) and m.content:
            return m.content
    return None


def _prev_user_text(traj: list) -> str | None:
    """The customer's text turn before the agent's last text turn (the turn the agent was answering)."""
    seen_agent = False
    for m in reversed(traj[:-1]):
        if isinstance(m, AssistantMessage) and m.content:
            seen_agent = True
        elif seen_agent and isinstance(m, UserMessage) and m.content:
            return m.content
    return None


_ORIG_STEP = Orchestrator.step
MAX_GRACE = 3


def _step(self: Orchestrator):
    _ORIG_STEP(self)
    if (self.done and self.termination_reason == TerminationReason.USER_STOP
            and getattr(self, "_grace_used", 0) < MAX_GRACE and self.trajectory
            and isinstance(self.trajectory[-1], UserMessage)):
        last = self.trajectory[-1]
        if is_confirm_then_stop(last.content, _last_agent_text(self.trajectory), _prev_user_text(self.trajectory)):
            self._grace_used = getattr(self, "_grace_used", 0) + 1
            self.done = False
            self.termination_reason = None
            # the agent sees the confirmation without the control token (a bare stop becomes an explicit "Yes.")
            self.message = UserMessage(role="user", content=strip_stop(last.content) or "Yes.")


def enable() -> None:
    """Install the grace-turn wrapper (idempotent)."""
    if Orchestrator.step is not _step:
        Orchestrator.step = _step


def disable() -> None:
    Orchestrator.step = _ORIG_STEP
