"""Research annotation and lossless handoff invariants; no model calls."""

import json
from unittest.mock import patch

from flight_data.annotations import scaffold
from flight_data.generate import PROJECT, load_source
from flight_data.handoff import CompleteHandoff
from flight_data.study import annotate_one, evidence_catalog, make_handoff, normalized


def record():
    return {
        "conversation_id": "example",
        "database_after": "frozen",
        "messages": [
            {"id": "m001", "role": "assistant", "content": "Which account?"},
            {
                "id": "m002",
                "role": "user",
                "content": "My ID is emma_kim_9957. Please upgrade to business.",
            },
        ],
    }


def test_handoff_retains_exact_history_but_excludes_research_labels():
    source = record()
    annotation = scaffold(source).model_dump()
    trace = [{"call": {"name": "get_user_details"}, "result": {"content": "actual"}}]
    payload = make_handoff(source, trace, annotation)
    CompleteHandoff.model_validate(payload)
    assert payload["transcript_appendix"] == source["messages"]
    assert payload["agent_a_work"]["read_tool_trace"] == trace
    assert payload["customer_present"] is False
    assert "recoverable" not in json.dumps(payload)
    assert "source_record_sha256" not in json.dumps(payload)
    assert "evaluation_criteria" not in json.dumps(payload)


def test_recovery_requires_matching_current_fact_not_desired_value(tmp_path):
    source = record()
    proposed = {
        "items": [
            {
                "message_id": "m002",
                "quote": "emma_kim_9957",
                "proposition": "Account ID emma_kim_9957",
                "kind": "identity",
                "context_message_ids": [],
                "fact_id": "user.user_id",
                "asserted_value": "emma_kim_9957",
                "rationale": "Existing identity.",
            },
            {
                "message_id": "m002",
                "quote": "upgrade to business",
                "proposition": "Wants business cabin",
                "kind": "goal",
                "context_message_ids": [],
                "fact_id": "cabin",
                "asserted_value": "business",
                "rationale": "Desired action.",
            },
        ]
    }
    catalog = {
        "user.user_id": {
            "value": "emma_kim_9957",
            "evidence": {
                "tool": "get_user_details",
                "arguments": {"user_id": "emma_kim_9957"},
                "field_path": "user_id",
                "recovered_value": "emma_kim_9957",
            },
        },
        "cabin": {"value": "business", "evidence": {}},
    }
    with (
        patch(
            "flight_data.study.evidence_catalog",
            return_value=({"user_id": "emma_kim_9957"}, catalog),
        ),
        patch("flight_data.study.structured_call", return_value=proposed),
    ):
        result = annotate_one(
            source, [], {}, tmp_path / "a.json", tmp_path / "logs", 42
        )
    items = result["customer_messages"][0]["items"]
    assert [i["recoverable"] for i in items] == [1, 0]
    assert not result["customer_messages"][0]["reviewed"]
    assert items[0]["recovery_evidence"][0]["recovered_value"] == "emma_kim_9957"


def test_actual_recovery_catalog_has_booking_and_joined_city_evidence():
    db, _, _ = load_source(PROJECT / "tau2-bench")
    keys, catalog = evidence_catalog(record(), db)
    assert keys == {"user_id": "emma_kim_9957"}
    assert catalog["reservation.EHGLP3.cabin"]["value"] == "basic_economy"
    city = catalog["reservation.EHGLP3.flights.0.origin_city"]
    assert city["value"]
    assert [e["tool"] for e in city["evidence"]] == [
        "get_reservation_details",
        "list_all_airports",
    ]


def test_literal_normalization():
    assert normalized("May 23") == normalized("2024-05-23")
    assert normalized("two") == normalized(2)


def test_positive_evidence_replay_rejects_corrupted_database_value():
    import pytest

    from flight_data.annotations import verify_recovery_evidence

    db, _, _ = load_source(PROJECT / "tau2-bench")
    annotation = scaffold(record()).model_dump()
    quote = "emma_kim_9957"
    start = record()["messages"][1]["content"].index(quote)
    annotation["customer_messages"][0]["items"] = [
        {
            "item_id": "i1",
            "proposition": "Account ID",
            "spans": [{"start": start, "end": start + len(quote), "text": quote}],
            "recoverable": 1,
            "recovery_evidence": [
                {
                    "tool": "get_user_details",
                    "arguments": {"user_id": quote},
                    "field_path": "user_id",
                    "recovered_value": quote,
                }
            ],
        }
    ]
    assert verify_recovery_evidence(annotation, db)["evidence_fields_replayed"] == 1
    annotation["customer_messages"][0]["items"][0]["recovery_evidence"][0][
        "recovered_value"
    ] = "invented"
    with pytest.raises(ValueError, match="does not replay"):
        verify_recovery_evidence(annotation, db)


def test_source_anchoring_repairs_punctuation_but_never_paraphrases():
    from flight_data.study import ExtractedItem, anchor_quote

    customer = {
        "m002": {"content": "The travel dates are May 17th, and I need a refund."}
    }
    item = ExtractedItem(
        message_id="m002",
        quote="the travel dates are May 17th.",
        proposition="Current travel date",
        kind="stored_fact",
        context_message_ids=[],
        fact_id=None,
        asserted_value=None,
        rationale="Test",
    )
    anchor_quote(item, customer)
    assert item.quote == "The travel dates are May 17th"
    item.quote = "I travel on May 17th."
    anchor_quote(item, customer)
    assert item.quote not in customer["m002"]["content"]


def test_literal_recovery_values_do_not_match_substrings_of_other_values():
    from flight_data.study import literal_value_in_quote

    assert not literal_value_in_quote("no", "This is not what I requested.")
    assert not literal_value_in_quote("2", "The year is 2024.")
    assert literal_value_in_quote("2", "I have two bags.")
    assert literal_value_in_quote("no", "There is no insurance.")


def test_source_anchoring_preserves_original_markdown_and_offsets():
    from flight_data.study import ExtractedItem, anchor_quote

    customer = {"m006": {"content": "So, I need a flight on **May 21st** in economy."}}
    item = ExtractedItem(
        message_id="m006",
        quote="I need a flight on May 21st in economy.",
        proposition="Desired date and cabin",
        kind="goal",
        context_message_ids=[],
        fact_id=None,
        asserted_value=None,
        rationale="Test",
    )
    anchor_quote(item, customer)
    assert item.quote == "I need a flight on **May 21st** in economy"
    assert item.quote in customer["m006"]["content"]
