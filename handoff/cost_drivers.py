"""Deeper descriptive execution-cost accounting on exact matched format pairs.

python -m handoff.cost_drivers --root .
No original results or judgments are changed. No agent experiments are run.
"""
import argparse
import hashlib
import json
import math
import os
import random
from collections import defaultdict
from pathlib import Path

from handoff.baseline_validity import rows, write_csv
from handoff.cross_table import MODELS, SHORT
from handoff.format_timing import summarize
from handoff.presentation_figures import metric, num

OUTCOMES=('both_pass','free_pass_struct_fail','free_fail_struct_pass','both_fail')


def outcome_group(a,b):
    values=(num(a),num(b))
    if any(v not in (0,1) for v in values):return None
    return {(1,1):OUTCOMES[0],(1,0):OUTCOMES[1],(0,1):OUTCOMES[2],(0,0):OUTCOMES[3]}[values]


def build_observation(pair,scored):
    a,b=scored[pair['free_form_run']],scored[pair['structured_run']]
    if metric(a,'tokens') is None or metric(b,'tokens') is None:return None
    values={}
    for prefix,r in [('free',a),('structured',b)]:
        for key,field in [('prompt','b_prompt_tokens'),('completion','b_completion_tokens'),('reads','b_reads'),('repeated','redundant_reads'),('seconds','wall_s')]:
            v=num(r.get(field))
            if v is None or v<0:return None
            values[prefix+'_'+key]=v
        if values[prefix+'_repeated']>values[prefix+'_reads']:raise ValueError('Repeated read count exceeds total read count')
        values[prefix+'_other_reads']=values[prefix+'_reads']-values[prefix+'_repeated']
        values[prefix+'_tokens']=values[prefix+'_prompt']+values[prefix+'_completion']
    if abs((values['structured_tokens']-values['free_tokens'])-float(pair['delta_tokens']))>1e-6:raise ValueError('Recorded pair token delta changed')
    group=outcome_group(pair['free_form_checker'],pair['structured_checker'])
    if group is None:return None
    return dict(cut_id=pair['cut_id'],domain=pair['domain'],task_id=pair['task_id'],agent_a=pair['agent_a'],agent_b=pair['agent_b'],stage=pair['stage'],
        free_form_run=pair['free_form_run'],structured_run=pair['structured_run'],checker_group=group,**values)


def relative_saving(records,key,reps):
    """Ratio of pooled means; jointly bootstrap task-level numerator/denominator."""
    by=defaultdict(lambda:[0.,0.])
    for r in records:
        a,b=r['free_'+key],r['structured_'+key]
        if a<0 or b<0 or not math.isfinite(a+b):raise ValueError('Invalid resource measurement')
        v=by[(r['domain'],r['task_id'])];v[0]+=a-b;v[1]+=a
    numerator=sum(v[0] for v in by.values());denominator=sum(v[1] for v in by.values())
    mean=100*numerator/denominator if denominator>0 else 'unknown'
    lo=hi='unknown'
    if len(by)>1 and denominator>0:
        rng=random.Random(0);values=list(by.values());boot=[]
        for _ in range(reps):
            n=d=0.
            for _ in values:
                v=values[rng.randrange(len(values))];n+=v[0];d+=v[1]
            if d>0:boot.append(100*n/d)
        if len(boot)!=reps:raise ValueError('Zero reference denominator in bootstrap draw')
        boot.sort();lo=boot[int(.025*reps)];hi=boot[int(.975*reps)-1]
    return dict(n=len(records),tasks=len(by),mean=mean,ci_low=lo,ci_high=hi)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));ap.add_argument('--bootstrap-reps',type=int,default=2000);args=ap.parse_args();root=args.root.resolve();reps=args.bootstrap_reps
    if reps<1:ap.error('bootstrap-reps must be positive')
    out=root/'reports/stage2/cost_drivers';out.mkdir(parents=True,exist_ok=True);hashes={}
    def table(name):
        data=(root/name).read_bytes();hashes[name]=hashlib.sha256(data).hexdigest();return rows(root/name)
    original=table('reports/stage2/format_timing/matched_format_pairs.csv');scored_rows=table('data/resume/scored.csv');scored={r['run_file']:r for r in scored_rows}
    if len(scored)!=len(scored_rows):raise ValueError('Duplicate scored run path')
    observations=[];excluded=[]
    for pair in original:
        if pair['delta_tokens']=='unknown':excluded.append(dict(cut_id=pair['cut_id'],agent_b=pair['agent_b'],reason='missing_or_unsaved_resample_token_usage'));continue
        r=build_observation(pair,scored)
        if r is None:excluded.append(dict(cut_id=pair['cut_id'],agent_b=pair['agent_b'],reason='incomplete_common_cost_accounting'));continue
        observations.append(r)
    write_csv(out/'paired_accounting.csv',observations)
    write_csv(out/'excluded_pairs.csv',excluded,fields=['cut_id','agent_b','reason'])
    def absolute(group,key):
        stat=summarize([((r['domain'],r['task_id']),r['free_'+key]-r['structured_'+key]) for r in group],reps)
        return dict(metric=key,**stat,free_mean=sum(r['free_'+key] for r in group)/len(group),structured_mean=sum(r['structured_'+key] for r in group)/len(group))
    accounting=[absolute(observations,k) for k in ('prompt','completion','tokens','reads','repeated','other_reads','seconds')]
    conditional=[dict(checker_group=g,**absolute([r for r in observations if r['checker_group']==g],'tokens')) for g in OUTCOMES]
    relative=[dict(receiver=m,metric=k,**relative_saving([r for r in observations if r['agent_b']==m],k,reps)) for m in MODELS for k in ('tokens','seconds')]
    write_csv(out/'accounting_summary.csv',accounting);write_csv(out/'outcome_conditioned_tokens.csv',conditional);write_csv(out/'relative_resource_savings.csv',relative)
    a={r['metric']:r for r in accounting};prompt_share=100*a['prompt']['mean']/a['tokens']['mean'];repeat_share=100*a['repeated']['mean']/a['reads']['mean']
    summary=dict(matched_pairs=len(original),common_cost_pairs=len(observations),excluded_pairs=len(excluded),tasks=len({(r['domain'],r['task_id']) for r in observations}),
        mean_total_tokens_saved=a['tokens']['mean'],prompt_share_of_net_token_saving_percent=prompt_share,repeated_lookup_share_of_net_read_reduction_percent=repeat_share,
        positive_saving_means='free_form_minus_structured',outcome_subgroups='descriptive_post_outcome_strata_not_causal_controls',bootstrap_reps=reps)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    render(out,accounting,conditional,relative)
    def ci(r):return f"{r['mean']:+,.2f} [{r['ci_low']:+,.2f}, {r['ci_high']:+,.2f}]" if isinstance(r['ci_low'],(int,float)) else 'unknown'
    lines=['# What drives execution time and token differences?','',
        f"Deeper descriptive accounting on {len(observations)} exact structured/free-form pairs across {summary['tasks']} tasks, seed 311. The same common cohort is used throughout all four panels; {len(excluded)} of the original {len(original)} pairs lack usable common token accounting. No LLM experiments, original labels or human decisions were changed.",'',
        '![Execution-cost drivers](13_execution_cost_drivers.png)','',
        'The figure deliberately has no embedded title, subtitle or bottom commentary. Every saving is free-form minus structured: positive means structured uses less. Whiskers are 95% task-clustered percentile bootstrap intervals, not individual-run ranges.','',
        '## Findings','',
        f"- **Prompt tokens account for {prompt_share:.1f}% of the net mean token reduction.** Prompt saving {ci(a['prompt'])}; completion saving {ci(a['completion'])}; total saving {ci(a['tokens'])}. This is additive accounting of recorded API usage, not a causal attribution to retrieval. Prompt totals include context, policy, tool definitions/results and repeated history across calls.",
        f"- **The pattern persists in the both-checker-pass subset.** {next(r['n'] for r in conditional if r['checker_group']=='both_pass')} pairs have token savings {ci(next(r for r in conditional if r['checker_group']=='both_pass'))}. This is an outcome-selected descriptive subset, not proof of equal substantive quality or a causal efficiency benefit.",
        f"- **Repeated A lookups account for {repeat_share:.1f}% of the net mean read-call reduction.** Repeated saving {ci(a['repeated'])}; other read-call saving {ci(a['other_reads'])}; total read saving {ci(a['reads'])}. A repeat means the same tool and serialized arguments appeared in A's prefix. These are recorded read/non-write attempts; success, necessary recovery and correct use are not established by a matching call.",
        '- **Lower token use and lower wall time are different outcomes.** The receiver panel compares relative reductions on the same measured pairs within each receiver, with jointly resampled reference denominators. Wall time is noisy under concurrent serving and depends on receiver/serving behavior. An interval crossing zero is uncertainty, not evidence of no difference. No token price or monetary cost is inferred.','',
        '## Full outcome-stratum accounting','',
        '| Free-form / structured checker outcomes | Pairs / tasks | Mean token saving [95% task-cluster CI] |','|---|---:|---|']
    names=dict(both_pass='Pass / pass',free_pass_struct_fail='Pass / fail',free_fail_struct_pass='Fail / pass',both_fail='Fail / fail')
    for r in conditional:lines.append(f"| {names[r['checker_group']]} | {r['n']} / {r['tasks']} | {ci(r)} |")
    lines += ['',
        'Showing all four groups prevents presenting early termination or a new checker failure as an unqualified efficiency gain. Conditioning on outcomes is post-treatment selection: the both-pass subset cannot establish a causal quality-preserving improvement, and checker passes are not human-confirmed substantive successes.','',
        '## Receiver-relative savings','',
        '| Receiver | Metric | Pairs / tasks | Reduction in pooled mean resource (%) [95% CI] |','|---|---|---:|---|']
    for r in relative:lines.append(f"| {r['receiver']} | {r['metric']} | {r['n']} / {r['tasks']} | {ci(r)} |")
    lines += ['',
        'Relative saving is 100 × (sum free-form − sum structured) / sum free-form within the receiver, not a mean of per-run ratios. The bootstrap jointly resamples task-level numerator and denominator, keeping model/writer/cut copies of a task together. Values can differ from earlier summaries using all 1,255 wall/read pairs because this figure fixes the common cohort at 1,224 token-usable pairs.','',
        '## Reproduction and limitations','',
        'All absolute intervals reuse handoff.analyze.boot_ci via format_timing.summarize; relative intervals use the same domain/task percentile-resampling principle. There are 2,000 resamples, with no multiple-comparison correction; findings are exploratory. Means are run-weighted, and source conversations were selected for original A success. Formats contain separately written content, so this is not a pure formatting intervention. No historical model/configuration or initial-DB equivalence is newly certified.','',
        'Recorded execution usage excludes intake, handoff generation, scheduler waiting and model startup. Cached-token pricing, actual monetary cost, peak memory and GPU-hours were not measured. Known unsaved resample usage is excluded; the scored table is not an independently complete per-call accounting of every historical request.','',
        '[PNG](13_execution_cost_drivers.png) · [PDF](13_execution_cost_drivers.pdf) · [SVG](13_execution_cost_drivers.svg). Data: paired_accounting.csv (exact run paths), accounting_summary.csv, outcome_conditioned_tokens.csv, relative_resource_savings.csv and excluded_pairs.csv.','',
        '```bash',
        'MPLCONFIGDIR=/tmp/agent-handoff-cost-drivers-mpl /fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python -m handoff.cost_drivers --root .',
        'python -m unittest discover -s tests -p test_cost_drivers.py',
        '```','']
    (out/'README.md').write_text('\n'.join(lines))
    for name in ['handoff/cost_drivers.py','handoff/format_timing.py','handoff/analyze.py','handoff/presentation_figures.py','handoff/score.py']:
        hashes[name]=hashlib.sha256((root/name).read_bytes()).hexdigest()
    (out/'manifest.json').write_text(json.dumps(dict(inputs=hashes,outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.name!='manifest.json'}),indent=2)+'\n')
    print(json.dumps(dict(summary=summary,accounting=accounting,conditional=conditional,relative=relative),indent=2))


def render(out,accounting,conditional,relative):
    os.environ.setdefault('MPLCONFIGDIR','/tmp/agent-handoff-cost-drivers-mpl')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    plt.rcParams.update({'font.size':14,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none','pdf.fonttype':42})
    fig=plt.figure(figsize=(16,9));a={r['metric']:r for r in accounting}
    ax=fig.add_axes([.15,.61,.29,.32])
    for y,key in enumerate(('prompt','completion','tokens')):
        r=a[key];color='#287d75' if key!='completion' else '#4479ac';ax.barh(y,r['mean']/1000,height=.52,color=color,zorder=3)
        ax.hlines(y,r['ci_low']/1000,r['ci_high']/1000,color='#222222',lw=1.5,zorder=4);ax.vlines([r['ci_low']/1000,r['ci_high']/1000],y-.06,y+.06,color='#222222',lw=1.5,zorder=4)
        ax.annotate(f"{r['mean']:+,.0f}",(r['mean']/1000,y),xytext=(0,13),textcoords='offset points',ha='center',fontsize=12)
    ax.set_yticks(range(3),['Prompt tokens','Completion tokens','Total tokens']);ax.invert_yaxis();ax.set_xlabel('Mean token savings (thousands)',fontsize=12);ax.axvline(0,color='#888888',lw=.8);ax.margins(x=.15);ax.grid(axis='x',alpha=.15)
    ax=fig.add_axes([.68,.61,.29,.32]);labels=['Both checker pass','Free-form passes;\nstructured fails','Free-form fails;\nstructured passes','Both checker fail']
    for y,(r,color) in enumerate(zip(conditional,['#287d75','#c0634d','#4479ac','#a4a8b0'])):
        ax.barh(y,r['mean']/1000,height=.55,color=color,zorder=3);ax.hlines(y,r['ci_low']/1000,r['ci_high']/1000,color='#222222',lw=1.4,zorder=4)
        ax.vlines([r['ci_low']/1000,r['ci_high']/1000],y-.06,y+.06,color='#222222',lw=1.4,zorder=4)
    ax.set_yticks(range(4),[label+f"\n(n={r['n']})" for label,r in zip(labels,conditional)],fontsize=10);ax.invert_yaxis();ax.set_xlabel('Mean token savings (thousands)',fontsize=12);ax.axvline(0,color='#888888',lw=.8);ax.grid(axis='x',alpha=.15)
    ax=fig.add_axes([.15,.14,.29,.29]);colors=['#4479ac','#77aaa4']
    for x,prefix in enumerate(('free','structured')):
        repeat=a['repeated'][prefix+'_mean'];other=a['other_reads'][prefix+'_mean'];total=repeat+other
        ax.bar(x,repeat,color=colors[0],width=.50,zorder=3);ax.bar(x,other,bottom=repeat,color=colors[1],width=.50,zorder=3)
        ax.text(x,repeat/2,f'{repeat:.2f}',ha='center',va='center',color='white',fontsize=12);ax.text(x,total+.08,f'{total:.2f}',ha='center',fontsize=13,weight='bold')
    ax.set_xticks([0,1],['Free-form\nhandoff','Structured\nhandoff']);ax.set_ylabel('Read calls per execution',fontsize=12);ax.set_ylim(0,4.2);ax.grid(axis='y',alpha=.15,zorder=0)
    ax.legend(handles=[Patch(facecolor=colors[0],label='Repeat of an A lookup'),Patch(facecolor=colors[1],label='Other read calls')],loc='upper left',bbox_to_anchor=(-.03,1.32),ncol=1,frameon=False,fontsize=11)
    ax=fig.add_axes([.68,.14,.29,.29]);colors={'tokens':'#287d75','seconds':'#4479ac'}
    for x,m in enumerate(MODELS):
        for key,offset in [('tokens',-.18),('seconds',.18)]:
            r=next(r for r in relative if r['receiver']==m and r['metric']==key);xx=x+offset;ax.bar(xx,r['mean'],width=.30,color=colors[key],zorder=3)
            if isinstance(r['ci_low'],(int,float)):
                ax.vlines(xx,r['ci_low'],r['ci_high'],color='#222222',lw=1.3,zorder=4);ax.hlines([r['ci_low'],r['ci_high']],xx-.05,xx+.05,color='#222222',lw=1.3,zorder=4)
    short={'qwen3.5-122b-a10b':'Qwen3.5','qwen3.6-27b':'Qwen3.6','glm-4.7-flash':'GLM-Flash','gpt-oss-20b':'gpt-oss-20B'}
    ax.set_xticks(range(4),[short[m] for m in MODELS],rotation=15,ha='right',fontsize=10);ax.set_ylabel('Relative resource reduction (%)',fontsize=12);ax.axhline(0,color='#888888',lw=.8);ax.grid(axis='y',alpha=.15,zorder=0)
    ax.legend(handles=[Patch(facecolor=colors[k],label=l) for k,l in [('tokens','Tokens'),('seconds','Wall time')]],loc='upper left',bbox_to_anchor=(-.03,1.22),ncol=2,frameon=False,fontsize=11)
    for ext in ('png','pdf','svg'):fig.savefig(out/('13_execution_cost_drivers.'+ext),dpi=180,facecolor='white')
    plt.close(fig)


if __name__=='__main__':main()
