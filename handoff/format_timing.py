"""Matched format and timing analysis of existing seed-311 cross-sample results.

python -m handoff.format_timing --root .
No experiments, original scores or human judgments are modified.
"""
import argparse
import hashlib
import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path

from handoff.analyze import boot_ci
from handoff.baseline_validity import rows, write_csv
from handoff.cross_table import MODELS, SHORT
from handoff.presentation_figures import metric, num, unique_index

STAGES=('early','mid','pre_commit')
CONTRASTS=(('mid','early'),('pre_commit','early'),('pre_commit','mid'))
CONFIG=('agent_b_llm','user_model','judge_model','grace_enabled','stop_check_enabled','prompt_version','writer_model')
METRICS=('checker','tokens','reads','questions','repeated_lookups','tool_calls','seconds')
FIELDS=dict(reads='b_reads',questions='b_questions',repeated_lookups='redundant_reads',tool_calls='b_tool_calls')


def value(row,key):
    if key=='checker':
        v=num(row.get('reward'));return v if v in (0,1) else None
    if key in ('tokens','seconds'):return metric(row,key)
    return num(row.get(FIELDS[key]))


def source_key(row):
    suffix='__'+row['cut_policy']
    if row['cut_policy'] not in STAGES or not row['cut_id'].endswith(suffix):raise ValueError('Unrecognized cut identity')
    return (row['cut_id'][:-len(suffix)],row['agent_a'],row['agent_b'])


def config_mismatches(a,b):
    return [k for k in CONFIG if a.get(k) not in ('',None) and b.get(k) not in ('',None) and a[k]!=b[k]]


def prepare(records):
    idx=unique_index(records);pairs=[];excluded=[]
    keys=sorted({(cut,a,b) for cut,a,b,c in idx if c in ('note','struct')})
    for key in keys:
        base=idx.get((*key,'note'));structured=idx.get((*key,'struct'))
        reason=None
        if base is None or structured is None:reason='missing_free_form' if base is None else 'missing_structured'
        elif any(value(r,'checker') is None for r in (base,structured)):reason='nonbinary_or_unknown_checker'
        elif config_mismatches(base,structured):reason='recorded_configuration_mismatch'
        elif base['cut_policy']!=structured['cut_policy'] or num(base.get('n_prefix_messages'))!=num(structured.get('n_prefix_messages')):reason='prefix_or_stage_mismatch'
        if reason:
            excluded.append(dict(cut_id=key[0],agent_a=key[1],agent_b=key[2],reason=reason));continue
        source_key(base)
        pairs.append(dict(note=base,struct=structured,full=idx.get((*key,'full'))))
    return pairs,excluded


def complete_groups(pairs,require_full=False):
    grouped=defaultdict(dict)
    for pair in pairs:
        r=pair['note'];key=source_key(r);stage=r['cut_policy']
        if stage in grouped[key]:raise ValueError('Duplicate timing stage in one source/receiver group')
        grouped[key][stage]=pair
    accepted=[];excluded=[]
    for key,stages in grouped.items():
        reason=None
        if not all(s in stages for s in STAGES):reason='incomplete_three_stage_format_coverage'
        else:
            lengths=[num(stages[s]['note'].get('n_prefix_messages')) for s in STAGES]
            if any(v is None for v in lengths) or not lengths[0]<lengths[1]<lengths[2]:reason='nonincreasing_or_missing_prefix_lengths'
            else:
                reference=stages['early']['note']
                if any(config_mismatches(reference,stages[s][c]) for s in STAGES for c in ('note','struct')):reason='configuration_changes_across_stages'
        if reason is None and require_full:
            for s in STAGES:
                full=stages[s]['full']
                if full is None or value(full,'checker') is None:reason='missing_or_unknown_full_history_control';break
                if config_mismatches(stages[s]['note'],full):reason='full_history_configuration_mismatch';break
                if num(full.get('n_prefix_messages'))!=num(stages[s]['note'].get('n_prefix_messages')):reason='full_history_prefix_length_mismatch';break
        if reason:excluded.append(dict(source_conversation=key[0],agent_a=key[1],agent_b=key[2],reason=reason))
        else:accepted.append(stages)
    return accepted,excluded


def format_gap(group,stage,key='checker'):
    a,b=value(group[stage]['note'],key),value(group[stage]['struct'],key)
    return b-a if a is not None and b is not None else None


def interaction(group,later,earlier,key='checker',reference='note',condition='struct'):
    vals=[value(group[s][c],key) for s,c in ((later,condition),(later,reference),(earlier,condition),(earlier,reference))]
    if any(v is None for v in vals):return None
    return (vals[0]-vals[1])-(vals[2]-vals[3])


def cluster(group):
    r=group['early']['note'];return (r['domain'],r['task_id'])


def summarize(pairs,reps):
    if not pairs:return dict(n=0,tasks=0,mean='unknown',ci_low='unknown',ci_high='unknown')
    if any(not math.isfinite(v) for _,v in pairs):raise ValueError('Nonfinite paired measurement')
    tasks=len({k for k,v in pairs})
    if tasks>=2:mean,lo,hi=boot_ci(pairs,reps=reps)
    else:mean=sum(v for _,v in pairs)/len(pairs);lo=hi='unknown'
    return dict(n=len(pairs),tasks=tasks,mean=mean,ci_low=lo,ci_high=hi)


def save_csv(path,records):
    if records:write_csv(path,records)
    else:write_csv(path,[],fields=['reason'])


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));ap.add_argument('--bootstrap-reps',type=int,default=2000)
    args=ap.parse_args();root=args.root.resolve();reps=args.bootstrap_reps
    if reps<1:ap.error('bootstrap-reps must be positive')
    out=root/'reports/stage2/format_timing';out.mkdir(parents=True,exist_ok=True);hashes={}
    def table(name):
        data=(root/name).read_bytes();hashes[name]=hashlib.sha256(data).hexdigest();return rows(root/name)
    cutset={r['cut_id'] for r in table('data/samples/cross.csv')}
    records=[r for r in table('data/resume/scored.csv') if r['cut_id'] in cutset and r.get('local')!='True' and (r.get('repeat_seed') or r['seed'])=='311' and r['condition'] in ('full','note','struct')]
    pairs,pair_excluded=prepare(records);complete,complete_excluded=complete_groups(pairs);controlled,control_excluded=complete_groups(pairs,True)
    def pair_records(group,cohort):
        result=[]
        for p in group:
            a,b=p['note'],p['struct'];r=dict(cohort=cohort,cut_id=a['cut_id'],source_conversation=source_key(a)[0],domain=a['domain'],task_id=a['task_id'],agent_a=a['agent_a'],agent_b=a['agent_b'],stage=a['cut_policy'],seed='311',prefix_messages=a.get('n_prefix_messages'),free_form_run=a['run_file'],structured_run=b['run_file'],full_history_run=p['full']['run_file'] if p['full'] is not None else 'missing')
            for key in METRICS:
                av,bv=value(a,key),value(b,key)
                r['free_form_'+key]=av if av is not None else 'unknown';r['structured_'+key]=bv if bv is not None else 'unknown';r['delta_'+key]=bv-av if av is not None and bv is not None else 'unknown'
            result.append(r)
        return result
    observations=pair_records(pairs,'all_available_format_pairs');save_csv(out/'matched_format_pairs.csv',observations);save_csv(out/'excluded_format_pairs.csv',pair_excluded)
    summaries=[]
    for receiver in ['ALL',*MODELS]:
        selected=[p for p in pairs if receiver=='ALL' or p['note']['agent_b']==receiver]
        for key in METRICS:
            vals=[(p,value(p['note'],key),value(p['struct'],key)) for p in selected];vals=[(p,a,b) for p,a,b in vals if a is not None and b is not None];scale=100 if key=='checker' else 1
            result=summarize([((p['note']['domain'],p['note']['task_id']),(b-a)*scale) for p,a,b in vals],reps)
            summaries.append(dict(receiver=receiver,metric=key,unit='percentage_points' if key=='checker' else key,**result,
                free_form_mean=sum(a*scale for p,a,b in vals)/len(vals) if vals else 'unknown',structured_mean=sum(b*scale for p,a,b in vals)/len(vals) if vals else 'unknown',
                available_pairs=len(selected),excluded_missing_metric=len(selected)-len(vals),reference='free_form_handoff',direction='structured_minus_free_form'))
    save_csv(out/'direct_format_summary.csv',summaries);print('Direct format contrasts complete',flush=True)
    stage=[]
    for receiver in ['ALL',*MODELS]:
        for s in STAGES:
            group=[p for p in pairs if p['note']['cut_policy']==s and (receiver=='ALL' or p['note']['agent_b']==receiver)]
            result=summarize([((p['note']['domain'],p['note']['task_id']),100*(value(p['struct'],'checker')-value(p['note'],'checker'))) for p in group],reps)
            stage.append(dict(cohort='available_by_stage_not_constant_conversations',receiver=receiver,stage=s,**result))
    save_csv(out/'available_stage_summary.csv',stage)
    balanced=[];interactions=[]
    for receiver in ['ALL',*MODELS]:
        groups=[g for g in complete if receiver=='ALL' or g['early']['note']['agent_b']==receiver]
        for s in STAGES:
            result=summarize([(cluster(g),100*format_gap(g,s)) for g in groups],reps)
            balanced.append(dict(receiver=receiver,stage=s,**result,
                free_form_rate=100*sum(value(g[s]['note'],'checker') for g in groups)/len(groups) if groups else 'unknown',
                structured_rate=100*sum(value(g[s]['struct'],'checker') for g in groups)/len(groups) if groups else 'unknown'))
        for later,earlier in CONTRASTS:
            result=summarize([(cluster(g),100*interaction(g,later,earlier)) for g in groups],reps)
            interactions.append(dict(receiver=receiver,contrast=later+'_minus_'+earlier,**result,definition='(structured-free_form)_later - (structured-free_form)_earlier'))
    save_csv(out/'complete_format_by_stage.csv',balanced);save_csv(out/'format_timing_interactions.csv',interactions)
    save_csv(out/'excluded_timing_groups.csv',complete_excluded);save_csv(out/'excluded_controlled_groups.csv',control_excluded)
    save_csv(out/'complete_timing_pairs.csv',pair_records([g[s] for g in complete for s in STAGES],'complete_three_stage_formats'))
    print('Complete-cohort timing interactions complete',flush=True)
    full_summary=[];within=[];full_interactions=[]
    for s in STAGES:
        for condition in ('full','note','struct'):
            v=[(cluster(g),100*value(g[s][condition],'checker')) for g in controlled]
            res=summarize(v,reps);full_summary.append(dict(stage=s,condition=condition,endpoint='checker_rate_percent',**res))
        for c in ('note','struct'):
            res=summarize([(cluster(g),100*(value(g[s][c],'checker')-value(g[s]['full'],'checker'))) for g in controlled],reps)
            full_summary.append(dict(stage=s,condition=c,endpoint='difference_vs_same_stage_full_pp',**res))
    for later,earlier in CONTRASTS:
        for c in ('full','note','struct'):
            res=summarize([(cluster(g),100*(value(g[later][c],'checker')-value(g[earlier][c],'checker'))) for g in controlled],reps)
            within.append(dict(condition=c,contrast=later+'_minus_'+earlier,**res))
        for c in ('note','struct'):
            res=summarize([(cluster(g),100*interaction(g,later,earlier,reference='full',condition=c)) for g in controlled],reps)
            full_interactions.append(dict(condition=c,contrast=later+'_minus_'+earlier,**res,definition='(written-full)_later - (written-full)_earlier'))
    save_csv(out/'full_controlled_timing.csv',full_summary);save_csv(out/'within_conversation_timing.csv',within);save_csv(out/'full_controlled_interactions.csv',full_interactions)
    save_csv(out/'controlled_timing_pairs.csv',pair_records([g[s] for g in controlled for s in STAGES],'complete_three_stage_with_full_controls'))
    print('Full-history timing controls complete',flush=True)
    summary=dict(seed=311,bootstrap_reps=reps,cluster='domain/task_id',estimand='run_weighted_available_sample_mean',
        all_format_pairs=len(pairs),all_format_tasks=len({(p['note']['domain'],p['note']['task_id']) for p in pairs}),all_format_by_stage=dict(Counter(p['note']['cut_policy'] for p in pairs)),
        excluded_format_pairs=len(pair_excluded),excluded_format_reasons=dict(Counter(r['reason'] for r in pair_excluded)),
        complete_conversation_receiver_groups=len(complete),complete_source_conversations=len({source_key(g['early']['note'])[0] for g in complete}),complete_tasks=len({cluster(g) for g in complete}),
        full_controlled_groups=len(controlled),full_controlled_tasks=len({cluster(g) for g in controlled}),
        complete_receiver_counts=dict(Counter(g['early']['note']['agent_b'] for g in complete)),
        all_pair_domains=dict(Counter(p['note']['domain'] for p in pairs)),complete_group_domains=dict(Counter(g['early']['note']['domain'] for g in complete)),
        missing_config_fields=dict(Counter(k for p in pairs for k in CONFIG if not p['note'].get(k) or not p['struct'].get(k))),
        human_validated=False,historical_configuration_fully_verified=False,initial_db_hash_verified=False,multiple_comparison_correction=False)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    render(out,summaries,balanced,interactions,full_summary)
    def estimate(r,unit=''):
        return f"{r['mean']:+.2f}{unit} [{r['ci_low']:+.2f}, {r['ci_high']:+.2f}]" if isinstance(r['mean'],(int,float)) and isinstance(r['ci_low'],(int,float)) else 'unknown'
    overall={r['metric']:r for r in summaries if r['receiver']=='ALL'}
    lines=['# Structured versus free-form handoffs and timing','',
        'Existing seed-311 cross-sample executions only. This is a new offline matched analysis, not new LLM experiments or human adjudication. Original scores, traces, annotations and review decisions are unchanged. Every outcome below is the automatic checker endpoint.','',
        '## Direct format comparison','',
        f"{len(pairs)} exact free-form/structured pairs across {summary['all_format_tasks']} domain/task clusters; all attempts retained, with no conditioning on B success. Stage coverage: {summary['all_format_by_stage']}. {len(pair_excluded)} format units are excluded: {summary['excluded_format_reasons']}. Positive checker differences favor structured handoffs; negative resource differences mean structured uses less.",'',
        '| Metric | Measured pairs / tasks | Free-form mean | Structured mean | Structured − free-form [95% task-cluster CI] |','|---|---:|---:|---:|---|']
    for key in METRICS:
        r=overall[key];lines.append(f"| {key} | {r['n']} / {r['tasks']} | {r['free_form_mean']:,.2f} | {r['structured_mean']:,.2f} | {estimate(r)} |")
    lines += ['', 'Checker rates are percentages and differences percentage points; token/count/second metrics use their native units. Each resource contrast retains only pairs with both measurements; missing token usage and known unsaved empty-output resamples are not treated as zero. Token totals concern recorded execution calls, excluding handoff writing and intake.','',
        '![Direct format comparison](10_direct_format.png)','',
        'Figure: mean paired structured-minus-free-form checker and execution-token changes, with 95% task-clustered percentile bootstrap intervals. Receiver subgroups have different available compositions; this is not an experimentally isolated receiver or writer-quality effect.','',
        '## Timing interaction on the same conversations','',
        f"The primary timing cohort has {len(complete)} conversation–receiver groups from {summary['complete_source_conversations']} source conversations and {summary['complete_tasks']} tasks. Every group contains distinct early, mid and pre-commit cuts, with both handoff formats and strictly increasing saved prefix lengths. The same groups appear at every stage; missing or collapsed cut aliases are not duplicated to manufacture three stages. This complete-case cohort may favor longer conversations and is not the whole cross sample.",'',
        '| Stage | Groups / tasks | Free-form checker % | Structured checker % | Format advantage [95% CI], pp |','|---|---:|---:|---:|---|']
    for r in balanced:
        if r['receiver']=='ALL':lines.append(f"| {r['stage']} | {r['n']} / {r['tasks']} | {r['free_form_rate']:.2f} | {r['structured_rate']:.2f} | {estimate(r)} |")
    lines += ['',
        'We test timing dependence directly using a within-group difference of differences: (structured − free-form) at the later stage minus that gap at the earlier stage. A positive value means structure gains relative to free-form later. Comparing whether separate stage-specific intervals include zero is not an interaction test.','',
        '| Stage contrast | Format × timing interaction [95% CI], pp |','|---|---|']
    for r in interactions:
        if r['receiver']=='ALL':lines.append(f"| {r['contrast']} | {estimate(r)} |")
    lines += ['', '![Format by timing](11_format_timing.png)','',
        'Receiver-specific stage estimates and interaction contrasts are in complete_format_by_stage.csv and format_timing_interactions.csv. These and the three pooled timing contrasts are exploratory percentile intervals, with no multiplicity correction, equivalence margin, or omnibus interaction test. An interval including zero is uncertainty, not proof of equal effects.','',
        '## Full-history controls and task progress','',
        f"{len(controlled)} groups / {summary['full_controlled_tasks']} tasks also have full-history B at all three stages. This constant nine-execution cohort (three conditions × three stages) is used for all full-control comparisons. Full-history is a reference condition, not a human-validated upper bound; source conversations remain selected for original A success.",'',
        '| Stage | Full-history checker % | Free-form checker % | Structured checker % | Free-form − full [95% CI], pp | Structured − full [95% CI], pp |','|---|---:|---:|---:|---|---|']
    for s in STAGES:
        rates={r['condition']:r for r in full_summary if r['stage']==s and r['endpoint']=='checker_rate_percent'};gaps={r['condition']:r for r in full_summary if r['stage']==s and r['endpoint']=='difference_vs_same_stage_full_pp'}
        lines.append(f"| {s} | {rates['full']['mean']:.2f} | {rates['note']['mean']:.2f} | {rates['struct']['mean']:.2f} | {estimate(gaps['note'])} | {estimate(gaps['struct'])} |")
    lines += ['', '![Timing with full-history controls](12_full_history_timing.png)','',
        'within_conversation_timing.csv shows later-minus-earlier changes within each condition. full_controlled_interactions.csv shows whether each written-minus-full gap changes with stage; this helps distinguish changes shared by all continuations from changes specific to the written-handoff conditions. It is still an observational contrast over naturally changing context, not a randomized causal effect of handoff timing.','',
        '## Interpretation and limits','',
        'Use the direct paired format contrast for RQ2 and the complete-cohort interaction for RQ3. Available-by-stage results are a sensitivity table only, because their conversation compositions differ. Do not promote the strongest receiver/stage cell to the primary conclusion after inspecting it.','',
        'Early/mid/pre-commit are positions among write-free eligible boundaries in the original conversation, not elapsed-time bins or all phases of task execution. All cuts precede the original agent’s first write/terminal action; longer prefixes can contain more resolved choices, customer authorization and tool facts. Later execution has less work left, so reduced remaining tokens or higher pass rates do not alone mean timing improved handoff quality.','',
        'Structured and free-form notes were written separately and can contain different information and lengths. The comparison measures a format/content package, not pure formatting. Live customers can restore omitted intent or change requests after the cut. Checker passes do not establish authorization or substantive success; use the existing human/trace audits separately. No original A-failure continuations are added here.','',
        'Recorded model/user/judge identifiers, grace/stop settings, prompt version and writer are checked for known mismatches within pairs and complete groups. Missing values remain unknown; historical weights, full decoding arguments, immutable initial DB hashes and serving revisions are not independently verified. The source scored table is used rather than rerunning or replaying the environment.','',
        f"Intervals reuse handoff.analyze.boot_ci: {reps} percentile bootstrap resamples of domain/task clusters, with all writers, receivers and cuts of a task resampled together. Means are run-weighted, not task-equal or benchmark-population estimates. Multiple receiver/stage/metric contrasts are exploratory; no corrected significance or equivalence claim is made.",'',
        '## Files and reproduction','',
        '- matched_format_pairs.csv: exact source run paths and paired metric deltas; excluded_format_pairs.csv: excluded matches.',
        '- direct_format_summary.csv: overall and receiver contrasts; available_stage_summary.csv: unmatched-across-stage sensitivity.',
        '- complete_timing_pairs.csv and complete_format_by_stage.csv: constant-stage population; format_timing_interactions.csv: direct differences of gaps.',
        '- controlled_timing_pairs.csv, full_controlled_timing.csv, within_conversation_timing.csv and full_controlled_interactions.csv: full-history controls.',
        '- summary.json: coverage and limitations; manifest.json: source/code/output fingerprints.',
        '- Figures 10–12: PNG, PDF and SVG exports, without embedded titles/subtitles/footer commentary. Axis and legend labels remain.','',
        '```bash',
        'MPLCONFIGDIR=/tmp/agent-handoff-format-timing-mpl /fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python -m handoff.format_timing --root .',
        'python -m unittest discover -s tests -p test_format_timing.py',
        '```','']
    late=next(r for r in balanced if r['receiver']=='ALL' and r['stage']=='pre_commit')
    full_early=next(r for r in full_summary if r['stage']=='early' and r['condition']=='full' and r['endpoint']=='checker_rate_percent')
    full_late=next(r for r in full_summary if r['stage']=='pre_commit' and r['condition']=='full' and r['endpoint']=='checker_rate_percent')
    takeaways=['## Main findings','',
        f"- **RQ2: no demonstrated checker-pass advantage for structure.** Structured minus free-form is {estimate(overall['checker'])} percentage points on {len(pairs)} pairs. This interval does not establish equivalence or absence of a meaningful performance difference.",
        f"- **Structured handoffs use fewer recorded execution resources on average.** Token difference {estimate(overall['tokens'])}; read-call difference {estimate(overall['reads'])}. Smaller resource totals can partly reflect different outcomes or earlier termination, so this is not automatically a quality-preserving efficiency improvement.",
        f"- **Pre-commit has an exploratory free-form advantage.** In the constant {len(complete)}-group cohort, free-form passes {late['free_form_rate']:.2f}% versus {late['structured_rate']:.2f}% for structured; the format gap is {estimate(late)} pp. However, all three pooled timing-interaction intervals include zero or touch zero. These results do not clearly establish that the format effect changes with timing.",
        f"- **Task progress matters for interpreting RQ3.** Full-history checker passes rise from {full_early['mean']:.2f}% early to {full_late['mean']:.2f}% at pre-commit on the same {len(controlled)} controlled groups. Higher late-stage performance is therefore not specific to written handoffs; it does not by itself show which information must survive at each stage.",
        f"- **Complete-case coverage differs from the broad cohort.** Complete timing groups by domain: {summary['complete_group_domains']}. The timing conclusions primarily concern airline/retail continuations and should not be generalized to all domains.",'']
    lines=lines[:4]+takeaways+lines[4:]
    lines += ['## Figure downloads','',
        '| Figure | PNG | PDF | SVG |','|---|---|---|---|',
        '| Direct format | [PNG](10_direct_format.png) | [PDF](10_direct_format.pdf) | [SVG](10_direct_format.svg) |',
        '| Format × timing | [PNG](11_format_timing.png) | [PDF](11_format_timing.pdf) | [SVG](11_format_timing.svg) |',
        '| Full-history timing controls | [PNG](12_full_history_timing.png) | [PDF](12_full_history_timing.pdf) | [SVG](12_full_history_timing.svg) |','']
    (out/'README.md').write_text('\n'.join(lines))
    for name in ['handoff/format_timing.py','handoff/analyze.py','handoff/presentation_figures.py']:
        hashes[name]=hashlib.sha256((root/name).read_bytes()).hexdigest()
    (out/'manifest.json').write_text(json.dumps(dict(inputs=hashes,bootstrap_reps=reps,outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.name!='manifest.json'}),indent=2)+'\n')
    print(json.dumps(dict(coverage=summary,direct_overall=overall,pooled_interactions=[r for r in interactions if r['receiver']=='ALL']),indent=2))


def render(out,direct,balanced,interactions,full):
    os.environ.setdefault('MPLCONFIGDIR','/tmp/agent-handoff-format-timing-mpl')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    plt.rcParams.update({'font.size':17,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none','pdf.fonttype':42})
    def save(fig,name):
        for ext in ('png','pdf','svg'):fig.savefig(out/(name+'.'+ext),dpi=180,facecolor='white')
        plt.close(fig)
    def interval(ax,x,r,scale=1):
        if isinstance(r['ci_low'],(int,float)):
            ax.vlines(x,r['ci_low']/scale,r['ci_high']/scale,color='#252525',lw=2,zorder=5);ax.hlines([r['ci_low']/scale,r['ci_high']/scale],x-.06,x+.06,color='#252525',lw=2,zorder=5)
    def grid(ax):ax.axhline(0,color='#777777',lw=1);ax.grid(axis='y',alpha=.15,zorder=0)
    models=[*MODELS,'ALL'];stagenames=['Early','Mid','Pre-commit']
    fig,axes=plt.subplots(1,2,figsize=(16,9));fig.subplots_adjust(left=.09,right=.98,bottom=.20,top=.94,wspace=.30)
    for ax,key,label,scale in zip(axes,('checker','tokens'),('Structured − free-form\nchecker-pass change (pp)','Structured − free-form\nexecution-token change (thousands)'),(1,1000)):
        rs=[next(r for r in direct if r['receiver']==m and r['metric']==key) for m in models]
        for x,r in enumerate(rs):ax.bar(x,r['mean']/scale,color='#287d75' if x<4 else '#3b6b99',width=.55,zorder=3);interval(ax,x,r,scale)
        ax.set_xticks(range(5),[(SHORT.get(m,'All receivers'))+f"\n(n={r['n']})" for m,r in zip(models,rs)],rotation=20,ha='right',fontsize=11);ax.set_ylabel(label,fontsize=15);grid(ax);ax.margins(y=.18)
    save(fig,'10_direct_format')
    fig,axes=plt.subplots(1,2,figsize=(16,9));fig.subplots_adjust(left=.09,right=.98,bottom=.18,top=.94,wspace=.30)
    for x,s in enumerate(STAGES):
        r=next(r for r in balanced if r['receiver']=='ALL' and r['stage']==s);axes[0].bar(x,r['mean'],color='#287d75',width=.55,zorder=3);interval(axes[0],x,r)
    axes[0].set_xticks(range(3),stagenames);axes[0].set_ylabel('Structured − free-form\nchecker-pass change (pp)',fontsize=15)
    rs=[r for r in interactions if r['receiver']=='ALL']
    for x,r in enumerate(rs):axes[1].bar(x,r['mean'],color='#3b6b99',width=.55,zorder=3);interval(axes[1],x,r)
    axes[1].set_xticks(range(3),['Mid − early','Pre-commit\n− early','Pre-commit\n− mid'],fontsize=13);axes[1].set_ylabel('Change in structured-format advantage\nacross stages (pp)',fontsize=15)
    for ax in axes:grid(ax);ax.margins(y=.18)
    save(fig,'11_format_timing')
    fig,axes=plt.subplots(1,2,figsize=(16,9));fig.subplots_adjust(left=.08,right=.98,bottom=.17,top=.87,wspace=.28)
    colors={'full':'#9a9fa7','note':'#287d75','struct':'#3b6b99'};labels={'full':'Full history','note':'Free-form handoff','struct':'Structured handoff'}
    for x,s in enumerate(STAGES):
        for c,offset in [('full',-.25),('note',0),('struct',.25)]:
            r=next(r for r in full if r['stage']==s and r['condition']==c and r['endpoint']=='checker_rate_percent');axes[0].bar(x+offset,r['mean'],width=.23,color=colors[c],zorder=3)
        for c,offset in [('note',-.16),('struct',.16)]:
            r=next(r for r in full if r['stage']==s and r['condition']==c and r['endpoint']=='difference_vs_same_stage_full_pp');axes[1].bar(x+offset,r['mean'],width=.28,color=colors[c],zorder=3);interval(axes[1],x+offset,r)
    axes[0].set_ylabel('Automatic checker pass rate (%)');axes[0].set_ylim(0,100);axes[1].set_ylabel('Written − same-stage full-history\nchecker-pass change (pp)',fontsize=15)
    for ax in axes:ax.set_xticks(range(3),stagenames);grid(ax)
    fig.legend(handles=[Patch(facecolor=colors[c],label=labels[c]) for c in ('full','note','struct')],loc='upper center',bbox_to_anchor=(.53,.99),ncol=3,frameon=False,fontsize=15)
    save(fig,'12_full_history_timing')


if __name__=='__main__':main()
