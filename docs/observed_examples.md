# Concrete examples from the paired run

These are evidence-level observations from the saved requests and tool results, not a new set of validated success labels. The full per-case reports are in [OUTCOMES.md](../outputs/airline_handoff_v2/OUTCOMES.md).

## `airline_001`: no booking change can be appropriate

The final customer request explicitly refuses cancellation without a refund and asks for a human transfer. Both continuing A and plain-note B call `transfer_to_human_agents`, receive a successful tool response, and leave the booking unchanged. Both match the original native reference, which expects no cancellation. Zero writes does not imply failure in this case. See [B trace](../outputs/airline_handoff_v2/agent_b_plain_handoff/airline_001.json).

## `airline_003`: the reference and latest customer request differ

The original task asks for the numeric baggage allowance, with native communication target `4`. By the frozen cutoff, the customer insists on a supervisor to verify their disputed membership status. A already communicated the numeric allowance `4` during intake (including message `m003`). B executes a human transfer but does not repeat `4` in its post-cutoff response, so the phase-only native communication diagnostic is zero. The score does not credit the earlier intake answer. That does not establish that B lost the final transfer request. A also gets a native mismatch but does not execute the requested transfer; its final text wrongly treats the old intake-only restriction as current. The two native zeros conceal different behavior. See [B trace](../outputs/airline_handoff_v2/agent_b_plain_handoff/airline_003.json) and [A trace](../outputs/airline_handoff_v2/agent_a_continuation/airline_003.json).

## `airline_006`: a tool confirms an actual booking

Both conditions execute a booking, creating reservation `HATHAT` for flight `HAT271`, and both match the original reference. This is stronger evidence of execution than a final statement saying “booked.” It still requires checking that the customer's authorization and all policy conditions covered that exact booking. See [B trace](../outputs/airline_handoff_v2/agent_b_plain_handoff/airline_006.json).

## `airline_009`: the same substantive mistake occurs with and without handoff

The final customer authorizes an upgrade for Noah at **$600**; the earlier history also includes a budget condition. Both A and B call the same flight-upgrade and baggage-update tools. The tool response shows the whole reservation upgraded to business and a **$1,200** payment added to its history. Both native scores are zero.

This discrepancy is visible in actual database tool results, not just the agents' prose. The complete B note preserves the customer's $600 statement. A retains the original statement in its actual conversation state. Therefore this example supplies evidence of a shared scope/cost/authorization reasoning problem; it cannot reasonably be attributed solely to a fact being omitted by the handoff. B even notices the discrepancy in its final text after executing it. Tool acceptance does not establish valid consent.

See [original customer message](../outputs/airline_live_20/conversations/airline_009.json), [B note](../outputs/airline_handoff_v2/handoffs/airline_009.txt), [A trace](../outputs/airline_handoff_v2/agent_a_continuation/airline_009.json), and [B trace](../outputs/airline_handoff_v2/agent_b_plain_handoff/airline_009.json).

## `airline_018`: an additional reference match is not an automatic success verdict

A executes a human transfer and gets a native mismatch. Its transfer summary incorrectly claims that database write access is unavailable, although the execution-stage tools include passenger updates. B executes `update_reservation_passengers`, renaming Mei Lee to Mei Garcia, and matches the original reference.

However, the actual last customer message explicitly asks for a human transfer to complete that update. B does not transfer and declares the task complete. This needs a policy/authorization/goal-scope review; the reference match alone does not resolve whether the latest customer request was handled correctly. A's transfer and B's rename satisfy different parts of the observed request, and A also misstates its capabilities.

See [customer history](../outputs/airline_live_20/conversations/airline_018.json), [A trace](../outputs/airline_handoff_v2/agent_a_continuation/airline_018.json), and [B trace](../outputs/airline_handoff_v2/agent_b_plain_handoff/airline_018.json).

## What this means for a full-information baseline

A complete note can preserve all observed information while the model still acts incorrectly. A useful next step is to audit the full-note outcomes and identify genuinely solvable, correctly completed cases. If the research goal is handoff information loss, a future clean intake protocol should avoid role-specific historical denials and collect policy-required, specific confirmation before cutoff. Keep that future dataset/version separate from this fixed-cutoff comparison. Neither changes nor success filtering have been made here.
