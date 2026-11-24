"""State-note imports, fixed environment variants, source isolation and reconciliation."""

import json
from pathlib import Path

import pytest

from flight_data.generate import PROJECT, state_hash
from flight_data.state_workflow import (
    CaseExtraction,
    StateItem,
    fresh_case,
    import_record,
    native_history,
    reconcile_items,
    render_state_note,
)

DATA = PROJECT / "outputs/airline_72b/agent_B/conversations"
SOURCE = Path("/Users/lianchenggong/Desktop/agent-handoff-848n-handoff")


@pytest.fixture(scope="module")
def supplied():
    if not SOURCE.exists() or not DATA.exists():
        pytest.skip("Supplied 72B import fixture not present")
    tasks = {
        t["id"]: t
        for t in json.loads((SOURCE / "handoff/tasks/airline/tasks.json").read_text())
    }
    db = json.loads((SOURCE / "data/tau2/domains/airline/db.json").read_text())
    return tasks, db


def test_all_imported_read_results_match_variant_and_keep_customer_cutoff(supplied):
    tasks, db = supplied
    files = sorted(DATA.glob("*.json"))
    assert len(files) == 24
    for path in files:
        raw = json.loads(path.read_text())
        record, history = import_record(raw, path.stem, tasks[raw["task_id"]], db)
        assert history[-1].role == "user"
        assert history[-1].content == raw["history"][-1]["content"]
        assert len(record["messages"]) == len(raw["history"])
        assert "labels" not in str(record)
        assert record["database_after"] == state_hash(
            fresh_case(db, tasks[raw["task_id"]])
        )


def test_f_and_u_have_distinct_initial_state(supplied):
    tasks, db = supplied
    f = fresh_case(db, tasks["17__traveller_amara_rossi__F"])
    u = fresh_case(db, tasks["17__traveller_amara_rossi__U"])
    assert state_hash(f) != state_hash(u)
    assert any(
        p.first_name == "Amara"
        for p in f.tools.db.users["omar_rossi_1241"].saved_passengers
    )
    assert not any(
        p.first_name == "Amara"
        for p in u.tools.db.users["omar_rossi_1241"].saved_passengers
    )


def test_state_note_has_no_transcript_or_research_fields_and_preserves_final(supplied):
    tasks, db = supplied
    path = DATA / "12__one_bag_only_chen__U__s1.json"
    raw = json.loads(path.read_text())
    record, _ = import_record(raw, path.stem, tasks[raw["task_id"]], db)
    annotation = {
        "items": [
            {
                "item_id": "research_goal",
                "message_id": "m0002",
                "kind": "goal",
                "proposition": "Customer previously requested a business upgrade.",
                "current_status": "superseded",
                "context_message_ids": [],
            },
            {
                "item_id": "research_constraint",
                "message_id": "m0002",
                "kind": "constraint",
                "proposition": "Add only one checked bag for Chen Lee; no bag for Noah.",
                "current_status": "active",
                "context_message_ids": [],
            },
        ],
        "agent_progress": [],
        "unresolved": [],
    }
    note, mapping = render_state_note(record, raw, annotation)
    assert "research_goal" not in note and "research_constraint" not in note
    assert "Customer previously requested a business upgrade." not in note
    assert "Add only one checked bag" in note
    assert raw["history"][1]["content"] not in note
    assert note.count(record["messages"][-1]["content"]) == 1
    assert "Agent A statement:" not in note and "Customer statement:" not in note
    assert not any(
        key in note for key in ["recoverable", "item_id", "label_key", "source_span"]
    )
    for segment in mapping["segments"]:
        assert note[segment["start"] : segment["end"]]
    assert mapping["sent_to_agent_b"] is False


def test_required_object_review_reclassifies_intent_and_preserves_atom_count(
    monkeypatch,
):
    import flight_data.state_workflow as workflow

    item = StateItem(
        message_id="m0002",
        quote="Do not spend over $650.",
        proposition="user.budget=650",
        kind="stored_fact",
        context_message_ids=[],
        fact_id=None,
        asserted_value=None,
        rationale="",
        status="active",
    )
    extracted = CaseExtraction(items=[item], agent_progress=[], unresolved=[])
    record = {
        "conversation_id": "test",
        "messages": [
            {"id": "m0001", "role": "assistant", "content": "What is your budget?"},
            {"id": "m0002", "role": "user", "content": "Do not spend over $650."},
        ],
    }
    monkeypatch.setattr(
        workflow,
        "structured_call",
        lambda *args, **kwargs: {
            "item_000": {
                "kind": "constraint",
                "status": "active",
                "text": "The spending limit is $650.",
            },
            "current_progress": [],
            "open_questions": [],
        },
    )
    reviewed = reconcile_items(extracted, record, Path("/unused"), 1)
    assert len(reviewed.items) == 1
    assert reviewed.items[0].kind == "constraint"
    assert reviewed.items[0].quote == "Do not spend over $650."


def test_import_rejects_pending_tool_without_result():
    raw = {
        "history": [
            {
                "idx": 0,
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {"name": "get_user_details", "arguments": {"user_id": "someone"}}
                ],
            },
            {"idx": 1, "role": "user", "content": "Continue"},
        ]
    }
    with pytest.raises(ValueError, match="pending tools"):
        native_history(raw)


def test_unique_exact_source_relocation_keeps_evidence_in_actual_customer_turn():
    from flight_data.state_workflow import align_unique_quote

    messages = [
        {"id": "m0001", "role": "assistant", "content": "Hello"},
        {"id": "m0002", "role": "user", "content": "My name is Raj Brown."},
        {"id": "m0003", "role": "assistant", "content": "Your account ID?"},
        {"id": "m0004", "role": "user", "content": "raj_brown_5782"},
    ]
    customers = {m["id"]: m for m in messages if m["role"] == "user"}
    item = StateItem(
        message_id="m0004",
        quote="Raj Brown",
        proposition="Raj Brown",
        kind="identity",
        status="active",
        context_message_ids=["m0003"],
        fact_id=None,
        asserted_value=None,
        rationale="",
    )
    aligned = align_unique_quote(item, customers, messages)
    assert aligned["actual_message_id"] == "m0002"
    assert item.message_id == "m0002" and item.context_message_ids == ["m0001"]
    assert item.quote in customers[item.message_id]["content"]


def test_history_cache_hash_ignores_local_timestamp_but_detects_customer_change():
    from copy import deepcopy

    from flight_data.state_workflow import history_input_hash

    raw = {
        "history": [
            {"idx": 0, "role": "assistant", "content": "What do you need?"},
            {"idx": 1, "role": "user", "content": "One checked bag only."},
        ]
    }
    assert history_input_hash(raw) == history_input_hash(raw)
    changed = deepcopy(raw)
    changed["history"][-1]["content"] = "Two checked bags."
    assert history_input_hash(raw) != history_input_hash(changed)


def test_source_only_repair_never_labels_assistant_ids_as_customer_quotes(
    monkeypatch, tmp_path
):
    import flight_data.state_workflow as workflow

    record = {
        "conversation_id": "citation_test",
        "database_after": "frozen",
        "messages": [
            {
                "id": "m0001",
                "role": "assistant",
                "content": "Reservation SECRET_FROM_ASSISTANT is listed.",
            },
            {
                "id": "m0002",
                "role": "user",
                "content": "Please cancel the other flight.",
            },
        ],
    }
    counts = {"primary": 0, "repair": 0}

    def unsupported_quote(*args, **kwargs):
        raise ValueError("No customer support for assistant-only IDs")

    monkeypatch.setattr(workflow, "repair_quotes", unsupported_quote)
    monkeypatch.setattr(workflow, "evidence_catalog", lambda *args: ({}, {}))

    def response(messages, schema, *args, **kwargs):
        if "items" in schema["properties"]:
            if messages[0]["content"].startswith("Select short exact"):
                counts["repair"] += 1
                return {
                    "items": [
                        {
                            "quote": "Please cancel the other flight.",
                            "fact_id": None,
                            "asserted_value": None,
                        }
                    ]
                }
            counts["primary"] += 1
            return {
                "items": [
                    {
                        "quote": "SECRET_FROM_ASSISTANT",
                        "fact_id": None,
                        "asserted_value": None,
                    }
                ]
            }
        return {
            "item_000": {
                "kind": "goal",
                "status": "active",
                "text": "The customer asks to cancel the other flight.",
            },
            "current_progress": [],
            "open_questions": [],
        }

    monkeypatch.setattr(workflow, "structured_call", response)
    annotation = workflow.extract_case(record, {}, tmp_path, 1)
    assert counts == {"primary": 3, "repair": 1}
    assert len(annotation["items"]) == 1
    assert (
        annotation["items"][0]["source_span"]["text"]
        == "Please cancel the other flight."
    )
    assert annotation["items"][0]["kind"] == "goal"
    assert annotation["items"][0]["recoverable"] == 0
    assert "SECRET_FROM_ASSISTANT" not in str(annotation["items"])
    rejected = list(tmp_path.rglob("m0002.json"))
    assert len(rejected) == 1
    assert (
        "SECRET_FROM_ASSISTANT"
        in json.loads(rejected[0].read_text())["rejected_quotes"]
    )


def test_generated_prose_hides_source_ids_but_final_customer_message_stays_verbatim():
    messages = [
        {"id": "m0001", "role": "assistant", "content": "Booking details were listed."},
        {"id": "m0002", "role": "user", "content": "Yes, proceed."},
    ]
    record = {"conversation_id": "safe_ids", "messages": messages}
    raw = {
        "history": [
            {"idx": 0, "role": "assistant", "content": messages[0]["content"]},
            {"idx": 1, "role": "user", "content": messages[1]["content"]},
        ]
    }
    annotation = {
        "items": [
            {
                "item_id": "private_item",
                "message_id": "m0002",
                "kind": "authorization",
                "proposition": "The customer confirmed the summary provided in m0001.",
                "current_status": "active",
                "context_message_ids": ["m0001"],
            }
        ],
        "agent_progress": [
            {
                "text": "The proposal in m0001 awaits execution.",
                "source_message_ids": ["m0001"],
            }
        ],
        "unresolved": [],
    }
    note, mapping = render_state_note(record, raw, annotation)
    assert "m0001" not in note and "m0002" not in note and "private_item" not in note
    assert note.endswith("Yes, proceed.\n\n")
    assert any(
        "m0001" in segment["source_message_ids"] for segment in mapping["segments"]
    )
