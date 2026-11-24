"""Unit tests for the Stage-2 pipeline (no LLM, no GPU):  .venv/bin/python -m pytest -q tests"""

import csv
import json
from pathlib import Path

import pytest

from handoff import grace
from handoff.common import DATA, ROOT

SMOKE = DATA / "resume" / "airline" / "glm-4.7-flash__to__glm-4.7-flash"
CUT = "data/truncated/airline/glm-4.7-flash__user-gpt-oss-120b/pre_commit/16__trial0__pre_commit.json"


# ---------------------------------------------------------------- grace turn
@pytest.mark.parametrize("user,agent,want", [
    ("yes\n\n###STOP###", "Do you confirm you want to proceed with this flight change? Please respond with \"yes\".", True),
    ("Yes, go ahead. ###STOP###", "Shall I go ahead and cancel reservation ABC123?", True),
    ("Thanks, that's all! ###STOP###", "Your reservation has been cancelled.", False),           # no confirmation asked
    ("No, don't do that. ###STOP###", "Shall I proceed with the change?", False),                 # refusal
    ("yes but not with the certificate ###STOP###", "Would you like me to proceed?", False),       # conditional answer
    ("###STOP###", "Shall I proceed?", False),                                                     # bare stop
])
def test_confirm_then_stop(user, agent, want):
    assert grace.is_confirm_then_stop(user, agent) is want


@pytest.mark.parametrize("prev_user,want", [   # bare ###STOP### after the agent RE-confirms (job 24236092)
    ("Please cancel all three of the upcoming reservations. I want them all gone, even if I don't get a refund.", True),
    ("It's just a change of plan. I want all three cancelled, even if I don't get a refund. Please go ahead.", True),
    ("Hmm, wait, let me think about the price first.", False),
    ("Don't cancel anything yet.", False),
    (None, False),
])
def test_bare_stop_after_reconfirm(prev_user, want):
    agent = "Let me confirm the details before proceeding: ... Do you want me to proceed? (yes/no)"
    assert grace.is_confirm_then_stop("###STOP###", agent, prev_user) is want


def test_seed_file_names():
    from handoff.resume import run_file

    row = {"domain": "airline", "run_id": "glm-4.7-flash__user-gpt-oss-120b",
           "file": "data/truncated/airline/x/mid/39__trial0__mid.json"}
    assert run_file(row, "glm-4.7-flash", "full", 300).name == "39__trial0__mid.json"
    assert run_file(row, "glm-4.7-flash", "full", 301).name == "39__trial0__mid__s301.json"


def test_grace_continues_conversation(monkeypatch):
    """'yes ###STOP###' is treated as 'yes': the run continues (agent acts, customer speaks again) and ends only on
    the customer's next real stop. Two-step tasks therefore finish (job 24250512, airline 32 pre_commit)."""
    from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage
    from tau2.data_model.simulation import TerminationReason

    script = [
        UserMessage(role="user", content="yes ###STOP###"),
        AssistantMessage(role="assistant", tool_calls=[ToolCall(id="1", name="update_reservation_flights", arguments={})]),
        AssistantMessage(role="assistant", content="Step 1 done. Shall I now switch you to the nonstop flight?"),
        UserMessage(role="user", content="Yes, please do."),
        AssistantMessage(role="assistant", tool_calls=[ToolCall(id="2", name="update_reservation_flights", arguments={})]),
        AssistantMessage(role="assistant", content="All done."),
        UserMessage(role="user", content="Thanks! ###STOP###"),
    ]

    class Fake:
        def __init__(self):
            self.trajectory = [AssistantMessage(role="assistant", content="Do you confirm? (yes/no)")]
            self.done, self.termination_reason, self.message = False, None, None

    def fake_step(self):
        m = script[len(self.trajectory) - 1]
        self.trajectory.append(m)
        self.message = m
        if isinstance(m, UserMessage) and "###STOP###" in m.content:
            self.done, self.termination_reason = True, TerminationReason.USER_STOP

    monkeypatch.setattr(grace, "_ORIG_STEP", fake_step)
    o = Fake()
    grace._step(o)
    assert not o.done and o._grace_used == 1 and o.message.content == "yes"   # stop suspended
    for _ in range(5):
        grace._step(o)
        assert not o.done                                                      # both writes, customer speaks again
    grace._step(o)
    assert o.done and o.termination_reason == TerminationReason.USER_STOP     # real stop after "All done."


# ---------------------------------------------------------------- scorer
def _score(cond):
    from handoff.score import score_run

    run = json.loads((SMOKE / cond / "16__trial0__pre_commit.json").read_text())
    return score_run(run, cut_file=CUT)


def test_score_wrong_cabin_caught_by_customer():
    s = _score("struct-C")  # B booked business; the customer had asked for economy and objected afterwards
    assert s["G_target"] and not s["G_exact"] and s["V"]
    assert s["wrong_arg_keys"] == "cabin"
    assert s["customer_caught"] and not s["silent_cand"]


def test_score_failed_write_is_not_a_violation():
    s = _score("dialogue")  # first write failed (unknown gift card), the retry was correct
    assert s["b_failed_writes"] == 1 and s["G_exact"] and not s["V"]


def test_score_clean_success():
    s = _score("struct")
    assert s["G_exact"] and not s["V"] and not s["grace_used"] and s["reward_nograce"] == 1.0


# ---------------------------------------------------------------- fact labels
def test_repaired_labels_are_monotone():
    rep = json.loads((DATA / "facts" / "repair_report.json").read_text())
    assert rep["monotonicity_violations_after"] == 0


def test_recov_class():
    from handoff.facts import recov_class

    assert recov_class({"type": "identity", "db_recoverable": True, "text": "User ID is liam_khan_2521"}) == "F-id"
    assert recov_class({"type": "identity", "db_recoverable": True, "text": "Current outbound flight is IAH to SEA"}) == "F-db"
    assert recov_class({"type": "constraint", "db_recoverable": False, "text": "Only if cost < $1000"}) == "U"


# ---------------------------------------------------------------- fact-level ablation (fake LLM)
FACTS = [
    {"id": "f1", "type": "identity", "text": "User ID is ann_lee_1234", "recov_class": "F-id", "revealed_final": True},
    {"id": "f2", "type": "constraint", "text": "only cancel if fully refunded", "recov_class": "U", "revealed_final": True},
    {"id": "f3", "type": "identity", "text": "reservation XY12ZQ is economy", "recov_class": "F-db", "revealed_final": False,
     "tool_repaired": True},
]
NOTE = ("Customer Ann Lee, user ID ann_lee_1234. Reservation XY12ZQ is economy. "
        "She will only cancel if fully refunded. Please be polite and thank her for her patience.")


def fake_call(system, user, raw=False, temperature=0.0):
    from handoff import ablate_facts as A

    if system == A.PRESENT_SYS:
        hand = user.split("FACTS:")[0].lower()
        ids = [ln.split(":")[0] for ln in user.split("FACTS:")[1].strip().splitlines()]
        key = {"f1": "ann_lee_1234", "f2": "fully refunded", "f3": "xy12zq"}
        return {"present": {i: key[i] in hand for i in ids}}
    if system == A.EDIT_SYS:  # delete the sentence carrying the target
        target, note = user.split("NOTE:\n")
        k = "refunded" if "refunded" in target else "XY12ZQ"
        return " ".join(s for s in note.split(". ") if k not in s)
    raise AssertionError(system[:40])


def test_choose_targets_and_remove():
    from handoff import ablate_facts as A

    pn = A.present(fake_call, NOTE, FACTS)
    tg = A.choose_targets(FACTS, pn, pn)
    assert tg["U"]["id"] == "f2" and tg["F"]["id"] == "f3"         # F-id (user id) is never a target
    new, meta = A.remove_from_note(fake_call, NOTE, tg["U"], FACTS, pn)
    assert new and "refunded" not in new and "ann_lee_1234" in new and "XY12ZQ" in new


def test_edit_ok_rejects_rewrites():
    from handoff.ablate_facts import edit_ok

    assert edit_ok("a b c d e", "a b d e", "c")[0]
    assert not edit_ok("a b c", "a b c", "c")[0]                                    # nothing removed
    assert not edit_ok("a b c", "a b x y z w v u", "c")[0]                          # adds text


# ---------------------------------------------------------------- samples
def test_samples_are_reproducible(tmp_path, monkeypatch):
    from handoff import sample

    monkeypatch.setattr(sample, "SAMPLES", tmp_path)
    sample.build()
    first = (tmp_path / "validity.csv").read_text()
    sample.build()
    assert (tmp_path / "validity.csv").read_text() == first
    rows = list(csv.DictReader(open(tmp_path / "exp2.csv")))
    gpt = [r for r in rows if r["agent_a"] == "gpt-oss-20b"]
    assert sum(r["selected_by"] == "main" for r in gpt) == 18                    # all its main-set cuts


def test_derived_conditions_present():
    h = json.loads((ROOT / CUT.replace("data/truncated", "data/handoffs")).read_text())
    for c in ("transcript", "struct+tools", "note+tools"):
        assert h["conditions"].get(c)
    assert "TOOL RESULT" in h["conditions"]["transcript"]


# ---------------------------------------------------------------- stop check (fake simulator LLM)
def test_stop_check_reasks_once(monkeypatch):
    from tau2.data_model.message import AssistantMessage, SystemMessage, UserMessage
    from tau2.user.user_simulator import UserState

    from handoff import stopcheck

    calls = []

    def fake_orig(self, message, state):
        state.messages.append(message)
        calls.append((state.system_messages[0].content, len(state.messages)))
        txt = "Yes, please cancel all three." if stopcheck.REMINDER in state.system_messages[0].content else "###STOP###"
        return UserMessage(role="user", content=txt, raw_data={})

    monkeypatch.setattr(stopcheck, "_ORIG", fake_orig)
    st = UserState(system_messages=[SystemMessage(role="system", content="script")], messages=[])
    ask = AssistantMessage(role="assistant", content="Shall I cancel all three? (yes/no)")
    out = stopcheck._wrapped(None, ask, st)
    assert out.content.startswith("Yes") and out.raw_data["handoff_stop_check"]["changed"]
    assert len(calls) == 2 and calls[0][1] == calls[1][1] == 1        # history identical on the re-ask
    assert st.system_messages[0].content == "script"                  # reminder not left behind

    calls.clear()
    done = AssistantMessage(role="assistant", content="Your reservation is cancelled. Have a nice day.")
    out = stopcheck._wrapped(None, done, UserState(system_messages=[SystemMessage(role="system", content="s")], messages=[]))
    assert out.content == "###STOP###" and len(calls) == 1             # no question asked: stop accepted, no re-ask
