"""Meaningful guards for F isolation, actual recovery and single-item cost runs."""

import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from flight_data.cluster_client import Client
from flight_data.cluster_study import collect_results, generate_intake, usage
from flight_data.generate import PROJECT, state_hash
from flight_data.item_notes import plan_ablations, render, system_atoms, verify_evidence
from flight_data.state_workflow import fresh_case


def example():
    fact = {
        "item_id": "case.date",
        "group_id": "dob",
        "source_kind": "tool_result",
        "kind": "stored_fact",
        "subject": "Saved passenger Kevin Smith",
        "field": "dob",
        "value": "2001-04-12",
        "proposition": 'Saved passenger Kevin Smith / dob: "2001-04-12"',
        "recoverable": 1,
        "recoverability_type": "customer_profile",
        "protected": False,
        "human_reviewed": False,
        "current_status": "active",
    }
    request = {
        "item_id": "case.goal",
        "group_id": "goal",
        "kind": "goal",
        "proposition": "Book the requested trip for Kevin.",
        "current_status": "active",
        "recoverable": 0,
        "protected": True,
        "human_reviewed": False,
    }
    annotation = {
        "lookup_keys": {"user_id": ["sophia_silva_7557"]},
        "customer_items": [request],
        "system_items": [fact],
        "progress_items": [],
        "unresolved": [],
        "human_reviewed": False,
    }
    raw = {"conversation_id": "case", "history": [{"content": "Yes, please proceed."}]}
    return annotation, raw


def test_single_item_removal_keeps_request_lookup_and_final_message():
    annotation, raw = example()
    full, _ = render(annotation, raw)
    plan, payloads = plan_ablations(annotation, raw)
    assert plan[0]["eligible"]
    note, omitted = payloads["without_dob"]
    assert omitted == ["dob"] and "2001-04-12" not in note and "2001-04-12" in full
    assert "Book the requested trip for Kevin." in note
    assert "sophia_silva_7557" in note and note.endswith("Yes, please proceed.\n")
    assert note.count("Current requests:") == 1
    assert "case.date" not in note and "recoverable" not in note


def test_duplicate_in_final_customer_message_prevents_fake_ablation():
    annotation, raw = example()
    raw["history"][-1]["content"] = "Use Kevin’s birth date 2001-04-12."
    plan, payloads = plan_ablations(annotation, raw)
    assert not plan[0]["eligible"] and not payloads
    assert "value_still_visible" in plan[0]["exclusion_reason"]


def test_protected_customer_intent_never_removed_even_if_value_is_stored():
    annotation, raw = example()
    annotation["customer_items"].append(
        {
            "item_id": "case.choice",
            "group_id": "dob",
            "kind": "constraint",
            "proposition": "Use the birth date 2001-04-12.",
            "current_status": "active",
            "recoverable": 0,
            "protected": True,
            "human_reviewed": False,
        }
    )
    plan, payloads = plan_ablations(annotation, raw)
    assert not payloads and "protected_customer" in plan[0]["exclusion_reason"]


def test_optional_progress_is_a_separate_removal():
    annotation, raw = example()
    annotation["progress_items"] = [
        {
            "item_id": "case.progress",
            "group_id": "progress_p",
            "proposition": "The account lookup is complete.",
        }
    ]
    plan, payloads = plan_ablations(annotation, raw)
    note, _ = payloads["without_progress_p"]
    assert "lookup is complete" not in note and "2001-04-12" in note
    assert any(r["recoverability_type"] == "optional_progress" for r in plan)


def test_zero_label_other_items_need_review_before_running():
    annotation, raw = example()
    annotation["customer_items"].append(
        {
            "item_id": "case.other",
            "group_id": "other",
            "kind": "other",
            "proposition": "The traveller has a blue suitcase.",
            "current_status": "active",
            "recoverable": 0,
            "protected": False,
            "human_reviewed": False,
        }
    )
    plan, payloads = plan_ablations(annotation, raw)
    assert "without_other_other" not in payloads
    assert any(
        r["exclusion_reason"] == "review_nonrecoverability_and_scope_before_execution"
        for r in plan
    )


def test_transport_rejects_local_model_fallback():
    with pytest.raises(ValueError, match="72B"):
        Client({"model": "qwen3.5:9b", "api_base": "http://localhost:11434/v1"})


def test_preflight_requires_exact_advertised_model(monkeypatch):
    client = Client(
        {
            "model": "Qwen/Qwen2.5-72B-Instruct-AWQ",
            "api_base": "http://localhost:8137/v1",
        }
    )
    monkeypatch.setattr(
        client, "request", lambda endpoint: {"data": [{"id": "qwen3.5:9b"}]}
    )
    with pytest.raises(ValueError, match="not advertised"):
        client.preflight()


def test_usage_counts_customer_simulator_even_without_generation_time():
    customer = SimpleNamespace(
        role="user",
        usage={"prompt_tokens": 11, "completion_tokens": 3},
        raw_data={"model": "72b"},
        generation_time_seconds=None,
    )
    agent = SimpleNamespace(
        role="assistant",
        usage={"prompt_tokens": 13, "completion_tokens": 5},
        raw_data={"model": "72b"},
        generation_time_seconds=1,
    )
    report = usage([customer, agent])
    assert report["prompt_tokens"] == 24 and report["completion_tokens"] == 8


@pytest.fixture(scope="module")
def case():
    root = PROJECT / "outputs/airline_72b"
    if (root / "source/database.json").exists():
        db = json.loads((root / "source/database.json").read_text())
        tasks = json.loads((root / "source/tasks.json").read_text())
        raw = json.loads(
            (root / "agent_A/conversations/8__dob_kevin__F__s1.json").read_text()
        )
    else:
        db = json.loads((root / "_research/source/airline_db.json").read_text())
        tasks = json.loads((root / "_research/source/variant_tasks.json").read_text())
        raw = json.loads(
            (root / "agent_B/conversations/8__dob_kevin__F__s1.json").read_text()
        )
    task = next(t for t in tasks if t["id"] == "8__dob_kevin__F")
    return db, task, raw


def test_verified_recovery_uses_f_patch_and_rejects_wrong_value(case):
    db, task, raw = case
    before = deepcopy(db)
    saved = fresh_case(db, task).tools.db.users["sophia_silva_7557"].saved_passengers
    index = next(i for i, p in enumerate(saved) if p.first_name == "Kevin")
    evidence = {
        "tool": "get_user_details",
        "arguments": {"user_id": "sophia_silva_7557"},
        "field_path": f"saved_passengers.{index}.dob",
        "recovered_value": "2001-04-12",
    }
    assert verify_evidence(db, task, evidence) == "2001-04-12"
    with pytest.raises(ValueError, match="differs"):
        verify_evidence(db, task, dict(evidence, recovered_value="1990-01-01"))
    assert db == before


def test_system_items_include_observed_search_facts_and_do_not_invent_date_field(case):
    db, task, raw = case
    atoms = system_atoms(raw, db, task)
    assert any(i["field"] == "dob" and i["value"] == "2001-04-12" for i in atoms)
    search = [
        i for i in atoms if i["recovery_evidence"][0]["tool"] == "search_direct_flight"
    ]
    assert search and any(i["field"] == "origin" for i in search)
    assert any(i["field"].startswith("prices.") for i in search)
    assert not any(
        i["field"] == "date" for i in search
    )  # Query date is not returned by this tool.
    assert len({i["item_id"] for i in atoms}) == len(atoms)


def test_read_only_intake_denies_write_and_does_not_call_database_write(
    case, monkeypatch
):
    import tau2.agent.llm_agent
    import tau2.user.user_simulator
    from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage

    db, task, _ = case

    class Agent:
        def __init__(self, **kwargs):
            assert all(t.name != "book_reservation" for t in kwargs["tools"])
            self.n = 0

        def get_init_state(self, **kwargs):
            return SimpleNamespace()

        def generate_next_message(self, incoming, state):
            self.n += 1
            if self.n == 1:
                return AssistantMessage(
                    role="assistant",
                    tool_calls=[
                        ToolCall(id="bad", name="book_reservation", arguments={})
                    ],
                ), state
            return AssistantMessage(
                role="assistant", content="Please confirm your request."
            ), state

    class Customer:
        def __init__(self, **kwargs):
            pass

        def get_init_state(self):
            return SimpleNamespace()

        def generate_next_message(self, incoming, state):
            return UserMessage(role="user", content="Please help me book."), state

    monkeypatch.setattr(tau2.agent.llm_agent, "LLMAgent", Agent)
    monkeypatch.setattr(tau2.user.user_simulator, "UserSimulator", Customer)
    client = SimpleNamespace(
        model="Qwen/Qwen2.5-72B-Instruct-AWQ", llm_args=lambda seed: {}
    )
    raw, row = generate_intake(
        task,
        {"condition": "F"},
        db,
        "policy",
        client,
        {"seed": 1, "customer_turns": 2, "max_intake_model_calls": 8},
        "case",
    )
    assert row["denied_nonread_calls"] == 1 and row["database_changed"] is False
    assert (
        raw["database_before"] == raw["database_after"]
        and row["status"] == "cutoff_reached"
    )


def test_csv_preserves_actual_report_and_deltas_and_manual_success(tmp_path):
    from flight_data.cluster_client import save

    save(
        tmp_path / "research/traces/case/full.json",
        {
            "metrics": {
                "conversation_id": "case",
                "condition": "full",
                "execution_seconds": 2.0,
                "prompt_tokens": 50,
                "completion_tokens": 10,
                "read_tool_calls": 0,
                "goal_after": True,
                "native_reference_match": 1,
                "final_report": "Booked, see details.\nSecond line.",
            }
        },
    )
    save(
        tmp_path / "research/traces/case/without_x.json",
        {
            "metrics": {
                "conversation_id": "case",
                "condition": "without_x",
                "execution_seconds": 3.5,
                "prompt_tokens": 70,
                "completion_tokens": 15,
                "read_tool_calls": 1,
                "goal_after": False,
                "native_reference_match": 0,
            }
        },
    )
    a, b = collect_results(tmp_path)
    removed = next(r for r in b if r["condition"] == "without_x")
    assert (
        removed["delta_execution_seconds"] == 1.5
        and removed["delta_read_tool_calls"] == 1
    )
    assert (
        removed["goal_proxy_lost"] is True and removed["validated_task_success"] is None
    )
    import csv

    with (tmp_path / "agent_B/results.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    full = next(r for r in rows if r["condition"] == "full")
    assert full["final_report"] == "Booked, see details.\nSecond line."


def test_entity_heading_is_not_repeated_for_each_fact():
    annotation, raw = example()
    atom = dict(
        annotation["system_items"][0],
        item_id="case.email",
        group_id="email",
        field="email",
        value="kevin@example.com",
        proposition='Saved passenger Kevin Smith / email: "kevin@example.com"',
    )
    annotation["system_items"].append(atom)
    note, _ = render(annotation, raw)
    assert note.count("Saved passenger Kevin Smith:") == 1
    assert note.count("Observed system facts:") == 1
    assert "- dob:" in note and "- email:" in note


def test_visible_lookup_identifier_is_protected_before_first_read(case):
    from flight_data.item_notes import protected_keys

    db, _, _ = case
    raw = {
        "history": [
            {"role": "user", "content": "My user ID is sophia_silva_7557.", "idx": 0}
        ]
    }
    assert protected_keys(raw, db)["user_id"] == ["sophia_silva_7557"]


def test_truncated_tool_response_is_not_executed(case, monkeypatch):
    import tau2.agent.llm_agent
    from tau2.data_model.message import AssistantMessage, ToolCall

    from flight_data.cluster_study import execute_b

    db, task, _ = case
    env = fresh_case(db, task)
    before = state_hash(env)

    class Agent:
        def __init__(self, **kwargs):
            pass

        def get_init_state(self):
            return object()

        def generate_next_message(self, incoming, state):
            return AssistantMessage(
                role="assistant",
                tool_calls=[
                    ToolCall(id="unexecuted", name="book_reservation", arguments={})
                ],
                raw_data={
                    "model": "Qwen/Qwen2.5-72B-Instruct-AWQ",
                    "choices": [{"finish_reason": "length"}],
                },
            ), state

    monkeypatch.setattr(tau2.agent.llm_agent, "LLMAgent", Agent)
    client = SimpleNamespace(
        model="Qwen/Qwen2.5-72B-Instruct-AWQ", llm_args=lambda seed: {}
    )
    stats, messages = execute_b(
        env, "Handoff", client, 1, {"max_execution_model_calls": 2}
    )
    assert stats["error"] == "OutputTruncated" and stats["write_tool_calls"] == 0
    assert state_hash(env) == before and len(messages) == 2


def test_dataset_retains_all_scenarios_with_f_preferred_and_u_only_kept():
    from collections import Counter

    from flight_data.cluster_study import load_dataset, scenario_key

    _, _, tasks, meta = load_dataset(PROJECT / "outputs/airline_72b")
    assert len(tasks) == 15
    assert Counter(meta[t["id"]]["condition"] for t in tasks) == {"F": 9, "U": 6}
    assert len({scenario_key(t["id"], meta) for t in tasks}) == 15
    assert {
        "35__always_insure_aarav__F",
        "35__traveller_dev_ahmed__F",
        "12__one_bag_only_chen__U",
    } <= {t["id"] for t in tasks}


def test_selection_prefers_f_without_dropping_u_only_or_distinct_same_task_scenarios():
    from flight_data.cluster_study import select_preferred_tasks

    meta = {
        "8__a__U": {"condition": "U", "base_task_id": "8", "item_id": "a"},
        "8__a__F": {"condition": "F", "base_task_id": "8", "item_id": "a"},
        "8__b__U": {"condition": "U", "base_task_id": "8", "item_id": "b"},
        "9__c__F": {"condition": "F", "base_task_id": "9", "item_id": "c"},
    }
    tasks = [{"id": tid} for tid in meta]
    for order in (tasks, list(reversed(tasks))):
        assert {t["id"] for t in select_preferred_tasks(order, meta)} == {
            "8__a__F",
            "8__b__U",
            "9__c__F",
        }


def test_loader_rejects_two_versions_of_same_scenario(tmp_path):
    from flight_data.cluster_client import save
    from flight_data.cluster_study import load_dataset

    save(tmp_path / "source/database.json", {})
    save(tmp_path / "source/tasks.json", [{"id": "8__a__F"}, {"id": "8__a__U"}])
    save(
        tmp_path / "source/meta.json",
        {
            "8__a__F": {"condition": "F", "base_task_id": "8", "item_id": "a"},
            "8__a__U": {"condition": "U", "base_task_id": "8", "item_id": "a"},
        },
    )
    (tmp_path / "source/policy.md").write_text("Policy")
    with pytest.raises(ValueError, match="one F/U version per scenario"):
        load_dataset(tmp_path)


def denied_history(raw):
    from flight_data.state_workflow import INTAKE_DENIAL_TEXT

    raw = deepcopy(raw)
    last = raw["history"][-1]
    raw["history"] = raw["history"][:-1] + [
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [{"name": "book_reservation", "arguments": {}}],
        },
        {"role": "tool", "content": INTAKE_DENIAL_TEXT, "error": True},
        last,
    ]
    for idx, message in enumerate(raw["history"]):
        message["idx"] = idx
    raw["conversation_id"] = raw["task_id"] + "__s1"
    raw["provenance"]["mode"] = "live_cluster_regeneration"
    raw["intake_metrics"] = {
        "conversation_id": raw["conversation_id"],
        "task_id": raw["task_id"],
        "status": "cutoff_reached",
        "denied_nonread_calls": 1,
        "database_changed": False,
    }
    return raw


def test_denied_intake_call_is_preserved_but_never_executed(case):
    from flight_data.state_workflow import (
        import_record,
        native_history,
        reference_intake,
    )

    db, task, raw = case
    raw = denied_history(raw)
    original = deepcopy(db)
    record, history = import_record(
        raw, raw["conversation_id"], task, db, allow_dispatcher_denials=True
    )
    assert db == original
    assert record["database_after"] == state_hash(fresh_case(db, task))
    assert any(
        c.name == "book_reservation"
        for m in history
        for c in getattr(m, "tool_calls", None) or []
    )
    replay = reference_intake(raw)
    assert not any(
        c.name == "book_reservation"
        for m in replay
        for c in getattr(m, "tool_calls", None) or []
    )
    assert replay[-1].content == native_history(raw)[-1].content
    corrupt = deepcopy(raw)
    corrupt["history"][-2]["content"] = "Reservation created successfully."
    corrupt["history"][-2]["error"] = False
    with pytest.raises(ValueError, match="does not match"):
        import_record(
            corrupt, raw["conversation_id"], task, db, allow_dispatcher_denials=True
        )
    with pytest.raises(ValueError, match="denial"):
        reference_intake(corrupt)


def test_a_control_gets_full_history_and_execution_tools_without_new_customer(
    case, monkeypatch
):
    import tau2.agent.llm_agent
    from tau2.data_model.message import AssistantMessage

    from flight_data.cluster_study import execute_b
    from flight_data.state_workflow import native_history

    db, task, raw = case
    history = native_history(denied_history(raw))
    captured = {}

    class Agent:
        def __init__(self, **kwargs):
            captured["tools"] = {t.name for t in kwargs["tools"]}
            captured["policy"] = kwargs["domain_policy"]

        def get_init_state(self, message_history=None):
            return SimpleNamespace(messages=message_history or [])

        def generate_next_message(self, incoming, state):
            captured["history"] = list(state.messages)
            captured["incoming"] = incoming.content
            return AssistantMessage(role="assistant", content="No change made."), state

    monkeypatch.setattr(tau2.agent.llm_agent, "LLMAgent", Agent)
    client = SimpleNamespace(
        model="Qwen/Qwen2.5-72B-Instruct-AWQ", llm_args=lambda seed: {}
    )
    stats, messages = execute_b(
        fresh_case(db, task),
        "",
        client,
        1,
        {"max_execution_model_calls": 2},
        initial_history=history,
    )
    assert "book_reservation" in captured["tools"]
    assert "restrictions have expired" in captured["policy"]
    assert captured["incoming"] == raw["history"][-1]["content"]
    assert len(captured["history"]) == len(history) - 1 and history[-1].role == "user"
    assert sum(m.role == "user" for m in messages) == 1
    assert stats["status"] == "final_response"


def test_b_executes_after_intake_denial_even_when_a_execution_control_fails(
    case, monkeypatch, tmp_path
):
    from tau2.data_model.message import AssistantMessage, ToolCall, UserMessage

    import flight_data.cluster_study as workflow
    from flight_data.cluster_client import save

    db, task, raw = case
    root = tmp_path / "dataset"
    raw = denied_history(raw)
    save(root / "source/database.json", db)
    save(root / "source/tasks.json", [task])
    (root / "source/policy.md").write_text("Test policy")
    meta = dict(raw["label_key"], condition="F", base_task_id="8", item_id="dob_kevin")
    save(root / "source/meta.json", {task["id"]: meta})
    save(root / "agent_A/conversations" / f"{raw['conversation_id']}.json", raw)
    monkeypatch.setenv("TAU_MODEL_REVISION", "test-revision")
    client = SimpleNamespace(
        model="Qwen/Qwen2.5-72B-Instruct-AWQ", preflight=lambda: {"model": "test"}
    )
    monkeypatch.setattr(workflow, "Client", lambda config: client)
    monkeypatch.setattr(
        workflow,
        "annotate",
        lambda *args: {"human_reviewed": False, "system_items": []},
    )
    monkeypatch.setattr(
        workflow,
        "render",
        lambda *args: (
            "Customer requests booking; existing confirmation retained.",
            [],
        ),
    )
    monkeypatch.setattr(workflow, "plan_ablations", lambda *args: ([], {}))
    monkeypatch.setattr(workflow, "token_count", lambda *args: 8)
    monkeypatch.setattr(
        workflow,
        "native_score",
        lambda task, trajectory, db, policy: {"native_reference_match": 1},
    )
    branches = []
    starts = []
    gold = next(
        a
        for a in task["evaluation_criteria"]["actions"]
        if a["name"] == "book_reservation"
    )

    def execute(env, note, client, seed, config, *, initial_history=None):
        starts.append(state_hash(env))
        branches.append("A" if initial_history else "B")
        incoming = UserMessage(
            role="user",
            content=initial_history[-1].content if initial_history else note,
        )
        if initial_history:
            return {
                "status": "model_error",
                "error": "SimulatedAError",
                "execution_seconds": 0.1,
            }, [incoming]
        call = ToolCall(
            id="real_test_write",
            name=gold["name"],
            arguments=gold["arguments"],
            requestor="assistant",
        )
        result = env.get_response(call)
        assert not result.error
        return {"status": "final_response", "error": None, "execution_seconds": 0.2}, [
            incoming,
            AssistantMessage(role="assistant", tool_calls=[call]),
            result,
            AssistantMessage(role="assistant", content="Booking completed."),
        ]

    monkeypatch.setattr(workflow, "execute_b", execute)
    config = {"model": client.model, "api_base": "http://unused/v1", "seed": 1}
    workflow.run(root, config, baseline_only=True)
    assert branches == ["B", "A"] and starts[0] == starts[1]
    a, b = workflow.collect_results(root)
    assert len(a) == len(b) == 1 and a[0]["status"] == "model_error"
    assert b[0]["goal_after"] is True and b[0]["intake_denied_calls"] == 1
    assert (
        b[0]["status"] == "final_response"
        and raw["intake_metrics"]["database_changed"] is False
    )
    assert (root / "agent_A/intake.csv").exists()


def migration_dataset(tmp_path, monkeypatch):
    from flight_data.cluster_client import save
    from flight_data.cluster_study import experiment_contract

    root = tmp_path / "dataset"
    config = {"model": "Qwen/Qwen2.5-72B-Instruct-AWQ", "seed": 1}
    save(root / "config.json", config)
    save(root / "source/database.json", {"frozen": True})
    save(root / "research/status.json", {"phase": "old"})
    monkeypatch.setenv("TAU_MODEL_REVISION", "fixed-checkpoint")
    old = experiment_contract(root, config)
    old.pop("execution_design")
    old["code_hashes"]["cluster_study.py"] = "old-code"
    save(root / "research/run_contract.json", old)
    save(root / "agent_A/conversations/case.json", {"history": ["unchanged"]})
    save(root / "research/traces/case/full.json", {"metrics": {"old": True}})
    save(root / "research/model_calls/case/intake/001.json", {"real_intake": True})
    save(root / "research/model_calls/case/full/001.json", {"old_execution": True})
    save(root / "research/annotation_cache/case/001.json", {"extraction": True})
    return root


def test_upgrade_preserves_intake_and_archives_old_protocol_executions(
    tmp_path, monkeypatch
):
    from flight_data.upgrade_branches import upgrade

    root = migration_dataset(tmp_path, monkeypatch)
    raw_path = root / "agent_A/conversations/case.json"
    original = raw_path.read_bytes()
    archive = upgrade(root, tmp_path / "archives")
    assert raw_path.read_bytes() == original
    assert (root / "research/model_calls/case/intake/001.json").exists()
    assert (root / "research/annotation_cache/case/001.json").exists()
    assert not (root / "research/traces").exists()
    assert not (root / "research/model_calls/case/full").exists()
    assert (archive / "research/traces/case/full.json").exists()
    assert (archive / "research/model_calls/case/full/001.json").exists()
    assert (
        json.loads((root / "research/run_contract.json").read_text())[
            "execution_design"
        ]
        == "independent_A_full_history_and_B_handoff_v1"
    )
    assert upgrade(root, tmp_path / "archives") is None


def test_upgrade_refuses_changed_frozen_inputs_before_moving_any_output(
    tmp_path, monkeypatch
):
    from flight_data.upgrade_branches import upgrade

    root = migration_dataset(tmp_path, monkeypatch)
    (root / "source/database.json").write_text('{"changed":true}')
    with pytest.raises(ValueError, match="source_hashes"):
        upgrade(root, tmp_path / "archives")
    assert (root / "research/traces/case/full.json").exists()
    assert not (tmp_path / "archives").exists()


def test_upgrade_refuses_live_job_or_locked_runner(tmp_path, monkeypatch):
    import fcntl

    import flight_data.upgrade_branches as migration
    from flight_data.cluster_client import save

    root = migration_dataset(tmp_path, monkeypatch)
    save(root / "research/cluster_environment.json", {"slurm_job_id": "23335337"})
    monkeypatch.setattr(migration.shutil, "which", lambda name: "/test/squeue")
    monkeypatch.setattr(
        migration.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            stdout="RUNNING\n", stderr="", returncode=0
        ),
    )
    with pytest.raises(RuntimeError, match="still active"):
        migration.upgrade(root, tmp_path / "archives")
    monkeypatch.setattr(migration, "require_stopped", lambda root: None)
    with (root / "research/.run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            migration.upgrade(root, tmp_path / "archives")
    assert (root / "research/traces/case/full.json").exists()


def test_no_price_lookup_keeps_actual_token_usage_and_generation_time(monkeypatch):
    import tau2.utils.llm_utils as llm_utils
    from litellm import ModelResponse
    from tau2.data_model.message import UserMessage

    from flight_data.cluster_study import without_dollar_costs

    def unwanted_price_lookup(response):
        raise AssertionError("Dollar price lookup must not be called")

    monkeypatch.setattr(llm_utils, "get_response_cost", unwanted_price_lookup)
    monkeypatch.setattr(
        llm_utils,
        "completion",
        lambda **kwargs: ModelResponse(
            model="Qwen/Qwen2.5-72B-Instruct-AWQ",
            choices=[
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": "Confirmed."},
                }
            ],
            usage={"prompt_tokens": 35, "completion_tokens": 9, "total_tokens": 44},
        ),
    )
    with without_dollar_costs():
        message = llm_utils.generate(
            model="openai/Qwen/Qwen2.5-72B-Instruct-AWQ",
            messages=[UserMessage(role="user", content="Please confirm.")],
        )
    assert message.cost is None
    assert message.usage == {"prompt_tokens": 35, "completion_tokens": 9}
    assert message.generation_time_seconds >= 0
    assert message.content == "Confirmed."
    assert llm_utils.get_response_cost is unwanted_price_lookup
    with pytest.raises(RuntimeError, match="test failure"):
        with without_dollar_costs():
            raise RuntimeError("test failure")
    assert llm_utils.get_response_cost is unwanted_price_lookup
