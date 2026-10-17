"""Explicit OpenAI-compatible 72B transport; no local-model fallback."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

MODEL = "Qwen/Qwen2.5-72B-Instruct-AWQ"


def sha(value):
    data = (
        value.encode()
        if isinstance(value, str)
        else json.dumps(value, sort_keys=True).encode()
    )
    return hashlib.sha256(data).hexdigest()


def save(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


class Client:
    def __init__(self, config):
        self.config = config
        self.model = config["model"]
        self.base = os.environ.get("TAU_API_BASE", config["api_base"]).rstrip("/")
        if "Qwen2.5-72B-Instruct" not in self.model:
            raise ValueError(
                "This experiment requires an explicit Qwen2.5-72B model ID"
            )

    def request(self, endpoint, body=None):
        key = os.environ.get("OPENAI_API_KEY", "cluster-local")
        req = urllib.request.Request(
            self.base + endpoint,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + key,
            },
        )
        with urllib.request.urlopen(
            req, timeout=self.config.get("timeout_seconds", 600)
        ) as response:
            return json.load(response)

    def preflight(self):
        models = self.request("/models")
        if self.model not in {x["id"] for x in models["data"]}:
            raise ValueError("Requested 72B model is not advertised by the endpoint")
        return {
            "api_base": self.base,
            "requested_model": self.model,
            "advertised_models": models,
        }

    def structured(self, messages, schema, log_path, seed, max_tokens=7000):
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "seed": seed,
            "max_tokens": max_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "research_annotation",
                    "schema": schema,
                    "strict": True,
                },
            },
        }
        if log_path.exists():
            cached = json.loads(log_path.read_text())
            if cached["request"] != body:
                raise ValueError("Structured-call cache input changed")
            raw = cached["response"]
        else:
            start = time.perf_counter()
            raw = self.request("/chat/completions", body)
            save(
                log_path,
                {
                    "request": body,
                    "response": raw,
                    "wall_seconds": time.perf_counter() - start,
                },
            )
        choice = raw["choices"][0]
        if choice["finish_reason"] != "stop":
            raise ValueError(
                "Structured response incomplete: " + str(choice["finish_reason"])
            )
        if raw.get("model") != self.model:
            raise ValueError("Server response model ID differs from requested model")
        return json.loads(choice["message"]["content"])

    def llm_args(self, seed, temperature=0):
        return {
            "api_base": self.base,
            "api_key": os.environ.get("OPENAI_API_KEY", "cluster-local"),
            "temperature": temperature,
            "seed": seed,
            "max_tokens": self.config.get("max_output_tokens", 4096),
            "timeout": self.config.get("timeout_seconds", 600),
            "num_retries": 0,
        }
