"""Check real environment behavior, exported data, and the live intake protocol."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

import pytest

from flight_data.generate import (
    PROJECT,
    READY,
    SCENARIOS,
    generate,
    live_conversation,
    load_source,
    lookup,
    make_environment,
    state_hash,
)
from flight_data.validate import validate


@pytest.fixture(scope="module")
def source():
    return load_source(PROJECT / "tau2-bench")


def options(output: Path, count: int = 20) -> argparse.Namespace:
    """Construct the same options used by the CLI."""
    return argparse.Namespace(
        repo=PROJECT / "tau2-bench",
        output=output,
        mode="scripted",
        count=count,
        agent_model=None,
        user_model=None,
        api_base=None,
        seed=42,
        min_customer_turns=4,
        max_model_calls=60,
    )


@pytest.fixture(scope="module")
def batch(tmp_path_factory):
    path = tmp_path_factory.mktemp("flight-data") / "batch"
    generate(options(path))
    return path


def test_complete_batch_replays_in_real_tau_environment(batch):
    report = validate(batch, expected_count=20, replay=True)
    assert report["status"] == "passed"
    assert report["conversations"] == report["unique_source_tasks"] == 20
    assert report["real_tool_replay"]
    assert report["database_writes"] == 0
    assert not report["annotation_fields_present"]


def test_wrong_count_is_rejected(batch):
    with pytest.raises(ValueError, match="batch size"):
        validate(batch, expected_count=19)


def test_never_overwrites_existing_output(batch):
    original = (batch / "conversations.jsonl").read_bytes()
    with pytest.raises(ValueError, match="already exists"):
        generate(options(batch))
    assert (batch / "conversations.jsonl").read_bytes() == original


def test_write_guard_blocks_actual_cancellation(source):
    db, _, _ = source
    env = make_environment(db)
    before = state_hash(env)
    with pytest.raises(ValueError, match="forbids"):
        lookup(env, "cancel_reservation", {"reservation_id": "EHGLP3"}, "bad_call")
    assert state_hash(env) == before


def test_unknown_customer_read_is_not_fabricated(source):
    db, _, _ = source
    with pytest.raises(ValueError, match="Read tool failed"):
        lookup(
            make_environment(db), "get_user_details", {"user_id": "missing"}, "bad_read"
        )


def test_bad_annotation_is_rejected(batch, tmp_path):
    import shutil

    altered = tmp_path / "altered"
    shutil.copytree(batch, altered)
    rows = [
        json.loads(line)
        for line in (altered / "conversations.jsonl").read_text().splitlines()
    ]
    rows[0]["messages"][1]["recoverable"] = 1
    (altered / "conversations.jsonl").write_text("\n".join(map(json.dumps, rows)))
    with pytest.raises(ValueError, match="annotations"):
        validate(altered, expected_count=20)


def test_scenarios_are_real_task_adaptations(source):
    db, tasks, _ = source
    specs = json.loads(SCENARIOS.read_text())
    assert len(specs) == len({spec["task_id"] for spec in specs}) == 20
    for spec in specs:
        task = tasks[spec["task_id"]]
        assert task["initial_state"] is None
        uid = next(uid for uid in db["users"] if uid in spec["opening"])
        if spec["reservation_id"]:
            assert spec["reservation_id"] in db["users"][uid]["reservations"]


def install_fake_participants(monkeypatch, customer_texts, agent_responses=None):
    """Replace only model generation; use real tau messages and airline tools."""
    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import AssistantMessage, UserMessage
    from tau2.user.user_simulator import UserSimulator

    users = iter(customer_texts)
    agents = iter(agent_responses) if agent_responses else None
    captured = {}

    def user_generate(self, incoming, state):
        captured["user_instructions"] = self.instructions
        return UserMessage(role="user", content=next(users)), state

    def agent_generate(self, incoming, state):
        captured["agent_policy"] = self.domain_policy
        captured["agent_tools"] = [tool.name for tool in self.tools]
        if agents:
            return next(agents), state
        return AssistantMessage(
            role="assistant", content="What conditions should be kept?"
        ), state

    monkeypatch.setattr(UserSimulator, "generate_next_message", user_generate)
    monkeypatch.setattr(LLMAgent, "generate_next_message", agent_generate)
    return captured


def test_live_stops_before_another_agent_reply_and_strips_marker(monkeypatch, source):
    db, tasks, _ = source
    captured = install_fake_participants(
        monkeypatch,
        [
            "I'm Emma, emma_kim_9957.",
            "The booking is EHGLP3.",
            "I need a refund if I cancel.",
            f"Please review cancellation with a refund. {READY}",
        ],
    )
    task = deepcopy(tasks["0"])
    task["evaluation_criteria"]["secret_sentinel"] = "DO_NOT_LEAK_GRADER"
    messages, trace = live_conversation(
        task, make_environment(db), "fake-agent", "fake-user", 42, None, 4, 20
    )
    assert len(messages) == 8
    assert messages[-1]["role"] == "user"
    assert READY not in messages[-1]["content"]
    assert trace == []
    assert "DO_NOT_LEAK_GRADER" not in captured["user_instructions"]
    assert "DO_NOT_LEAK_GRADER" not in captured["agent_policy"]
    assert "cancel_reservation" not in captured["agent_tools"]


def test_live_controller_ignores_early_marker_and_keeps_four_replies(
    monkeypatch, source
):
    db, tasks, _ = source
    install_fake_participants(
        monkeypatch,
        [
            f"Cancel please. {READY}",
            "My ID is emma_kim_9957.",
            "Refund only.",
            "Please review cancellation.",
        ],
    )
    messages, _ = live_conversation(
        tasks["0"], make_environment(db), "fake", "fake", 42, None, 4, 20
    )
    assert len(messages) == 8
    assert all("###" not in m["content"] for m in messages)
    assert messages[-1]["content"] == "Please review cancellation."


def test_live_rejects_missing_cutoff(monkeypatch, source):
    db, tasks, _ = source
    install_fake_participants(monkeypatch, ["More context."] * 5)
    with pytest.raises(ValueError, match="No valid final"):
        live_conversation(
            tasks["0"], make_environment(db), "fake", "fake", 42, None, 4, 6
        )


def test_live_routes_read_results_back_to_agent(monkeypatch, source):
    from tau2.data_model.message import AssistantMessage, ToolCall

    db, tasks, _ = source
    responses = [
        AssistantMessage(
            role="assistant",
            content="I will look up your account.",
            tool_calls=[
                ToolCall(
                    id="live_read",
                    name="get_user_details",
                    arguments={"user_id": "emma_kim_9957"},
                    requestor="assistant",
                )
            ],
        )
    ] + [AssistantMessage(role="assistant", content="Please continue.")] * 3
    install_fake_participants(
        monkeypatch,
        [
            "I'm emma_kim_9957.",
            "EHGLP3.",
            "Refund only.",
            f"Please review cancellation. {READY}",
        ],
        responses,
    )
    messages, trace = live_conversation(
        tasks["0"], make_environment(db), "fake", "fake", 42, None, 4, 20
    )
    assert len(messages) == 8
    assert "I will look up your account." in messages[2]["content"]
    assert len(trace) == 1
    assert trace[0]["call"]["id"] == "live_read"
    assert "emma_kim_9957" in trace[0]["result"]["content"]


def test_live_blocks_model_attempted_write(monkeypatch, source):
    from tau2.data_model.message import AssistantMessage, ToolCall

    db, tasks, _ = source
    env = make_environment(db)
    before = state_hash(env)
    install_fake_participants(
        monkeypatch,
        ["I'm emma_kim_9957."],
        [
            AssistantMessage(
                role="assistant",
                tool_calls=[
                    ToolCall(
                        id="bad_write",
                        name="cancel_reservation",
                        arguments={"reservation_id": "EHGLP3"},
                        requestor="assistant",
                    )
                ],
            )
        ],
    )
    with pytest.raises(ValueError, match="forbids"):
        live_conversation(tasks["0"], env, "fake", "fake", 42, None, 4, 20)
    assert state_hash(env) == before


def test_unavailable_transfer_is_denied_without_executing(monkeypatch, source):
    from tau2.data_model.message import AssistantMessage, ToolCall

    db, tasks, _ = source
    env = make_environment(db)
    before = state_hash(env)
    responses = [
        AssistantMessage(
            role="assistant",
            tool_calls=[
                ToolCall(
                    id="denied_transfer",
                    name="transfer_to_human_agents",
                    arguments={"summary": "Needs escalation"},
                    requestor="assistant",
                )
            ],
        )
    ] + [
        AssistantMessage(role="assistant", content="I will record this for Agent B.")
    ] * 3
    install_fake_participants(
        monkeypatch,
        [
            "I'm emma_kim_9957.",
            "EHGLP3.",
            "Refund only.",
            f"Please review cancellation. {READY}",
        ],
        responses,
    )
    messages, trace = live_conversation(
        tasks["0"], env, "fake", "fake", 42, None, 4, 20
    )
    assert len(messages) == 8
    assert trace[0]["dispatch_status"] == "denied_not_executed"
    assert trace[0]["result"]["error"]
    assert state_hash(env) == before
