"""Launch the stock tau2 CLI with every *evaluation* LLM redirected to an open model.

tau2 v2.0 hard-codes paid OpenAI judges:
  * NL-assertion judge   (retail reward):      tau2.config.DEFAULT_LLM_NL_ASSERTIONS = gpt-5.4-mini
  * semantic communicate (airline reward):     DEFAULT_SEMANTIC_COMMUNICATE_MODEL = gpt-5.5
  * env interface helper:                      DEFAULT_LLM_ENV_INTERFACE = gpt-4.1
The communicate judge is passed via --communicate-judge by handoff.generate; the module-level
constants are patched here from env vars, so upstream code stays unmodified:
  HANDOFF_JUDGE_LLM=hosted_vllm/openai/gpt-oss-120b  HANDOFF_JUDGE_ARGS='{"api_base": "...", ...}'
"""

import json
import os
import sys


def patch_judges() -> None:
    llm = os.environ.get("HANDOFF_JUDGE_LLM")
    if not llm:
        return
    args = json.loads(os.environ.get("HANDOFF_JUDGE_ARGS", "{}"))
    import tau2.config as C
    import tau2.evaluator.evaluator_nl_assertions as NL

    for mod in (C, NL):
        if hasattr(mod, "DEFAULT_LLM_NL_ASSERTIONS"):
            mod.DEFAULT_LLM_NL_ASSERTIONS = llm
            mod.DEFAULT_LLM_NL_ASSERTIONS_ARGS = dict(args)
    C.DEFAULT_LLM_ENV_INTERFACE = llm
    C.DEFAULT_LLM_ENV_INTERFACE_ARGS = dict(args)
    C.DEFAULT_SEMANTIC_COMMUNICATE_MODEL = llm
    C.DEFAULT_SEMANTIC_COMMUNICATE_MODEL_ARGS = dict(args)
    print(f"[handoff] evaluation judges -> {llm}", file=sys.stderr)


HARMONY_ERR = ("Unexpected token", "expecting start token", "HarmonyError")


def patch_harmony_retry() -> None:
    """gpt-oss (Harmony format) sometimes emits an immediate end token; vLLM's parser then returns
    HTTP 500 "Unexpected token 200002 while expecting start token 200006". At temperature 0 the
    identical request fails identically on every retry (airline job 24195719, task 20). Only for
    that specific error we re-sample at temperature 0.7 (max $HANDOFF_RESAMPLE_MAX, default 2) and log it, so all other
    calls stay deterministic and every non-greedy call is accounted for.
    Log: $HANDOFF_RESAMPLE_LOG (jsonl), one line per re-sampled call."""
    import time

    import tau2.utils.llm_utils as U

    orig = U.completion
    log_path = os.environ.get("HANDOFF_RESAMPLE_LOG")

    def completion(*args, **kwargs):
        try:
            return orig(*args, **kwargs)
        except Exception as e:  # noqa: BLE001
            if not any(s in str(e) for s in HARMONY_ERR):
                raise
            last = e
            for attempt in range(1, int(os.environ.get("HANDOFF_RESAMPLE_MAX", "2")) + 1):
                kw = dict(kwargs, temperature=0.7)
                try:
                    out = orig(*args, **kw)
                    if log_path:
                        with open(log_path, "a") as f:
                            f.write(json.dumps({"t": time.time(), "model": kwargs.get("model"),
                                                "attempt": attempt, "ok": True, "error": str(last)[:200]}) + "\n")
                    return out
                except Exception as e2:  # noqa: BLE001
                    last = e2
            if log_path:
                with open(log_path, "a") as f:
                    f.write(json.dumps({"t": time.time(), "model": kwargs.get("model"), "ok": False,
                                        "error": str(last)[:200]}) + "\n")
            raise last

    U.completion = completion


if __name__ == "__main__":
    patch_judges()
    patch_harmony_retry()
    if os.environ.get("HANDOFF_GRACE") == "1":  # same grace turn as Agent B (handoff/grace.py), for A re-runs
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from handoff import grace

        grace.enable()
        print("[handoff] grace turn ON", file=sys.stderr)
    if os.environ.get("HANDOFF_STOP_CHECK") == "1":  # same stop check as Agent B (handoff/stopcheck.py)
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from handoff import stopcheck

        stopcheck.enable()
        print("[handoff] stop check ON", file=sys.stderr)
    from tau2.cli import main

    sys.argv = ["tau2", *sys.argv[1:]]
    sys.exit(main())
