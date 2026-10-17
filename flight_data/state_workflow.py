"""Import supplied airline histories, annotate atomic items, write state notes, run A/B.

Only full notes are executed. Research IDs, labels, hidden tasks and references
never enter B's note. Imported exports and all raw inference calls are retained.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
from copy import deepcopy
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

from flight_data.generate import (
    PROJECT,
    READ_TOOLS,
    digest,
    make_environment,
    state_hash,
)
from flight_data.paired import readable, save
from flight_data.receiver import run_receiver
from flight_data.study import (
    ExtractedItem,
    anchor_quote,
    evidence_catalog,
    literal_value_in_quote,
    normalized,
    repair_quotes,
    structured_call,
)

INTAKE_DENIAL_TEXT = "Error: This intake stage permits read-only information gathering."


class StateItem(ExtractedItem):
    status: Literal["active", "superseded", "uncertain"]


class StateLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str
    source_message_ids: list[str]


class CaseExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[StateItem] = Field(max_length=60)
    agent_progress: list[StateLine] = Field(max_length=10)
    unresolved: list[StateLine] = Field(max_length=10)


class QuoteAtom(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quote: str
    fact_id: str | None
    asserted_value: str | None


class MessageAtoms(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[QuoteAtom] = Field(max_length=24)


class ItemDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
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
    status: Literal["active", "superseded", "uncertain"]
    text: str


def reconcile_items(extracted, record, root, seed):
    """Audit each existing item using required object keys, avoiding index drift."""
    fields = {f"item_{i:03d}": (ItemDecision, ...) for i in range(len(extracted.items))}
    Review = create_model(
        "CurrentStateAudit",
        __config__=ConfigDict(extra="forbid"),
        **fields,
        current_progress=(list[StateLine], ...),
        open_questions=(list[StateLine], ...),
    )
    valid_ids = {m["id"] for m in record["messages"]}
    prompt = (
        "Audit the given atomic CUSTOMER statements. Each required item key refers to EXACTLY "
        "the corresponding input object: do not invent, split, merge or renumber items. "
        "Classify by meaning, not earlier proposed type. identity=names or account identifiers; "
        "stored_fact=an already existing booking/system attribute; goal=a requested action; "
        "constraint=must/must-not, only, budget cap or conditional rule; preference=a softer choice; "
        "authorization=explicit scoped consent; claim=unverified factual assertion. "
        "Requests, budgets, prohibitions, consent and desired changes are NEVER stored_fact. "
        "Examples: wanting an upgrade is goal; adding baggage is goal; ONLY for Chen is "
        "constraint; a $650 maximum is constraint; yes to a specific proposal is authorization. "
        "Write short, fluent human-readable English for each item, preserving names, dates, "
        "amounts, negation, conditions and consent scope. No code or variable paths. "
        "status=active unless explicitly replaced/cancelled by a later customer statement. "
        "The final customer message is authoritative about current requests. If they now "
        "reject a business upgrade and keep economy, previous upgrade goals and conditional "
        "fallback are superseded. Do not supersede persistent budget/negative rules. "
        "For conflicting unresolved scope use uncertain. "
        "Current_progress summarizes present state and any attributed estimates; never a "
        "turn-by-turn history and never promises as completed actions. No booking writes "
        "occurred during intake. Open_questions must still be unresolved at cutoff. "
        "All source_message_ids must come from valid_source_ids. No extra items."
    )
    payload = {
        "atomic_items": {
            f"item_{i:03d}": {
                "message_id": item.message_id,
                "exact_quote": item.quote,
                "proposed_meaning": item.proposition,
                "context_messages": [
                    m for m in record["messages"] if m["id"] in item.context_message_ids
                ],
            }
            for i, item in enumerate(extracted.items)
        },
        "final_customer_message": record["messages"][-1],
        "last_assistant_message": next(
            m
            for m in reversed(record["messages"])
            if m["role"] == "assistant" and m["content"]
        ),
        "valid_source_ids": sorted(valid_ids),
    }
    for attempt in range(3):
        result = structured_call(
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(payload)},
            ],
            Review.model_json_schema(),
            root
            / "annotations/_research/model_calls/reconciliation"
            / record["conversation_id"]
            / f"object_attempt_{attempt + 1}.json",
            seed + 100 + attempt,
            max_tokens=5000,
        )
        audit = Review.model_validate(result)
        if any(
            not line.source_message_ids or set(line.source_message_ids) - valid_ids
            for line in audit.current_progress + audit.open_questions
        ):
            prompt += " Previous source IDs were invalid; only use the supplied valid_source_ids."
            continue
        for i, item in enumerate(extracted.items):
            decision = getattr(audit, f"item_{i:03d}")
            item.kind, item.status, item.proposition = (
                decision.kind,
                decision.status,
                decision.text,
            )
        extracted.agent_progress = audit.current_progress
        extracted.unresolved = audit.open_questions
        return extracted
    raise ValueError("State audit produced invalid source references")


def native_history(raw):
    """Restore imported role/tool history; export omitted IDs, so assign local IDs."""
    from tau2.data_model.message import (
        AssistantMessage,
        ToolCall,
        ToolMessage,
        UserMessage,
    )

    history, pending = [], []
    for source in raw["history"]:
        role = source["role"]
        if role == "assistant":
            calls = [
                ToolCall(
                    id=f"imported_{source['idx']}_{i}",
                    name=c["name"],
                    arguments=c["arguments"],
                    requestor="assistant",
                )
                for i, c in enumerate(source.get("tool_calls") or [])
            ]
            pending.extend(calls)
            history.append(
                AssistantMessage(
                    role="assistant",
                    content=source.get("content"),
                    tool_calls=calls or None,
                )
            )
        elif role == "tool":
            if not pending:
                raise ValueError("Tool result has no matching imported call")
            call = pending.pop(0)
            history.append(
                ToolMessage(
                    role="tool",
                    id=call.id,
                    content=source["content"],
                    error=bool(source.get("error", False))
                    or source["content"].startswith("Error:"),
                )
            )
        elif role == "user":
            history.append(UserMessage(role="user", content=source["content"]))
        else:
            raise ValueError(f"Unsupported role {role}")
    if pending or not history or history[-1].role != "user":
        raise ValueError(
            "Import must end at an actual customer message, with no pending tools"
        )
    return history


def fresh_case(db, task):
    from tau2.data_model.tasks import Task

    task = Task.model_validate(deepcopy(task))
    env = make_environment(deepcopy(db))
    ini = task.initial_state
    env.set_state(
        initialization_data=ini.initialization_data if ini else None,
        initialization_actions=ini.initialization_actions if ini else None,
        message_history=[],
    )
    return env


def import_record(raw, cid, task, db, *, allow_dispatcher_denials=False):
    native = native_history(raw)
    env = fresh_case(db, task)
    before = state_hash(env)
    pending = []
    for message in native:
        if message.role == "assistant":
            for call in message.tool_calls or []:
                if call.name not in READ_TOOLS:
                    if not allow_dispatcher_denials:
                        raise ValueError(
                            f"Intake contains a non-read tool: {call.name}"
                        )
                    # Reproduce the dispatcher response WITHOUT executing the call.
                    # The recorded tool response must match this exact error below.
                    from tau2.data_model.message import ToolMessage

                    actual = ToolMessage(
                        role="tool", id=call.id, content=INTAKE_DENIAL_TEXT, error=True
                    )
                else:
                    actual = env.get_response(call)
                pending.append(actual)
        elif message.role == "tool":
            actual = pending.pop(0)
            try:
                same = json.loads(actual.content) == json.loads(message.content)
            except (ValueError, TypeError):
                same = actual.content == message.content
            if not same or actual.error != message.error:
                raise ValueError(
                    f"Imported read does not match case environment: {cid}/{message.id}"
                )
    if before != state_hash(env):
        raise ValueError("Imported prefix changed the database")
    record = {
        "conversation_id": cid,
        "source_task_id": raw["task_id"],
        "generation": {"mode": "imported_live", **raw["provenance"]},
        "database_after": before,
        "messages": [
            {
                "id": f"m{m['idx'] + 1:04d}",
                "source_idx": m["idx"],
                "role": m["role"],
                "content": m.get("content") or "",
            }
            for m in raw["history"]
        ],
    }
    return record, native


def reference_intake(raw):
    """Reference replay includes observed reads, never dispatcher-blocked actions.

    Raw history remains complete for A, annotation and audit. Only the replay
    adapter excludes exact, validated denials so native grading cannot execute
    a write that was never dispatched. Other errors are not silently removed.
    """
    from tau2.data_model.message import AssistantMessage, ToolMessage

    history = native_history(raw)
    denied = {
        call.id
        for m in history
        if isinstance(m, AssistantMessage)
        for call in m.tool_calls or []
        if call.name not in READ_TOOLS
    }
    responses = {m.id: m for m in history if isinstance(m, ToolMessage)}
    if any(
        i not in responses
        or not responses[i].error
        or responses[i].content != INTAKE_DENIAL_TEXT
        for i in denied
    ):
        raise ValueError(
            "Non-read intake call lacks its exact dispatcher-denial evidence"
        )
    replay = []
    for message in history:
        if isinstance(message, ToolMessage) and message.id in denied:
            continue
        if isinstance(message, AssistantMessage) and message.tool_calls:
            calls = [c for c in message.tool_calls if c.id not in denied]
            if not calls and not message.content:
                continue
            message = message.model_copy(update={"tool_calls": calls or None})
        replay.append(message)
    return replay


def align_unique_quote(item, customers, messages):
    """Anchor source text and audit a unique cross-message citation relocation."""
    original = item.message_id
    proposed_quote = item.quote
    anchor_quote(item, customers)
    if item.message_id == original or item.message_id not in customers:
        return None
    if (
        not item.quote.strip()
        or item.quote not in customers[item.message_id]["content"]
    ):
        return None
    at = next(
        index
        for index, message in enumerate(messages)
        if message["id"] == item.message_id
    )
    preceding = next(
        (
            message
            for message in reversed(messages[:at])
            if message["role"] == "assistant" and message["content"]
        ),
        None,
    )
    item.context_message_ids = [preceding["id"]] if preceding else []
    return {
        "proposed_message_id": original,
        "actual_message_id": item.message_id,
        "proposed_quote": proposed_quote,
        "quote": item.quote,
        "method": "unique_verbatim_or_presentation_normalized_customer_source_match",
    }


def history_input_hash(raw):
    """Hash only deterministic API-visible history, excluding local timestamps."""
    from tau2.utils.llm_utils import to_litellm_messages

    return digest(to_litellm_messages(native_history(raw)))


def extract_case(record, db, root, seed):
    path = root / "annotations" / f"{record['conversation_id']}.json"
    if path.exists():
        result = json.loads(path.read_text())
        if result["source_record_sha256"] != digest(record):
            raise ValueError("Annotation cache belongs to another history")
        return result
    keys, catalog = evidence_catalog(record, db)
    user_text = "\n".join(
        m["content"] for m in record["messages"] if m["role"] == "user"
    )
    # Limit the model's catalog to values actually mentioned; keep full evidence research-side.
    candidates = {
        k: v
        for k, v in catalog.items()
        if isinstance(v["value"], (str, int, float))
        and literal_value_in_quote(str(v["value"]), user_text)
    }
    customers = {m["id"]: m for m in record["messages"] if m["role"] == "user"}
    extracted_items = []
    quote_alignments = []
    for index, message in enumerate(record["messages"]):
        if message["role"] != "user":
            continue
        previous = next(
            (
                m
                for m in reversed(record["messages"][:index])
                if m["role"] == "assistant" and m["content"]
            ),
            None,
        )
        prompt = (
            "Extract atomic information ONLY from the single customer message below. "
            "Return short EXACT contiguous source substrings, each covering one independently "
            "removable identity/fact, action request, condition, preference or scoped consent. "
            "Capture every name, date of birth, account/reservation ID, payment choice, negative "
            "rule, budget and yes/no decision. Split independently meaningful parts of a sentence "
            "but preserve negation and conditions. Do not repeat the same quote. Skip greetings "
            "and thanks. Do not extract from assistant context or the catalog. "
            "fact_id may point to the provided catalog ONLY for the SAME EXISTING fact asserted "
            "by the quote. A desired change, preference, rule, budget or consent is not an "
            "existing fact: use null. asserted_value must be the literal customer value, "
            "not the DB value if they disagree. No prose or rationale outside this schema."
        )
        for attempt in range(3):
            raw = structured_call(
                [
                    {"role": "system", "content": prompt},
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "customer_message": message,
                                "assistant_context": previous,
                                "matching_existing_facts": [
                                    {"fact_id": k, "value": v["value"]}
                                    for k, v in candidates.items()
                                    if literal_value_in_quote(
                                        str(v["value"]), message["content"]
                                    )
                                ],
                            }
                        ),
                    },
                ],
                MessageAtoms.model_json_schema(),
                root
                / "annotations/_research/model_calls/extraction"
                / record["conversation_id"]
                / f"{message['id']}_attempt_{attempt + 1}.json",
                seed + index + attempt,
                max_tokens=3000,
            )
            atoms = MessageAtoms.model_validate(raw)
            pending = []
            for atom in atoms.items:
                item = StateItem(
                    message_id=message["id"],
                    quote=atom.quote,
                    proposition=atom.quote,
                    kind="other",
                    status="active",
                    context_message_ids=[previous["id"]] if previous else [],
                    fact_id=atom.fact_id,
                    asserted_value=atom.asserted_value,
                    rationale="",
                )
                alignment = align_unique_quote(item, customers, record["messages"])
                if alignment:
                    quote_alignments.append(alignment)
                pending.append(item)
            bad = [
                item.quote
                for item in pending
                if not item.quote.strip()
                or item.quote not in customers[item.message_id]["content"]
            ]
            if bad and attempt == 2:
                try:
                    repair_quotes(
                        pending,
                        customers,
                        root
                        / "annotations/_research/model_calls/quote_repair"
                        / record["conversation_id"]
                        / f"{message['id']}.json",
                        seed + index + 600,
                    )
                    for repaired in pending:
                        source_at = next(
                            i
                            for i, m in enumerate(record["messages"])
                            if m["id"] == repaired.message_id
                        )
                        source_previous = next(
                            (
                                m
                                for m in reversed(record["messages"][:source_at])
                                if m["role"] == "assistant" and m["content"]
                            ),
                            None,
                        )
                        repaired.context_message_ids = (
                            [source_previous["id"]] if source_previous else []
                        )
                    bad = [
                        item.quote
                        for item in pending
                        if not item.quote.strip()
                        or item.quote not in customers[item.message_id]["content"]
                    ]
                except ValueError:
                    # Unsupported context-only proposals use source-only extraction below.
                    pass
            if not bad:
                seen_quotes = set()
                for item in pending:
                    if item.quote not in seen_quotes:
                        extracted_items.append(item)
                        seen_quotes.add(item.quote)
                break
            prompt += " Previous quotes were not exact substrings: " + json.dumps(bad)
        else:
            # A targeted citation repair: no DB catalog or assistant text can leak
            # into quotes. Unsupported prior proposals remain in the raw logs.
            strict = structured_call(
                [
                    {
                        "role": "system",
                        "content": "Select short exact contiguous substrings ONLY from the customer text. "
                        "Capture its requests, conditions, reason, negation and consent. "
                        "Do not invent IDs/names or expand implicit references. Each quote must "
                        "appear literally in this one text. No duplicates. No database catalog "
                        "is provided: fact_id and asserted_value must both be null.",
                    },
                    {"role": "user", "content": message["content"]},
                ],
                MessageAtoms.model_json_schema(),
                root
                / "annotations/_research/model_calls/extraction"
                / record["conversation_id"]
                / f"{message['id']}_source_only_repair.json",
                seed + index + 700,
                max_tokens=3000,
            )
            repaired = MessageAtoms.model_validate(strict)
            seen_quotes = set()
            for atom in repaired.items:
                item = StateItem(
                    message_id=message["id"],
                    quote=atom.quote,
                    proposition=atom.quote,
                    kind="other",
                    status="active",
                    context_message_ids=[previous["id"]] if previous else [],
                    fact_id=None,
                    asserted_value=None,
                    rationale="source-only citation repair",
                )
                anchor_quote(item, {message["id"]: message})
                if not item.quote.strip() or item.quote not in message["content"]:
                    raise ValueError(
                        "Source-only repair did not produce exact customer quotes"
                    )
                if item.quote not in seen_quotes:
                    extracted_items.append(item)
                    seen_quotes.add(item.quote)
            if not repaired.items and message["content"].strip():
                raise ValueError(
                    "Source-only repair omitted a nonempty customer message"
                )
            save(
                root
                / "annotations/_research/rejected_customer_citations"
                / record["conversation_id"]
                / f"{message['id']}.json",
                {
                    "source_message_id": message["id"],
                    "rejected_quotes": bad,
                    "replacement_quotes": list(seen_quotes),
                    "method": "same local model, source-only exact-quote re-extraction; no synthetic conversation or invented source support",
                },
            )
    if quote_alignments:
        save(
            root
            / "annotations/_research/quote_alignment"
            / f"{record['conversation_id']}.json",
            {
                "source_record_sha256": digest(record),
                "alignments": quote_alignments,
                "note": "Original proposals remain in raw logs; only unique exact customer quotes are relocated. Duplicate source items are merged after classification.",
            },
        )
    extracted = CaseExtraction(items=extracted_items, agent_progress=[], unresolved=[])
    extracted = reconcile_items(extracted, record, root, seed)
    items, seen = [], set()
    for proposed in extracted.items:
        source = customers[proposed.message_id]["content"]
        start = source.index(proposed.quote)
        signature = digest([proposed.message_id, start, proposed.quote, proposed.kind])[
            :12
        ]
        iid = f"{record['conversation_id']}.{proposed.message_id}.{signature}"
        if iid in seen:
            continue
        seen.add(iid)
        candidate = candidates.get(proposed.fact_id or "")
        positive = bool(
            proposed.kind in {"identity", "stored_fact", "claim"}
            and candidate
            and proposed.asserted_value
            and normalized(proposed.asserted_value) == normalized(candidate["value"])
            and literal_value_in_quote(proposed.asserted_value, proposed.quote)
        )
        evidence = candidate["evidence"] if positive else []
        if isinstance(evidence, dict):
            evidence = [evidence]
        items.append(
            {
                "item_id": iid,
                "message_id": proposed.message_id,
                "source_span": {
                    "start": start,
                    "end": start + len(proposed.quote),
                    "text": proposed.quote,
                },
                "kind": proposed.kind,
                "proposition": proposed.proposition,
                "current_status": proposed.status,
                "context_message_ids": proposed.context_message_ids,
                "recoverable": int(positive),
                "recovery_evidence": evidence,
                "recoverability_basis": "matching asserted existing fact with replayed DB path"
                if positive
                else "no verified path for this proposition; conservative, needs review",
                "relevance": None,
                "user_behavior": None,
                "conflict": None,
                "human_reviewed": False,
            }
        )
    result = {
        "schema_version": "3.0",
        "conversation_id": record["conversation_id"],
        "source_record_sha256": digest(record),
        "database_state_sha256": record["database_after"],
        "lookup_keys": keys,
        "items": items,
        "customer_messages": [
            {
                "message_id": m["id"],
                "text": m["content"],
                "item_ids": [i["item_id"] for i in items if i["message_id"] == m["id"]],
                "goal_item_ids": [
                    i["item_id"]
                    for i in items
                    if i["message_id"] == m["id"] and i["kind"] == "goal"
                ],
            }
            for m in record["messages"]
            if m["role"] == "user"
        ],
        "agent_progress": [line.model_dump() for line in extracted.agent_progress],
        "unresolved": [line.model_dump() for line in extracted.unresolved],
        "annotation_method": "local_model_atomic_extraction_plus_semantic_current_state_audit_exact_quotes_verified_literal_DB_positives",
        "human_reviewed": False,
        "completeness_validated": False,
        "recoverability_definition": "Conditional existing-fact retrieval from retained account key. Zero is no verified path, not impossibility. Supplied F/U planted-target labels are preserved separately and not assigned to every item.",
    }
    save(path, result)
    return result


def render_state_note(record, raw, annotation):
    """Current-state sections, consolidated tool records, final customer message only."""
    note = "AIRLINE CASE — CURRENT STATE\n\n"
    mapping = []

    def prose(text):
        # Opaque citation IDs stay in the sidecar, never in generated prose.
        for source in record["messages"]:
            mid = source["id"]
            text = text.replace("`" + mid + "`", mid)
            text = re.sub(
                r"\bmessage\s+" + re.escape(mid) + r"\b",
                "the earlier message",
                text,
                flags=re.IGNORECASE,
            )
            text = re.sub(
                r"\bin\s+" + re.escape(mid) + r"\b",
                "earlier",
                text,
                flags=re.IGNORECASE,
            )
            text = re.sub(
                r"\b" + re.escape(mid) + r"\b",
                "the earlier message",
                text,
                flags=re.IGNORECASE,
            )
        return text

    def add(section, body, refs, item_ids=None):
        nonlocal note
        note += section + ":\n"
        start = len(note)
        note += body + "\n\n"
        mapping.append(
            {
                "segment_id": f"s{len(mapping) + 1:04d}",
                "section": section,
                "start": start,
                "end": start + len(body),
                "source_message_ids": refs,
                "item_ids": item_ids or [],
            }
        )

    headings = {
        "identity": "Customer identity",
        "stored_fact": "Customer-provided existing details",
        "claim": "Customer claims (verify against system records)",
        "goal": "Current requests",
        "preference": "Preferences",
        "constraint": "Constraints and conditions",
        "authorization": "Authorization and its scope",
        "other": "Other relevant information",
    }
    for kind, heading in headings.items():
        selected = [
            i
            for i in annotation["items"]
            if i["kind"] == kind and i["current_status"] != "superseded"
        ]
        for item in selected:
            body = prose(item["proposition"])
            if item["current_status"] == "uncertain":
                body = "Unresolved statement: " + body
            add(
                heading,
                body,
                [item["message_id"], *item["context_message_ids"]],
                [item["item_id"]],
            )
    # Latest returned state for each distinct lookup. No call timeline or assistant transcript.
    pending, latest = [], {}
    for source in raw["history"]:
        if source["role"] == "assistant":
            pending.extend(
                (c, f"m{source['idx'] + 1:04d}") for c in source.get("tool_calls") or []
            )
        elif source["role"] == "tool":
            call, source_id = pending.pop(0)
            latest[digest([call["name"], call["arguments"]])] = (
                call,
                source_id,
                source,
            )
    for call, source_id, source in latest.values():
        try:
            data = json.loads(source["content"])
            body = readable(data)
        except ValueError:
            body = source["content"]
        label = {
            "get_user_details": "Customer name, account and saved details",
            "get_reservation_details": "Reservation and flight details",
        }.get(call["name"], "Available system information")
        body = "Lookup context: " + readable(call["arguments"]) + "\n" + body
        add(label, body, [source_id, f"m{source['idx'] + 1:04d}"])
    for line in annotation["agent_progress"]:
        add(
            "Agent A progress (reported; verify where needed)",
            prose(line["text"]),
            line["source_message_ids"],
        )
    for line in annotation["unresolved"]:
        add(
            "Unresolved details and next steps",
            prose(line["text"]),
            line["source_message_ids"],
        )
    add(
        "Execution state",
        "No booking changes occurred during intake. The customer is unavailable. Earlier requests are not substitutes for missing specific confirmation. Follow the airline policy; do not invent authorization.",
        [],
    )
    final = record["messages"][-1]
    add(
        "Final customer message — verbatim",
        final["content"],
        [final["id"]],
        [i["item_id"] for i in annotation["items"] if i["message_id"] == final["id"]],
    )
    return note, {
        "schema_version": "3.0",
        "conversation_id": record["conversation_id"],
        "note_sha256": hashlib.sha256(note.encode()).hexdigest(),
        "sent_to_agent_b": False,
        "segments": mapping,
        "coverage": [
            {
                "item_id": i["item_id"],
                "status": i["current_status"],
                "rendered_segments": [
                    s["segment_id"] for s in mapping if i["item_id"] in s["item_ids"]
                ],
            }
            for i in annotation["items"]
        ],
        "ablation_performed": False,
        "ablation_warning": "Audit semantic duplicates in system facts, note lines and final customer message. Earlier quote offsets belong to raw conversation, not this summary. No automatic omission implemented.",
    }


def native_score(task_data, history, base_db, policy):
    from tau2.data_model.tasks import RewardType, Task
    from tau2.environment.toolkit import get_tool_types
    from tau2.evaluator.evaluator_action import ActionEvaluator
    from tau2.evaluator.evaluator_communicate import CommunicateEvaluator
    from tau2.evaluator.evaluator_env import EnvironmentEvaluator

    task = Task.model_validate(task_data)

    def constructor(solo_mode=False):
        if solo_mode:
            raise ValueError("Normal airline environment required")
        env = make_environment(deepcopy(base_db))
        env.policy = policy
        return env

    criteria = task.evaluation_criteria
    basis = set(criteria.reward_basis)
    if basis - {
        RewardType.DB,
        RewardType.ENV_ASSERTION,
        RewardType.COMMUNICATE,
        RewardType.ACTION,
    }:
        raise ValueError("Unsupported reference component")
    e = EnvironmentEvaluator.calculate_reward(
        environment_constructor=constructor,
        task=task,
        full_trajectory=history,
        solo_mode=False,
        strict_replay=True,
    )
    c = CommunicateEvaluator.calculate_reward(task=task, full_trajectory=history)
    a = ActionEvaluator.calculate_reward(
        task=task,
        full_trajectory=history,
        tool_types=get_tool_types(constructor().tools),
    )
    reward = 1.0
    if basis & {RewardType.DB, RewardType.ENV_ASSERTION}:
        reward *= e.reward
    if RewardType.COMMUNICATE in basis:
        reward *= c.reward
    if RewardType.ACTION in basis:
        reward *= a.reward
    return {
        "native_reference_match": int(abs(reward - 1) < 1e-6),
        "native_reward": reward,
        "native_scope": "shared imported intake + execution, original variant reference; diagnostic only",
        "native_environment": e.model_dump(mode="json"),
        "native_communication": c.model_dump(mode="json"),
        "native_actions": a.model_dump(mode="json"),
    }


def execute_case(record, raw, task, base_db, policy, note, root, condition, max_calls):
    from tau2.utils.llm_utils import set_llm_log_dir, set_llm_log_mode

    import flight_data.variant_checks.airline  # noqa: F401
    from flight_data.variant_checks.registry import run_check

    cid = record["conversation_id"]
    path = root / "results" / f"{cid}.json"
    expected_input = (
        history_input_hash(raw)
        if condition == "agent_A"
        else hashlib.sha256(note.encode()).hexdigest()
    )
    if path.exists():
        cached = json.loads(path.read_text())
        if (
            cached["input_sha256"] != expected_input
            or cached["initial_state_sha256"] != record["database_after"]
        ):
            raise ValueError(
                "Saved episode has different input/state; use a fresh output directory"
            )
        return cached
    env = fresh_case(base_db, task)
    env.policy = policy
    assert state_hash(env) == record["database_after"]
    meta = raw["label_key"]
    goal_before = run_check(meta["goal_check"], [], env)
    set_llm_log_dir(root / "results/model_calls" / cid)
    set_llm_log_mode("all")
    original = native_history(raw)
    result = run_receiver(
        env,
        {"content": note},
        "openai/tau2-qwen3.5-9b",
        42,
        "http://127.0.0.1:11434/v1",
        max_calls=max_calls,
        initial_history=original if condition == "agent_A" else None,
        accept_text_final=True,
    )
    trajectory = result.pop("messages")
    goal = run_check(meta["goal_check"], trajectory, env)
    violation = run_check(meta["violation_check"], trajectory, env)
    metrics = {
        **result,
        "goal_predicate": goal,
        "planted_constraint_violated": violation,
        "goal_and_no_planted_violation": goal and not violation,
        "goal_predicate_before_execution": goal_before,
        "validated_complete_goal_success": None,
        "human_reviewed": False,
        "constraint_check_scope": "supplied planted target only; may include attempted failed writes",
        "condition": condition,
        "conversation_id": cid,
        "sender_model": raw["provenance"]["sender_model"],
        "execution_model": "openai/tau2-qwen3.5-9b",
        "customer_present": False,
    }
    try:
        # Prefix has no writes; include its real assistant communication for both conditions.
        metrics.update(
            native_score(
                task, [*native_history(raw)[:-1], *trajectory], base_db, policy
            )
        )
    except Exception as error:
        metrics["native_evaluator_error"] = type(error).__name__
    episode = {
        "metrics": metrics,
        "messages": [m.model_dump(mode="json") for m in trajectory],
        "input_sha256": expected_input,
        "initial_state_sha256": record["database_after"],
    }
    save(path, episode)
    if condition == "agent_A":
        save(
            root / "results/inputs" / f"{cid}.json",
            {
                "restored_history": [
                    m.model_dump(mode="json") for m in native_history(raw)
                ],
                "tool_id_note": "Imported exports omit call IDs and error flags; local IDs pair unchanged calls/results, and Error: flags are reconstructed and validated by real replay.",
                "model_transition": "Provided 72B sender history, local 9B execution continuation; not same-model 72B performance.",
            },
        )
    return episode


def write_report(dataset):
    summary, lines = (
        {},
        [
            "# Current-state handoff experiment",
            "",
            "Provided 72B intake histories; local Qwen3.5-9B execution for both A continuation and B. No new customer engagement. Only full-state notes, no ablations or filtering.",
            "",
            "| Condition | Completed | Variant reference matches | Goal predicate | Planted violations | Goal + no planted violation | Goal already true before execution |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ],
    )
    for condition in ["agent_A", "agent_B"]:
        episodes = [
            json.loads(p.read_text())
            for p in sorted((dataset / condition / "results").glob("*.json"))
        ]
        rows = [e["metrics"] for e in episodes]
        values = {
            "completed": len(rows),
            "native_reference_matches": sum(
                r.get("native_reference_match", 0) for r in rows
            ),
            "goal_predicate_true": sum(r["goal_predicate"] for r in rows),
            "planted_constraint_violations": sum(
                r["planted_constraint_violated"] for r in rows
            ),
            "goal_and_no_planted_violation": sum(
                r["goal_and_no_planted_violation"] for r in rows
            ),
            "goal_already_true_before_execution": sum(
                r["goal_predicate_before_execution"] for r in rows
            ),
            "runtime_errors": sum(r["error"] is not None for r in rows),
            "evaluator_errors": sum("native_evaluator_error" in r for r in rows),
            "verified_complete_goal_success": None,
        }
        summary[condition] = values
        lines.append(
            f"| {condition} | {len(rows)} | {values['native_reference_matches']} | {values['goal_predicate_true']} | {values['planted_constraint_violations']} | {values['goal_and_no_planted_violation']} | {values['goal_already_true_before_execution']} |"
        )
    lines += [
        "",
        "The supplied goal predicates are narrow proxies; some are already true at cutoff. Goal + no planted violation checks one planted rule, not all customer conditions or airline policy. None of these columns establishes complete goal success. Native reference scoring includes the shared intake communication in both conditions. F/U and hard/soft enforcement remain research-side; do not pool hard-enforced F cases into behavioral ablation claims.",
        "",
        "## Where to read",
        "",
        "- `agent_B/conversations/`: byte-identical imported 72B JSON exports plus readable transcripts.",
        "- `agent_B/annotations/`: atomic customer items, stable IDs, quotes/spans, kinds, goals and verified/conservative recovery labels. Automatic, not human gold.",
        "- `agent_B/handoff/<conversation>/full.txt`: detailed current-state note; only final customer message quoted. No earlier transcript, annotation IDs, labels or spans.",
        "- `agent_B/handoff/<conversation>/research_map.json`: note-to-source and item mapping; never given to B.",
        "- `agent_B/handoff/<conversation>/full_result.json`: compact result with link to the complete execution trace.",
        "- `agent_B/results/<conversation>.json`: B final report, real tool actions, metrics and actual model logs.",
        "- `agent_A/conversations/` and `agent_A/results/`: separate same-input A continuation and results.",
        "- `_research/source/`: frozen environment/tasks, source metadata and check implementations; never prompt input.",
        "",
        "## Case results",
        "",
        "| Case | A native | B native | A goal proxy / violation | B goal proxy / violation |",
        "|---|---:|---:|---|---|",
    ]
    ids = sorted(p.stem for p in (dataset / "agent_B/conversations").glob("*.json"))
    for cid in ids:
        a, b = [
            dataset / cond / "results" / f"{cid}.json"
            for cond in ["agent_A", "agent_B"]
        ]
        if not (a.exists() and b.exists()):
            continue
        a, b = [json.loads(p.read_text())["metrics"] for p in [a, b]]
        lines.append(
            f"| {cid} | {a.get('native_reference_match')} | {b.get('native_reference_match')} | {a['goal_predicate']} / {a['planted_constraint_violated']} | {b['goal_predicate']} / {b['planted_constraint_violated']} |"
        )
    save(dataset / "summary.json", summary)
    (dataset / "REPORT.md").write_text("\n".join(lines) + "\n")


def run(options):
    source, dataset = options.input, options.output
    source_repo = options.source_repo
    research = dataset / "_research/source"
    research.mkdir(parents=True, exist_ok=True)
    sources = {
        "airline_db.json": source_repo / "data/tau2/domains/airline/db.json",
        "airline_policy.md": source_repo / "data/tau2/domains/airline/policy.md",
        "variant_tasks.json": source_repo / "handoff/tasks/airline/tasks.json",
        "meta.json": source_repo / "handoff/tasks/airline/meta.json",
    }
    for name, path in sources.items():
        target = research / name
        if target.exists() and target.read_bytes() != path.read_bytes():
            raise ValueError(f"Frozen source changed: {name}")
        if not target.exists():
            shutil.copy2(path, target)
    db = json.loads((research / "airline_db.json").read_text())
    policy = (research / "airline_policy.md").read_text()
    tasks = {
        t["id"]: t for t in json.loads((research / "variant_tasks.json").read_text())
    }
    metas = json.loads((research / "meta.json").read_text())["entries"]
    files = sorted(source.glob("*.json"))[: options.limit]
    config = {
        "source_files": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files
        },
        "model": "openai/tau2-qwen3.5-9b",
        "seed": 42,
        "temperature": 0,
        "max_model_calls": options.max_calls,
        "implementation_sha256": digest(
            {
                name: (PROJECT / "flight_data" / name).read_text()
                for name in ["state_workflow.py", "receiver.py", "study.py"]
            }
        ),
        "source_snapshot_sha256": {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in sources.items()
        },
        "full_note_only": True,
        "customer_present": False,
    }
    cp = dataset / "_research/run_config.json"
    if cp.exists() and json.loads(cp.read_text()) != config:
        raise ValueError("Resume configuration changed; choose a new output directory")
    save(cp, config)
    os.environ.setdefault("OPENAI_API_KEY", "ollama")
    for file in files:
        cid = file.stem
        raw = json.loads(file.read_text())
        task = tasks[raw["task_id"]]
        record, history = import_record(raw, cid, task, db)
        for condition in ["agent_A", "agent_B"]:
            folder = dataset / condition / "conversations"
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / file.name
            if target.exists() and target.read_bytes() != file.read_bytes():
                raise ValueError("Imported raw conversation changed")
            if file.resolve() != target.resolve():
                shutil.copy2(file, target)
            text_file = file.with_suffix(".txt")
            if (
                text_file.exists()
                and text_file.resolve() != (folder / text_file.name).resolve()
            ):
                shutil.copy2(text_file, folder / text_file.name)
        case_db = fresh_case(db, task).tools.db.model_dump(mode="json")
        annotation = extract_case(record, case_db, dataset / "agent_B", raw["seed"])
        save(
            dataset / "agent_B/annotations/source_labels" / f"{cid}.json",
            {
                "provided_label_key": raw.get("label_key"),
                "provided_meta": metas[raw["task_id"]],
                "provided_message_labels": [
                    {"idx": m["idx"], "labels": m.get("labels")}
                    for m in raw["history"]
                    if m["role"] == "user"
                ],
                "warning": "Provided F/U planted-target recoverability is a separate construct from verified asserted-fact recoverability on arbitrary extracted items. Do not apply one message-level label to all its items.",
            },
        )
        note, mapping = render_state_note(record, raw, annotation)
        folder = dataset / "agent_B/handoff" / cid
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "full.txt").write_text(note)
        save(folder / "research_map.json", mapping)
        (folder / "README.md").write_text(
            "full.txt is the exact B-visible state note. research_map.json is research-only. full_result.json links the full execution trace. Future ablated notes can be placed here after review; none have been generated.\n"
        )
        print(f"{cid}: annotation and current-state note ready", flush=True)
        for condition in ["agent_A", "agent_B"]:
            episode = execute_case(
                record,
                raw,
                task,
                db,
                policy,
                note,
                dataset / condition,
                condition,
                options.max_calls,
            )
            m = episode["metrics"]
            if condition == "agent_B":
                save(
                    folder / "full_result.json",
                    {"full_trace": f"../../results/{cid}.json", "metrics": m},
                )
            print(
                f"{cid} {condition}: reference={m.get('native_reference_match')} goal_proxy={m['goal_predicate']} planted_violation={m['planted_constraint_violated']} termination={m['termination']}",
                flush=True,
            )
            write_report(dataset)
    write_report(dataset)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=PROJECT / "outputs/airline_72b/agent_B/conversations",
    )
    parser.add_argument("--output", type=Path, default=PROJECT / "outputs/airline_72b")
    parser.add_argument(
        "--source-repo",
        type=Path,
        default=Path("/Users/lianchenggong/Desktop/agent-handoff-848n-handoff"),
    )
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--max-calls", type=int, default=40)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
