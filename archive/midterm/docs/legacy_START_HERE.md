# Current comparison

Open [paired A-continuation versus plain-handoff results](airline_handoff_v2/REPORT.md). B gets `airline_handoff_v2/handoffs/*.txt`; IDs and labels stay in `research_maps/*.json`. See [experiment guide](../docs/paired_experiment.md). Both conditions use all 20 existing live histories; no ablation or filtering.

## Earlier dataset and pilot

# Current live Ollama study

Open [the live results report](airline_live_20/REPORT.md), [all 20 live conversations](airline_live_20/conversations.md), or [the first live conversation](airline_live_20/conversations/airline_001.json).

Customer annotations are in `airline_live_20/annotations/`, complete handoffs in `airline_live_20/handoffs/`, and actual Agent B traces/results in `airline_live_20/receiver/`.

The separately named `airline_pilot_20/` folder is the older scripted pilot. `local_model_check.json` is only a connectivity check. Neither is the live study. The live dataset is published only once all 20 generation cases pass structural validation.

Methodology: [project README](../README.md), [handoff design](../docs/handoff_design.md), and [handoff JSON schema](../schemas/complete_handoff.schema.json). Labels and outcome reviews are automatic pilot judgments awaiting human audit. No ablation study is included.
