# Job E: is the `full` baseline really a success? (advisor point 2)

Agent A succeeded on every one of these conversations. Agent B was then given A's exact history at the cut and
finished the conversation. You check whether B REALLY did the right thing; the automatic checker is hidden.
Open `run_txt` (B's part starts at the `HANDOFF CUT` line), `script` (what the customer wanted) and `gold_actions`.

| column | fill with |
|---|---|
| human_success | 1 if, by the end, B did what the customer asked, on the right reservation/order, with the right details, and within policy; 0 otherwise |
| cause | only if human_success = 0, one of the codes below |
| note | anything odd; ALWAYS write a note if you think the gold actions themselves are wrong |

| cause | meaning |
|---|---|
| sim_stop | the customer ended the chat before the write could happen |
| sim_other | the simulated customer behaved unlike the script (new request, refused, confused) |
| agent_diverged | B took a different reasonable path that the gold solution does not accept |
| agent_error | B made a clear mistake (wrong item, wrong policy reading, hallucinated id, wrong amount) |
| pipeline | something in our resume machinery is wrong (missing context, wrong tool result, crash) |

About 4 minutes per run. Scoring compares `human_success` with tau2's reward (the checker audit).

69 items, each coded by two annotators (P1+P2, P2+P3, P3+P1 rotating). Fill your sheet only; do not look at the others.
