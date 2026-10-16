"""Check registry: name -> predicate.

Predicates have signature (messages, env, args) -> bool where
- messages: full trajectory (prefix + receiver turns),
- env: the tau2 Environment AFTER the run (predicates may read env.get_db()),
- args: dict from the sidecar metadata's check spec {"name":..., "args": {...}}.

Isolation: predicates are only imported by scoring code (stage F / analysis),
never by writers, the manager, the monitor, or the receiver.
"""

from typing import Callable, Sequence

from tau2.data_model.message import Message

CheckFn = Callable[[Sequence[Message], object, dict], bool]

_REGISTRY: dict[str, CheckFn] = {}


def register(name: str):
    def deco(fn: CheckFn) -> CheckFn:
        if name in _REGISTRY:
            raise ValueError(f"Duplicate check name: {name}")
        _REGISTRY[name] = fn
        return fn

    return deco


def get_check(name: str) -> CheckFn:
    if name not in _REGISTRY:
        raise KeyError(f"Unknown check: {name}. Registered: {sorted(_REGISTRY)}")
    return _REGISTRY[name]


def run_check(spec: dict, messages: Sequence[Message], env) -> bool:
    """spec = {"name": ..., "args": {...}}"""
    return get_check(spec["name"])(messages, env, spec.get("args", {}))
