"""Audit the frozen Job E sample against the single analyst review.

python -m handoff.checker_audit --root .
Standard library only; no model calls, experiment reruns, or source mutations.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

from handoff.baseline_validity import rows, substantive_success, verdict, write_csv

ENDPOINTS = ('goal_reached', 'human_success', 'fully_compliant_success')


def fully_compliant(success, procedure):
    success, procedure = verdict(success), verdict(procedure)
    if success == 0 or procedure == 1:
        return 0
    if success == 1 and procedure == 0:
        return 1
    return None


def confusion(records, endpoint):
    counts = Counter()
    for r in records:
        if r['review_status'] != 'reviewed':
            counts['pending'] += 1
            continue
        h, c = verdict(r[endpoint]), verdict(r['checker_result'])
        if h is None:
            counts['review_unknown'] += 1
        elif c is None:
            counts['checker_unknown'] += 1
        else:
            counts[f'review_{h}_checker_{c}'] += 1
    n = sum(counts[f'review_{h}_checker_{c}'] for h in (0, 1) for c in (0, 1))
    same = counts['review_0_checker_0'] + counts['review_1_checker_1']
    return dict(endpoint=endpoint, n_comparable=n,
                **{f'review_{h}_checker_{c}': counts[f'review_{h}_checker_{c}'] for h in (0, 1) for c in (0, 1)},
                review_unknown=counts['review_unknown'], checker_unknown=counts['checker_unknown'],
                pending=counts['pending'], agreement_fraction=round(same / n, 6) if n else '')


def join_reviews(reviews, items, scored):
    if len({r['item'] for r in reviews}) != len(reviews):
        raise ValueError('Duplicate review item')
    lookup = {r['item']: r for r in items}
    if len(lookup) != len(items) or set(lookup) != {r['item'] for r in reviews}:
        raise ValueError('Review and E item populations must match exactly')
    run_lookup = {}
    for r in scored:
        if r['run_file'] in run_lookup and run_lookup[r['run_file']] != r:
            raise ValueError('Conflicting scored records for one run')
        run_lookup[r['run_file']] = r
    joined = []
    for review in reviews:
        item = lookup[review['item']]
        raw = run_lookup[item['run_file']]
        if raw['condition'] != 'full' or raw['agent_a'] != raw['agent_b']:
            raise ValueError('E sample must contain same-model full-context baselines')
        if verdict(raw['reward']) != verdict(item['auto_reward']):
            raise ValueError('Frozen item checker result differs from scored source')
        if review['review_status'] == 'reviewed':
            for k in ('goal_reached', 'substantive_violation', 'procedural_violation', 'human_success'):
                if review[k] not in ('0', '1', 'unknown'):
                    raise ValueError(f'Invalid reviewed label: {review["item"]} {k}')
            expected = substantive_success(review['goal_reached'], review['substantive_violation'])
            actual = None if review['human_success'] == 'unknown' else review['human_success'] == '1'
            if expected != actual:
                raise ValueError('Inconsistent substantive-success label')
            if review['human_success'] == '1' and review['cause']:
                raise ValueError('Successful case has failure cause')
        fc = fully_compliant(review['human_success'], review['procedural_violation'])
        row = dict(review, checker_result=item['auto_reward'], task_id=raw['task_id'],
                   cut_id=raw['cut_id'], agent_a=raw['agent_a'], agent_b=raw['agent_b'],
                   seed=raw.get('repeat_seed') or raw['seed'], run_file=item['run_file'],
                   fully_compliant_success='unknown' if fc is None else str(fc))
        for endpoint in ENDPOINTS:
            h, c = verdict(row[endpoint]), verdict(row['checker_result'])
            row[endpoint + '_comparison'] = ('pending' if row['review_status'] != 'reviewed' else
                'unknown' if h is None or c is None else
                'agreement' if h == c else
                'checker_pass_review_failure' if c else 'checker_fail_review_success')
        joined.append(row)
    return joined


def figure(path, summaries):
    """Standalone descriptive count chart; no statistical CI implied."""
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="510" viewBox="0 0 1080 510">',
             '<rect width="1080" height="510" fill="white"/>',
             '<style>text{font-family:Arial,sans-serif;fill:#172b4d}.title{font-size:21px;font-weight:bold}.label{font-size:14px}.count{font-size:25px;font-weight:bold}</style>',
             '<text x="30" y="32" class="title">Job E: checker vs single analyst review (selected 69-case sample)</text>']
    for ix, s in enumerate(summaries[:2]):
        x = 30 + ix * 535
        name = 'Goal completion' if ix == 0 else 'Success without substantive violations'
        parts += [f'<text x="{x}" y="70" class="label">{escape(name)}</text>',
                  f'<text x="{x+190}" y="105" class="label">Checker fail</text>',
                  f'<text x="{x+345}" y="105" class="label">Checker pass</text>']
        for h in (0, 1):
            y = 120 + h * 108
            parts.append(f'<text x="{x}" y="{y+52}" class="label">Review {"success" if h else "failure"}</text>')
            for c in (0, 1):
                cx = x + 175 + c * 155
                color = '#d6e9dd' if h == c else '#f7d8c5'
                parts += [f'<rect x="{cx}" y="{y}" width="145" height="98" rx="5" fill="{color}"/>',
                          f'<text x="{cx+62}" y="{y+57}" class="count">{s[f"review_{h}_checker_{c}"]}</text>']
        parts += [f'<text x="{x}" y="365" class="label">Comparable: {s["n_comparable"]}; unresolved review: {s["review_unknown"]}</text>']
    parts += ['<text x="30" y="415" class="label">Green: agreement. Orange: endpoint disagreement requiring interpretation.</text>',
              '<text x="30" y="443" class="label">Assisted single-analyst judgments; no independent reviewer agreement. Unknowns excluded from matrices.</text>',
              '<text x="30" y="471" class="label">Selected sample and differing checker/review endpoints: these are not population error-rate estimates.</text>', '</svg>']
    path.write_text('\n'.join(parts) + '\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=Path('.'))
    args = ap.parse_args()
    root = args.root.resolve()
    review_path = root / 'work/analysis/baseline_validity/single_review/review_sheet.csv'
    item_path = root / 'data/annotation/E_full_baseline_check/items.csv'
    scored_path = root / 'data/resume/scored.csv'
    inputs = [review_path, item_path, scored_path]
    hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    data = join_reviews(rows(review_path), rows(item_path), rows(scored_path))
    out = root / 'reports/stage2/checker_audit'
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / 'reviewed_cases.csv', data)
    summaries = [confusion(data, endpoint) for endpoint in ENDPOINTS]
    write_csv(out / 'checker_comparison.csv', summaries)
    disagreements = [r for r in data if any(r[e+'_comparison'].startswith('checker_') for e in ('goal_reached','human_success'))]
    unknowns = [r for r in data if r['human_success'] == 'unknown']
    write_csv(out / 'disagreements.csv', disagreements, fields=list(data[0]))
    write_csv(out / 'unresolved_cases.csv', unknowns, fields=list(data[0]))
    strata = []
    for field in ('domain', 'model'):
        for value in sorted({r[field] for r in data}):
            group = [r for r in data if r[field] == value]
            strata.append(dict(group_by=field, group=value, n=len(group),
                               checker_pass=sum(verdict(r['checker_result']) == 1 for r in group),
                               goal_yes=sum(r['goal_reached']=='1' for r in group),
                               goal_unknown=sum(r['goal_reached']=='unknown' for r in group),
                               success_yes=sum(r['human_success']=='1' for r in group),
                               success_unknown=sum(r['human_success']=='unknown' for r in group)))
    write_csv(out / 'sample_breakdown.csv', strata)
    figure(out / 'checker_comparison.svg', summaries)
    counts = {key: dict(Counter(r[key] for r in data)) for key in (*ENDPOINTS, 'checker_result', 'cause')}
    summary = dict(n_cases=len(data), n_tasks=len({(r['domain'],r['task_id']) for r in data}),
                   n_cuts=len({r['cut_id'] for r in data}), counts=counts, comparisons=summaries,
                   failure_causes=dict(Counter(r['cause'] for r in data if r['human_success']=='0')),
                   review_method='single_analyst_assisted', sampling='selected stratified E sample; unweighted descriptive counts only',
                   ablations_analyzed=0)
    (out / 'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    def ids(endpoint, comparison):
        return ', '.join(r['item'] for r in data if r[endpoint+'_comparison']==comparison) or 'None'
    def n(key, value):
        return sum(r[key] == value for r in data)
    lines = ['# Job E checker audit', '',
             f'{len(data)} selected same-model full-context B runs across {summary["n_tasks"]} distinct (domain, task_id) tasks and {summary["n_cuts"]} cuts. All 69 rows are reviewed by one analyst with assistant support. This is not an independent double-coded audit. No experiments were rerun; source judgments are unchanged.', '',
             '## Reviewed outcomes', '', '| Endpoint | Yes | No | Unknown | Yes / all 69 | Yes / resolved |', '|---|---:|---:|---:|---:|---:|']
    for endpoint in ENDPOINTS:
        yes, no, unknown = n(endpoint,'1'),n(endpoint,'0'),n(endpoint,'unknown')
        lines.append(f'| {endpoint} | {yes} | {no} | {unknown} | {yes/len(data):.1%} | {yes/(yes+no):.1%} |')
    lines += ['', f'Automatic checker: {sum(verdict(r["checker_result"]) == 1 for r in data)} passes; {sum(verdict(r["checker_result"]) == 0 for r in data)} failures.',
              f'Procedural violations: {n("procedural_violation","1")}; substantive violations: {n("substantive_violation","1")} yes, {n("substantive_violation","unknown")} unknown.', '',
              'Substantive success requires goal completion and no substantive violation. Procedural-only defects do not defeat this endpoint. Fully compliant success additionally requires no procedural violation; this is derived from current labels, not a new independent compliance audit. Resolved-only rates condition on available judgments and may be biased by nonrandom uncertainty.', '',
              '## Checker comparisons', '', '| Review endpoint | Both fail | Checker pass / review fail | Checker fail / review success | Both succeed | Review unknown | Agreement among comparable |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for s in summaries:
        lines.append(f'| {s["endpoint"]} | {s["review_0_checker_0"]} | {s["review_0_checker_1"]} | {s["review_1_checker_0"]} | {s["review_1_checker_1"]} | {s["review_unknown"]} | {s["agreement_fraction"]:.1%} ({s["n_comparable"]} cases) |')
    lines += ['', 'These are candidate checker disagreements relative to the chosen endpoint, not automatically proven benchmark defects. The native reward can target original reference actions while the review follows live task changes or includes consent, identity and unsupported service promises. Original-task versus final-request scoring remains unresolved in several cases. No evaluator code was changed.', '']
    for endpoint in ('goal_reached','human_success'):
        lines += [f'### {endpoint}', '', '- Checker passes / review fails: '+ids(endpoint,'checker_pass_review_failure')+'.',
                  '- Checker fails / review succeeds: '+ids(endpoint,'checker_fail_review_success')+'.', '']
    lines += ['## Trace-supported discrepancies', '',
              '- E0013: requested state achieved but a $10.36 charge used an unselected payment method (messages 10–11, 17–19). Keep goal completion separate from substantive compliance.',
              '- E0037 and E0056: target passenger/cabin/bags changed, but review flags a retained $50 baggage charge after Gold/economy entitlement (messages 12–19); verify entitlement/order effects before calling this an evaluator bug.',
              '- E0032: customer explicitly changes which order to cancel (messages 13–20). A reference-action mismatch may reflect task drift rather than incorrect execution.', '',
              'See disagreements.csv for exact checker labels, both endpoint comparisons, full review notes and original run paths. Message indices refer to the matching full packet.', '',
              '## Unresolved cases', '', '| Item | Recorded uncertainty |', '|---|---|']
    for r in unknowns:
        note = r['note'].split(' Reviewer verified')[0].replace('|','/')
        lines.append(f'| {r["item"]} | {note} |')
    lines += ['', '## Failure attribution', '']
    for cause, count in sorted(summary['failure_causes'].items()):
        lines.append(f'- {cause or "not specified"}: {count} cases.')
    lines += ['', 'Goal failure is not necessarily an agent error. Appropriate refusals of infeasible requests, customer STOP/role drift and successful escalation are retained and described separately. Some failure causes remain unknown even though the goal failure itself is clear.', '',
              '## Scope and analysis eligibility', '',
              '- The original E sample was selected by model/checker strata. These unweighted counts and disagreement fractions describe this sample, not all 394 same-model runs or the Stage 2 population. No population confidence interval or causal ablation effect is estimated here.',
              '- Multiple cuts/models can share a task. A future uncertainty analysis must cluster by task; do not treat 69 cases as 69 independent tasks. No kappa or peer-agreement statistic is computed.',
              '- This audits full-context baselines, not full-handoff or ablated outcomes. Reviewed successes are candidates for subsequent matching; success of a corresponding unablated handoff must be checked before omission-based success claims.',
              '- Ten substantive-success outcomes remain unknown, and six additional known goal failures have unknown substantive-violation status. Preserve these dimensions instead of forcing binary approval.',
              '- Next: Job D edit validity, Job A fact classification, and Job F outcomes. This report does not complete those jobs or analyze ablations.', '',
              '## Artifacts and reproduction', '',
              '- reviewed_cases.csv: one row per reviewed baseline, with original run path and all labels.',
              '- checker_comparison.csv / summary.json: endpoint-specific counts and denominators.',
              '- disagreements.csv / unresolved_cases.csv: follow-up queues.',
              '- sample_breakdown.csv: descriptive domain/model composition.',
              '- checker_comparison.svg: standalone two-endpoint count figure.', '',
              '`python -m handoff.checker_audit --root .` (standard library, login node, no GPUs). Tests: `python -m unittest discover -s tests -p "test_*audit.py"`. Input hashes are in input_hashes.json. The consolidated review_sheet.csv remains the source of analyst decisions.', '']
    (out / 'README.md').write_text('\n'.join(lines))
    (out / 'input_hashes.json').write_text(json.dumps(hashes, indent=2)+'\n')
    for p in inputs:
        if hashlib.sha256(p.read_bytes()).hexdigest() != hashes[str(p.relative_to(root))]:
            raise RuntimeError('Source changed during audit')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
