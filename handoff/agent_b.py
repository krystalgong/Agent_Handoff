"""Agent B: a stock tau2 LLMAgent whose own context is replaced by a handoff.

tau2 replays the cut's prefix into the environment and the user simulator as usual (the customer keeps the
true history). Only the agent's LLM context differs:
  full        B gets the native prefix messages (exactly what Agent A saw); this is the stock LLMAgent
  any other   system prompt = tau2's own agent prompt + a takeover instruction + <handoff>…</handoff>;
              conversation = the customer's most recent message, verbatim, as B's first user turn
tau2 itself is unmodified: we override LLMAgent.get_init_state (orchestrator.py:559 passes the prefix there)
and the first _generate_next_message call.

The handoff for a run is looked up through a key in the agent's llm_args (`_handoff_key`), which the factory
pops before any LLM call. handoff/resume.py fills HANDOFF_REGISTRY.
"""

from __future__ import annotations

import threading

from tau2.agent.llm_agent import AGENT_INSTRUCTION, SYSTEM_PROMPT, LLMAgent, LLMAgentState
from tau2.data_model.message import MultiToolMessage, SystemMessage, ToolMessage, UserMessage

TAKEOVER = """
You are taking over a customer conversation that is already in progress. The previous agent (Agent A) had to
stop and left you the handoff in <handoff> below. You cannot see the earlier conversation. The customer does not
know that the agent has changed; continue naturally from where Agent A stopped. Re-check anything you need with
your tools; follow the policy exactly as if you had handled the whole conversation.
""".strip()

HANDOFF_BLOCK = "\n<handoff>\n{handoff}\n</handoff>"
EMPTY_HANDOFF = "(Agent A left no handoff.)"
EMPTY_RETRIES = 2

HANDOFF_REGISTRY: dict[str, dict] = {}
_LOCK = threading.Lock()


def register_handoff(key: str, condition: str, text: str | None, latest_customer: str) -> None:
    with _LOCK:
        HANDOFF_REGISTRY[key] = {"condition": condition, "text": text, "latest_customer": latest_customer}


class HandoffAgent(LLMAgent):
    def __init__(self, *args, condition: str, handoff_text: str | None, latest_customer: str, **kw):
        super().__init__(*args, **kw)
        self.condition = condition
        self.handoff_text = handoff_text
        self.latest_customer = latest_customer
        self.empty_resamples = 0

    @property
    def native(self) -> bool:
        return self.condition == "full"

    @property
    def system_prompt(self) -> str:
        if self.native:
            return super().system_prompt
        sp = SYSTEM_PROMPT.format(domain_policy=self.domain_policy,
                                  agent_instruction=AGENT_INSTRUCTION + "\n\n" + TAKEOVER)
        return sp + HANDOFF_BLOCK.format(handoff=(self.handoff_text or "").strip() or EMPTY_HANDOFF)

    def get_init_state(self, message_history=None):
        if self.native:
            return super().get_init_state(message_history)
        # B starts with no conversation; the prefix still drives the environment and the user simulator
        return LLMAgentState(system_messages=[SystemMessage(role="system", content=self.system_prompt)],
                             messages=[])

    def _generate_next_message(self, message, state):
        if not self.native and not state.messages and isinstance(message, (ToolMessage, MultiToolMessage)):
            # first turn after a cut that ended on A's tool results: B never made that call, so the results
            # cannot be shown as tool messages. B sees the customer's latest message instead; what A learned
            # from the results reaches B only through the handoff (that is the ablation).
            message = UserMessage(role="user", content=self.latest_customer or "(The customer is waiting.)")
        elif not self.native and not state.messages and isinstance(message, UserMessage):
            # cut ended on a customer turn: that IS the latest customer message; keep it as is
            pass
        n_msgs, base_args = len(state.messages), self.llm_args
        try:
            for attempt in range(EMPTY_RETRIES + 1):
                try:
                    out = super()._generate_next_message(message, state)
                    out.validate()  # tau2 checks this only later, in Orchestrator.step, where it is fatal
                    return out
                except ValueError as e:
                    # the model returned neither text nor a tool call and tau2 rejects that message. Re-sample
                    # this one call at temperature 0.7 (a greedy retry fails identically); counted in run meta.
                    if "must have either content or tool_calls" not in str(e) or attempt == EMPTY_RETRIES:
                        raise
                    del state.messages[n_msgs:]  # drop the input message the failed call appended
                    self.llm_args = {**base_args, "temperature": 0.7}
                    self.empty_resamples += 1
        finally:
            self.llm_args = base_args


def create_handoff_agent(tools, domain_policy, **kwargs):
    llm_args = dict(kwargs.get("llm_args") or {})
    key = llm_args.pop("_handoff_key")
    h = HANDOFF_REGISTRY[key]
    agent = HandoffAgent(
        tools=tools, domain_policy=domain_policy, llm=kwargs.get("llm"), llm_args=llm_args,
        additional_stop_tool_names=kwargs.get("additional_stop_tool_names", frozenset()),
        condition=h["condition"], handoff_text=h["text"], latest_customer=h["latest_customer"],
    )
    h["agent"] = agent
    return agent


def register() -> None:
    from tau2.registry import registry

    if "handoff_agent" not in registry.get_agents():
        registry.register_agent_factory(create_handoff_agent, "handoff_agent")
