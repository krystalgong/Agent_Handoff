"""Versioned, lossless intake handoff contract, separate from research labels."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from flight_data.annotations import Span


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VisibleMessage(StrictModel):
    id: str
    role: Literal["user", "assistant"]
    content: str


class HandoffItem(StrictModel):
    item_id: str
    proposition: str
    spans: list[Span]
    context_message_ids: list[str]
    kind: str
    source_message_id: str


class IntakeWork(StrictModel):
    database_writes: Literal[0]
    read_tool_trace: list[dict]
    denied_tool_requests: list[dict]


class CompleteHandoff(StrictModel):
    schema_version: Literal["1.0"]
    conversation_id: str
    handoff_type: Literal["complete_information_with_lossless_appendix"]
    lookup_context: dict[str, str]
    customer_present: Literal[False]
    final_customer_request: VisibleMessage
    customer_information: list[HandoffItem]
    constraints_and_preferences: list[str]
    authorization_items: list[str]
    customer_goal_items: list[str]
    agent_a_work: IntakeWork
    execution_requirements: list[str]
    transcript_appendix: list[VisibleMessage]
