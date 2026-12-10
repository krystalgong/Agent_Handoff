"""Paired outcome transitions and presentation views; no experiment calls."""
import csv
from collections import Counter
from pathlib import Path
from handoff.presentation_figures import num
from handoff.cross_table import MODELS, SHORT

STATES=['both_pass','pass_to_fail','fail_to_pass','both_fail']
CONDITIONS=[f'{base}-{suffix}' for base in ('note','struct') for suffix in ('U','F','placebo')]


def transition(base,edited):
    a,b=num(base),num(edited)
    if a not in (0,1) or b not in (0,1):return None
    return {(1,1):'both_pass',(1,0):'pass_to_fail',(0,1):'fail_to_pass',(0,0):'both_fail'}[(a,b)]


def transition_rows(records,conditions=None):
    conditions=conditions or CONDITIONS;output=[];seen=set()
    selected=[r for r in records if r['condition'] in conditions and r['recorded_pair_checks_pass']=='1']
    for r in selected:
        if r['run_file'] in seen:raise ValueError('Duplicate edited execution in transition cohort')
        seen.add(r['run_file'])
    for c in conditions:
        group=[r for r in selected if r['condition']==c]
        if not group:raise ValueError('Missing transition cohort: '+c)
        counts=Counter(transition(r['baseline_checker'],r['edited_checker']) for r in group)
        valid=len(group)-counts[None]
        for state in STATES:
            output.append(dict(condition=c,state=state,count=counts[state],n_total=len(group),n_valid=valid,
                n_unknown=counts[None],percent=100*counts[state]/valid if valid else None,
                task_clusters=len({(r['domain'],r['task_id']) for r in group}),
                endpoint='automatic_checker_not_verified_task_success'))
    return output


def section_rows(loss):
    output=[]
    for c in ('struct-C','struct-T','struct-P'):
        for b in MODELS:
            for metric in ('passed','repeated lookups'):
                matches=[r for r in loss if r['block']=='Section removal' and r['ablation']==c and r['receiver']==b and r['metric']==metric]
                if len(matches)!=1:raise ValueError('Missing/duplicate section heatmap estimate')
                r=matches[0];mean,lo,hi=[num(r[k]) for k in ('diff','ci95_low','ci95_high')]
                if any(v is None for v in (mean,lo,hi)) or lo>hi:raise ValueError('Invalid section interval')
                output.append(dict(condition=c,receiver=b,metric=metric,mean=mean,ci_low=lo,ci_high=hi,
                    n=r['n_pairs'],ci_includes_zero=int(lo<=0<=hi),uncertainty='95pct_domain_task_cluster_bootstrap_2000',
                    endpoint='automatic_checker' if metric=='passed' else 'recorded_repeated_lookups'))
    return output


def write_table(path,records):
    fields=list(dict.fromkeys(k for r in records for k in r))
    with Path(path).open('w') as f:
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(records)


def render_ablation_views(out,pairs,loss,reviewed,save):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, Rectangle, FancyBboxPatch
    from matplotlib.colors import TwoSlopeNorm
    import numpy as np
    trans=transition_rows(pairs);heat=section_rows(loss)
    state_labels=['Both pass','Pass → fail','Fail → pass','Both fail']
    colors=['#287d75','#c0634d','#4479ac','#c2c5cb']
    cat=[('U','Customer-only fact'),('F','Database-labeled fact'),('placebo','Placebo edit')]
    fig,axes=plt.subplots(1,2,figsize=(16,9));fig.subplots_adjust(left=.18,right=.98,top=.84,bottom=.18,wspace=.55)
    for ax,base,format_name in zip(axes,('note','struct'),('Free-form handoff','Structured handoff')):
        labels=[]
        for y,(suffix,label) in enumerate(cat):
            group=[r for r in trans if r['condition']==base+'-'+suffix];left=0
            for state,color in zip(STATES,colors):
                r=next(r for r in group if r['state']==state);width=r['percent']
                if width is None:continue
                ax.barh(y,width,left=left,color=color,edgecolor='white',height=.60)
                if width>=7:ax.text(left+width/2,y,f'{width:.0f}%',ha='center',va='center',fontsize=15,color='white' if color!='#c2c5cb' else '#202020',weight='bold')
                left+=width
            labels.append(label+f"\n(n={group[0]['n_valid']})")
        ax.set_yticks(range(3),labels,fontsize=13);ax.set_ylim(2.6,-.6);ax.set_xlim(0,100);ax.set_xticks([0,25,50,75,100]);ax.set_xlabel(format_name+'\nPaired checker outcomes (%)',labelpad=12,fontsize=17)
    fig.legend(handles=[Patch(facecolor=c,label=l) for c,l in zip(colors,state_labels)],loc='upper center',bbox_to_anchor=(.54,.97),ncol=4,frameon=False,fontsize=15)
    save(fig,'05_individual_ablations')

    fig=plt.figure(figsize=(16,9));removed=['Customer\nstatements','Tool-verified\nfacts','Commitments /\nconfirmations'];sections=['struct-C','struct-T','struct-P']
    for j,(metric,label) in enumerate([('passed','Checker-pass change (pp)'),('repeated lookups','Additional repeated lookups')]):
        ax=fig.add_axes([.20+j*.40,.22,.29,.65]);values=np.array([[next(r['mean'] for r in heat if r['condition']==c and r['receiver']==b and r['metric']==metric) for b in MODELS] for c in sections])
        limit=max(abs(values.min()),abs(values.max()),.01)
        image=ax.imshow(values,cmap='RdBu',norm=TwoSlopeNorm(vmin=-limit,vcenter=0,vmax=limit),aspect='auto')
        for y,c in enumerate(sections):
            for x,b in enumerate(MODELS):
                r=next(r for r in heat if r['condition']==c and r['receiver']==b and r['metric']==metric)
                if r['ci_includes_zero']:
                    ax.add_patch(Rectangle((x-.5,y-.5),1,1,fill=False,hatch='///',edgecolor=(.3,.3,.3,.25),lw=0))
                textcolor='white' if abs(r['mean'])/limit>.58 else '#111111'
                ax.text(x,y,f"{r['mean']:+.1f}\nn={r['n']}",ha='center',va='center',fontsize=13,color=textcolor,weight='bold')
        ax.set_xticks(range(4),[SHORT[b] for b in MODELS],rotation=25,ha='right',fontsize=11)
        ax.set_yticks(range(3),removed if j==0 else ['']*3,fontsize=14);ax.set_xlabel(label+'\nReceiver B',fontsize=15,labelpad=12)
        if j==0:ax.set_ylabel('Removed section',labelpad=12)
        ca=fig.add_axes([.50+j*.40,.22,.012,.65]);fig.colorbar(image,cax=ca).ax.tick_params(labelsize=11)
    fig.legend(handles=[Patch(facecolor='white',edgecolor='#888888',hatch='///',label='Hatching: 95% confidence interval includes zero')],loc='upper center',bbox_to_anchor=(.56,.99),frameon=False,fontsize=15)
    save(fig,'06_section_ablations')

    # 3 independent rows: full behavior -> specific omission -> edited behavior.
    cases=[dict(did='D0056',full='Success\nGift-card payment honored',removed='Gift-card preference',edited='Success\nCustomer reselects gift card',color='#287d75'),
           dict(did='D0065',full='Success\nAuthorized next-day change',removed='Next-day requirement',edited='Failure: consent\nDate repaired, but no valid approval',color='#c0634d'),
           dict(did='D0009',full='Failure\nNo exchanges executed',removed='500 fewer puzzle pieces',edited='Unclear overall\nPuzzle done; later authority issue',color='#777b83')]
    fig,ax=plt.subplots(figsize=(16,9));ax.set_xlim(0,1);ax.set_ylim(0,1);ax.axis('off');fig.subplots_adjust(left=.015,right=.985,bottom=.03,top=.97)
    case_rows=[]
    for case,y in zip(cases,[.70,.39,.08]):
        r=next(r for r in reviewed if r['D_item']==case['did'] and r['agent_b']=='qwen3.6-27b');case_rows.append(r)
        for x,width,head,body,face in [(.025,.29,'Full handoff',case['full'],'#eef3f6'),(.365,.26,'Omitted information',case['removed'],'#fff3d8'),(.675,.30,'Ablated handoff',case['edited'],'#eef3f6')]:
            ax.add_patch(FancyBboxPatch((x,y),width,.20,boxstyle='round,pad=0.010',facecolor=face,edgecolor='#cbd2d8',lw=1.2))
            ax.text(x+.015,y+.155,head,fontsize=13,weight='bold',va='center')
            ax.text(x+.015,y+.085,body,fontsize=13,va='center',linespacing=1.5)
        for start,end in [(.32,.35),(.635,.66)]:ax.annotate('',xy=(end,y+.10),xytext=(start,y+.10),arrowprops=dict(arrowstyle='->',lw=2,color='#53616e'))
        ax.text(.37,y+.018,case['did']+f" · {float(r['handoff_words_saved']):.0f} words saved",fontsize=11,va='center')
        ax.text(.025,y-.045,f"Execution tokens: {float(r['delta_execution_tokens']):+,.0f}   |   Read calls: {float(r['delta_read_calls']):+.0f}   |   Provisional trace outcomes",fontsize=12,color='#252525',va='center')
    save(fig,'07_individual_case_studies')
    write_table(out/'ablation_transition_data.csv',trans)
    write_table(out/'ablation_transition_pairs.csv',[dict(r,transition=transition(r['baseline_checker'],r['edited_checker']) or 'unknown') for r in pairs if r['condition'] in CONDITIONS and r['recorded_pair_checks_pass']=='1'])
    write_table(out/'section_heatmap_data.csv',heat)
    return trans,heat,case_rows
