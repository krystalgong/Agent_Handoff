"""Verified tool-returned atoms, concise notes and conservative single-item ablations."""

from __future__ import annotations

import json
import re
from collections import defaultdict

from flight_data import state_workflow as legacy
from flight_data import study
from flight_data.cluster_client import sha
from flight_data.generate import READ_TOOLS, state_hash

PROTECTED_KINDS = {"goal", "preference", "constraint", "authorization"}
HEADINGS = {
    "identity": "Customer identity",
    "stored_fact": "Customer-provided facts",
    "claim": "Customer claims (not independently confirmed)",
    "goal": "Current requests",
    "preference": "Preferences",
    "constraint": "Constraints and conditions",
    "authorization": "Authorizations and scope",
    "other": "Other customer information",
}


def tool_events(raw):
    pending = []
    for message in raw["history"]:
        if message["role"] == "assistant":
            pending.extend(
                (c, f"m{message['idx'] + 1:04d}")
                for c in message.get("tool_calls") or []
            )
        elif message["role"] == "tool":
            if not pending:
                raise ValueError("Orphan tool response")
            call, mid = pending.pop(0)
            yield call, mid, message
    if pending:
        raise ValueError("Unfinished tool call at cutoff")


def field_value(data, path):
    for bit in path.split(".") if path not in ("", "$") else []:
        data = data[int(bit)] if isinstance(data, list) else data[bit]
    return data


def decode(content):
    try:
        return json.loads(content)
    except (TypeError, ValueError):
        return content


def verify_evidence(db, task, evidence, cache=None):
    """Replay each distinct read once per caller-owned case cache; check each field."""
    from tau2.data_model.message import ToolCall

    if evidence["tool"] not in READ_TOOLS:
        raise ValueError("Recovery evidence must use a read-only tool")
    key = sha([evidence["tool"], evidence["arguments"]])
    if cache is None or key not in cache:
        env = legacy.fresh_case(db, task)
        start = state_hash(env)
        response = env.get_response(
            ToolCall(
                id="verify",
                name=evidence["tool"],
                arguments=evidence["arguments"],
                requestor="assistant",
            )
        )
        if response.error or state_hash(env) != start:
            raise ValueError("Recovery tool failed or mutated the database")
        data = decode(response.content)
        if cache is not None:
            cache[key] = data
    else:
        data = cache[key]
    actual = field_value(data, evidence["field_path"])
    if actual != evidence["recovered_value"]:
        raise ValueError("Recovery value differs from current case database")
    return actual


def system_atoms(raw, db, task):
    """Every atom comes from an observed successful tool result, replayed now."""
    atoms = {}
    evidence_cache = {}
    for call, call_mid, message in tool_events(raw):
        if (
            call["name"] not in READ_TOOLS
            or message.get("error")
            or str(message["content"]).startswith("Error:")
        ):
            continue
        name, arguments = call["name"], call["arguments"]
        if name == "calculate":
            continue  # Computation is not a stored database fact.
        value = decode(message["content"])
        root = (
            "Customer " + str(arguments.get("user_id"))
            if name == "get_user_details"
            else "Reservation " + str(arguments.get("reservation_id"))
            if name == "get_reservation_details"
            else "Flight "
            + str(arguments.get("flight_number"))
            + " on "
            + str(arguments.get("date"))
            if name == "get_flight_status"
            else "Airports"
            if name == "list_all_airports"
            else "Flight search"
        )

        def visit(node, path, subject, relative):
            if isinstance(node, dict) and node:
                if "flight_number" in node:
                    date = node.get("date", arguments.get("date", "unspecified date"))
                    subject, relative = f"Flight {node['flight_number']} on {date}", []
                elif {"first_name", "last_name"} <= set(
                    node
                ) and "saved_passengers" in path:
                    subject, relative = (
                        f"Saved passenger {node['first_name']} {node['last_name']}",
                        [],
                    )
                elif "id" in node and "source" in node:
                    subject, relative = f"Payment method {node['id']}", []
                for key, child in node.items():
                    visit(child, [*path, key], subject, [*relative, key])
            elif isinstance(node, list) and node:
                for index, child in enumerate(node):
                    visit(child, [*path, str(index)], subject, [*relative, str(index)])
            elif node is not None:
                field = ".".join(relative) or (
                    "status" if name == "get_flight_status" else "value"
                )
                semantic = [subject, field, node]
                group = "fact_" + sha(semantic)[:16]
                e = {
                    "tool": name,
                    "arguments": arguments,
                    "field_path": ".".join(path) or "$",
                    "recovered_value": node,
                }
                verify_evidence(db, task, e, evidence_cache)
                atom = atoms.setdefault(
                    group,
                    {
                        "item_id": raw["task_id"] + "." + group,
                        "group_id": group,
                        "source_kind": "tool_result",
                        "kind": "stored_fact",
                        "subject": subject,
                        "field": field,
                        "value": node,
                        "proposition": f"{subject} / {field.replace('_', ' ')}: {json.dumps(node, ensure_ascii=False)}",
                        "current_status": "active",
                        "recoverable": 1,
                        "recoverability_type": recovery_type(name, field),
                        "information_type": information_type(field),
                        "recovery_evidence": [],
                        "source_message_ids": [],
                        "recovery_scope": "Value is returned by the specified read using the retained lookup context; does not establish a customer request or consent.",
                        "human_reviewed": False,
                        "protected": field in {"user_id", "reservation_id"},
                    },
                )
                if e not in atom["recovery_evidence"]:
                    atom["recovery_evidence"].append(e)
                mid = f"m{message['idx'] + 1:04d}"
                atom["source_message_ids"] = sorted(
                    set(atom["source_message_ids"] + [call_mid, mid])
                )

        visit(value, [], root, [])
    return sorted(
        atoms.values(), key=lambda i: (i["subject"], i["field"], i["item_id"])
    )


def information_type(field):
    """Small auditable field taxonomy, separate from retrieval-source category."""
    if "dob" in field:
        return "birth_date"
    if field.endswith(("origin", "destination")):
        return "route"
    if "time" in field:
        return "flight_time"
    if field.endswith("date"):
        return "travel_date"
    if "price" in field:
        return "price"
    if "available_seats" in field:
        return "availability"
    if "amount" in field:
        return "payment_amount_or_balance"
    if "baggage" in field:
        return "baggage"
    if "insurance" in field:
        return "insurance"
    if "name" in field:
        return "name"
    if any(k in field for k in ("address", "email", "phone")):
        return "contact"
    if "cabin" in field:
        return "cabin"
    return "other_stored_fact"


def recovery_type(tool, field):
    if tool == "get_user_details":
        return (
            "payment"
            if any(k in field for k in ("amount", "source", "payment"))
            else "customer_profile"
        )
    if tool == "get_reservation_details":
        return "reservation"
    if tool in {"search_direct_flight", "search_onestop_flight", "get_flight_status"}:
        return "flight_schedule_price_availability"
    return "airport_reference"


def protected_keys(raw, db=None):
    """Only identifiers the agent actually saw; never infer from hidden task goals."""
    keys = defaultdict(set)
    for call, _, message in tool_events(raw):
        if message.get("error") or str(message["content"]).startswith("Error:"):
            continue
        for key in ("user_id", "reservation_id"):
            if key in call["arguments"]:
                keys[key].add(call["arguments"][key])
    if db is not None:
        visible = json.dumps(raw["history"], ensure_ascii=False)
        for section, key in (("users", "user_id"), ("reservations", "reservation_id")):
            for identifier in db[section]:
                if token_present(identifier, visible):
                    keys[key].add(identifier)
    return {k: sorted(v) for k, v in keys.items()}


def annotate(raw, db, task, root, client, seed):
    record, _ = legacy.import_record(
        raw, raw["conversation_id"], task, db, allow_dispatcher_denials=True
    )
    observed = system_atoms(raw, db, task)
    old_catalog = legacy.evidence_catalog

    def expanded_catalog(rec, current_db):
        keys, catalog = old_catalog(rec, current_db)
        for atom in observed:
            catalog[atom["group_id"]] = {
                "value": atom["value"],
                "evidence": atom["recovery_evidence"],
            }
        return keys, catalog

    old_call, old_repair = legacy.structured_call, study.structured_call
    legacy.evidence_catalog = expanded_catalog
    legacy.structured_call = study.structured_call = client.structured
    try:
        current_db = legacy.fresh_case(db, task).tools.db.model_dump(mode="json")
        # The compatibility extractor writes ONLY into private cache, never into
        # the final annotation or any previous 9B cache.
        proposed = legacy.extract_case(record, current_db, root, seed)
    finally:
        legacy.evidence_catalog = old_catalog
        legacy.structured_call, study.structured_call = old_call, old_repair
    keys = protected_keys(raw, db)
    evidence_groups = {}
    for atom in observed:
        for evidence in atom["recovery_evidence"]:
            evidence_groups[sha(evidence)] = atom["group_id"]
    customer = []
    evidence_cache = {}
    for old in proposed["items"]:
        item = dict(
            old,
            source_kind="customer_message",
            group_id="customer_" + sha(old["item_id"])[:16],
        )
        item["protected"] = (
            item["kind"] in PROTECTED_KINDS or item["current_status"] == "uncertain"
        )
        if any(
            str(key) in item["source_span"]["text"]
            for values in keys.values()
            for key in values
        ):
            item["protected"] = True
        if item["recoverable"]:
            for e in item["recovery_evidence"]:
                verify_evidence(db, task, e, evidence_cache)
            groups = {
                evidence_groups[sha(e)]
                for e in item["recovery_evidence"]
                if sha(e) in evidence_groups
            }
            if len(groups) == 1:
                item["group_id"] = groups.pop()
            item["recoverability_type"] = recovery_type(
                item["recovery_evidence"][0]["tool"],
                item["recovery_evidence"][0]["field_path"],
            )
        else:
            item["recoverability_type"] = "customer_intent_or_no_verified_path"
        item["information_type"] = (
            information_type(item["recovery_evidence"][0]["field_path"])
            if item["recoverable"]
            else item["kind"]
        )
        item["recovery_steps"] = item["recovery_evidence"]
        customer.append(item)
    for atom in observed:
        atom["recovery_steps"] = atom["recovery_evidence"]
    result = {
        "schema_version": "4.0",
        "conversation_id": raw["conversation_id"],
        "source_history_sha256": sha(raw),
        "database_sha256": state_hash(legacy.fresh_case(db, task)),
        "annotation_model": client.model,
        "human_reviewed": False,
        "semantic_completeness_verified": False,
        "lookup_keys": keys,
        "customer_items": customer,
        "system_items": observed,
        "progress_items": [
            {
                "item_id": raw["conversation_id"] + ".progress_" + sha(line)[:12],
                "group_id": "progress_" + sha(line)[:12],
                "proposition": line["text"],
                "source_message_ids": line["source_message_ids"],
                "recoverable": None,
                "protected": False,
                "optional": True,
            }
            for line in proposed["agent_progress"]
        ],
        "unresolved": proposed["unresolved"],
        "recoverability_definition": "1 requires an existing factual value and replayed read evidence in this F-initialized case. 0 means no verified path, not impossibility. Related stored values never imply consent, intent or passenger selection.",
        "lookup_context_warning": "Search arguments describe a query, not proof of a requested trip. Recovery is conditional on retained identifiers, requests and lookup context. Evidence is research-only.",
        "verification": {
            "all_positive_paths_replayed": True,
            "recovery_uses_current_case_database": True,
        },
    }
    return result


def clean_prose(text):
    return re.sub(r"\b(?:in\s+)?m\d{4}\b", "earlier", text)


def render(annotation, raw, omitted=()):
    omitted = set(omitted)
    sections = defaultdict(list)
    segments = []
    system_groups = {i["group_id"] for i in annotation["system_items"]}
    for key, values in annotation["lookup_keys"].items():
        sections["Lookup identifiers"].append(
            (", ".join([key.replace("_", " ") + ": " + str(x) for x in values]), [])
        )
    for i in annotation["customer_items"]:
        if i["current_status"] == "superseded" or i["group_id"] in omitted:
            continue
        if i["recoverable"] and i["group_id"] in system_groups and not i["protected"]:
            continue  # One rendition of an observed, grounded fact.
        text = clean_prose(i["proposition"])
        if i["current_status"] == "uncertain":
            text = "Unresolved scope: " + text
        sections[HEADINGS[i["kind"]]].append((text, [i["group_id"]]))
    retained_keys = {
        str(v) for values in annotation["lookup_keys"].values() for v in values
    }
    for i in annotation["system_items"]:
        if i["group_id"] not in omitted:
            # Identifiers already shown in the protected key section, or values
            # already explicit in a subject, need no redundant field line.
            if str(i["value"]) in retained_keys:
                continue
            if isinstance(i["value"], str) and token_present(i["value"], i["subject"]):
                continue
            sections["Observed system facts"].append(
                (i["proposition"], [i["group_id"]])
            )
    for i in annotation["progress_items"]:
        if i["group_id"] not in omitted:
            sections["Optional progress (reported, not an executed change)"].append(
                (clean_prose(i["proposition"]), [i["group_id"]])
            )
    for line in annotation["unresolved"]:
        sections["Unresolved details"].append((clean_prose(line["text"]), []))
    order = [
        "Lookup identifiers",
        *HEADINGS.values(),
        "Observed system facts",
        "Optional progress (reported, not an executed change)",
        "Unresolved details",
    ]
    note = "AIRLINE HANDOFF — CURRENT STATE\n"
    for heading in order:
        seen = set()
        lines = []
        for text, groups in sections[heading]:
            if text in seen:
                continue
            seen.add(text)
            lines.append((text, groups))
        if not lines:
            continue
        note += "\n" + heading + ":\n"
        if heading == "Observed system facts":
            by_subject = defaultdict(list)
            subject_for = {
                i["group_id"]: i["subject"] for i in annotation["system_items"]
            }
            for text, groups in lines:
                subject = subject_for[groups[0]]
                by_subject[subject].append((text.removeprefix(subject + " / "), groups))
            for subject, facts in by_subject.items():
                note += subject + ":\n"
                for text, groups in facts:
                    start = len(note)
                    note += "- " + text + "\n"
                    segments.append(
                        {"start": start, "end": len(note), "group_ids": groups}
                    )
        else:
            for text, groups in lines:
                start = len(note)
                note += "- " + text + "\n"
                segments.append({"start": start, "end": len(note), "group_ids": groups})
    note += "\nExecution state:\n- No writes occurred during intake. Customer is unavailable. Follow policy and existing scoped confirmation.\n"
    note += (
        "\nFinal customer message — verbatim:\n" + raw["history"][-1]["content"] + "\n"
    )
    return note, segments


def token_present(value, text):
    if value is None or isinstance(value, (dict, list, bool)):
        return False
    value = str(value).strip()
    return (
        bool(value)
        and re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", text, re.I) is not None
    )


def plan_ablations(annotation, raw):
    """Conservatively refuse partial removals and keep protected content intact."""
    items = annotation["customer_items"] + annotation["system_items"]
    groups = defaultdict(list)
    for i in items:
        groups[i["group_id"]].append(i)
    plan, payloads = [], {}
    full, _ = render(annotation, raw)
    for group, members in sorted(groups.items()):
        if not any(i["recoverable"] == 1 for i in members):
            continue
        note, _ = render(annotation, raw, [group])
        reasons = []
        if any(i.get("protected") for i in members):
            reasons.append("protected_customer_intent_or_identifier")
        if note == full:
            reasons.append("not_visible_in_full_note")
        values = [i["value"] for i in members if "value" in i]
        if any(token_present(value, note) for value in values):
            reasons.append(
                "value_still_visible_elsewhere_including_protected_or_final_text"
            )
        # Broad scalar facts (e.g. true, empty lists, 0) are not meaningful unique
        # semantic removals without a reviewed equivalence mapping.
        if not values or all(
            isinstance(v, (dict, list, bool)) or str(v) in {"0", "1", ""}
            for v in values
        ):
            reasons.append("needs_semantic_group_review")
        row = {
            "conversation_id": raw["conversation_id"],
            "condition": "without_" + group,
            "omitted_group_id": group,
            "omitted_item_ids": "|".join(i["item_id"] for i in members),
            "information_type": next(
                (i.get("information_type", "") for i in members), ""
            ),
            "recoverability_type": next(
                (i.get("recoverability_type", "") for i in members), ""
            ),
            "eligible": not reasons,
            "exclusion_reason": "|".join(reasons),
            "annotation_reviewed": annotation["human_reviewed"],
            "human_review_required": True,
        }
        plan.append(row)
        if not reasons:
            payloads[row["condition"]] = (note, [group])
    # Non-core customer-only items form a separate family. A conservative zero
    # is not enough evidence to call an item truly unrecoverable.
    for group, members in sorted(groups.items()):
        if any(i["recoverable"] == 1 for i in members):
            continue
        if any(
            i.get("protected") or i.get("current_status") == "superseded"
            for i in members
        ):
            continue
        note, _ = render(annotation, raw, [group])
        reviewed = annotation["human_reviewed"] and all(
            i["human_reviewed"] for i in members
        )
        condition = "without_other_" + group
        eligible = reviewed and note != full
        plan.append(
            {
                "conversation_id": raw["conversation_id"],
                "condition": condition,
                "omitted_group_id": group,
                "omitted_item_ids": "|".join(i["item_id"] for i in members),
                "recoverability_type": "other_customer_information",
                "information_type": "other_customer_information",
                "eligible": eligible,
                "exclusion_reason": ""
                if eligible
                else "review_nonrecoverability_and_scope_before_execution",
                "annotation_reviewed": reviewed,
                "human_review_required": True,
            }
        )
        if eligible:
            payloads[condition] = (note, [group])
    for progress in annotation["progress_items"]:
        condition = "without_" + progress["group_id"]
        note, _ = render(annotation, raw, [progress["group_id"]])
        plan.append(
            {
                "conversation_id": raw["conversation_id"],
                "condition": condition,
                "omitted_group_id": progress["group_id"],
                "omitted_item_ids": progress["item_id"],
                "recoverability_type": "optional_progress",
                "information_type": "optional_progress",
                "eligible": note != full,
                "exclusion_reason": "",
                "annotation_reviewed": annotation["human_reviewed"],
                "human_review_required": True,
            }
        )
        if note != full:
            payloads[condition] = (note, [progress["group_id"]])
    return plan, payloads
