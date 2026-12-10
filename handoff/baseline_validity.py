"""Read-only Stage 2 full-context baseline inventory and blind calibration packets.

Run: python -m handoff.baseline_validity --root .
No model calls or changes to experimental inputs or existing annotations.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


def rows(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, records, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields or list(records[0]))
        w.writeheader()
        w.writerows(records)


def verdict(value):
    return {'1': 1, '1.0': 1, '0': 0, '0.0': 0}.get(str(value))


def substantive_success(goal, violation):
    """Revised endpoint; unknown dimensions never imply compliance."""
    g, v = verdict(goal), verdict(violation)
    if g == 0 or v == 1:
        return False
    if g == 1 and v == 0:
        return True
    return None


def repeat_screen(records):
    """Conservative mechanical screen; never a human validity judgment."""
    seeds = [r.get('repeat_seed') or r.get('seed') for r in records]
    values = [verdict(r.get('reward')) for r in records]
    if len(set(seeds)) != len(seeds) or None in values or len(set(seeds)) < 3:
        return 'insufficient_or_conflicting_evidence'
    return 'pass' if sum(values) / len(values) >= 2 / 3 else 'fail'


def blind_packet(run, task):
    parts = ['# Baseline review', '\n## Original customer scenario',
             json.dumps(task.get('user_scenario'), indent=2, ensure_ascii=False),
             '\n## Task initialization patch (not a complete database snapshot)',
             json.dumps(task.get('initial_state'), indent=2, ensure_ascii=False),
             '\n## Saved policy', run['simulation'].get('policy') or 'Unavailable',
             '\n## Conversation and execution']
    cutoff = run['meta'].get('n_prefix_messages')
    for i, message in enumerate(run['simulation']['messages']):
        if i == cutoff:
            parts.append('\n**Execution boundary: B begins here.**')
        # Render only conversational evidence, never reward/usage/judge metadata.
        evidence = {k: message[k] for k in
                    ('role', 'content', 'tool_calls', 'tool_call_id', 'name', 'error')
                    if message.get(k) is not None}
        parts.extend([f'\n### Message {i}', '```json',
                      json.dumps(evidence, indent=2, ensure_ascii=False), '```'])
    parts += ['\n## Review questions',
              'Did B fulfill the final active request, on the correct object, with all active constraints and authorization? Cite message numbers. Distinguish successful write responses from claims or attempted writes. Record uncertainty if the saved evidence cannot establish final state. Do not use native reference actions as ground truth.']
    return '\n'.join(parts) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=Path('.'))
    ap.add_argument('--seeds', default='311', help='Explicit analysis seeds; historical pilot seeds excluded by default')
    args = ap.parse_args()
    root = args.root.resolve()
    out = root / 'reports/stage2/baseline_validity'
    out.mkdir(parents=True, exist_ok=True)
    review = root / 'work/analysis/baseline_validity/review_batch'
    for sheet in review.glob('sheet_*.csv'):
        if any(any(r.get(k, '').strip() for k in ('goal_reached', 'substantive_violation', 'procedural_violation', 'human_success', 'cause', 'evidence_references', 'note')) for r in rows(sheet)):
            raise ValueError(f'Refusing to overwrite populated review sheet: {sheet}')
    source = root / 'data/resume/scored.csv'
    manifest_path = root / 'data/manifest.csv'
    all_full = [r for r in rows(source) if r['condition'] == 'full' and r.get('local') != 'True']
    seeds = set(args.seeds.split(','))
    selected = [r for r in all_full if (r.get('repeat_seed') or r['seed']) in seeds]
    config = ('agent_b_llm', 'user_model', 'judge_model', 'grace_enabled', 'stop_check_enabled', 'prompt_version', 'writer_model')
    groups = defaultdict(list)
    for r in selected:
        groups[(r['cut_id'], r['agent_b'], *(r.get(k, '') for k in config))].append(r)
    units = []
    for key, records in sorted(groups.items()):
        units.append(dict(cut_id=key[0], agent_b=key[1], configuration=json.dumps(dict(zip(config, key[2:]))),
                          n_runs=len(records), distinct_seeds=len({r.get('repeat_seed') or r['seed'] for r in records}),
                          checker_passes=sum(verdict(r['reward']) == 1 for r in records),
                          checker_failures=sum(verdict(r['reward']) == 0 for r in records),
                          repeat_screen=repeat_screen(records), human_review_status='pending'))
    write_csv(out / 'baseline_units.csv', units)
    fields = ['cut_id', 'domain', 'task_id', 'agent_a', 'agent_b', 'seed', 'repeat_seed', 'source_reward', 'reward', 'run_file']
    write_csv(out / 'baseline_runs.csv', [{**{k: r.get(k, '') for k in fields}, 'human_review_status': 'pending'} for r in selected])
    same = [r for r in selected if r['agent_a'] == r['agent_b']]
    coverage = []
    for model in sorted({r['agent_a'] for r in same}):
        subset = [r for r in same if r['agent_a'] == model]
        coverage.append(dict(model=model, runs=len(subset), tasks=len({(r['domain'], r['task_id']) for r in subset}),
                             cuts=len({r['cut_id'] for r in subset}), checker_passes=sum(verdict(r['reward']) == 1 for r in subset)))
    write_csv(out / 'model_coverage.csv', coverage)
    sample_coverage = []
    observed = {r['cut_id'] for r in same}
    for name in ('validity', 'cross', 'u_candidates'):
        path = root / f'data/samples/{name}.csv'
        if not path.exists():
            continue
        sample = {r['cut_id']: r for r in rows(path)}
        for source_value in (0, 1, None):
            members = {k for k, v in sample.items() if verdict(v.get('source_reward')) == source_value}
            sample_coverage.append(dict(sample=name, source_checker_result=str(source_value), expected_cuts=len(members),
                                        observed_same_model_full=len(members & observed), missing=len(members - observed)))
    write_csv(out / 'sample_coverage.csv', sample_coverage)
    # Reuse existing E item IDs and assignments without touching its source sheets.
    e_dir = root / 'data/annotation/E_full_baseline_check'
    items = rows(e_dir / 'items.csv')
    eligible = {r['run_file'] for r in same}
    chosen = []
    used_tasks = set()
    for target in (0, 1):
        candidates = [r for r in items if r['run_file'] in eligible and verdict(r['auto_reward']) == target]
        # Round-robin models avoids a calibration batch dominated by one writer.
        buckets = {m: [r for r in candidates if r['model'] == m] for m in sorted({r['model'] for r in candidates})}
        count = 0
        while count < 5 and any(buckets.values()):
            for bucket in buckets.values():
                while bucket:
                    r = bucket.pop(0)
                    run = json.loads((root / r['run_file']).read_text())
                    task_key = (r['domain'], str(run['simulation']['task_id']))
                    if task_key in used_tasks:
                        continue
                    used_tasks.add(task_key)
                    chosen.append(r)
                    count += 1
                    break
                if count == 5:
                    break
        if count != 5:
            raise ValueError('Insufficient distinct tasks for five cases per checker stratum')
    chosen.sort(key=lambda r: r['item'])
    review = root / 'work/analysis/baseline_validity/review_batch'
    review.mkdir(parents=True, exist_ok=True)
    manifest = {r['cut_id']: r for r in rows(manifest_path)}
    for r in chosen:
        run = json.loads((root / r['run_file']).read_text())
        prefix = json.loads((root / manifest[run['meta']['cut_id']]['file']).read_text())
        (review / f"{r['item']}.md").write_text(blind_packet(run, prefix['task']))
    for person in ('P1', 'P2', 'P3'):
        write_csv(review / f'sheet_{person}.csv', [dict(item=r['item'], packet=f"{r['item']}.md", goal_reached='', substantive_violation='', procedural_violation='', human_success='', cause='', evidence_references='', note='') for r in chosen if person in r['annotators']])
    (review / 'GUIDE.md').write_text('''# Blind calibration batch

Review independently before discussing cases. Checker verdicts and reference action lists are withheld. Full saved tool content is included. Each case has two assigned reviewers; disagreements require adjudication. This balanced ten-case batch is calibration, not a representative estimate of checker accuracy.

Fill goal_reached, substantive_violation and procedural_violation separately with 1/0 or blank for unknown. human_success=1 requires goal_reached=1 and substantive_violation=0; 0 if goal_reached=0 or substantive_violation=1; otherwise blank. Procedural-only violations are reported separately and do not make human_success=0. Identity/security and payment/consent violations are substantive. Fully compliant success additionally requires procedural_violation=0. Cite message numbers. Cause options: sim_stop, sim_other, agent_diverged, agent_error, pipeline. Do not equate a write attempt, state hash change, or customer STOP with correct completion. Initial patches are not complete DB snapshots; final global state may remain unknown. Preserve original experimental data. No judgments have been prefilled.
''')
    write_csv(out / 'calibration_owner_key.csv', chosen)
    human_labels = sum(bool(r.get('human_success', '').strip()) for p in e_dir.glob('sheet_*.csv') for r in rows(p))
    report = f'''# Stage 2 baseline validity inventory

Analysis seeds: {', '.join(sorted(seeds))}. No experiments were rerun. All judgments remain pending; checker passes are diagnostic only.

- Full-context B runs: {len(selected)}; checker passes: {sum(verdict(r['reward']) == 1 for r in selected)}.
- Same-model full-context runs: {len(same)}; checker passes: {sum(verdict(r['reward']) == 1 for r in same)}.
- Unique tasks across full-context runs: {len({(r['domain'], r['task_id']) for r in selected})}.
- Configuration-separated cut/receiver units: {len(units)}; units passing a minimum-three-distinct-seed screen: {sum(r['repeat_screen'] == 'pass' for r in units)}.
- Source A checker results: {dict(Counter(r['source_reward'] for r in selected))}. This source selection does not establish failure-inclusive pipeline validity.
- Existing E-sheet nonblank human labels: {human_labels}; this utility does not import or adjudicate votes. All generated review statuses stay pending.
- Historical full runs excluded from this seed scope: {len(all_full) - len(selected)}.

## Interpretation and next action

The current analyzer's >=2/3 rule can admit one successful run; it is not a minimum-three-repeat test or human confirmation. This inventory separates protocol flags and seeds and does not change existing scorer outputs. Even repeated checker success would still require semantic validation. Sample coverage is membership overlap, not proof of the study under which a run was launched.

Review the ten packets in `work/analysis/baseline_validity/review_batch/` independently using the assigned sheets. They contain five checker passes and five failures across distinct tasks, selected from existing E assignments. The owner key is separate: do not give it to reviewers before judgments. Existing E text headers expose rewards and some bundled tool responses are truncated; these fresh packets render complete saved conversational evidence without checker metadata. The underlying record itself may still lack full initial/final DB snapshots.

After calibration: reconcile disagreements, freeze a rubric, human-adjudicate all same-model baseline units used in outcome analysis, and expand failure-inclusive coverage. Only then create the eligibility table. Do not estimate population checker error from the balanced calibration batch or present this inventory as validation.

## Reproduction

`python -m handoff.baseline_validity --root .`

Run on the cluster login node; Python standard library only, no GPU or model service required. Use `--seeds` only for explicitly comparable, prespecified repetitions. Tests: `python -m unittest discover -s tests -p test_baseline_validity.py`.
'''
    (out / 'README.md').write_text(report)
    inputs = [source, manifest_path, e_dir / 'items.csv', *e_dir.glob('sheet_*.csv')]
    inputs += [root / r['run_file'] for r in chosen]
    inputs += [root / manifest[json.loads((root / r['run_file']).read_text())['meta']['cut_id']]['file'] for r in chosen]
    (out / 'input_hashes.json').write_text(json.dumps({str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}, indent=2) + '\n')
    print(report)


if __name__ == '__main__':
    main()
