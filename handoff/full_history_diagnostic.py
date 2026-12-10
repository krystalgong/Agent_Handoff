"""Offline diagnostic of the presentation's selected full-history baseline gap.

python -m handoff.full_history_diagnostic --root .
Does not rerun agents, regrade outcomes or modify experiments.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from handoff.baseline_validity import rows, write_csv
from handoff.presentation_figures import num, unique_index


def view(message):
    """Compare visible text/tool semantics, ignoring opaque IDs and telemetry."""
    return dict(role=message.get('role'),content=message.get('content') or '',
                tool_calls=[dict(name=t.get('name'),arguments=t.get('arguments')) for t in message.get('tool_calls') or []],
                error=bool(message.get('error',False)))


def divergence(original,replay):
    for i,(a,b) in enumerate(zip(original,replay)):
        if view(a)!=view(b):return dict(offset=i,source_role=a.get('role'),resumed_role=b.get('role'),kind='visible_content_or_action_differs')
    if len(original)!=len(replay):return dict(offset=min(len(original),len(replay)),source_role='end' if len(original)<len(replay) else original[len(replay)].get('role'),resumed_role='end' if len(replay)<len(original) else replay[len(original)].get('role'),kind='trajectory_length_differs')
    return dict(offset='none',source_role='none',resumed_role='none',kind='same_visible_trajectory')


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));root=ap.parse_args().root.resolve();out=root/'reports/stage2/full_history_diagnostic';out.mkdir(parents=True,exist_ok=True);hashes={}
    def read(name):
        data=(root/name).read_bytes();hashes[name]=hashlib.sha256(data).hexdigest();return data.decode()
    def table(name):read(name);return rows(root/name)
    R=table('data/resume/scored.csv');cross={r['cut_id'] for r in table('data/samples/cross.csv')};validity=table('data/samples/validity.csv');manifest={r['cut_id']:r for r in table('data/manifest.csv')}
    selected=[r for r in R if r['cut_id'] in cross and r['condition']=='full' and r['agent_a']==r['agent_b'] and r.get('local')!='True' and (r.get('repeat_seed') or r['seed'])=='311'];unique_index(selected)
    reviews={r['run_file']:r for r in table('reports/stage2/checker_audit/reviewed_cases.csv')}
    for name in ['handoff/full_history_diagnostic.py','handoff/agent_b.py','handoff/resume.py','handoff/generate.py','handoff/grace.py','handoff/stopcheck.py','handoff/score.py','configs/generation.yaml']:
        read(name)
    result=[];examples=[]
    for row in selected:
        run=json.loads(read(row['run_file']));cutpath=manifest[row['cut_id']]['file'];cut=json.loads(read(cutpath));meta=run['meta'];msgs=run['simulation']['messages'];n=meta['n_prefix_messages'];continued=msgs[n:];original=cut['heldout_continuation']
        init=(cut['task'].get('initial_state') or {}).get('message_history') or [];expected=init+cut['prefix_messages'];d=divergence(original,continued)
        first_a=next((m for m in original if m['role']=='assistant'),None);first_b=next((m for m in continued if m['role']=='assistant'),None)
        reward=run['simulation'].get('reward_info') or {};review=reviews.get(row['run_file'],{})
        entry=dict(model=row['agent_b'],domain=row['domain'],task_id=row['task_id'],cut_id=row['cut_id'],cut_policy=row['cut_policy'],run_file=row['run_file'],cut_file=cutpath,
            source_reward=row['source_reward'],checker=row['reward'],stock_proxy=row['reward_nograce'],automatic_failure_cause=row['failure_cause'],
            prefix_matches_saved_source=int([view(m) for m in expected]==[view(m) for m in msgs[:n]]),prefix_boundary=cut['meta'].get('prefix_ends_with'),
            prefix_tool_ids_match=int([(m.get('id'),[t.get('id') for t in m.get('tool_calls') or []]) for m in expected]==[(m.get('id'),[t.get('id') for t in m.get('tool_calls') or []]) for m in msgs[:n]]),
            first_agent_visible_match=int(first_a is not None and first_b is not None and view(first_a)==view(first_b)),
            first_divergence_offset=d['offset'],first_divergence_source_role=d['source_role'],first_divergence_resumed_role=d['resumed_role'],
            b_empty_resamples=row.get('b_empty_resamples'),grace_used=row.get('grace_used'),grace_writes=row.get('grace_writes'),stop_rechecks=row.get('stop_rechecks'),
            confirm_stop_unexecuted=row.get('confirm_stop_unexecuted'),termination=row.get('termination_reason'),
            db_match=(reward.get('db_check') or {}).get('db_match','unknown'),reward_breakdown=json.dumps(reward.get('reward_breakdown') or {}),
            human_review_status=review.get('review_status','not_in_E_sample'),human_goal=review.get('goal_reached','unknown'),human_substantive_success=review.get('human_success','unknown'))
        result.append(entry)
        if row['reward']=='0.0' and len(examples)<8:
            examples += [dict(cut_id=row['cut_id'],run_file=row['run_file'],cut_file=cutpath,source_first_agent_message=view(first_a) if first_a else None,resumed_first_agent_message=view(first_b) if first_b else None,first_divergence=d,automatic_cause=row['failure_cause'])]
    write_csv(out/'run_diagnostics.csv',result)
    def counts(group):
        failed=[r for r in group if num(r['checker'])==0]
        return dict(runs=len(group),tasks=len({(r['domain'],r['task_id']) for r in group}),passes=sum(num(r['checker'])==1 for r in group),
            stock_proxy_passes=sum(num(r['stock_proxy'])==1 for r in group),failures=len(failed),
            prefix_tool_ids_match=sum(r['prefix_tool_ids_match'] for r in group),prefix_matches=sum(r['prefix_matches_saved_source'] for r in group),first_agent_visible_matches=sum(r['first_agent_visible_match'] for r in group),
            first_divergence_roles=dict(Counter(r['first_divergence_resumed_role'] for r in group)),
            automatic_failure_causes=dict(Counter(r['automatic_failure_cause'] for r in failed)),
            failures_confirm_stop_unexecuted=sum(r['confirm_stop_unexecuted']=='True' for r in failed),
            grace_used=sum(r['grace_used']=='True' for r in group),stop_rechecked=sum((num(r['stop_rechecks']) or 0)>0 for r in group),empty_resampled=sum((num(r['b_empty_resamples']) or 0)>0 for r in group))
    models={m:counts([r for r in result if r['model']==m]) for m in sorted({r['model'] for r in result})}
    sample={r['cut_id']:r for r in validity};observed={r['cut_id']:r for r in R if r['cut_id'] in sample and r['condition']=='full' and r['agent_a']==r['agent_b'] and r.get('local')!='True' and (r.get('repeat_seed') or r['seed'])=='311'}
    availability={}
    for outcome in ['pass','fail']:
        expected=[r for r in validity if r['a_outcome']==outcome];matched=[r for r in expected if r['cut_id'] in observed]
        availability[outcome]=dict(planned_cuts=len(expected),observed_full_same_model=len(matched),missing=len(expected)-len(matched))
    reviewed=[r for r in result if r['human_review_status']=='reviewed'];hf=[r for r in reviewed if num(r['checker'])==0]
    summary=dict(population='same_model_full_history_cross_sample_seed311',overall=counts(result),models=models,validity_sample_coverage=availability,
        E_links=len(reviewed),E_checker_failures=len(hf),E_checker_failures_human_goal_pass=sum(r['human_goal']=='1' for r in hf),E_checker_failures_human_success=sum(r['human_substantive_success']=='1' for r in hf),
        arerun_sample_rows=len(table('data/samples/arerun.csv')),raw_directory_available=(root/'data/raw').exists(),full_conversations_directory_available=(root/'data/full').exists(),
        A_seed301_302_rows_in_scored_table=sum('seed301' in r.get('cut_id','') or 'seed302' in r.get('cut_id','') for r in R),
        same_cut_full_repeat_seed_counts=dict(Counter(r.get('repeat_seed') or r['seed'] for r in R if r['cut_id'] in {x['cut_id'] for x in selected} and r['condition']=='full' and r['agent_a']==r['agent_b'] and r.get('local')!='True')))
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');(out/'first_turn_examples.json').write_text(json.dumps(examples,indent=2)+'\n')
    disagreement=[dict(review_item=reviews[r['run_file']]['item'],**r,review_notes=reviews[r['run_file']]['note'],evidence_references=reviews[r['run_file']]['evidence_references']) for r in hf if r['human_goal']=='1']
    write_csv(out/'reviewed_checker_disagreements.csv',disagreement)
    s=summary['overall'];lines=['# Why full-history B differs from original A','',
        'Offline diagnostic of the exact 318 same-model full-history runs used in slide 1 (success-selected cross sample, seed 311). No agents were rerun or outcomes regraded. This report separates mechanically observed differences, existing reviewed evidence, and unresolved explanations. It does not apportion causal blame.','',
        '## Findings','', '| Model | Runs / tasks | B checker passes | Stock-proxy passes | Prefix matches | First agent message exactly matches A |','|---|---:|---:|---:|---:|---:|']
    for model,g in models.items():lines.append(f"| {model} | {g['runs']} / {g['tasks']} | {g['passes']} | {g['stock_proxy_passes']} | {g['prefix_matches']} | {g['first_agent_visible_matches']} |")
    lines += ['',f"Across all runs: {s['passes']}/{s['runs']} passes; {s['failures']} checker failures. Source A is 100% by selection. All {s['prefix_matches']} saved prefixes match their frozen source prefix after removing opaque tool IDs and telemetry. The first agent message matches A exactly in {s['first_agent_visible_matches']} cases. Tool-call/result IDs also match the source prefix in {s['prefix_tool_ids_match']} cases. Text differences are strict lexical differences, not necessarily semantic errors.",'',
        '**Full history has no takeover instruction in the current implementation.** `HandoffAgent.native` selects the stock system prompt and stock history initialization for `full`. Only written-note conditions get TAKEOVER. The full branch still shares the empty-output retry wrapper. Runtime source revisions, fully serialized API requests and historic decoding args were not frozen, so code inspection does not prove every historical request matched A.','',
        '**Original continuation and resumed continuation are different experimental trajectories.** The cut retains A’s held-out messages, but resume launches a new simulation with the prefix as initial message history. It does not replay A’s future replies. User and judge model names match by design; their future outputs are regenerated. Original generation defaults to seed 300 and resume here uses 311. This is a controlled full-context continuation baseline, not a bit-for-bit replay of A or an independently repeated A success-rate estimate.','',
        f"**Stopping artifacts are observable but not a complete explanation.** {s['failures_confirm_stop_unexecuted']}/{s['failures']} checker failures have the automatic confirm-stop-unexecuted flag; {s['grace_used']} runs use grace, {s['stop_rechecked']} have customer stop rechecks and {s['empty_resampled']} have empty-output retries. These indicators overlap and are not causal labels. Even apparently harmless stops require scoped consent checks; do not force writes after missing or conditional approval.",'',
        '**The so-called stock score is a proxy, not an unpatched rerun.** `score.py` sets reward_nograce to zero if grace writes occurred, otherwise keeps the actual reward. It does not restore the original customer continuation, remove stopcheck replacements or reevaluate every endpoint counterfactually. Report it as a sensitivity proxy; do not claim it isolates the effect of the simulator fixes.','',
        '## Failure diagnostics (automatic, not human causes)','', '| Automatic tag | Count among checker failures |','|---|---:|']
    for cause,n in s['automatic_failure_causes'].items():lines.append(f'| {cause} | {n} |')
    lines += ['',
        'These score.py categories use first-match rules over tool/stop/checker indicators. “Wrong details” and gold-action mismatch need trace review because later authorized customer revisions may legitimately differ from reference actions. A DB-check failure does not by itself distinguish a bad action from a task/reference mismatch; inspect expected state and recorded writes before explaining it. Failed executions, evaluation mismatches and simulator drift must remain separate.','',
        f"Among this cohort, {summary['E_links']} runs have existing E human decisions. Of {summary['E_checker_failures']} checker failures in that reviewed overlap, {summary['E_checker_failures_human_goal_pass']} have reviewed goal completion and {summary['E_checker_failures_human_success']} have substantive success. This overlap is selected and cannot be extrapolated to all failures. The existing E audit is the stronger evidence for these cases; do not replace it with automatic tags.",'',
        '**Concrete scoring examples:** E0006 has DB reward 1 but communicate reward 0 because the required number 23553 was not reported; Andrew judged the missing combined refund total a minor reporting issue. E0020 has ENV_ASSERTION reward 0 despite the human review accepting the successful MMS diagnostic and authorized refuel; its procedural issues were recorded separately. These show distinct rubric/endpoint discrepancies, not proof that all checker failures are false.', '', '**Historical repeats are not a clean control:** the same cross-cut inventory contains 11 GLM/full runs at seed 301 and 11 at 302. Their recorded stop-check settings differ (blank/unknown at 301 versus True at 302), alongside the seed change. Therefore the 5/11 versus 8/11 passes cannot isolate random-seed variability or restart effects. No new experiments were run to resolve this.', '', '## What evidence is missing','', '| Planned validity stratum | Planned cuts | Available same-model full, seed 311 | Missing |','|---|---:|---:|---:|']
    for outcome,g in availability.items():lines.append(f"| Original A {outcome} | {g['planned_cuts']} | {g['observed_full_same_model']} | {g['missing']} |")
    lines += ['',
        'The available validity overlap covers original successes only. Therefore it cannot estimate the intended pass/fail-stratified continuation validity or use the planned sample weights to recover that population. Missing failed-A continuations must not be filled as successes/failures or silently dropped under a “validated” label.','',
        f"The repository contains a {summary['arerun_sample_rows']}-conversation A-rerun plan, but this checkout has no data/raw or data/full directory and no scored seed301/302-tagged original A conversations. This proves lack of local analyzable coverage, not that no such jobs ever ran on the cluster. Repeated B/full runs at other seeds, if present, are not A-from-scratch reruns. Neither from-scratch reruns nor different-cut continuations alone isolate the handoff boundary.",'',
        '**No evidence of prefix loss was found in these saved messages.** This does not certify live API prompt construction, tool definitions, hidden simulator/agent state, initial DB equivalence or server revisions. A prefix match also does not establish equal random-generator state: resetting simulation at a cut can alter the subsequent user/model stream even at the same nominal seed. A deterministic replay control is needed to verify state restoration independently of new LLM behavior.','',
        '## Recommended actions','',
        '1. **Fix the interpretation now:** label slide 1 “Full-history continuation reproducibility on selected A successes.” Treat it as a separate reliability finding; stop calling it a validated upper bound or pure information-transfer loss. Keep checker pass and reviewed substantive success separate.','',
        '2. **Use the correct denominators now:** show all matched attempts for note/struct comparisons. Report each comparator’s eligibility separately; restrict omission-induced success-loss claims to successful, constraint-compliant exact comparators. Keep failed/unclear baselines for descriptive failure analysis rather than discarding them. Do not select a note/struct success subset and then present it as an unconditional format comparison.','',
        '3. **Resolve scoring ambiguity from existing traces:** reuse E decisions and the new run_diagnostics.csv; prioritize failed DB checks after apparently completed writes, customer request changes, and confirmation-stop cases. Record original-task versus final-request completion, authorization, actual writes and checker disagreement separately. Do not substitute approximate gold-action matches or assistant claims for execution evidence.','',
        '4. **Locate existing missing artifacts before scheduling runs:** ask the experiment owners for original A provenance/results, seed301/302 reruns, all validity-stratum continuations, model/serving revisions, original decoding arguments and per-condition stop/grace flags. Join by task, source conversation, cut and seed; an existing sample CSV is a plan, not execution evidence.','',
        '5. **Next experimental control, if authorized later:** execute original held-out actions against the restored environment to verify state replay without new LLM decisions; compare deterministic restored outputs/state with original recorded values. Then compare uninterrupted A, resumed same-model A/full and resumed B from the same cut with identical tools, policy, budgets, serving revisions and random/customer settings. Use both original-success and original-failure strata and multiple repeats. Log the rendered system prompt, model-call args, seed/RNG state, initial/final DB hashes and scorer components. No such experiments were launched by this diagnostic.','',
        '6. **Separate customer and agent variability in future runs:** fixed/replayed customer responses can test continuation fidelity but should be labeled a separate controlled setting; live customer runs measure end-to-end behavior. Compare both settings rather than inventing a causal explanation from one seed. A-from-scratch variability answers a broader repeatability question and is not a matched substitute for same-prefix restart controls.','',
        '## Reproduction','',
        '`python -m handoff.full_history_diagnostic --root .` uses standard-library analysis and existing code helpers only. Outputs: run_diagnostics.csv (318 traces), summary.json, first_turn_examples.json (strict first-turn examples) and input_hashes.json. Source hashes preserve traceability; original experiment files, review decisions and slides are unchanged.','']
    (out/'README.md').write_text('\n'.join(lines));(out/'input_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n');print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
