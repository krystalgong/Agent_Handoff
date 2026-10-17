"""Verify evidence preservation, receiver isolation and actual A state restoration."""

import hashlib
import json

import pytest

from flight_data.generate import PROJECT, digest, load_source, make_environment
from flight_data.paired import build_note, restore_a
from flight_data.receiver import run_receiver

DATA = PROJECT / "outputs/airline_live_20"


@pytest.mark.skipif(
    not DATA.exists(),
    reason="Historical 20-case artifacts were archived by the F-only cleanup",
)
def test_plain_note_exact_dialogue_and_spans_without_research_metadata():
    record = json.loads((DATA / "conversations/airline_001.json").read_text())
    annotation = json.loads((DATA / "annotations/airline_001.json").read_text())
    trace = json.loads((DATA / "tool_traces/airline_001.json").read_text())
    before = digest(annotation)
    note, mapping = build_note(record, trace, annotation)
    dialogue = [s for s in mapping["segments"] if s["source_kind"] == "dialogue"]
    assert len(dialogue) == len(record["messages"])
    for message, segment in zip(record["messages"], dialogue, strict=True):
        assert segment["source_message_ids"] == [message["id"]]
        assert note[segment["start"] : segment["end"]] == message["content"]
        for item in segment["information_items"]:
            assert item["item_id"] not in note
            for span in item["note_spans"]:
                assert note[span["start"] : span["end"]] == span["text"]
    assert {
        s["source_trace_index"]
        for s in mapping["segments"]
        if s["source_kind"] == "tool_result"
    } == set(range(len(trace)))
    assert mapping["note_sha256"] == hashlib.sha256(note.encode()).hexdigest()
    assert all(
        key not in note
        for key in [
            "item_id",
            "canonical_item_id",
            "recoverable",
            "context_message_ids",
        ]
    )
    assert digest(annotation) == before
    assert "Customer name:" in note and "Flight:" in note


@pytest.mark.skipif(
    not DATA.exists(),
    reason="Historical 20-case artifacts were archived by the F-only cleanup",
)
def test_restore_actual_a_history_tools_and_final_cutoff_once():
    record = json.loads((DATA / "conversations/airline_002.json").read_text())
    trace = json.loads((DATA / "tool_traces/airline_002.json").read_text())
    provenance = json.loads((DATA / "llm_provenance.json").read_text())
    history, audit = restore_a(record, trace, provenance)
    assert history[-1].role == "user"
    assert history[-1].content == record["messages"][-1]["content"]
    assert sum(m.role == "user" for m in history) == 4
    calls = [c.id for m in history if m.role == "assistant" for c in m.tool_calls or []]
    assert calls == [t["call"]["id"] for t in trace]
    tools = [m for m in history if m.role == "tool"]
    assert [m.error for m in tools] == [t["result"]["error"] for t in trace]
    assert len(history) == len(audit["restored_history"])


def test_b_sees_only_note_and_a_preserves_previous_history(monkeypatch):
    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import AssistantMessage, UserMessage

    db, _, _ = load_source(PROJECT / "tau2-bench")
    captured = []

    def reply(self, incoming, state):
        captured.append(([m.content for m in state.messages], incoming.content))
        return AssistantMessage(
            role="assistant", content="No action taken; authorization is missing."
        ), state

    monkeypatch.setattr(LLMAgent, "generate_next_message", reply)
    note = "Customer name: Test. Flight: ABC. Request: review only."
    b = run_receiver(
        make_environment(db),
        {"conversation_id": "research-id", "content": note},
        "fake",
        42,
        None,
        accept_text_final=True,
    )
    assert captured[-1] == ([], note)
    assert b["termination"] == "final_response"
    assert b["final_response"] and b["customer_turns_after_handoff"] == 0
    history = [
        UserMessage(role="user", content="Original first request"),
        AssistantMessage(role="assistant", content="Original answer"),
        UserMessage(role="user", content="Original cutoff request"),
    ]
    a = run_receiver(
        make_environment(db),
        {"content": note},
        "fake",
        42,
        None,
        initial_history=history,
        accept_text_final=True,
    )
    assert captured[-1] == (
        ["Original first request", "Original answer"],
        "Original cutoff request",
    )
    assert a["customer_turns_after_handoff"] == 0
    assert history[-1].content == "Original cutoff request"  # input history not popped


def test_empty_tool_results_and_arguments_are_explicit():
    from flight_data.paired import readable

    assert readable([]) == "[]"
    assert readable({}) == "{}"
    assert readable({"flights": []}) == "Flights: []"
    assert readable([[]]) == "Entry 1:\n  []"
