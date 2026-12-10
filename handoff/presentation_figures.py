"""Presentation figures from exact seed-311 cross-sample matches. No model calls."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
from handoff.analyze import boot_ci
from handoff.cross_table import MODELS, SHORT


def num(x):
    try:v=float(x)
    except (ValueError,TypeError):return None
    return v if math.isfinite(v) else None


def unique_index(records):
    idx={}
    for r in records:
        key=(r['cut_id'],r['agent_a'],r['agent_b'],r['condition'])
        if key in idx:raise ValueError('Duplicate execution identity: '+str(key))
        idx[key]=r
    return idx


def common_groups(idx,receiver=None):
    keys={(cut,a,b) for cut,a,b,c in idx if receiver is None or b==receiver}
    result=[]
    for key in sorted(keys):
        if all((*key,c) in idx and num(idx[(*key,c)]['reward']) is not None for c in ('full','note','struct')):
            result.append({c:idx[(*key,c)] for c in ('full','note','struct')})
    return result


def metric(r,name):
    if name=='tokens':
        p,c=num(r.get('b_prompt_tokens')),num(r.get('b_completion_tokens'))
        # Preserve missing usage; discard runs known to omit resample cost.
        if p is None or c is None or num(r.get('b_empty_resamples')) not in (None,0):return None
        return p+c
    return num(r.get('wall_s'))


def paired_resource_observations(idx):
    """Same complete triple cohort per metric; do not trim distribution tails."""
    distributions=[]
    for model in MODELS:
        groups=common_groups(idx,model)
        for met in ('tokens','seconds'):
            valid=[g for g in groups if all(metric(g[c],met) is not None for c in ('full','note','struct'))]
            for g in valid:
                for c in ('note','struct'):
                    distributions.append(dict(receiver=model,metric=met,condition=c,delta=metric(g[c],met)-metric(g['full'],met),
                        cut_id=g[c]['cut_id'],task_id=g[c]['task_id'],domain=g[c]['domain'],
                        run_file=g[c]['run_file'],baseline_run_file=g['full']['run_file']))
    return distributions


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));root=ap.parse_args().root.resolve()
    out=root/'reports/stage2/presentation';out.mkdir(parents=True,exist_ok=True);hashes={}
    def table(name):
        p=root/name;data=p.read_bytes();hashes[name]=hashlib.sha256(data).hexdigest();return list(csv.DictReader(data.decode().splitlines()))
    cuts={r['cut_id'] for r in table('data/samples/cross.csv')}
    allrows=table('data/resume/scored.csv');data=[r for r in allrows if r['cut_id'] in cuts and r.get('local')!='True' and (r.get('repeat_seed') or r['seed'])=='311' and r['condition'] in ('full','note','struct')]
    idx=unique_index(data);plot=[]
    def summarize(kind,model,condition,pairs,**extra):
        mean,lo,hi=boot_ci(pairs,reps=2000)
        row=dict(figure=kind,receiver=model,condition=condition,n=len(pairs),tasks=len({k for k,v in pairs}),mean=mean,ci_low=lo,ci_high=hi,**extra);plot.append(row);return row
    s1=[];s2=[];s4=[]
    for model in MODELS:
        full=[r for r in data if r['agent_a']==r['agent_b']==model and r['condition']=='full' and num(r['reward']) is not None and num(r['source_reward']) is not None]
        if not full:raise ValueError('Missing same-model full-history group')
        pairs=[((r['domain'],r['task_id']),float(r['reward'])-float(r['source_reward'])) for r in full]
        s1.append(summarize('1_full_history',model,'full_minus_A',pairs,A_rate=sum(float(r['source_reward']) for r in full)/len(full),B_rate=sum(float(r['reward']) for r in full)/len(full)))
        groups=common_groups(idx,model)
        for c in ('note','struct'):
            pair=[((g[c]['domain'],g[c]['task_id']),float(g[c]['reward'])-float(g['full']['reward'])) for g in groups]
            s2.append(summarize('2_written_handoff',model,c,pair,full_rate=sum(float(g['full']['reward']) for g in groups)/len(groups),condition_rate=sum(float(g[c]['reward']) for g in groups)/len(groups)))
        for m in ('tokens','seconds'):
            valid=[g for g in groups if all(metric(g[c],m) is not None for c in ('full','note','struct'))]
            for c in ('note','struct'):
                pair=[((g[c]['domain'],g[c]['task_id']),metric(g[c],m)-metric(g['full'],m)) for g in valid]
                s4.append(summarize('4_'+m,model,c,pair,excluded_missing_or_resample=len(groups)-len(valid)))
    # Source writer groups differ in intake; select identical note+struct cuts for
    # all four receivers WITHIN each source row. No missing cell is filled as 0.
    s3=[]
    for a in MODELS:
        common={cut for cut,aa,b,c in idx if aa==a}
        common={cut for cut in common if all((cut,a,b,c) in idx and num(idx[(cut,a,b,c)]['reward']) is not None for b in MODELS for c in ('note','struct'))}
        for c in ('note','struct'):
            for b in MODELS:
                group=[idx[(cut,a,b,c)] for cut in sorted(common)]
                row=dict(figure='3_cross_model',source=a,receiver=b,condition=c,n=len(group),tasks=len({(r['domain'],r['task_id']) for r in group}),mean=sum(float(r['reward']) for r in group)/len(group) if group else None)
                s3.append(row);plot.append(row)
    loss=table('reports/stage2/loss.csv')
    resource=table('reports/stage2/paired_audit/resource_summary.csv')
    reviewed=table('reports/stage2/paired_outcomes/u_multireceiver_assessments.csv')
    distributions=paired_resource_observations(idx)
    os.environ.setdefault('MPLCONFIGDIR','/tmp/agent-handoff-presentation-mpl')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.patches import Patch
    plt.rcParams.update({'font.size':18,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none','pdf.fonttype':42})
    colors={'note':'#287d75','struct':'#3b6b99'}
    labels={'note':'Free-form handoff','struct':'Structured handoff'}
    def save(fig,name):
        for ext in ('png','pdf','svg'):fig.savefig(out/(name+'.'+ext),dpi=180,facecolor='white')
        plt.close(fig)
    def legend(ax,where='upper right'):
        ax.legend(handles=[Patch(facecolor=colors[c],label=labels[c]) for c in ('note','struct')],loc=where,frameon=False,fontsize=15)
    def interval(ax,x,lo,hi,color='#252525',width=.055):
        ax.vlines(x,lo,hi,color=color,lw=2,zorder=5)
        ax.hlines([lo,hi],x-width,x+width,color=color,lw=2,zorder=5)
    def grid(ax):ax.axhline(0,color='#777777',lw=1);ax.grid(axis='y',alpha=.15,zorder=0)

    # 1: selected A success is documented in the external caption; show B only.
    fig,ax=plt.subplots(figsize=(16,9));fig.subplots_adjust(left=.10,right=.96,top=.95,bottom=.17)
    for x,r in enumerate(s1):
        value=100*r['B_rate'];ax.bar(x,value,width=.55,color=colors['note'],zorder=3)
        ax.text(x,value+2,f"{value:.0f}%",ha='center',va='bottom',weight='bold',size=27)
    ax.set_xticks(range(4),[SHORT[r['receiver']]+f"\n(n={r['n']})" for r in s1]);ax.set_ylim(0,102);ax.set_yticks([0,20,40,60,80,100]);ax.set_ylabel('Full-history B checker pass rate (%)');ax.grid(axis='y',alpha=.15,zorder=0)
    save(fig,'01_full_history')

    # 2: paired mean changes, standard capped 95% bootstrap intervals.
    fig,ax=plt.subplots(figsize=(16,9));fig.subplots_adjust(left=.10,right=.97,top=.91,bottom=.18)
    for x,m in enumerate(MODELS):
        for c,offset in [('note',-.18),('struct',.18)]:
            r=next(r for r in s2 if r['receiver']==m and r['condition']==c)
            ax.bar(x+offset,100*r['mean'],width=.31,color=colors[c],zorder=3)
            interval(ax,x+offset,100*r['ci_low'],100*r['ci_high'])
    ax.set_xticks(range(4),[SHORT[m]+f"\n(n={next(r['n'] for r in s2 if r['receiver']==m)})" for m in MODELS]);ax.set_ylabel('Checker pass-rate change vs full history (pp)');grid(ax)
    ax.margins(y=.22);legend(ax);save(fig,'02_written_handoff')

    # 3: format names are axis labels, not headings.
    fig=plt.figure(figsize=(16,9))
    for j,c in enumerate(('note','struct')):
        ax=fig.add_axes([.19+j*.37,.22,.30,.72]);values=np.array([[next(r['mean'] for r in s3 if r['source']==a and r['receiver']==b and r['condition']==c) for b in MODELS] for a in MODELS],dtype=float)
        im=ax.imshow(values*100,vmin=0,vmax=100,cmap='YlGnBu',aspect='auto')
        for y,a in enumerate(MODELS):
            for x,b in enumerate(MODELS):
                r=next(r for r in s3 if r['source']==a and r['receiver']==b and r['condition']==c)
                ax.text(x,y,f"{100*r['mean']:.0f}%\nn={r['n']}",ha='center',va='center',size=16,color='white' if r['mean']>.55 else '#222222')
        ax.set_xticks(range(4),[SHORT[m] for m in MODELS],rotation=25,ha='right',fontsize=12)
        ax.set_yticks(range(4),[SHORT[m] for m in MODELS] if j==0 else ['']*4)
        ax.set_xlabel(labels[c]+'\nReceiver B',labelpad=12)
        if j==0:ax.set_ylabel('Source agent A + intake',labelpad=10)
    ca=fig.add_axes([.90,.22,.015,.72]);fig.colorbar(im,cax=ca,label='Checker pass (%)');save(fig,'03_cross_model')

    # 4: actual run distributions, not confidence intervals for a mean.
    fig,axes=plt.subplots(1,2,figsize=(16,9));fig.subplots_adjust(left=.08,right=.98,top=.88,bottom=.20,wspace=.24)
    for ax,(met,label,scale) in zip(axes,[('tokens','Execution-token change (thousands)',1000),('seconds','Wall-clock change (seconds)',1)]):
        for x,m in enumerate(MODELS):
            for c,offset in [('note',-.18),('struct',.18)]:
                values=[r['delta']/scale for r in distributions if r['receiver']==m and r['condition']==c and r['metric']==met]
                box=ax.boxplot([values],positions=[x+offset],widths=.29,patch_artist=True,showfliers=False,whis=(5,95),manage_ticks=False,
                    medianprops=dict(color='black',lw=2.2),whiskerprops=dict(color=colors[c],lw=1.6),capprops=dict(color=colors[c],lw=1.6))
                box['boxes'][0].set(facecolor=colors[c],edgecolor=colors[c],alpha=.75)
        ns=[sum(r['receiver']==m and r['condition']=='note' and r['metric']==met for r in distributions) for m in MODELS]
        ax.set_xticks(range(4),[SHORT[m]+f"\n(n={n})" for m,n in zip(MODELS,ns)],rotation=20,ha='right',fontsize=12)
        ax.set_ylabel(label,fontsize=15);grid(ax)
    fig.legend(handles=[Patch(facecolor=colors[c],label=labels[c]) for c in ('note','struct')],loc='upper center',bbox_to_anchor=(.53,.99),ncol=2,frameon=False,fontsize=17)
    save(fig,'04_time_cost')

    # 5: individual information-group removal families, automatic condition effects.
    # Checker intervals come from saved loss summaries; reads use audited resources.
    removal=[('U','Customer-only fact'),('F','Database-labeled fact'),('placebo','Placebo edit')]
    ablation_data=[]
    fig,axes=plt.subplots(1,2,figsize=(16,9));fig.subplots_adjust(left=.09,right=.97,top=.85,bottom=.20,wspace=.28)
    for ax,(met,ylabel) in zip(axes,[('passed','Automatic checker\npass-rate change (pp)'),('delta_read_calls','Additional read-tool calls per execution')]):
        for x,(suffix,label) in enumerate(removal):
            for c,offset in [('note',-.18),('struct',.18)]:
                condition=c+'-'+suffix
                if met=='passed':
                    source=next(r for r in loss if r['receiver']=='all' and r['block']=='Single-fact edits' and r['ablation']==condition and r['metric']=='passed')
                    mean,lo,hi=[float(source[k]) for k in ('diff','ci95_low','ci95_high')];n=source['n_pairs'];origin='reports/stage2/loss.csv'
                else:
                    source=next(r for r in resource if r['condition']==condition and r['metric']==met)
                    mean,lo,hi=[float(source[k]) for k in ('mean','ci95_low','ci95_high')];n=source['n'];origin='reports/stage2/paired_audit/resource_summary.csv'
                ax.bar(x+offset,mean,width=.31,color=colors[c],zorder=3);interval(ax,x+offset,lo,hi)
                ablation_data.append(dict(figure='08_individual_ablation_intervals',condition=condition,metric=met,mean=mean,ci_low=lo,ci_high=hi,n=n,source=origin))
        ax.set_xticks(range(3),[label for _,label in removal],fontsize=13);ax.set_ylabel(ylabel,fontsize=15);grid(ax);ax.margins(y=.23)
    fig.legend(handles=[Patch(facecolor=colors[c],label=labels[c]) for c in ('note','struct')],loc='upper center',bbox_to_anchor=(.53,.98),ncol=2,frameon=False,fontsize=17)
    save(fig,'08_individual_ablation_intervals')

    # 6: section deletions have different cohorts; never imply matched cross-section contrasts.
    sections=[('struct-C','Customer statements'),('struct-T','Tool-verified facts'),('struct-P','Commitments / confirmations')]
    fig,axes=plt.subplots(1,2,figsize=(16,9));fig.subplots_adjust(left=.09,right=.97,top=.94,bottom=.24,wspace=.28)
    for ax,(met,ylabel) in zip(axes,[('passed','Automatic checker\npass-rate change (pp)'),('repeated lookups','Additional repeated lookups\nper execution')]):
        for x,(condition,label) in enumerate(sections):
            r=next(r for r in loss if r['receiver']=='all' and r['block']=='Section removal' and r['ablation']==condition and r['metric']==met)
            mean,lo,hi=[float(r[k]) for k in ('diff','ci95_low','ci95_high')]
            ax.bar(x,mean,width=.55,color=['#287d75','#3b6b99','#9c7a36'][x],zorder=3);interval(ax,x,lo,hi)
            ablation_data.append(dict(figure='09_section_ablation_intervals',condition=condition,metric=met,mean=mean,ci_low=lo,ci_high=hi,n=r['n_pairs'],source='reports/stage2/loss.csv'))
        ax.set_xticks(range(3),[label.replace('Customer statements','Customer\nstatements').replace('Tool-verified facts','Tool-verified\nfacts').replace('Commitments / confirmations','Commitments /\nconfirmations')+f"\n(n={next(r['n_pairs'] for r in loss if r['receiver']=='all' and r['block']=='Section removal' and r['ablation']==c and r['metric']=='passed')})" for c,label in sections],rotation=0,ha='center',fontsize=12)
        ax.set_ylabel(ylabel,fontsize=15);grid(ax);ax.margins(y=.23)
    save(fig,'09_section_ablation_intervals')

    from handoff.ablation_views import render_ablation_views
    paired=table('reports/stage2/paired_audit/paired_metrics.csv')
    transitions,heatmap,case_data=render_ablation_views(out,paired,loss,reviewed,save)

    def output_csv(name,records):
        fields=list(dict.fromkeys(k for r in records for k in r))
        with (out/name).open('w') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(records)
    output_csv('figure_data.csv',plot);output_csv('resource_distribution.csv',distributions)
    output_csv('ablation_figure_data.csv',ablation_data);output_csv('individual_case_data.csv',case_data)
    names=['01_full_history','02_written_handoff','03_cross_model','04_time_cost','05_individual_ablations','06_section_ablations','07_individual_case_studies','08_individual_ablation_intervals','09_section_ablation_intervals']
    lines=['# Presentation figures','',
        'Nine title-free 16:9 figures (seven primary views plus two interval-chart backups). Titles, subtitles and bottom commentary are outside the artwork, ready for the slide text or speaker notes. Axis/legend/table labels remain. PNG previews and PDF/SVG vector exports are included. No experiments or original judgments were modified.','',
        '## Reading the uncertainty and distributions','',
        '- Figures 2, 8 and 9: bar = mean paired change; black capped whisker = 95% percentile bootstrap interval, clustered by domain/task (2,000 resamples). These are uncertainty intervals for the mean, not individual-run ranges. The original horizontal lines through dots were the same kind of confidence intervals; they did not connect models or conditions.',
        '- Figure 5: four automatic checker transitions on matched unablated → ablated runs. Counts and percentages include both starting successes and starting failures; repair/addition conditions are excluded. Unknown/nonbinary checker values would be excluded from the plotted denominator and retained explicitly in the data. Displayed percentages are rounded; exact counts and percentages are in ablation_transition_data.csv. This is not an estimate of omission-caused true failure.',
        '- Figure 6: mean paired checker/read changes by section and receiver; hatching means the 95% task-cluster interval includes zero. Unhatched cells have intervals excluding zero, without correction for multiple comparisons. Exact intervals/counts are in section_heatmap_data.csv. Colors encode signed change, not universally better/worse: extra reads can be appropriate recovery.',
        '- Figure 4: actual per-run paired token/time differences. Black line = median; box = 25th–75th percentiles; whiskers = 5th–95th percentiles. Outlying tail observations are omitted from the graphic, not from resource_distribution.csv. These boxes/whiskers are NOT confidence intervals. They describe the observed distribution, with correlated task/model copies; no independence or inferential claim is made.',
        '- Legend labels: Free-form handoff (`note`) and Structured handoff (`struct`). These are different content/format packages, not a pure formatting intervention.','',
        '## Populations and cautions for speaker notes','',
        '1. Full-history B: only B bars remain; A is 100% by selection in this matched cross sample. The chart is NOT overall A/B success on all original cases. Counts are 100/100/100/18 by model; original A-failure continuations are unavailable. Three hundred eighteen B runs span 106 task clusters in total.','',
        '2. Written versus full: exact seed-311 full/note/struct triple matches from the cross sample, with all B attempts retained. No conditioning on full B passing. Confidence intervals crossing zero do not establish equivalence. Automatic checker outcomes are not all human-validated. Per-model n and tasks are in figure_data.csv.','',
        '3. Cross model: identical cuts across all four receivers AND both written conditions within each source row. Different source rows have different conversations; do not describe this as a pure writer-quality effect. Actual independently rewritten shared-prefix crosswrite executions were not available.','',
        '4. Time/cost: same triple-match population with metric-specific complete recorded values; token runs with known unsaved resample cost are excluded. Recorded API token totals exclude handoff-writing/intake cost and are not dollar cost. Wall time is sensitive to serving load. Negative Δ means less than full history. Medians can differ in sign from mean effects shown in earlier figures; both can be true for skewed distributions.','',
        '5. Individual removals: original single-information-group U/F/placebo condition labels, pooled across writers/receivers. Primary figure 5 uses the audited exact paired_metrics.csv checker transitions; backup figure 8 uses loss.csv checker intervals and resource_summary.csv read intervals. Sample sizes differ by condition (589/504 U, 273/146 F, 591/886 placebo for free-form/structured). The audit found semantic edit/label flaws; this is an all-attempt descriptive condition comparison, not a human-validated clean-fact causal effect. F labels are not verified recovery paths. Placebo changes are important controls. Do not claim U-versus-F significance from separate intervals. Repair/addition runs are not mixed into removal bars.','',
        '6. Section removals: primary figure 6 uses per-receiver loss.csv summaries; backup figure 9 shows pooled intervals. Each heatmap cell is its own paired section-versus-structured cohort. Customer statements (struct-C), tool-verified facts (struct-T), and commitments/confirmations (struct-P), each against its own matched full structured handoff. Cohorts are unequal (1,255 / 1,133 / 609). The next-step section is not removed in these conditions; related information can remain there or in the separately supplied latest customer message. These are automatic diagnostics without semantic verification of every section deletion. The three section cohorts are not matched to one another.','',
        '7. Individual cases: before → omission → after cards, Qwen3.6 receiver only, three purposive trace examples from the 39-pair audit. D0056 succeeds after the live customer restores gift intent; D0065 executes the corrected date but violates consent; D0009 already fails in the full comparator and has an unclear edited outcome. Do NOT interpret D0009 as an omission-induced failure. Full/edited trace paths and message references are retained in individual_case_data.csv. “Success” means the provisional substantive outcome, not physical fulfillment. A customer lookup is not proof of recovered intent.','',
        'Global limitations: selected success-source data, live customer continuations, one primary seed, no fully frozen historical model/decoding configuration or immutable initial DB hashes. Counts are matched runs, not independent tasks. Keep model comparisons and pooled condition comparisons distinct; all reference traces and original review decisions are unchanged.','',
        '## Files','']
    for name in names:lines += [f'### {name}','',f'![{name}]({name}.png)','',f'[PNG]({name}.png) · [PDF]({name}.pdf) · [SVG]({name}.svg)','']
    lines += ['## Reproduction and data','',
        'figure_data.csv preserves the prior mean/CI estimates for slides 1–4. resource_distribution.csv contains every paired observation underlying the new boxplots, including undisplayed tails. ablation_transition_data.csv and ablation_transition_pairs.csv preserve every four-category count and its exact paired source runs; section_heatmap_data.csv preserves all 24 per-receiver estimates and confidence intervals. ablation_figure_data.csv preserves the backup interval-chart estimates, cohort counts and source tables. individual_case_data.csv links all three cases to their original traces and prior assessments.','',
        'Run `MPLCONFIGDIR=/tmp/agent-handoff-presentation-mpl /fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python -m handoff.presentation_figures --root .`. Tests: `python -m unittest discover -s tests -p test_presentation_figures.py`.','']
    (out/'README.md').write_text('\n'.join(lines))
    hashes['handoff/ablation_views.py']=hashlib.sha256((root/'handoff/ablation_views.py').read_bytes()).hexdigest()
    hashes['handoff/presentation_figures.py']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (out/'manifest.json').write_text(json.dumps(dict(inputs=hashes,seed=311,bootstrap_reps=2000,matplotlib=matplotlib.__version__,outputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.name!='manifest.json'}),indent=2))
    print(json.dumps(dict(figures=len(names),distribution_observations=len(distributions),ablation_summary_rows=len(ablation_data),case_studies=len(case_data)),indent=2))


if __name__=='__main__':main()
