# Project-local Qwen3.5-9B

The official Ollama application is installed in `.local/ollama/Ollama.app` and
the model files are stored in `.local/models`. The `scripts/ollama` wrapper
selects those paths. They are excluded from Git; the model is not included in
the small project ZIP files. No system-wide application install or shell-profile
change is needed.

Run all commands from the project root:

```bash
cd /Users/lianchenggong/Desktop/848N_generative_AI_agent/project
```

## Start and inspect the local server

If the server is not already running, start it in one terminal and leave it open:

```bash
./scripts/ollama serve
```

The server listens only at `http://127.0.0.1:11434`. If it says the port is already
in use, the server may already be running; check it from a second terminal:

```bash
./scripts/ollama list
./scripts/ollama ps
```

The wrapper defaults to a 16,384-token context, one parallel request, and one loaded model at a time. The handoff study uses the `tau2-qwen3.5-9b` alias with a 32,768-token model context, defined in `models/Modelfile`:

```bash
./scripts/ollama create tau2-qwen3.5-9b -f models/Modelfile
```

The alias reuses the downloaded Qwen weights; it does not download another model. The live generator disables reasoning through the OpenAI-compatible request body so responses fit the budget; the annotation/review API uses `think: false`.

## Try the model

```bash
./scripts/ollama run qwen3.5:9b
```

To repeat the synthetic local API/tool-format check:

```bash
tau2-bench/.venv/bin/python scripts/check_local_model.py
```

That check looks up a fictional booking through a dummy tool and checks the
follow-up response. Its report is `outputs/local_model_check.json`. It is a real
inference check, not a tau task, a research conversation, or a benchmark score.

## Connect the actual conversation generator

Ollama's compatible API requires a placeholder client key, which the local
server ignores. This is not a paid API key:

```bash
export OPENAI_API_KEY=ollama
tau2-bench/.venv/bin/python -m flight_data.generate \
  --mode live --count 2 --task-ids 20 40 \
  --agent-model openai/tau2-qwen3.5-9b --user-model openai/tau2-qwen3.5-9b \
  --api-base http://127.0.0.1:11434/v1 \
  --output outputs/airline_live_smoke_2
```

The `openai/` prefix chooses the API protocol in LiteLLM; inference runs on the
local Qwen model. Downloading a model does not itself generate conversations. The complete live study commands and output paths are in [README](../README.md); the connectivity check remains a separate artifact.

Official references: [Ollama for macOS](https://docs.ollama.com/macos),
[Qwen3.5-9B](https://ollama.com/library/qwen3.5:9b),
[local API compatibility](https://docs.ollama.com/api/openai-compatibility).

## Another Mac

The `.local/` installation and weights are not bundled with source archives. Install the official macOS Ollama application, then either use its `ollama` command or place `Ollama.app` under `.local/ollama/` to use this project's wrapper. With the server running, download the weights and create the context alias:

```bash
./scripts/ollama pull qwen3.5:9b
./scripts/ollama create tau2-qwen3.5-9b -f models/Modelfile
```
