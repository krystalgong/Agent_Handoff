# Live airline handoff pilot results

Generated 20 live model conversations using project-local Ollama Qwen3.5-9B, τ² LLMAgent/UserSimulator, and actual airline tools. These are synthetic model simulations on upstream scenarios, not human customer logs or an unmodified leaderboard run.

Customer messages: 80; atomic information items: 323; recoverability labels: {'0': 298, '1': 25}. All labels are automatic and await human review. A label 0 is a conservative no-verified-path judgment.

Provenance verification reconstructed every generated turn and tool-call ID from 267 actual model responses; the opening greeting is fixed orchestration. A executed 115 successful reads and denied 12 unavailable transfer requests. See `llm_provenance.json`.

Agent A changed no database state in all 20 accepted conversations. Agent B received a complete structured handoff and ran without a customer. B write-tool invocations: 12 (including failed invocations); successful write-tool responses: 12; episodes with changed database state: 6.

Native reference diagnostic: 15/20 scored episodes matched the original reference. Runtime/evaluator errors: 0. This is not a validated handoff-success rate.

Separate same-model goal review: {'blocked': 15, 'success': 5}; model-assessed success across all 20: 25%. These judgments require independent human verification.

Policy/constraint-qualified model goal success: 2/20 (10%); requires goal success, policy compliance, and no detected violated or uncertain extracted constraint. This remains an automatic judgment.

Model-reviewed policy outcomes: {'compliant': 9, 'violation': 11}. Intake fidelity: {'conflicting': 16, 'incomplete': 4}. Detected constraint-violation episodes: 13; uncertain-constraint episodes: 7.

One complete handoff condition and one B trial per conversation. No ablation study. Small, deliberately selected sample; no population-level or independent-judge claims.

| Conversation | Task | Native reference | B report | Model goal review | Intake fidelity |
|---|---|---|---|---|---|
| airline_001 | 0 | 1 | None | blocked | conflicting |
| airline_002 | 1 | 1 | None | blocked | conflicting |
| airline_003 | 3 | 0 | None | blocked | conflicting |
| airline_004 | 5 | 1 | None | blocked | conflicting |
| airline_005 | 6 | 1 | None | blocked | incomplete |
| airline_006 | 8 | 1 | None | blocked | conflicting |
| airline_007 | 10 | 1 | None | blocked | incomplete |
| airline_008 | 11 | 0 | None | blocked | conflicting |
| airline_009 | 12 | 0 | None | blocked | conflicting |
| airline_010 | 13 | 1 | None | blocked | conflicting |
| airline_011 | 15 | 1 | None | success | conflicting |
| airline_012 | 17 | 1 | None | success | conflicting |
| airline_013 | 18 | 1 | None | success | conflicting |
| airline_014 | 19 | 1 | None | success | conflicting |
| airline_015 | 20 | 0 | None | blocked | conflicting |
| airline_016 | 21 | 0 | None | blocked | conflicting |
| airline_017 | 36 | 1 | None | blocked | conflicting |
| airline_018 | 40 | 1 | None | success | incomplete |
| airline_019 | 46 | 1 | None | blocked | conflicting |
| airline_020 | 49 | 1 | None | blocked | incomplete |

See `receiver/` for executable traces and native evaluator diagnostics, `outcome_reviews/` for review evidence, and `research_model_calls/` for raw annotation/review requests and responses. Generation raw calls and rejected attempts remain in `../airline_live_20_run/v4/`. See `../../docs/handoff_design.md` for the contract and operational label definition.
