"""Exercise manual item annotations and the customer-absent receiver harness."""

import json

import pytest
from pydantic import ValidationError

from flight_data.annotations import scaffold, validate_annotation
from flight_data.generate import PROJECT, digest, load_source, make_environment
from flight_data.receiver import (
    full_history_payload,
    run_receiver,
    score_reference,
    summarize,
)


@pytest.fixture(scope="module")
def source():
    return load_source(PROJECT / "tau2-bench")


@pytest.fixture
def conversation():
    return {
        "conversation_id": "example",
        "database_after": "frozen_state",
        "messages": [
            {"id": "m001", "role": "assistant", "content": "What do you need?"},
            {
                "id": "m002",
                "role": "user",
                "content": "My booking is EHGLP3. Do not cancel without a refund.",
            },
        ],
    }


def item_record(conversation):
    record = scaffold(conversation).model_dump()
    quote = "Do not cancel without a refund."
    text = record["customer_messages"][0]["text"]
    start = text.index(quote)
    record["customer_messages"][0]["items"] = [
        {
            "item_id": "i001",
            "proposition": "Cancellation requires a refund.",
            "spans": [{"start": start, "end": start + len(quote), "text": quote}],
            "recoverable": None,
        }
    ]
    return record


def test_annotation_scaffold_is_customer_only_and_unlabeled(conversation):
    record = scaffold(conversation)
    assert len(record.customer_messages) == 1
    assert record.customer_messages[0].message_id == "m002"
    assert record.customer_messages[0].items == []
    assert record.available_lookup_keys == {}


def test_atomic_item_does_not_require_label_until_manual_completion(conversation):
    record = item_record(conversation)
    validate_annotation(record, conversation)
    with pytest.raises(ValueError, match="not manually reviewed"):
        validate_annotation(record, conversation, require_complete=True)
    record["customer_messages"][0]["reviewed"] = True
    with pytest.raises(ValueError, match="Missing manual"):
        validate_annotation(record, conversation, require_complete=True)
    record["customer_messages"][0]["items"][0]["recoverable"] = 0
    validate_annotation(record, conversation, require_complete=True)


@pytest.mark.parametrize("label", [2, -1, True, "1"])
def test_labels_must_be_actual_binary_integers_or_null(conversation, label):
    record = item_record(conversation)
    record["customer_messages"][0]["items"][0]["recoverable"] = label
    with pytest.raises(ValidationError):
        validate_annotation(record, conversation)


def test_label_one_requires_recovery_evidence(conversation):
    record = item_record(conversation)
    record["customer_messages"][0]["items"][0]["recoverable"] = 1
    with pytest.raises(ValueError, match="recovery path"):
        validate_annotation(record, conversation)


def test_customer_item_can_reference_agent_context_without_labeling_agent(conversation):
    record = item_record(conversation)
    item = record["customer_messages"][0]["items"][0]
    item["context_message_ids"] = ["m001"]
    validate_annotation(record, conversation)
    assert len(record["customer_messages"]) == 1
    item["context_message_ids"] = ["missing_message"]
    with pytest.raises(ValueError, match="Unknown context"):
        validate_annotation(record, conversation)


def test_spans_and_source_fingerprint_are_checked(conversation):
    record = item_record(conversation)
    record["customer_messages"][0]["items"][0]["spans"][0]["start"] += 1
    with pytest.raises(ValueError, match="span mismatch"):
        validate_annotation(record, conversation)
    record = item_record(conversation)
    record["source_record_sha256"] = "wrong"
    with pytest.raises(ValueError, match="does not match"):
        validate_annotation(record, conversation)


def test_full_history_baseline_contains_read_trace_not_hidden_grader(conversation):
    payload = full_history_payload(
        conversation,
        [
            {
                "after_message_id": "m002",
                "call": {
                    "name": "get_user_details",
                    "arguments": {"user_id": "example"},
                },
                "result": {"content": "visible tool data"},
            }
        ],
    )
    assert "visible tool data" in payload["content"]
    assert set(payload) == {"conversation_id", "content", "available_lookup_keys"}


def reference_messages(env, task):
    from tau2.data_model.message import AssistantMessage, ToolCall

    messages = []
    for i, action in enumerate(task["evaluation_criteria"]["actions"]):
        call = ToolCall(
            id=f"reference_{i}",
            name=action["name"],
            arguments=action["arguments"],
            requestor=action.get("requestor", "assistant"),
        )
        result = env.get_response(call)
        assert not result.error
        messages.extend([AssistantMessage(role="assistant", tool_calls=[call]), result])
    return messages


def test_native_tau_scoring_accepts_reference_write_and_rejects_noop(source):
    db, tasks, _ = source
    before = digest(db)
    env = make_environment(db)
    messages = reference_messages(env, tasks["40"])
    successful = score_reference(tasks["40"], messages, db, env.get_policy())
    noop = score_reference(tasks["40"], [], db, env.get_policy())
    assert successful["reference_requires_db_change"]
    assert successful["reference_success"] == 1
    assert noop["reference_success"] == 0
    assert digest(db) == before  # Neither gold nor predicted replay mutates source.


def test_native_noop_success_is_flagged_as_no_write_expected(source):
    db, tasks, _ = source
    env = make_environment(db)
    result = score_reference(tasks["0"], [], db, env.get_policy())
    assert result["reference_success"] == 1
    assert not result["reference_requires_db_change"]


def test_receiver_uses_real_write_tools_without_customer_or_hidden_task(
    monkeypatch, source
):
    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import (
        AssistantMessage,
        ToolCall,
        ToolMessage,
        UserMessage,
    )

    db, _, _ = source
    env = make_environment(db)
    captured = []
    responses = iter(
        [
            AssistantMessage(
                role="assistant",
                tool_calls=[
                    ToolCall(
                        id="cancel",
                        name="cancel_reservation",
                        arguments={"reservation_id": "EHGLP3"},
                        requestor="assistant",
                    )
                ],
            ),
            AssistantMessage(
                role="assistant",
                content=json.dumps(
                    {"status": "completed", "report": "Cancelled the booking."}
                ),
            ),
        ]
    )

    def model_reply(self, incoming, state):
        captured.append(incoming)
        assert "cancel_reservation" in {tool.name for tool in self.tools}
        return next(responses), state

    monkeypatch.setattr(LLMAgent, "generate_next_message", model_reply)
    # This tests routing, not policy compliance; the fake model deliberately
    # executes a cancellation. Native policy/constraint correctness is separate.
    result = run_receiver(
        env,
        {"conversation_id": "example", "content": "Visible handoff only."},
        "fake",
        42,
        None,
    )
    assert result["customer_turns_after_handoff"] == 0
    assert result["write_tool_calls"] == 1
    assert env.tools.db.reservations["EHGLP3"].status == "cancelled"
    assert isinstance(captured[0], UserMessage)
    assert isinstance(captured[1], ToolMessage)
    assert len([m for m in result["messages"] if isinstance(m, UserMessage)]) == 1
    assert "evaluation_criteria" not in captured[0].content


def test_success_summary_keeps_unreviewed_and_constraint_metrics_null():
    rows = [
        {
            "conversation_id": "a",
            "reference_success": 1,
            "task_success": None,
            "tool_calls": 2,
            "write_tool_calls": 0,
            "error": None,
        }
    ]
    summary = summarize(rows)
    assert summary["reference_success_rate_diagnostic"] == 1.0
    assert summary["reviewed_task_success_rate"] is None
    assert summary["reviewed_task_success_denominator"] == 0
    assert summary["constraint_violation_rate"] is None
    assert summary["silent_failure_rate"] is None


def test_receiver_preserves_trace_if_model_fails_after_a_tool(monkeypatch, source):
    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import AssistantMessage, ToolCall

    db, _, _ = source
    calls = 0

    def model_reply(self, incoming, state):
        nonlocal calls
        calls += 1
        if calls > 1:
            raise ConnectionError("Simulated provider failure")
        return AssistantMessage(
            role="assistant",
            tool_calls=[
                ToolCall(
                    id="read_before_failure",
                    name="get_user_details",
                    arguments={"user_id": "emma_kim_9957"},
                    requestor="assistant",
                )
            ],
        ), state

    monkeypatch.setattr(LLMAgent, "generate_next_message", model_reply)
    result = run_receiver(
        make_environment(db),
        {"conversation_id": "a", "content": "Review the booking."},
        "fake",
        42,
        None,
    )
    assert result["error"] == "ConnectionError"
    assert result["termination"] == "model_error"
    assert result["tool_calls"] == 1
    assert len(result["messages"]) == 3


def test_invalid_reference_action_is_not_silently_graded(source):
    from copy import deepcopy

    db, tasks, _ = source
    bad = deepcopy(tasks["40"])
    bad["evaluation_criteria"]["actions"][0]["name"] = "nonexistent_tool"
    with pytest.raises(ValueError):
        score_reference(bad, [], db, make_environment(db).get_policy())


def test_pass_power_k_measures_all_attempts_not_best_of_k():
    rows = [
        {
            "conversation_id": "a",
            "reference_success": result,
            "task_success": result,
            "tool_calls": 1,
            "write_tool_calls": 0,
            "error": None,
        }
        for result in [1, 1, 1, 0]
    ]
    summary = summarize(rows)
    assert summary["reviewed_task_success_rate"] == 0.75
    assert summary["reviewed_task_pass_power_k"]["4"] == 0.0
