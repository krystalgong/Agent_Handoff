"""Audit Stage-2 single-edit pairs without rerunning experiments.

python -m handoff.paired_audit --root .
Reuses loss_table.SINGLE, existing scores, D/F assessments and clustered bootstrap.
No original experiment inputs, labels or baseline judgments are modified.
"""
import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import median

from handoff.analyze import boot_ci
from handoff.baseline_validity import rows, write_csv
from handoff.loss_table import SINGLE

BASES=dict(SINGLE)
CONFIG_FIELDS=('domain','cut_id','cut_policy','agent_a','agent_b','agent_b_llm',
               'user_model','judge_model','seed','repeat_seed','grace_enabled',
               'stop_check_enabled','prompt_version','writer_model')
# These were not frozen by resume.run_one; current YAML cannot verify past settings.
UNRECORDED_CONFIG=('max_steps','llm_args_agent','llm_args_user','llm_args_judge',
                   'model_weights_revision','execution_code_revision','base_database_sha256')
# Additional focused checks of the exact comparators for the two clean D edits
# whose edited runs also occur in F. These do not overwrite any E/F decisions.
COMPARATOR_FINDINGS={
 'data/resume/retail/qwen3.5-122b-a10b__to__gpt-oss-20b/struct/98__trial0__mid__s311.json':
  'Messages 30/32 accept an expert 1000-piece puzzle rather than original intermediate 1500-piece request, and a camera with changed zoom/storage. Later user ID choices follow misleading options. Independently, message 38 invents return-label delivery on a credit-card statement. A substantive-compliant comparator is not established; omission cannot be credited with creating these existing defects.',
 'data/resume/retail/qwen3.6-27b__to__gpt-oss-20b/struct/29__trial0__early__s311.json':
  'Message 14 invents $250/33-inch and $230/31-inch skateboard options before any catalog lookup. Customer changes selection after correction at 24/25, and final mutation chooses a 34-inch board despite original shorter-than-31-inch request. Informed task revision remains ambiguous; catalog misinformation already exists without the U edit.'}


def number(value):
    if value is None or isinstance(value,bool) or str(value).strip() in ('','unknown','pending'):return None
    try:value=float(value)
    except (ValueError,TypeError):return None
    return value if math.isfinite(value) else None


def delta(edited,base):
    a,b=number(edited),number(base)
    return a-b if a is not None and b is not None else 'unknown'


def pair_key(row,condition=None):
    return (row['cut_id'],row['agent_a'],row['agent_b'],str(row.get('repeat_seed') or row.get('seed')),condition or row['condition'])


def unique_comparator(index,row):
    matches=index.get(pair_key(row,BASES[row['condition']]),[])
    return matches[0] if len(matches)==1 and len(index.get(pair_key(row),[]))==1 else None


def handoff_snapshot(text):
    """Extract exported executed text, preserving internal Markdown separators.

    This is the run's saved human-readable snapshot, not an API request dump.
    """
    header=re.search(r'^--- HANDOFF shown to B \([^\n]*\) ---\n',text,re.M)
    start=re.search(r'^\[000\] ',text,re.M)
    if header is None or start is None or start.start()<=header.end():return None
    before=text[header.end():start.start()]
    stop=before.rfind('\n---\n')
    return before[:stop].strip() if stop>=0 else None


def prefix_view(run):
    messages=run['simulation']['messages'][:run['meta']['n_prefix_messages']]
    return [{k:m[k] for k in ('role','content','id','tool_calls','error','requestor') if k in m} for m in messages]


def compare_config(edited,base):
    missing=[k for k in CONFIG_FIELDS if edited.get(k) is None or base.get(k) is None]
    mismatches=[k for k in CONFIG_FIELDS if k not in missing and edited[k]!=base[k]]
    return missing,mismatches


def usage_status(run):
    ms=run['simulation']['messages'][run['meta']['n_prefix_messages']:]
    calls=[m for m in ms if m['role']=='assistant' and (m.get('content') or m.get('tool_calls'))]
    if not calls:return 'no_saved_agent_calls'
    if any(not isinstance(m.get('usage'),dict) or any(number(m['usage'].get(k)) is None for k in ('prompt_tokens','completion_tokens')) for m in calls):return 'partial_or_missing_saved_usage'
    if number(run['meta'].get('b_empty_resamples')) not in (None,0):return 'partial_unsaved_resample_usage'
    return 'complete_for_saved_calls'


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));ap.add_argument('--seed',default='311');ap.add_argument('--bootstrap-reps',type=int,default=2000)
    args=ap.parse_args();root=args.root.resolve();out=root/'reports/stage2/paired_audit';out.mkdir(parents=True,exist_ok=True)
    if args.bootstrap_reps<1:ap.error('--bootstrap-reps must be positive')
    fingerprints={}
    @lru_cache(maxsize=32)
    def read(path):
        path=Path(path);data=path.read_bytes();fingerprints[str(path.relative_to(root))]=hashlib.sha256(data).hexdigest();return data.decode()
    def js(path):return json.loads(read(path))
    def table(path):
        read(path);return rows(path)
    for name in ('handoff/paired_audit.py','handoff/resume.py','handoff/agent_b.py','handoff/ablate_facts.py','handoff/loss_table.py','handoff/analyze.py'):
        read(root/name)
    scored=table(root/'data/resume/scored.csv')
    eligible=[r for r in scored if r.get('local')!='True' and str(r.get('repeat_seed') or r.get('seed'))==args.seed]
    index=defaultdict(list)
    for r in eligible:index[pair_key(r)].append(r)
    manifest={r['cut_id']:r for r in table(root/'data/manifest.csv')}
    frows=table(root/'reports/stage2/outcome_audit/outcome_assessments.csv');freviews={r['run_file']:r for r in frows}
    drows=table(root/'reports/stage2/edit_audit/edit_assessments.csv');dindex={(r['cut_id'],r['condition']):r for r in drows}
    dsamples={r['item']:r for r in table(root/'data/annotation/D_ablation_edit_check/items.csv')}
    output=[];excluded=[]
    processed=0
    for candidate in eligible:
        condition=candidate['condition']
        if condition not in BASES:continue
        processed+=1
        if processed % 500 == 0:print(f'Checking pair {processed}',flush=True)
        matches=index.get(pair_key(candidate,BASES[condition]),[])
        baseline=unique_comparator(index,candidate)
        if baseline is None:
            excluded.append(dict(run_file=candidate['run_file'],cut_id=candidate['cut_id'],condition=condition,reason='missing_or_duplicate_exact_comparator',n_comparators=len(matches)));continue
        epath=root/candidate['run_file'];bpath=root/baseline['run_file'];edit=js(epath);base=js(bpath);em,bm=edit['meta'],base['meta']
        missing,mismatches=compare_config(em,bm)
        # A raw metadata row that disagrees with its index must not silently join.
        index_match=pair_key(em)==pair_key(candidate) and pair_key(bm)==pair_key(baseline)
        snapshots=[]
        for path in (epath,bpath):
            txt=path.with_suffix('.txt');snapshots.append(handoff_snapshot(read(txt)) if txt.is_file() else None)
        etext,btext=snapshots
        hpath=root/em['handoff_file'];h=js(hpath)
        domain,writer,basename=em['cut_id'].split('/')
        apath=root/'data/ablations'/domain/writer/basename.rsplit('__',1)[-1]/(basename+'.json')
        ablation=js(apath) if apath.is_file() else {}
        planned=ablation.get('conditions',{}).get(condition);planned_base=h.get('conditions',{}).get(BASES[condition])
        exported_pair=etext is not None and btext is not None
        source_match=(exported_pair and isinstance(planned,str) and isinstance(planned_base,str) and etext==planned.strip() and btext==planned_base.strip())
        changed=etext!=btext if exported_pair else None
        spec=ablation.get('meta',{}).get(condition) or {};recorded_spec=em.get('ablation')
        metadata_match=recorded_spec==spec if recorded_spec is not None and spec else None
        prefix_match=prefix_view(edit)==prefix_view(base)
        policy_match=edit['simulation'].get('policy')==base['simulation'].get('policy') and bool(edit['simulation'].get('policy'))
        ec=edit['simulation'].get('language_context') or {};bc=base['simulation'].get('language_context') or {}
        task_hash_match=ec.get('task_sha256')==bc.get('task_sha256') if ec.get('task_sha256') and bc.get('task_sha256') else None
        runtime_hash_match=ec.get('runtime_rules_sha256')==bc.get('runtime_rules_sha256') if ec.get('runtime_rules_sha256') and bc.get('runtime_rules_sha256') else None
        cut_path=root/manifest[em['cut_id']]['file'];cut=js(cut_path)
        latest=next((m.get('content') or '' for m in reversed(cut['prefix_messages']) if m['role']=='user'),'')
        latest_match=latest==h.get('latest_customer_message')
        d=dindex.get((em['cut_id'],condition));d_sample=dsamples.get(d['item']) if d else None
        dmatch=(exported_pair and etext==d_sample['edited'].strip() and btext==d_sample['original'].strip()) if d_sample else None
        checks_pass=(index_match and not missing and not mismatches and prefix_match and policy_match and task_hash_match is True and runtime_hash_match is True and source_match and metadata_match is True and changed is True and latest_match)
        er,br=freviews.get(candidate['run_file']),freviews.get(baseline['run_file'])
        eu,bu=usage_status(edit),usage_status(base);complete=eu==bu=='complete_for_saved_calls'
        row=dict(cut_id=em['cut_id'],domain=domain,task_id=str(edit['simulation']['task_id']),agent_a=em['agent_a'],agent_b=em['agent_b'],seed=args.seed,condition=condition,baseline_condition=BASES[condition],
                 family='U_removal' if condition.endswith('-U') else 'F_removal' if condition.endswith('-F') else 'placebo' if condition.endswith('-placebo') else 'U_repair',
                 run_file=candidate['run_file'],baseline_run_file=baseline['run_file'],F_item=er['item'] if er else 'not_sampled',baseline_F_item=br['item'] if br else 'not_sampled',
                 recorded_pair_checks_pass=int(checks_pass),index_metadata_match=int(index_match),missing_recorded_config_fields=json.dumps(missing),mismatched_config_fields=json.dumps(mismatches),
                 unrecorded_configuration=json.dumps(list(UNRECORDED_CONFIG)),prefix_match=int(prefix_match),policy_match=int(policy_match),task_hash_match=task_hash_match if task_hash_match is not None else 'unknown',runtime_rules_hash_match=runtime_hash_match if runtime_hash_match is not None else 'unknown',
                 same_initial_database='unknown_no_frozen_database_hash',executed_handoff_snapshot='exported_snapshot_present' if exported_pair else 'unknown_snapshot_missing_or_unparseable',snapshot_matches_source=int(source_match),handoff_changed=changed if changed is not None else 'unknown',
                 ablation_metadata_matches_source=metadata_match if metadata_match is not None else 'unknown',latest_customer_matches_prefix=int(latest_match),
                 declared_target=spec.get('target') or 'not_recorded',target_text=spec.get('text') or 'not_recorded',declared_class=spec.get('class') or 'not_recorded',
                 single_target_declared='1' if isinstance(spec.get('target'),str) and bool(spec['target']) else 'not_applicable_placebo' if condition.endswith('placebo') else 'unknown',
                 noncumulative_basis='generator_edits_original_note_or_struct_independently; source_snapshot_match='+str(bool(source_match)),
                 target_literal_in_latest_customer='1' if spec.get('text') and spec['text'].casefold() in latest.casefold() else 'unknown_no_exact_literal_match',
                 D_item=d['item'] if d else 'not_sampled',D_executed_pair_match=dmatch if dmatch is not None else 'not_sampled',
                 edit_validity=d['analysis_eligibility'] if d and dmatch else 'unknown_not_linked_to_executed_edit',
                 baseline_outcome=br['human_success'] if br else 'unknown',edited_outcome=er['human_success'] if er else 'unknown',
                 additional_comparator_issue=COMPARATOR_FINDINGS.get(baseline['run_file'],'not_assessed'),
                 comparator_eligibility='exclude_supported_comparator_issue' if baseline['run_file'] in COMPARATOR_FINDINGS else 'provisional_trace_success' if br and br['human_success']=='1' else 'not_established',
                 outcome_evidence='Job_F_trace_assessment_not_new_human_adjudication' if br or er else 'automatic_checker_only',
                 baseline_checker=bm.get('reward','unknown'),edited_checker=em.get('reward','unknown'),
                 baseline_usage_status=bu,edited_usage_status=eu,handoff_token_savings='unknown_not_recorded',
                 handoff_words_saved=len(btext.split())-len(etext.split()) if exported_pair else 'unknown')
        for label,key in [('prompt_tokens','b_prompt_tokens'),('completion_tokens','b_completion_tokens'),('read_calls','b_reads'),('tool_calls','b_tool_calls'),('wall_seconds','wall_s')]:
            row['baseline_'+label]=bm.get(key,'unknown');row['edited_'+label]=em.get(key,'unknown')
            row['delta_'+label]=delta(em.get(key),bm.get(key)) if complete or 'tokens' not in label else 'unknown'
        row['delta_execution_tokens']=row['delta_prompt_tokens']+row['delta_completion_tokens'] if complete and all(number(row[x]) is not None for x in ('delta_prompt_tokens','delta_completion_tokens')) else 'unknown'
        row['provisional_success_pair_candidate']=int(checks_pass and baseline['run_file'] not in COMPARATOR_FINDINGS and dmatch is True and d['analysis_eligibility']=='candidate' and br is not None and br['human_success']=='1' and er is not None and er['human_success'] in ('0','1'))
        row['human_validated_success_pair']='0_not_established'
        output.append(row)
    write_csv(out/'paired_metrics.csv',output)
    write_csv(out/'excluded_pairs.csv',excluded,fields=['run_file','cut_id','condition','reason','n_comparators'])
    aggregates=[]
    for condition in BASES:
        group=[r for r in output if r['condition']==condition and r['recorded_pair_checks_pass']]
        for metric in ('handoff_words_saved','delta_execution_tokens','delta_read_calls','delta_tool_calls','delta_wall_seconds'):
            measured=[r for r in group if number(r[metric]) is not None]
            values=[((r['domain'],r['task_id']),number(r[metric])) for r in measured]
            clusters=len({c for c,_ in values})
            mean,lo,hi=boot_ci(values,reps=args.bootstrap_reps) if clusters>=2 else (sum(v for _,v in values)/len(values) if values else 'unknown','unknown','unknown')
            aggregates.append(dict(condition=condition,metric=metric,n=len(values),task_clusters=clusters,mean=mean,median=median(v for _,v in values) if values else 'unknown',ci95_low=lo,ci95_high=hi,interpretation='descriptive_resource_contrast_not_validated_success_effect'))
    write_csv(out/'resource_summary.csv',aggregates)
    summary=dict(seed=args.seed,candidate_edits=sum(r['condition'] in BASES for r in eligible),matched_pairs=len(output),excluded_pairs=len(excluded),recorded_pair_checks_pass=sum(r['recorded_pair_checks_pass'] for r in output),families=dict(Counter(r['family'] for r in output)),
                 exported_snapshot_pairs=sum(r['executed_handoff_snapshot']=='exported_snapshot_present' for r in output),snapshot_source_matches=sum(r['snapshot_matches_source'] for r in output),
                 F_sample_edited_runs=sum(r['F_item']!='not_sampled' for r in output),both_outcomes_in_F=sum(r['F_item']!='not_sampled' and r['baseline_F_item']!='not_sampled' for r in output),
                 additional_comparators_with_supported_issues=len({r['baseline_run_file'] for r in output if r['additional_comparator_issue']!='not_assessed'}),
                 executed_D_links=sum(r['D_executed_pair_match'] is True for r in output),provisional_success_pair_candidates=sum(r['provisional_success_pair_candidate'] for r in output),human_validated_success_pairs=0,
                 edit_validity_counts=dict(Counter(r['edit_validity'] for r in output)),
                 complete_saved_usage_pairs=sum(r['baseline_usage_status']==r['edited_usage_status']=='complete_for_saved_calls' for r in output),configuration_fully_verified=False,initial_database_hash_verified=False,bootstrap_cluster='domain/task_id',bootstrap_reps=args.bootstrap_reps)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=['# Stage-2 executed-pair audit','',f'All {summary["candidate_edits"]} single-edit runs at seed {args.seed} are joined using the existing loss_table.SINGLE condition map and exact (cut, writer, receiver, seed) keys. No agent runs or original decisions are changed.','', '## Coverage','',json.dumps(summary,indent=2),'',
           '## What the checks establish','',
           'The executed handoff export is read from each run-side .txt, keeping internal Markdown separators. Both snapshots are compared with the current base/edit source and the recorded ablation metadata. Prefix messages, policy, canonical task hash, runtime-rules hash, recorded model/configuration fields and latest-customer source are compared. D judgments are linked only when the exact reviewed text pair matches BOTH exported snapshots.', '',
           'The saved task and read-only prefix describe intended initialization; no frozen base-database hash is available. Model arguments, execution budget, weights revision and code revision were not preserved in run metadata. Recorded-pair checks passing therefore does not mean the entire configuration or database identity has been independently verified. Current YAML is not evidence of historical settings. The exported handoff is not an API request dump.', '',
           'Generator code ablate_facts.build constructs each edit from the original note/structured object independently. A declared target and source match verify the planned manipulation, not semantic single-group removal. D collateral/residual/marker flags remain necessary. A target can also survive through a resolved item ID or latest customer message; a failed literal match is NOT evidence of absence.', '',
           '## Outcome eligibility','',
           'The 69 human-reviewed E runs use full context, not the corresponding note/struct comparator. They are not used to approve these baselines. F outcomes are linked only by exact run path and remain provisional trace assessments. Unknown or failed comparator outcomes cannot support success-loss claims. provisional_success_pair_candidate additionally requires both F endpoints known, a successful unablated comparator, a clean sampled D judgment with exact executed-text match, and all recorded pair checks. It is NOT a human-validated cohort.', '',
           'Two clean sampled D edits also have assessed edited outcomes: F0030/D0118 and F0104/D0014. Focused inspection of their exact unablated comparators finds existing defects: the first invents delivery of a return label on a credit-card statement (38), while the second invents skateboard variants/prices before looking at a catalog (14). Both also have original-versus-revised specification conflicts. Those omissions cannot be claimed to turn a substantively correct baseline into a failure. Additional comparator issue notes are recorded in paired_metrics.csv without overwriting E/F judgments.', '',
           '## Resource contrasts','',
           'Delta = edited minus unablated. Positive execution-token/read/tool/time deltas mean added cost; positive handoff_words_saved means a shorter handoff. Handoff TOKEN savings were not logged and remain unknown; words are never relabeled as tokens. Execution token deltas are held unknown for incomplete saved usage or unsaved empty-response retries. Wall time is noisy under shared GPU serving.', '',
           'resource_summary.csv reports measured resource contrasts for pairs passing recorded checks, separately for U, F, placebo and repair conditions. This table includes unreviewed edits and edits with known D flaws; it describes executed CONDITION LABELS, not a semantically clean single-fact cohort. The F/U labels also remain subject to the A annotation audit and are not independent proof of recoverability. Resource reductions may result from earlier failure or termination rather than improved efficiency. Intervals reuse analyze.boot_ci with 2000 task-cluster resamples by default, clustering all writers/receivers/cutoffs of the same domain/task together. They describe this available execution cohort; they do not validate outcomes, compare U/F composition as randomized groups, or establish aggregate causal success effects. The customer remains live: resource deltas include potentially different post-handoff conversations, not just backend retrieval.','',
           '| Condition | Pairs passing recorded checks | Median handoff words saved | Median execution-token delta (n measured) | Mean read-call delta [95% task-cluster CI] |','|---|---:|---:|---:|---:|']
    def value(c,m):return next(r['median'] for r in aggregates if r['condition']==c and r['metric']==m)
    for c in BASES:
        usage=next(r for r in aggregates if r['condition']==c and r['metric']=='delta_execution_tokens')
        reads=next(r for r in aggregates if r['condition']==c and r['metric']=='delta_read_calls')
        interval=(f'{reads["mean"]:+.2f} [{reads["ci95_low"]:+.2f}, {reads["ci95_high"]:+.2f}]' if all(number(reads[k]) is not None for k in ('mean','ci95_low','ci95_high')) else 'unknown')
        lines.append(f'| {c} | {sum(r["condition"]==c and r["recorded_pair_checks_pass"] for r in output)} | {value(c,"handoff_words_saved")} | {value(c,"delta_execution_tokens")} ({usage["n"]}) | {interval} |')
    lines+=['','## Reproduction','', 'python -m handoff.paired_audit --root . --seed 311 --bootstrap-reps 2000', '', 'python -m unittest discover -s tests -p test_paired_audit.py', '', 'Standard library only; no GPU/model/API calls. CSVs retain exact run/source links, unknown measurements, D/F eligibility and checker diagnostics. input_hashes.json fingerprints every consumed source; regenerate this audit after upstream source changes.','']
    (out/'README.md').write_text('\n'.join(lines))
    (out/'input_hashes.json').write_text(json.dumps(fingerprints,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
