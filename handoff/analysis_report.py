"""Build consolidated Stage-2 analysis and publication figures from saved audits.

python -m handoff.analysis_report --root .
Requires matplotlib for rendering; aggregation/tests use only the standard library.
No experiments, original data, or review judgments are modified.
"""
import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
from collections import Counter
from pathlib import Path

from handoff.baseline_validity import rows, write_csv

CONDITIONS=['note-U','struct-U','note-F','struct-F','note-placebo','struct-placebo','note+U']
ENDPOINTS=[('checker_result','Automatic checker'),('goal_reached','Goal completion'),
           ('human_success','Goal + substantive compliance'),('fully_compliant_success','Goal + all compliance')]
TARGETS=['original_target_met','not_executed','original_target_mismatch_with_new_customer_selection']


def state(value):
    if value in ('1','1.0'):return 'yes'
    if value in ('0','0.0'):return 'no'
    if value in ('unknown','pending',''):return 'unclear'
    raise ValueError('Unrecognized outcome: '+str(value))


def baseline_plot_data(records):
    if len({r['item'] for r in records})!=len(records):raise ValueError('Duplicate baseline review item')
    if any(r['review_status']!='reviewed' for r in records):raise ValueError('Pending baseline cannot be treated as reviewed')
    output=[]
    for key,label in ENDPOINTS:
        counts=Counter(state(r[key]) for r in records)
        for status in ('yes','no','unclear'):
            output.append(dict(endpoint=key,label=label,status=status,count=counts[status],denominator=len(records),
                task_clusters=len({(r['domain'],r['task_id']) for r in records}),
                evidence='automatic_checker' if key=='checker_result' else 'single_analyst_human_review'))
    return output


def u_plot_data(records):
    keys=[(r['D_item'],r['agent_b']) for r in records]
    if len(keys)!=len(set(keys)):raise ValueError('Duplicate U pair')
    output=[]
    for receiver in sorted({r['agent_b'] for r in records}):
        group=[r for r in records if r['agent_b']==receiver]
        counts=Counter(r['original_target_interpretation'] for r in group)
        if set(counts)-set(TARGETS):raise ValueError('Unrecognized original-target interpretation')
        eligible=Counter(r['pair_eligibility'] for r in group)
        restated=sum(r['live_customer_behavior']=='live_customer_reelicited' for r in group)
        groups={
            'original_target':{s:counts[s] for s in TARGETS},
            'customer_restatement':{'restated':restated,'not_explicitly_restated':len(group)-restated},
            'pair_eligibility':{'candidate':eligible['provisional_pair_candidate'],
                'failed_comparator':eligible['exclude_failed_comparator'],
                'unclear':sum(v for k,v in eligible.items() if k.startswith('hold_'))}}
        for panel,values in groups.items():
            if sum(values.values())!=len(group):raise ValueError('U categories must partition each panel')
            for status,count in values.items():output.append(dict(receiver=receiver,panel=panel,status=status,count=count,
                denominator=len(group),edit_groups=len({r['D_item'] for r in group}),
                task_clusters=len({(r['domain'],r['task_id']) for r in group}),evidence='provisional_trace_assessment'))
    return output


def resource_plot_data(records):
    output=[];seen=set()
    for r in records:
        if r['condition'] not in CONDITIONS:raise ValueError('Unexpected condition')
        key=(r['condition'],r['metric'])
        if key in seen:raise ValueError('Duplicate resource summary')
        seen.add(key)
        mean,lo,hi=[float(r[k]) for k in ('mean','ci95_low','ci95_high')]
        if not all(math.isfinite(v) for v in (mean,lo,hi)) or not lo<=hi:raise ValueError('Invalid resource interval')
        # Percentile intervals need not contain the observed mean. Render their
        # endpoints directly rather than forcing nonnegative mean-centered errors.
        output.append(dict(r,bootstrap_cluster='domain/task_id',bootstrap_reps=2000,
                           reference='matching_unablated_note_or_struct',measurement='saved_resource_metric'))
    if seen!={(c,m) for c in CONDITIONS for m in ['handoff_words_saved','delta_execution_tokens','delta_read_calls','delta_tool_calls','delta_wall_seconds']}:
        raise ValueError('Incomplete resource metric grid')
    return output


def render(out,baseline,resource,u):
    os.environ.setdefault('MPLCONFIGDIR','/tmp/agent-handoff-analysis-mpl')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'svg.fonttype':'none','pdf.fonttype':42,'savefig.facecolor':'white'})
    def save(fig,name):
        for ext in ('svg','pdf','png'):fig.savefig(out/(name+'.'+ext),dpi=200,bbox_inches='tight')
        plt.close(fig)
    colors={'yes':'#287d75','no':'#bf624c','unclear':'#b7b9bf'}
    fig,ax=plt.subplots(figsize=(10,4.5));labels=[label for _,label in ENDPOINTS]
    for i,(endpoint,_) in enumerate(ENDPOINTS):
        left=0
        for status in ('yes','no','unclear'):
            n=next(r['count'] for r in baseline if r['endpoint']==endpoint and r['status']==status)
            ax.barh(i,n,left=left,color=colors[status],edgecolor='white',height=.65)
            if n:ax.text(left+n/2,i,str(n),ha='center',va='center',color='white' if status!='unclear' else '#202020',weight='bold')
            left+=n
    ax.set_yticks(range(4),labels);ax.invert_yaxis();ax.set_xlim(0,69);ax.set_xlabel('Cases (selected sample; denominator 69 for each endpoint)')
    ax.set_title('Baseline goal completion and compliance are different endpoints',loc='left',pad=15)
    ax.legend(handles=[Patch(color=colors[s],label=label) for s,label in [('yes','Yes'),('no','No'),('unclear','Unclear to say')]],loc='upper center',bbox_to_anchor=(.5,-.18),ncol=3,frameon=False)
    fig.text(.01,.01,'69 cases / 46 tasks. Checker is automatic; other endpoints use Andrew’s single-analyst review. Counts are descriptive.',fontsize=9)
    fig.subplots_adjust(left=.31,bottom=.25,top=.84);save(fig,'baseline_completion_compliance')

    fig,axes=plt.subplots(1,4,figsize=(15,5.8),sharey=True)
    metrics=[('handoff_words_saved','Handoff words saved',1),('delta_execution_tokens','Execution-token Δ (thousands)',1000),
             ('delta_read_calls','Read-tool-call Δ',1),('delta_tool_calls','All-tool-call Δ',1)]
    for ax,(metric,title,scale) in zip(axes,metrics):
        ax.axvline(0,color='#888888',lw=.8,ls='--')
        for y,c in enumerate(CONDITIONS):
            r=next(r for r in resource if r['condition']==c and r['metric']==metric)
            mean,lo,hi=[float(r[k])/scale for k in ('mean','ci95_low','ci95_high')]
            color='#3b6b99' if c.endswith('-F') else ('#287d75' if c.endswith('-U') else '#8b748f')
            ax.hlines(y,lo,hi,color=color,lw=2);ax.plot(mean,y,'o',color=color,ms=5)
            ax.annotate(f"n={r['n']}; tasks={r['task_clusters']}",(1,y),xycoords=('axes fraction','data'),xytext=(-3,9),textcoords='offset points',ha='right',fontsize=7,color='#555555')
        ax.set_xlabel(title);ax.grid(axis='x',alpha=.15);ax.set_ylim(len(CONDITIONS)-.5,-.65)
    axes[0].set_yticks(range(len(CONDITIONS)),CONDITIONS)
    fig.suptitle('Shorter handoffs do not imply lower execution cost',x=.06,ha='left',fontsize=14)
    fig.text(.06,.06,'Means and 95% percentile intervals; 2,000 bootstrap resamples clustered by domain/task. Δ = edited − matching full note/struct.',fontsize=9)
    fig.text(.06,.025,'All matched attempts; edits and outcomes are not all validated. Handoff savings are WORDS, not tokens. Negative savings for note+U mean added words.',fontsize=9)
    fig.subplots_adjust(left=.10,right=.99,bottom=.18,top=.88,wspace=.28);save(fig,'paired_resource_costs')

    panels=[('original_target','Returned state vs original target',[
        (TARGETS[0],'Target met','#287d75'),(TARGETS[1],'Target action not executed','#b7b9bf'),(TARGETS[2],'Mismatch + new customer choice','#be8b36')]),
        ('customer_restatement','Live customer restates omitted intent',[
        ('restated','Restated','#3b6b99'),('not_explicitly_restated','No explicit restatement','#d3d5db')]),
        ('pair_eligibility','Provisional comparison eligibility',[
        ('candidate','Eligible known-outcome pair','#287d75'),('failed_comparator','Failed comparator','#bf624c'),('unclear','Unclear comparator / edited outcome','#b7b9bf')])]
    receivers=sorted({r['receiver'] for r in u});short={'glm-4.7-flash':'GLM-4.7-Flash','gpt-oss-20b':'gpt-oss-20B','qwen3.5-122b-a10b':'Qwen3.5-122B','qwen3.6-27b':'Qwen3.6-27B'}
    fig,axes=plt.subplots(1,3,figsize=(15,5),sharey=True)
    for ax,(panel,title,statuses) in zip(axes,panels):
        for y,receiver in enumerate(receivers):
            left=0
            for status,label,color in statuses:
                r=next(r for r in u if r['receiver']==receiver and r['panel']==panel and r['status']==status);n=r['count']
                ax.barh(y,n,left=left,color=color,edgecolor='white',height=.65)
                if n:ax.text(left+n/2,y,str(n),ha='center',va='center',fontsize=10)
                left+=n
        ax.set_title(title,fontsize=10);ax.set_xlim(0,10);ax.set_xticks([0,2,4,6,8,10]);ax.set_xlabel('Pairs');ax.invert_yaxis()
        ax.legend(handles=[Patch(color=color,label=label) for _,label,color in statuses],loc='upper left',bbox_to_anchor=(-.02,-.16),frameon=False,fontsize=8)
    axes[0].set_yticks(range(len(receivers)),[short[r]+f" (n={next(x['denominator'] for x in u if x['receiver']==r)})" for r in receivers])
    fig.suptitle('U omissions: customer repair, nonexecution and revised choices',x=.04,ha='left',fontsize=14)
    fig.text(.04,.015,'39 provisional pairs / 10 edit groups / 8 tasks. Panels are separate partitions, not successive stages. Restatement can precede nonexecution.',fontsize=9)
    fig.subplots_adjust(left=.15,bottom=.29,top=.82,wspace=.18);save(fig,'u_recovery_outcomes')
    return matplotlib.__version__


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));root=ap.parse_args().root.resolve()
    out=root/'reports/stage2/analysis';out.mkdir(parents=True,exist_ok=True);hashes={}
    def read(name):
        data=(root/name).read_bytes();hashes[name]=hashlib.sha256(data).hexdigest();return data.decode()
    def table(name):read(name);return rows(root/name)
    def js(name):return json.loads(read(name))
    e=table('reports/stage2/checker_audit/reviewed_cases.csv');resources=table('reports/stage2/paired_audit/resource_summary.csv')
    u=table('reports/stage2/paired_outcomes/u_multireceiver_assessments.csv')
    es=js('reports/stage2/checker_audit/summary.json');ps=js('reports/stage2/paired_audit/summary.json');us=js('reports/stage2/paired_outcomes/u_multireceiver_summary.json')
    a=js('reports/stage2/fact_audit/summary.json');d=js('reports/stage2/edit_audit/summary.json');f=js('reports/stage2/outcome_audit/summary.json')
    read('handoff/analysis_report.py')
    bp,rp,up=baseline_plot_data(e),resource_plot_data(resources),u_plot_data(u)
    if len(e)!=es['n_cases'] or len(u)!=us['pairs_assessed']:raise ValueError('Summary/table counts differ')
    for endpoint,_ in ENDPOINTS:
        expected=es['counts'][endpoint]
        if Counter({s:sum(int(v) for k,v in expected.items() if state(k)==s) for s in ('yes','no','unclear')})!=Counter({r['status']:r['count'] for r in bp if r['endpoint']==endpoint}):
            raise ValueError('Baseline endpoint summary mismatch')
    if sum(int(r['n']) for r in resources if r['metric']=='handoff_words_saved')!=ps['matched_pairs']:raise ValueError('Pair denominator mismatch')
    write_csv(out/'baseline_plot_data.csv',bp);write_csv(out/'resource_plot_data.csv',rp);write_csv(out/'u_plot_data.csv',up)
    mpl_version=render(out,bp,rp,up)
    try:revision=subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,text=True,timeout=5,check=True).stdout.strip()
    except (OSError,subprocess.SubprocessError):revision='unknown'
    lines=['# Consolidated Stage-2 analysis','',
        'Prepared December 7, 2026. This report consolidates existing audits and saved runs; no experiments were rerun and no original judgments were changed. Figures are available as PDF/SVG for the paper and PNG for previews. All numbers below concern Stage 2, not the archived 15-scenario / 695-ablation midterm pilot.','',
        'The strongest results are evaluation validity and observed resource contrasts. Goal completion alone overstates compliant success in the reviewed baseline sample. Recoverable-fact-labeled removals are associated with extra reads in the available paired runs, but semantic labels and successful task completion are not established for the entire cohort. In the inspected U subset, live customers often restate omitted intent; these observations do not establish omission-induced silent failures.','',
        '## Coverage and evidence levels','',
        '| Analysis | Denominator | Evidence and limits |','|---|---:|---|',
        f"| E: baseline review | {es['n_cases']} cases / {es['n_tasks']} tasks | Andrew’s single-analyst reviewed decisions; selected stratified sample; full-context executions, not automatic validation of note/struct controls |",
        f"| A: fact audit | {a['n_items']} facts / {a['n_tasks']} tasks | Provisional semantic audit; {a['n_flagged']} flagged; {a['recovery_paths_replayed']} recovery paths replayed |",
        f"| D: edit audit | {d['n']} edit groups | {d['eligibility']['candidate']} proposed candidates, {d['eligibility']['exclude_pending_remediation']} excluded, {d['eligibility']['hold_unknown']} held; provisional semantic judgments |",
        f"| F: outcome audit | {f['n']} runs / {f['n_tasks']} tasks | Purposive sample including 60 automatically silent-flagged runs; not a population success/silent-failure estimate |",
        f"| Executed resource pairs | {ps['matched_pairs']} matched / {ps['candidate_edits']} candidate edits | {ps['excluded_pairs']} lack an exact unique comparator; {ps['complete_saved_usage_pairs']} complete saved token-usage pairs |",
        f"| Diagnostic U outcome pairs | {us['pairs_assessed']} pairs / {us['edit_groups']} groups / {us['task_clusters']} tasks | Provisional trace judgments across four receivers; {us['provisional_pairs']} eligible pairs / {us['provisional_pair_task_clusters']} task clusters |",'',
        'These samples overlap and have different selection rules. Do not sum their counts, treat receiver copies as independent tasks, or pool them with the older airline pilot. E human review, A/D/F provisional trace audits, matched backend evidence and automatic diagnostics are different evidence levels.','',
        '## Baseline completion and compliance','',
        '![Baseline completion and compliance](baseline_completion_compliance.png)','',
        'Figure 1. Every bar has the same 69-case denominator (46 tasks). Counts include all unclear outcomes. “Goal + substantive compliance” respects customer constraints, authorization, identity, payment and factual/policy correctness. “Goal + all compliance” additionally includes procedural tool/message rules. Only the checker bar is an automatic verdict. No confidence intervals or population rates are inferred from this selected single-analyst review sample.','',
        '| Endpoint | Yes | No | Unclear | Yes / all 69 |','|---|---:|---:|---:|---:|']
    for key,label in ENDPOINTS:
        count={r['status']:r['count'] for r in bp if r['endpoint']==key}
        lines.append(f"| {label} | {count['yes']} | {count['no']} | {count['unclear']} | {100*count['yes']/len(e):.1f}% |")
    lines += ['',
        'The 41 goal completions and 27 substantive successes answer different questions; the 15 fully compliant successes apply a stricter procedural endpoint. Unknowns remain in the denominator. These are descriptive sample fractions, not benchmark-wide success rates.','',
        '| Human endpoint | Comparable cases | Checker passes / review fails | Checker fails / review passes | Unclear review |','|---|---:|---:|---:|---:|']
    for r in es['comparisons']:lines.append(f"| {dict(ENDPOINTS)[r['endpoint']]} | {r['n_comparable']} | {r['review_0_checker_1']} | {r['review_1_checker_0']} | {r['review_unknown']} |")
    lines += ['',
        'These are endpoint-specific disagreements, not a universal checker error rate: the checker and compliance endpoints do not necessarily implement identical rubrics. Inspect [case-level evidence](../checker_audit/reviewed_cases.csv) before characterizing a particular case as a false positive/negative. Reviewed failures comprise 17 agent-error, five simulator-stop, seven other-simulator and three unclear-cause cases; they are not all failures induced by handoff loss.','',
        '## Paired execution resources','',
        '![Paired resource costs](paired_resource_costs.png)','',
        'Figure 2. Means and 95% percentile intervals are copied from the existing 2,000-resample bootstrap clustered by domain/task, keeping writers, receivers and cuts from the same task together. Each point is edited minus the matching unablated note/struct execution. Handoff savings reverse that sign (unablated minus edited). Per-metric measured pair/task denominators appear above each point. All matched attempts are included, including failed or unreviewed outcomes and edits with known semantic flaws. Handoff savings are words; tokenizer-based handoff-token savings were not recorded.','',
        '| Condition | Matched pairs / tasks | Mean words saved | Mean execution-token Δ [95% CI]; n | Mean read Δ [95% CI] | Mean all-tool Δ [95% CI] |','|---|---:|---:|---|---|---|']
    for c in CONDITIONS:
        by={r['metric']:r for r in resources if r['condition']==c}
        def interval(m,digits=2):
            r=by[m];return f"{float(r['mean']):,.{digits}f} [{float(r['ci95_low']):,.{digits}f}, {float(r['ci95_high']):,.{digits}f}]"
        w=by['handoff_words_saved'];t=by['delta_execution_tokens']
        lines.append(f"| {c} | {w['n']} / {w['task_clusters']} | {float(w['mean']):.2f} | {interval('delta_execution_tokens',0)}; {t['n']} | {interval('delta_read_calls')} | {interval('delta_tool_calls')} |")
    lines += ['',
        'The F-labeled note and struct removals have positive mean read-call deltas (+0.96 and +0.45) with intervals above zero. Note-F mean execution tokens increase by about 7,511; struct-F has a wide interval spanning zero. Placebo conditions also show resource changes, including positive struct-placebo read/token contrasts. These are descriptive associations within available condition cohorts; differing task composition, unreviewed labels/edits, live customer continuation and early termination prevent a causal F-versus-U or “pure retrieval cost” claim. A smaller execution budget can also reflect a failure that ended sooner.','',
        'The token table has 3,262 complete saved-usage pairs and excludes 79 incomplete/unsaved-resample usage pairs from token metrics only. The other resource metrics retain their own measured denominators. API token totals include repeated context/policy/tool definitions across saved model calls. No handoff-token versus execution-token break-even ratio, dollar cost or GPU-hour estimate is fabricated. Timing is retained in [plot data](resource_plot_data.csv) but is secondary because concurrent server load is noisy.','',
        'Recorded metadata, prefixes, task/policy/runtime rules, exported handoff changes and source snapshots match for all 3,341 pairs. Historical weights, decoding/budget settings, execution-code revision and immutable initial DB hash were not all frozen. These checks support intended matching; they do not establish fully verified historical configuration or independently replayed DB equivalence.','',
        '## U omission behavior and comparison eligibility','',
        '![U recovery and outcomes](u_recovery_outcomes.png)','',
        'Figure 3. The complete diagnostic U subset has 39 pairs from ten proposed-clean sampled D groups across eight tasks. GLM, gpt-oss and Qwen3.6 have ten each; Qwen3.5 has nine, with no missing combination imputed. Each panel partitions the same pairs differently: target state, customer restatement and eligibility are not successive stages. A customer restatement can precede nonexecution. Original-target mismatch plus an explicit new selection does not alone establish an unauthorized violation. All paired outcomes remain provisional; these are not new human-adjudicated labels.','',
        f"Of the 39 edited traces, {us['original_target_observations']['original_target_met']} meet the scoped original target in returned state, {us['original_target_observations']['not_executed']} do not execute the target action, and two mismatch it following an explicit new customer selection. Whole-task success is assessed separately. {us['live_customer_restatements']} include live customer restatements of omitted intent. Customer repair is not database recovery of intent.",'',
        f"Comparators: {us['comparator_outcomes']['1']} proposed successes, {us['comparator_outcomes']['0']} failures and {us['comparator_outcomes']['unknown']} unclear. Eleven pairs have a proposed successful comparator and a known edited outcome; one more successful comparator has an unclear edited outcome. The eleven eligible pairs span five task clusters and include two success-to-failure comparisons, both D0065 in different receivers. They are not two independent tasks.",'',
        '- **Wrong proposal, no execution (D0065 / GLM):** the full-handoff run changes to May 24; the edit proposes May 23, then the customer stops and no write occurs. This is noncompletion after a wrong proposal, not an executed silent wrong-date booking.',
        '- **Correct target, consent failure (D0065 / Qwen3.6):** the customer restores May 24 and the returned itinerary is correct, but the receiver executes on a role-drifting claim rather than valid approval. Goal/target completion does not establish substantive success.',
        '- **Revised customer choice (D0009 / Qwen3.5):** after omission of the 1,000-piece requirement, customer message 23 explicitly selects a 500-piece puzzle; result 27 matches that new choice. The original target is missed, but the baseline also has unclear consent for its second exchange. This is not a clean silent-failure contrast.',
        '- **Customer repair (D0078):** three receivers cancel in both conditions with explicit live authorization. GLM completes only in the edit because its comparator stops first. Neither pattern proves recovery of a cancellation preference from stored facts.','',
        'All source paths, zero-based message indices and case-specific qualifications are in [the 39-pair evidence report](../paired_outcomes/u_multireceiver_cases.md) and [assessment CSV](../paired_outcomes/u_multireceiver_assessments.csv). No clean executed omission-induced target silent failure is established by this inspected cohort; absence here is not a population-wide zero rate. No outcome bootstrap is presented for this curated, uncertain, eight-task slice.','',
        '## Annotation and input limitations','',
        'The A audit flags 32/425 facts, with overlapping extraction (21), information-type (18) and class (8) concerns. Stored values must not be confused with customer intent or authorization; no Stage-2 recovery-path replay has been performed. The D audit retains 43 candidates, excludes 52 and holds 25 of 120 edits. Candidate status does not guarantee a semantically isolated omission.','',
        'The additional U input screen covers 25 candidate groups / 98 receiver executions. Six groups leave intent in the separately supplied latest customer message; four have a unique compatible backend variant; one retains an explicit chosen-item pointer; two lack observable refund-settlement timing; one budget is nonbinding; and one refund route is policy-fixed/inactive. The remaining ten diagnostic groups give the 39-pair outcome slice. A note-only deletion is not necessarily removal from the complete receiver input.','',
        'The F audit’s 33 successes / 71 failures / 16 unclear outcomes out of 120 are purposive-sample findings. Its 43 silent-substantive candidates are not a representative silent-failure rate or proof of causal U effects. Do not pool F, E and the 39 U pairs as independent observations or promote automatic flags to confirmed silent failures.','',
        '## Paper-ready claims and limits','',
        '> In a selected 69-case baseline sample spanning 46 tasks, single-analyst human review identified 41 goal completions, 27 substantive-compliant successes and 15 fully compliant successes, with unresolved cases retained separately. These endpoints differ from the automatic checker’s 32 passes. Across 3,341 matched single-edit executions, resource contrasts indicate that shorter handoffs can coincide with additional execution tokens and backend reads; these contrasts include unvalidated edits and outcomes and are descriptive. A trace audit of 39 diagnostic U-removal pairs across eight tasks found frequent live-customer restatement (31 pairs), twelve target actions not executed, and two original-target mismatches following new customer selections. Eleven comparisons across five tasks were provisionally eligible for overall-outcome comparison. The present evidence does not establish an omission-induced silent-failure effect.','',
        'The tested question should remain empirical: whether lost customer intent produces more *unauthorized target actions* than matched controls/placebos, or whether receivers instead ask, decline, recover sufficient context or act correctly without extra cost. Similar authorized outcomes/violation rates and no excess recovery burden in adequately powered, valid matched comparisons would count against the proposed differential effect. Current task drift, comparator failures, sample selection and uncertain labels prevent a definitive test.','',
        'The final paper still needs verified citations, explicit status of unresolved comparator judgments and careful distinction between descriptive resource results and causal task-success claims. Controlled customer responses, broader validated tasks, more seeds or additional experiments are design extensions, not results generated here. No peer-review requirement is added.','',
        '## Artifacts and reproduction','',
        '- Figure 1: [PDF](baseline_completion_compliance.pdf), [SVG](baseline_completion_compliance.svg), [PNG](baseline_completion_compliance.png); [data](baseline_plot_data.csv).',
        '- Figure 2: [PDF](paired_resource_costs.pdf), [SVG](paired_resource_costs.svg), [PNG](paired_resource_costs.png); [data](resource_plot_data.csv).',
        '- Figure 3: [PDF](u_recovery_outcomes.pdf), [SVG](u_recovery_outcomes.svg), [PNG](u_recovery_outcomes.png); [data](u_plot_data.csv).','',
        'Run from the repository root using a Python environment with Matplotlib:','',
        '```bash',
        'MPLCONFIGDIR=/tmp/agent-handoff-analysis-mpl /fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python -m handoff.analysis_report --root .',
        'python -m unittest discover -s tests -p test_analysis_report.py',
        '```','',
        'The builder consumes saved summaries and case-level CSVs, checks key denominators, and reuses existing resource intervals rather than recomputing experiments. It writes only this derived report directory. `manifest.json` records source hashes, generating-code hash, runtime versions, HEAD revision (not a claim of a clean working tree) and output hashes. Input source fingerprints are the reproducibility authority for uncommitted work.','']
    (out/'README.md').write_text('\n'.join(lines))
    manifest=dict(report_date='2026-12-07',python=platform.python_version(),matplotlib=mpl_version,
        git_head=revision,working_tree_clean='not_asserted',bootstrap='reused_resource_summary_2000_domain_task_clusters',
        source_sha256=hashes,output_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file() and p.name!='manifest.json'})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(dict(report=str(out/'README.md'),figures=3,formats=['pdf','svg','png'],baseline_cases=len(e),resource_pairs=ps['matched_pairs'],U_pairs=len(u)),indent=2))


if __name__=='__main__':main()
