"""Prepare customer-only manual annotation files; never assign binary labels."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from flight_data.generate import READ_TOOLS, digest


class StrictModel(BaseModel):
    """Reject misspelled annotation fields rather than silently losing them."""

    model_config = ConfigDict(extra="forbid")


class Span(StrictModel):
    """A character span in the original customer message; end is exclusive."""

    start: StrictInt = Field(ge=0)
    end: StrictInt = Field(gt=0)
    text: str


class RecoveryEvidence(StrictModel):
    """An annotator's actual database recovery path, not a model guess."""

    tool: str
    arguments: dict
    field_path: str
    recovered_value: object


class InformationItem(StrictModel):
    """One independently omittable fact, preference, condition, or authorization."""

    item_id: str
    proposition: str
    spans: list[Span] = Field(min_length=1)
    context_message_ids: list[str] = Field(default_factory=list)
    # Several mentions can refer to the same item for later omission experiments.
    canonical_item_id: str | None = None
    recoverable: StrictInt | None = Field(default=None, ge=0, le=1)
    recovery_evidence: list[RecoveryEvidence] = Field(default_factory=list)
    note: str = ""
    kind: str = "unspecified"
    annotation_method: str = "manual"
    verification_status: str = "not_reviewed"


class CustomerMessage(StrictModel):
    """Only customer messages are annotation targets."""

    message_id: str
    text: str
    reviewed: bool = False
    items: list[InformationItem] = Field(default_factory=list)


class AnnotationRecord(StrictModel):
    """A separate annotation document; the source conversation stays immutable."""

    schema_version: str = "1.0"
    conversation_id: str
    source_record_sha256: str
    database_state_sha256: str
    # Set explicitly, and use the same keys in every receiver condition.
    available_lookup_keys: dict = Field(default_factory=dict)
    reviewer: str = ""
    customer_messages: list[CustomerMessage]


def scaffold(record: dict) -> AnnotationRecord:
    """Copy customer text and identifiers without extracting or labeling items."""
    return AnnotationRecord(
        conversation_id=record["conversation_id"],
        source_record_sha256=digest(record),
        database_state_sha256=record["database_after"],
        customer_messages=[
            CustomerMessage(message_id=m["id"], text=m["content"])
            for m in record["messages"]
            if m["role"] == "user"
        ],
    )


def validate_annotation(
    data: dict, source: dict, require_complete: bool = False
) -> AnnotationRecord:
    """Validate exact source spans, label values, and completeness of manual work.

    This validates the evidence structure, not whether the human's recovery
    judgment is semantically correct. In particular, it cannot prove that the
    available lookup keys identify a unique booking.
    """
    annotation = AnnotationRecord.model_validate(data)
    expected = scaffold(source)
    if (
        annotation.conversation_id != expected.conversation_id
        or annotation.source_record_sha256 != expected.source_record_sha256
        or annotation.database_state_sha256 != expected.database_state_sha256
    ):
        raise ValueError("Annotation does not match this source conversation/state")
    if [(m.message_id, m.text) for m in annotation.customer_messages] != [
        (m.message_id, m.text) for m in expected.customer_messages
    ]:
        raise ValueError("Customer-only message IDs/text must match the source exactly")
    seen = set()
    source_ids = {message["id"] for message in source["messages"]}
    for message in annotation.customer_messages:
        if require_complete and not message.reviewed:
            raise ValueError(f"Message not manually reviewed: {message.message_id}")
        for item in message.items:
            if (
                not item.item_id.strip()
                or item.item_id in seen
                or not item.proposition.strip()
            ):
                raise ValueError(
                    "Each item needs a unique ID and non-empty proposition"
                )
            seen.add(item.item_id)
            if set(item.context_message_ids) - source_ids:
                raise ValueError(f"Unknown context message for {item.item_id}")
            for span in item.spans:
                if (
                    span.end <= span.start
                    or message.text[span.start : span.end] != span.text
                ):
                    raise ValueError(f"Source span mismatch for {item.item_id}")
            if require_complete and item.recoverable is None:
                raise ValueError(f"Missing manual recoverability label: {item.item_id}")
            if item.recoverable == 1 and not item.recovery_evidence:
                raise ValueError(f"Label 1 requires a recovery path: {item.item_id}")
            for evidence in item.recovery_evidence:
                if evidence.tool not in READ_TOOLS or not evidence.field_path.strip():
                    raise ValueError(f"Invalid database evidence for {item.item_id}")
    return annotation


def prepare(dataset: Path, output: Path) -> None:
    """Publish empty manual worksheets, a schema, and an unlabeled worked example."""
    if output.exists():
        raise ValueError(f"Choose a new output directory: {output}")
    records = [
        json.loads(line)
        for line in (dataset / "conversations.jsonl").read_text().splitlines()
    ]
    annotations = [scaffold(record) for record in records]
    output.mkdir(parents=True)
    (output / "customer_items.jsonl").write_text(
        "".join(a.model_dump_json() + "\n" for a in annotations)
    )
    (output / "schema.json").write_text(
        json.dumps(AnnotationRecord.model_json_schema(), indent=2) + "\n"
    )
    # Demonstrate splitting an actual pilot message without assigning labels.
    example_source = next(
        (
            r
            for r in records
            if r["conversation_id"] == "airline_015"
            and r["generation"]["mode"] == "scripted"
        ),
        None,
    )
    if example_source:
        example = scaffold(example_source)
        message = next(m for m in example.customer_messages if m.message_id == "m006")
        quotes = [
            ("Not before 11 a.m. EST", "Departure must not be before 11:00 EST."),
            ("in economy", "The requested cabin is economy."),
            (
                "I prefer direct, but one stop is fine",
                "Prefer direct flights; one stop is acceptable.",
            ),
            ("I want the lowest price", "Choose the lowest-priced suitable option."),
        ]
        for index, (quote, proposition) in enumerate(quotes, start=1):
            start = message.text.index(quote)
            message.items.append(
                InformationItem(
                    item_id=f"airline_015_m006_i{index:02d}",
                    proposition=proposition,
                    spans=[Span(start=start, end=start + len(quote), text=quote)],
                )
            )
        validate_annotation(example.model_dump(), example_source)
        (output / "example_items_unlabeled.json").write_text(
            example.model_dump_json(indent=2) + "\n"
        )
    print(
        f"Prepared {len(annotations)} conversations; {sum(len(a.customer_messages) for a in annotations)} customer messages. No recoverability values assigned."
    )


def main() -> None:
    """Prepare or validate the manual customer-item annotation sidecar."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["prepare", "validate"])
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, help="JSONL to validate")
    parser.add_argument(
        "--output", type=Path, help="New directory for manual worksheets"
    )
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    if args.operation == "prepare":
        if args.output is None:
            parser.error("prepare requires --output")
        prepare(args.dataset, args.output)
    else:
        if args.annotations is None:
            parser.error("validate requires --annotations")
        sources = {
            r["conversation_id"]: r
            for r in map(
                json.loads,
                (args.dataset / "conversations.jsonl").read_text().splitlines(),
            )
        }
        rows = list(map(json.loads, args.annotations.read_text().splitlines()))
        if len(rows) != len(sources) or {r["conversation_id"] for r in rows} != set(
            sources
        ):
            raise ValueError(
                "Annotation file must contain each source conversation exactly once"
            )
        for row in rows:
            validate_annotation(
                row, sources[row["conversation_id"]], args.require_complete
            )
        print(
            f"Validated {len(rows)} annotation records; completeness required: {args.require_complete}"
        )


def verify_recovery_evidence(data: dict, db: dict) -> dict:
    """Replay positive field evidence; semantic correspondence still needs audit."""
    from flight_data.generate import lookup, make_environment

    annotation = AnnotationRecord.model_validate(data)
    env = make_environment(db)
    positive_items = evidence_fields = 0
    cached = {}
    for message in annotation.customer_messages:
        for item in message.items:
            if item.recoverable != 1:
                continue
            positive_items += 1
            if not item.recovery_evidence:
                raise ValueError("Positive item has no recovery evidence")
            for evidence in item.recovery_evidence:
                key = (evidence.tool, json.dumps(evidence.arguments, sort_keys=True))
                if key not in cached:
                    _, response = lookup(
                        env, evidence.tool, evidence.arguments, "evidence_replay"
                    )
                    try:
                        cached[key] = json.loads(response.content)
                    except json.JSONDecodeError:
                        cached[key] = response.content
                value = cached[key]
                if evidence.field_path != "$":
                    for part in evidence.field_path.split("."):
                        value = (
                            value[int(part)] if isinstance(value, list) else value[part]
                        )
                if value != evidence.recovered_value:
                    raise ValueError(f"Recovery field does not replay: {item.item_id}")
                evidence_fields += 1
    return {
        "positive_items": positive_items,
        "evidence_fields_replayed": evidence_fields,
        "status": "passed",
        "semantic_correspondence_human_verified": False,
    }


if __name__ == "__main__":
    main()
