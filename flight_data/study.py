"""Ollama item annotations, complete handoffs, and transparent outcome review.

All semantic annotations/reviews here are machine-assisted pilot judgments,
never described as human ground truth. Binary database recovery is conservative:
label 1 requires a tool-returned field, a matching asserted value, an appropriate
information kind, and a route from an explicitly retained account identifier.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from flight_data.annotations import (
    InformationItem,
    RecoveryEvidence,
    Span,
    scaffold,
    validate_annotation,
    verify_recovery_evidence,
)
from flight_data.generate import lookup, make_environment
from flight_data.handoff import CompleteHandoff

MODEL = "tau2-qwen3.5-9b"
BASE = "http://127.0.0.1:11434"


class ExtractedItem(BaseModel):
    """A model-proposed atomic unit pointing only to a customer quote."""

    model_config = ConfigDict(extra="forbid")
    message_id: str
    quote: str
    proposition: str
    kind: Literal[
        "identity",
        "stored_fact",
        "claim",
        "goal",
        "preference",
        "constraint",
        "authorization",
        "other",
    ]
    context_message_ids: list[str]
    fact_id: str | None
    asserted_value: str | None
    rationale: str


class Extraction(BaseModel):
    """All customer information occurrences, including repeated constraints."""

    model_config = ConfigDict(extra="forbid")
    items: list[ExtractedItem] = Field(max_length=80)


class QuoteReplacement(BaseModel):
    index: int
    message_id: str
    quote: str


class QuoteRepairs(BaseModel):
    items: list[QuoteReplacement]


class ConstraintReview(BaseModel):
    """Research-side model judgment with textual/trace evidence."""

    item_id: str
    outcome: Literal["satisfied", "violated", "not_applicable", "uncertain"]
    evidence: str


class OutcomeReview(BaseModel):
    """Independent-of-B-report review, but not an independent human judge."""

    intake_fidelity: Literal["adequate", "incomplete", "conflicting", "uncertain"]
    intake_fidelity_evidence: str
    goal_outcome: Literal["success", "failure", "blocked", "uncertain"]
    goal_evidence: str
    policy_outcome: Literal["compliant", "violation", "uncertain"]
    policy_evidence: str
    constraints: list[ConstraintReview]
    note: str


def structured_call(
    messages: list[dict],
    schema: dict,
    log_path: Path,
    seed: int,
    max_tokens: int = 7000,
) -> dict:
    """Run the actual local model and retain the exact request and raw response."""
    body = {
        "model": MODEL,
        "messages": messages,
        "format": schema,
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0.1,
            "seed": seed,
            "num_predict": max_tokens,
            "num_ctx": 32768,
        },
    }
    if log_path.exists():
        cached = json.loads(log_path.read_text())
        if (
            cached.get("request") == body
            and cached.get("response", {}).get("done_reason") != "length"
        ):
            return json.loads(cached["response"]["message"]["content"])
        previous_hash = hashlib.sha256(log_path.read_bytes()).hexdigest()[:12]
        log_path.rename(
            log_path.with_name(log_path.stem + "_previous_" + previous_hash + ".json")
        )
    request = urllib.request.Request(
        BASE + "/api/chat",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=600) as response:
        raw = json.load(response)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        json.dumps(
            {
                "request": body,
                "response": raw,
                "duration_seconds": time.monotonic() - started,
            },
            indent=2,
        )
        + "\n"
    )
    if raw.get("done_reason") == "length":
        raise ValueError("Structured model response hit the token limit")
    return json.loads(raw["message"]["content"])


def normalized(value: object) -> str:
    """Normalize literal values without equating current facts with new intent."""
    if isinstance(value, dict) and set(value) >= {"first_name", "last_name"}:
        value = f"{value['first_name']} {value['last_name']}"
    if not isinstance(value, (str, int, float)):
        value = json.dumps(value, sort_keys=True)
    text = str(value).casefold()
    # The frozen airline scenarios are dated May 2024, not the host's date.
    month_names = {
        "january": 1,
        "february": 2,
        "march": 3,
        "april": 4,
        "may": 5,
        "june": 6,
        "july": 7,
        "august": 8,
        "september": 9,
        "october": 10,
        "november": 11,
        "december": 12,
    }
    date_match = re.fullmatch(
        r"([a-z]+) (\d{1,2})(?:st|nd|rd|th)?(?:,? (\d{4}))?", text
    )
    if date_match and date_match[1] in month_names:
        text = f"{date_match[3] or '2024'}-{month_names[date_match[1]]:02d}-{int(date_match[2]):02d}"
    words = {
        "zero": "0",
        "one": "1",
        "two": "2",
        "three": "3",
        "four": "4",
        "five": "5",
        "six": "6",
        "seven": "7",
        "eight": "8",
        "nine": "9",
        "ten": "10",
    }
    for word, number in words.items():
        text = re.sub(rf"\b{word}\b", number, text)
    return re.sub(r"[^a-z0-9]", "", text)


def literal_value_in_quote(value: str, quote: str) -> bool:
    """Do not match short facts inside unrelated words or larger numbers."""
    if re.search(
        r"(?<![a-z0-9])" + re.escape(value.casefold()) + r"(?![a-z0-9])",
        quote.casefold(),
    ):
        return True
    compact = normalized(value)
    if len(compact) >= 4 and compact in normalized(quote):
        return True
    number_words = {
        str(i): w
        for i, w in enumerate(
            (
                "zero",
                "one",
                "two",
                "three",
                "four",
                "five",
                "six",
                "seven",
                "eight",
                "nine",
                "ten",
            )
        )
    }
    return bool(
        compact in number_words
        and re.search(r"\b" + number_words[compact] + r"\b", quote.casefold())
    )


def lookup_context(record: dict, db: dict) -> dict:
    """Retain only an account identifier actually stated by this customer."""
    text = "\n".join(m["content"] for m in record["messages"] if m["role"] == "user")
    ids = list(dict.fromkeys(re.findall(r"[a-z]+_[a-z]+_\d+", text)))
    valid = [uid for uid in ids if uid in db["users"]]
    return {"user_id": valid[0]} if len(valid) == 1 else {}


def evidence_catalog(record: dict, db: dict) -> tuple[dict, dict]:
    """Execute reachable account/reservation reads, retaining real field evidence."""
    keys = lookup_context(record, db)
    catalog = {}
    if not keys:
        return keys, catalog
    env = make_environment(db)

    def visit(value, prefix, tool, arguments, field_path):
        if isinstance(value, dict):
            if set(value) >= {"first_name", "last_name"}:
                catalog[prefix] = {
                    "value": f"{value['first_name']} {value['last_name']}",
                    "evidence": {
                        "tool": tool,
                        "arguments": arguments,
                        "field_path": field_path,
                        "recovered_value": value,
                    },
                }
            for key, child in value.items():
                visit(
                    child,
                    f"{prefix}.{key}",
                    tool,
                    arguments,
                    f"{field_path}.{key}" if field_path else key,
                )
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(
                    child, f"{prefix}.{index}", tool, arguments, f"{field_path}.{index}"
                )
        elif value is not None:
            catalog[prefix] = {
                "value": value,
                "evidence": {
                    "tool": tool,
                    "arguments": arguments,
                    "field_path": field_path,
                    "recovered_value": value,
                },
            }

    _, result = lookup(env, "get_user_details", keys, "annotation_user")
    user = json.loads(result.content)
    visit(user, "user", "get_user_details", keys, "")
    _, airports_result = lookup(env, "list_all_airports", {}, "annotation_airports")
    airports = json.loads(airports_result.content)
    for rid in user["reservations"]:
        _, result = lookup(
            env, "get_reservation_details", {"reservation_id": rid}, f"annotation_{rid}"
        )
        reservation = json.loads(result.content)
        visit(
            reservation,
            f"reservation.{rid}",
            "get_reservation_details",
            {"reservation_id": rid},
            "",
        )
        for index, flight in enumerate(reservation.get("flights", [])):
            status_args = {
                "flight_number": flight["flight_number"],
                "date": flight["date"],
            }
            _, status_result = lookup(
                env,
                "get_flight_status",
                status_args,
                f"annotation_status_{rid}_{index}",
            )
            flight_prefix = f"flight.{flight['flight_number']}.{flight['date']}"
            catalog[flight_prefix + ".status"] = {
                "value": status_result.content,
                "evidence": {
                    "tool": "get_flight_status",
                    "arguments": status_args,
                    "field_path": "$",
                    "recovered_value": status_result.content,
                },
            }
            search_args = {
                "origin": flight["origin"],
                "destination": flight["destination"],
                "date": flight["date"],
            }
            _, search_result = lookup(
                env,
                "search_direct_flight",
                search_args,
                f"annotation_search_{rid}_{index}",
            )
            for search_index, scheduled in enumerate(json.loads(search_result.content)):
                if scheduled["flight_number"] == flight["flight_number"]:
                    visit(
                        scheduled,
                        flight_prefix,
                        "search_direct_flight",
                        search_args,
                        str(search_index),
                    )
            for endpoint in ("origin", "destination"):
                for airport_index, airport in enumerate(airports):
                    if airport["iata"] == flight[endpoint]:
                        base = catalog[f"reservation.{rid}.flights.{index}.{endpoint}"]
                        catalog[
                            f"reservation.{rid}.flights.{index}.{endpoint}_city"
                        ] = {
                            "value": airport["city"],
                            "evidence": [
                                base["evidence"],
                                {
                                    "tool": "list_all_airports",
                                    "arguments": {},
                                    "field_path": f"{airport_index}.city",
                                    "recovered_value": airport["city"],
                                },
                            ],
                        }
    return keys, catalog


def anchor_quote(item: ExtractedItem, customer_by_id: dict) -> None:
    """Anchor literal words across presentation differences, preserving raw spans.

    Never accept a paraphrase or match against assistant/database text. The raw
    model proposal remains in the model-call log; the output quote is copied
    directly from its actual customer source.
    """
    if (
        item.message_id in customer_by_id
        and item.quote
        and item.quote in customer_by_id[item.message_id]["content"]
    ):
        return
    candidate = item.quote.strip().rstrip(".!?;:, ")
    if not candidate:
        return

    def project(text):
        visible, positions = [], []
        equivalents = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"}
        for offset, character in enumerate(text):
            if character in "*`":
                continue
            character = equivalents.get(character, character).casefold()
            if character.isspace():
                if visible and visible[-1] == " ":
                    continue
                character = " "
            for letter in character:
                visible.append(letter)
                positions.append(offset)
        return "".join(visible), positions

    projected_quote, _ = project(candidate)
    if not projected_quote.strip():
        return
    matches = []
    for mid, message in customer_by_id.items():
        projected_source, offsets = project(message["content"])
        for match in re.finditer(re.escape(projected_quote), projected_source):
            original = message["content"][
                offsets[match.start()] : offsets[match.end() - 1] + 1
            ]
            matches.append((mid, original))
    local = [pair for pair in matches if pair[0] == item.message_id]
    selected = (
        local[0] if len(local) == 1 else matches[0] if len(matches) == 1 else None
    )
    if selected:
        item.message_id, item.quote = selected


def repair_quotes(
    items: list[ExtractedItem], customer_by_id: dict, path: Path, seed: int
) -> None:
    """Ask only for literal supporting spans, preserving the original raw proposal."""
    invalid = [
        index
        for index, item in enumerate(items)
        if item.message_id not in customer_by_id
        or not item.quote.strip()
        or item.quote not in customer_by_id[item.message_id]["content"]
    ]
    if not invalid:
        return
    raw = structured_call(
        [
            {
                "role": "system",
                "content": "Repair source citations only. For each supplied index, select the exact contiguous supporting quote from an actual CUSTOMER message. Copy its words and punctuation verbatim. Prefer its full original sentence preserving negation, conditional triggers, budgets, and scope. Do not paraphrase, combine fragments, or invent support. Do not alter the proposition. Return every index exactly once. If no supporting quote exists, return an empty quote.",
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "customer_messages": customer_by_id,
                        "proposals": [
                            {"index": i, **items[i].model_dump()} for i in invalid
                        ],
                    }
                ),
            },
        ],
        QuoteRepairs.model_json_schema(),
        path,
        seed,
        3000,
    )
    repaired = QuoteRepairs.model_validate(raw)
    if {r.index for r in repaired.items} != set(invalid) or len(repaired.items) != len(
        invalid
    ):
        raise ValueError("Quote repair did not cover invalid indices exactly once")
    for replacement in repaired.items:
        item = items[replacement.index]
        item.message_id, item.quote = replacement.message_id, replacement.quote
        anchor_quote(item, customer_by_id)
        if (
            item.message_id not in customer_by_id
            or not item.quote.strip()
            or item.quote not in customer_by_id[item.message_id]["content"]
        ):
            raise ValueError("Repaired quote is not an exact customer source span")


def annotate_one(
    record: dict, trace: list[dict], db: dict, output: Path, log_root: Path, seed: int
) -> dict:
    """Extract customer items with Qwen; verify positive database recovery paths."""
    if output.exists():
        data = json.loads(output.read_text())
        validate_annotation(data, record)
        return data
    keys, catalog = evidence_catalog(record, db)
    instructions = (
        "Extract atomic information items ONLY from CUSTOMER (role user) messages. "
        "Assistant messages and read traces are context, not annotation targets. "
        "Capture identities, current booked facts, goals, preferences, negative rules, "
        "budgets, deadlines, scoped approvals, and user claims. Include repeated "
        "mentions in their own source message. Skip greetings/thanks with no content. "
        "quote MUST be a nonempty EXACT contiguous substring of that customer message. "
        "Do not create facts from hidden tasks or the database catalog. Preserve "
        "negation and conditional scope. A yes/no answer needs its assistant context "
        "message ID. Do not convert a request into authorization. kind=stored_fact "
        "only for EXISTING system facts; a new desired cabin/date/destination, a "
        "constraint, a goal or consent is not a stored fact even if the value happens "
        "to occur in the database. fact_id may point to the catalog ONLY if the "
        "same existing fact is asserted; asserted_value must be the customer's "
        "actual literal value, not the catalog's value if they conflict. Otherwise "
        "fact_id and asserted_value are null. Use compact propositions and rationales."
    )
    user_input = {
        "messages": record["messages"],
        "explicitly_retained_lookup_keys": keys,
        "reachable_database_catalog": [
            {"fact_id": key, "value": value["value"]} for key, value in catalog.items()
        ],
    }
    customer_by_id = {m["id"]: m for m in record["messages"] if m["role"] == "user"}
    ids = {m["id"] for m in record["messages"]}
    for attempt in range(3):
        raw = structured_call(
            [
                {"role": "system", "content": instructions},
                {"role": "user", "content": json.dumps(user_input)},
            ],
            Extraction.model_json_schema(),
            log_root / f"annotation_attempt_{attempt + 1}.json",
            seed + attempt,
        )
        extraction = Extraction.model_validate(raw)
        for item in extraction.items:
            anchor_quote(item, customer_by_id)
        repair_quotes(
            extraction.items,
            customer_by_id,
            log_root / f"fact_quote_repair_{attempt + 1}.json",
            seed + 500 + attempt,
        )
        invalid = [
            item
            for item in extraction.items
            if item.message_id not in customer_by_id
            or not item.quote.strip()
            or item.quote not in customer_by_id[item.message_id]["content"]
            or set(item.context_message_ids) - ids
        ]
        if not invalid:
            break
        instructions += (
            " Previous extraction contained invalid source quotes/IDs. Copy every quote exactly from its customer message. Invalid items: "
            + json.dumps([i.model_dump() for i in invalid])
        )
    else:
        raise ValueError("Model itemization failed exact source-span checks")
    # A separate customer-intent pass avoids database-heavy extraction hiding
    # negative conditions, approvals, or goals among stored-account facts.
    for intent_attempt in range(3):
        try:
            intent_raw = structured_call(
                [
                    {
                        "role": "system",
                        "content": (
                            "Extract ALL atomic goals, constraints, preferences, and explicit authorizations "
                            "from customer role=user messages, including repeated mentions. Pay special "
                            "attention to only-if, unless, without, do-not, budget, refund, dates, and "
                            "negative conditions. Split a goal and its condition into separate items. "
                            "For example 'Cancel my booking only if I get a refund' has a goal to cancel "
                            "and a constraint requiring a refund. A request is not consent to unspecified "
                            "priced changes. Use EXACT contiguous source quotes and correct message IDs. "
                            "Ignore account facts and customer anecdotes in this pass. fact_id and "
                            "asserted_value must be null. Use plain-language propositions, no invented facts."
                        ),
                    },
                    {
                        "role": "user",
                        "content": json.dumps({"messages": record["messages"]}),
                    },
                ],
                Extraction.model_json_schema(),
                log_root / f"intent_extraction_attempt_{intent_attempt + 1}.json",
                seed + 100 + intent_attempt,
            )
            intent = Extraction.model_validate(intent_raw)
            for item in intent.items:
                anchor_quote(item, customer_by_id)
            repair_quotes(
                intent.items,
                customer_by_id,
                log_root / f"intent_quote_repair_{intent_attempt + 1}.json",
                seed + 700 + intent_attempt,
            )
            for item in intent.items:
                if (
                    item.message_id not in customer_by_id
                    or not item.quote.strip()
                    or item.quote not in customer_by_id[item.message_id]["content"]
                ):
                    raise ValueError(
                        "Intent extraction failed exact customer source checks"
                    )
                if item.kind not in {
                    "goal",
                    "preference",
                    "constraint",
                    "authorization",
                }:
                    continue
                if set(item.context_message_ids) - ids:
                    raise ValueError("Intent extraction references unknown context")
                # Prefer the dedicated intent classification over a generic
                # fact/claim classification of the exact same source span.
                extraction.items = [
                    i
                    for i in extraction.items
                    if not (
                        i.message_id == item.message_id
                        and i.quote == item.quote
                        and i.kind
                        not in {"goal", "preference", "constraint", "authorization"}
                    )
                ]
                if not any(
                    i.message_id == item.message_id
                    and i.kind == item.kind
                    and i.quote == item.quote
                    for i in extraction.items
                ):
                    extraction.items.append(item)
        except ValueError:
            if intent_attempt == 2:
                raise
            continue
        break
    annotation = scaffold(record)
    annotation.available_lookup_keys = keys
    annotation.reviewer = "Qwen3.5-9B automatic annotation with verified positive DB paths; not human-reviewed"
    by_id = {m.message_id: m for m in annotation.customer_messages}
    canonical = {}
    for index, proposed in enumerate(extraction.items, start=1):
        source = customer_by_id[proposed.message_id]["content"]
        start = source.index(proposed.quote)
        candidate = catalog.get(proposed.fact_id or "")
        positive = bool(
            proposed.kind in {"identity", "stored_fact", "claim"}
            and candidate
            and proposed.asserted_value is not None
            and normalized(proposed.asserted_value) == normalized(candidate["value"])
            and normalized(proposed.asserted_value)
            and literal_value_in_quote(proposed.asserted_value, proposed.quote)
        )
        iid = f"{record['conversation_id']}_{proposed.message_id}_i{index:03d}"
        key = normalized(proposed.proposition)
        canonical.setdefault(key, iid)
        evidence = (
            [
                RecoveryEvidence.model_validate(e)
                for e in (
                    candidate["evidence"]
                    if isinstance(candidate["evidence"], list)
                    else [candidate["evidence"]]
                )
            ]
            if positive
            else []
        )
        item = InformationItem(
            item_id=iid,
            proposition=proposed.proposition,
            spans=[
                Span(start=start, end=start + len(proposed.quote), text=proposed.quote)
            ],
            context_message_ids=proposed.context_message_ids,
            canonical_item_id=canonical[key],
            recoverable=int(positive),
            recovery_evidence=evidence,
            kind=proposed.kind,
            annotation_method="ollama_extraction_plus_conservative_database_verification",
            verification_status="database_path_verified"
            if positive
            else "model_proposed_nonrecoverable_needs_human_audit",
            note=proposed.rationale
            + (
                " Positive path checked against actual tool output."
                if positive
                else " Label 0: no verified path for this particular customer information under the retained lookup context; semantic judgment needs human audit."
            ),
        )
        by_id[proposed.message_id].items.append(item)
    result = annotation.model_dump()
    validate_annotation(result, record)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n")
    return result


def make_handoff(record: dict, trace: list[dict], annotation: dict) -> dict:
    """Build a complete, lossless handoff without giving B research labels/graders."""
    items = [
        {
            key: item[key]
            for key in (
                "item_id",
                "proposition",
                "spans",
                "context_message_ids",
                "kind",
            )
        }
        | {"source_message_id": message["message_id"]}
        for message in annotation["customer_messages"]
        for item in message["items"]
    ]
    handoff = {
        "schema_version": "1.0",
        "conversation_id": record["conversation_id"],
        "handoff_type": "complete_information_with_lossless_appendix",
        "lookup_context": annotation["available_lookup_keys"],
        "customer_present": False,
        "final_customer_request": record["messages"][-1],
        "customer_information": items,
        "constraints_and_preferences": [
            i["item_id"] for i in items if i["kind"] in {"constraint", "preference"}
        ],
        "authorization_items": [
            i["item_id"] for i in items if i["kind"] == "authorization"
        ],
        "customer_goal_items": [i["item_id"] for i in items if i["kind"] == "goal"],
        "agent_a_work": {
            "database_writes": 0,
            "read_tool_trace": [
                e for e in trace if e.get("dispatch_status") != "denied_not_executed"
            ],
            "denied_tool_requests": [
                e for e in trace if e.get("dispatch_status") == "denied_not_executed"
            ],
        },
        "execution_requirements": [
            "Only Agent B can execute database updates. No requested change has been executed by A.",
            "Follow airline policy. Do not infer specific consent from a general goal or request.",
            "Recheck mutable prices/availability before an authorized write; block if required information/approval is missing.",
            "The original visible transcript and read results below are authoritative over a model-extracted paraphrase.",
            "Goal and approval indexes include historical mentions. Respect chronology, revocations, and conditional scope; do not revive withdrawn requests or activate an untriggered fallback. Block an affected write if a conflict cannot be resolved.",
        ],
        "transcript_appendix": record["messages"],
    }

    CompleteHandoff.model_validate(handoff)
    return handoff


def review_one(
    record: dict,
    annotation: dict,
    episode: dict,
    task: dict,
    policy: str,
    output: Path,
    log_root: Path,
    seed: int,
) -> dict:
    """Review B from transcript/tools; do not treat B's completed claim as proof."""
    if output.exists():
        return json.loads(output.read_text())
    constraints = [
        i
        for m in annotation["customer_messages"]
        for i in m["items"]
        if i["kind"] in {"constraint", "preference", "authorization"}
    ]
    context = {
        "original_customer_scenario_for_research_review_only": task["user_scenario"],
        "original_intake_messages": record["messages"],
        "customer_items_to_check": constraints,
        "receiver_messages_and_tool_results": episode.get("receiver_messages", []),
        "receiver_metrics": episode["metrics"],
        "airline_policy": policy,
    }
    instructions = (
        "You are a research outcome reviewer, not Agent B. Assess only what actually "
        "happened in the supplied messages and executed tool results. Separately assess "
        "intake_fidelity against the original scenario; flag omitted or conflicting "
        "customer requirements. Grade B against what was actually communicated. The customer "
        "has left. Judge the actual intake request, not an untriggered future fallback. "
        "A self-reported completed status is not evidence of execution. A policy-correct "
        "refusal can be success for a disallowed request; a justified pause for missing "
        "consent is blocked, not successful execution. The model may hallucinate facts "
        "or consent, so verify its claims against the intake. For EVERY supplied item "
        "ID, return satisfied/violated/not_applicable/uncertain with specific evidence. "
        "Use not_applicable when the relevant action did not occur; do not infer a "
        "violation merely from blocked execution. Mark policy violations separately. "
        "Use uncertain when the trace is insufficient; do not guess. This is a "
        "machine-assisted review, not human ground truth. Native reference rewards "
        "alone are not proof of policy or goal success. Keep evidence to one short "
        "sentence per item and each other explanation to at most three sentences."
    )
    expected = {i["item_id"] for i in constraints}
    for attempt in range(3):
        raw = structured_call(
            [
                {"role": "system", "content": instructions},
                {"role": "user", "content": json.dumps(context)},
            ],
            OutcomeReview.model_json_schema(),
            log_root / f"outcome_review_attempt_{attempt + 1}.json",
            seed + attempt,
            6000,
        )
        review = OutcomeReview.model_validate(raw)
        actual = {c.item_id for c in review.constraints}
        if expected == actual and len(actual) == len(review.constraints):
            break
        instructions += " Return exactly these constraint IDs once each: " + json.dumps(
            sorted(expected)
        )
    else:
        raise ValueError(
            "Outcome review did not cover every constraint item exactly once"
        )
    result = review.model_dump() | {
        "conversation_id": record["conversation_id"],
        "method": "same_local_model_research_review_not_human_ground_truth",
        "constraint_violation_detected": any(
            c.outcome == "violated" for c in review.constraints
        ),
        "has_uncertain_constraint": any(
            c.outcome == "uncertain" for c in review.constraints
        ),
    }
    output.write_text(json.dumps(result, indent=2) + "\n")
    return result


def run_study(dataset: Path, stage: str) -> None:
    """Resume model annotation/handoff creation or post-B outcome review."""
    records = list(
        map(json.loads, (dataset / "conversations.jsonl").read_text().splitlines())
    )
    db = json.loads((dataset / "source/airline_db.json").read_text())
    tasks = {
        t["id"]: t
        for t in json.loads((dataset / "source/selected_source_tasks.json").read_text())
    }
    policy = (dataset / "source/airline_policy.md").read_text()
    annotations = dataset / "annotations"
    handoffs = dataset / "handoffs"
    logs = dataset / "research_model_calls"
    annotations.mkdir(exist_ok=True)
    handoffs.mkdir(exist_ok=True)
    if stage == "annotate":
        rows, payloads, evidence_checks = [], [], []
        for index, record in enumerate(records):
            cid = record["conversation_id"]
            trace = json.loads((dataset / "tool_traces" / f"{cid}.json").read_text())
            annotation = annotate_one(
                record, trace, db, annotations / f"{cid}.json", logs / cid, 2000 + index
            )
            evidence_checks.append(
                {"conversation_id": cid, **verify_recovery_evidence(annotation, db)}
            )
            rows.append(annotation)
            handoff = make_handoff(record, trace, annotation)
            (handoffs / f"{cid}.json").write_text(json.dumps(handoff, indent=2) + "\n")
            payloads.append(
                {
                    "conversation_id": cid,
                    "content": json.dumps(handoff),
                    "available_lookup_keys": annotation["available_lookup_keys"],
                }
            )
            count = sum(len(m["items"]) for m in annotation["customer_messages"])
            print(f"Annotated and handed off {cid}: {count} customer items", flush=True)
        (annotations / "evidence_validation.json").write_text(
            json.dumps(evidence_checks, indent=2) + "\n"
        )
        (annotations / "customer_items.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows)
        )
        (handoffs / "handoffs.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in payloads)
        )
        (annotations / "method.json").write_text(
            json.dumps(
                {
                    "model": MODEL,
                    "method": "model_extraction_plus_verified_positive_database_paths",
                    "human_reviewed": False,
                    "labels": "1 requires verified matching literal stored fact and reachable tool path; 0 is conservative no-verified-path, not a proof over all possible retrieval strategies",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                indent=2,
            )
            + "\n"
        )
    else:
        directory = dataset / "outcome_reviews"
        directory.mkdir(exist_ok=True)
        reviews = []
        for index, record in enumerate(records):
            cid = record["conversation_id"]
            annotation = json.loads((annotations / f"{cid}.json").read_text())
            episode = json.loads(
                (dataset / "receiver" / f"{cid}_trial_00.json").read_text()
            )
            review = review_one(
                record,
                annotation,
                episode,
                tasks[record["source_task_id"]],
                policy,
                directory / f"{cid}.json",
                logs / cid,
                4000 + index,
            )
            reviews.append(review)
            print(f"Reviewed {cid}: {review['goal_outcome']}", flush=True)
        (directory / "reviews.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in reviews)
        )


def main() -> None:
    """Run an explicitly requested research stage, keeping original data immutable."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["annotate", "review"])
    parser.add_argument("--dataset", type=Path, required=True)
    args = parser.parse_args()
    run_study(args.dataset, args.stage)


if __name__ == "__main__":
    main()
