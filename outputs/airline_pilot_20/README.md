# Airline conversation data for the handoff project

This project prepares **20 unannotated, multi-turn Customer–Agent A conversation
histories**, grounded in the airline domain of the adjacent `tau2-bench` clone.
Each history stops immediately after the customer's final consolidated request.
There is no Agent B execution, handoff-note generation, recoverability annotation,
or ablation in this stage.

## What has actually been generated

The delivered batch in `outputs/airline_pilot_20/` uses **scripted synthetic
dialogues**, authored from 20 upstream customer scenarios. Agent A's database
lookups are executed through the real tau airline environment. The dialogue
turns themselves are authored templates, **not independent LLM simulations**.
No configured API credentials or responding local model endpoint were found
when preparing the batch. Do not use this pilot to report model performance,
user-simulator fidelity, or ablation results.

A separate `--mode live` implementation uses tau's `LLMAgent` and
`UserSimulator`, with independent conversation state and configurable models.
It has automated protocol tests; a real provider-backed run still requires a
model configuration and has not been performed here. It never silently falls
back to scripted output.

## Layout

```text
README.md                     Setup, methodology, limitations, commands
flight_data/
  scenarios.json              Twenty authored intake blueprints and task IDs
  generate.py                 Scripted/live generation and read-only tool guard
  validate.py                 Dataset checks and optional real-tool replay
tests/                        Data integrity and live-loop protocol tests
tau2-bench/                   Unmodified upstream Git clone; isolated .venv
outputs/
  airline_pilot_20/
    conversations.md          All conversations in one readable document
    conversations.jsonl       Machine-readable records with stable message IDs
    conversations/            One JSON and Markdown file per conversation
    tool_traces/              Actual read-tool calls and returned results
    index.csv                 Conversation/task IDs, turn counts, generation mode
    manifest.json             Source commit, checksums, mode, batch statistics
    source/
      airline_db.json         Full frozen initial database for later research
      airline_policy.md       Matching domain policy
      selected_source_tasks.json  Research-only task references, including graders
    validation.json           Integrity and replay results
work/                         Scratch files; not part of the deliverable
```

Keep `source/selected_source_tasks.json` **research-side only**: it includes
upstream expected actions and evaluation criteria. Do not give it to Agent A,
Agent B, or a note writer. Customer-visible messages and tool traces are separate.
Likewise, the full database snapshot is an environment artifact, not a prompt.

## Setup

Use Python 3.12 or 3.13. Run commands below from this project folder (the parent
of `tau2-bench`), not from inside the clone.

The clone and environment have already been created in this workspace. On a
fresh machine:

```bash
git clone https://github.com/sierra-research/tau2-bench.git tau2-bench
git -C tau2-bench checkout 5ade54e282a4555e4d6c52d6b9b861ea8872afa6
python3 -m venv tau2-bench/.venv
tau2-bench/.venv/bin/python -m pip install -r requirements-lock.txt
```

The repository name says tau2-bench; this pinned checkout identifies itself as
version 1.0.1 and includes newer tau-bench features. The manifest records the
actual commit and hashes so later runs can be compared against the right source.
The optional source archive in `outputs/flight_data_project.zip` contains this
package, tests, and the delivered dataset, not the large upstream clone or its
virtual environment. `requirements-lock.txt` records the tested Python package
versions; `requirements.txt` is the less restrictive dependency specification.
The extra audio packages work around eager voice imports in this checkout; Python
3.13 also needs the `audioop-lts` compatibility package. No microphone, audio
service, or voice credentials are used.

## Reproduce the delivered pilot

```bash
tau2-bench/.venv/bin/python -m flight_data.generate \
  --mode scripted --count 20 --output outputs/airline_pilot_20_reproduced

tau2-bench/.venv/bin/python -m flight_data.validate \
  outputs/airline_pilot_20_reproduced --expected-count 20 --replay
```

Choose a **new output directory** for each generation; existing data is never
overwritten. Scripted mode uses no model, API key, sampling, or random dialogue
selection. Its conversation content is deterministic. Creation timestamps in
manifests differ between runs.

The 20 task IDs are deliberately selected for variety, not sampled randomly:
`0, 1, 3, 5, 6, 8, 10, 11, 12, 13, 15, 17, 18, 19, 20, 21, 36, 40, 46, 49`.
They cover booking enquiries, cancellation/refund requests, schedule and cabin
changes, baggage, passenger corrections, insurance, and compensation. They are
**intake adaptations** of those scenarios, not completed original benchmark
episodes. Contingent later-stage behavior is not necessarily reached in intake.
Some customers make inaccurate claims in the original tasks; their claims are
preserved as speech, not endorsed as database truth. Disallowed requests are
included; a final request is not a guarantee that the requested action is legal.

Each conversation has 4–6 customer turns. Agent A first obtains identity/trip
context, executes read-only lookups, asks about conditions, and invites the final
consolidated request. The generator stops at that request, even though earlier
messages can mention the customer's general goal. This is a deliberate cutoff
definition; stopping at the first request would often yield only one turn.

## Generate real model conversations later

Load your provider credentials into the environment. The generator loads
`tau2-bench/.env` if present, without overriding existing environment variables.
Do not place credentials in output files or commit `.env`.

Example for an OpenAI-compatible provider (replace model names with ones your
account supports):

```bash
export OPENAI_API_KEY='your-key'
tau2-bench/.venv/bin/python -m flight_data.generate \
  --mode live --count 20 \
  --agent-model openai/gpt-4.1 --user-model openai/gpt-4.1 \
  --seed 42 --output outputs/airline_live_20
```

For a local OpenAI-compatible server, use a LiteLLM model ID such as
`openai/YOUR_SERVED_MODEL`, `--api-base http://127.0.0.1:8000/v1`, and whatever
API key that server requires. The server/model must support tool calling.
The key is configured through environment variables, never a CLI argument.
The example model names are configuration examples, not models used to create
the delivered pilot. Provider charges may apply to live runs.

Live mode supplies the customer with only the upstream customer scenario and
intake instructions; Agent A receives policy, conversation history, and read-only
tools. It does not receive the task's hidden grader or reference actions. The
customer emits a control marker after at least four customer messages. That
marker is stripped from the exported conversation. The loop stops immediately,
without another Agent A reply. The minimum count is four; live conversations may
be longer than the scripted pilot.

Protocol failures (early marker, missing marker, premature stop, empty response,
multiple simultaneous tool calls, or an attempted write) fail the batch without
publishing a partial dataset. Progress is printed, but there is currently no
resume/checkpoint or automatic provider retry at the batch layer. Model token
usage/cost accounting is not yet exported. Seeds are passed to the provider;
live outputs are not guaranteed to be deterministic. Review live outputs for
scenario fidelity, sufficient context, and a meaningful final request before
using them in research; structural validation does not establish those properties.

## Validation and tests

```bash
tau2-bench/.venv/bin/python -m pytest tests -q
tau2-bench/.venv/bin/ruff check flight_data tests
tau2-bench/.venv/bin/ruff format --check flight_data tests
tau2-bench/.venv/bin/python -m flight_data.validate \
  outputs/airline_pilot_20 --expected-count 20 --replay
```

Validation checks the record count, unique conversation/task IDs, alternating
roles, stable IDs, final customer cutoff, forbidden annotation fields, unchanged
database fingerprints, source hashes, trace alignment, and successful real-tool
replay against the frozen database. These are integrity checks, **not task
success scores or manual recoverability labels**. The validator writes a
`validation.json` report inside the batch directory.

## Relationship to the proposal and next stage

The supplied proposal discusses F/Upro/Upas conditions, a pre-write cutoff, an
active customer after handoff, and a larger previously built benchmark. Those are
research context, not executed work in this folder. This deliverable follows the
latest explicit request: airline intake histories ending at the final customer
request, followed by the customer's departure. No labels, recoverability
conditions, planted account notes, handoff notes, Agent B runs, or ablations have
been generated. The claimed larger benchmark was not supplied or verified.

This offline pilot can exercise your later annotation interface and handoff
loader. For model-based results, run live generation and audit a sample before
freezing the dataset. Retain the original transcript and frozen database; give
Agent B only the inputs allowed by the experimental condition. Airline writes
still require policy-compliant authorization: a general request to find a flight
does not approve a specific purchase. Also, the pinned airline factory rejects
`solo_mode=True`; the later customer-absent receiver needs a custom adapter.

Upstream code and fixtures are MIT-licensed; see `tau2-bench/LICENSE`.
