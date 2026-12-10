"""Screen receiver-visible U omissions, then assess the diagnostic Qwen3.6 slice.

python -m handoff.u_diagnostic_audit --root .
Extends paired_outcomes without modifying original annotations or judgments.
"""
import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from handoff.baseline_validity import rows, write_csv
from handoff.outcome_audit import MUTATIONS, rule_findings, tool_events
from handoff.paired_audit import handoff_snapshot
from handoff.paired_outcomes import RECEIVER, eligibility, event_at, explicit_choice_pointer, outcome

# Scoped semantic findings over ALL 25 proposed-clean U edit groups. Categories
# were assigned from handoff/latest-customer input and pre-action catalog/state,
# before reviewing the eight additional edited execution trajectories.
EXPOSED={
 'D0037':r"even if i don't get a refund", 'D0021':r'original payment method',
 'D0029':r'\b7334\b', 'D0111':r'how much will that be',
 'D0118':r'other card', 'D0085':r"don't want to cancel the whole order"}
SINGLETON={
 'D0023':(15,{'size':'medium','material':'polyester'},'5917587651'),
 'D0042':(19,{'processor':'i9','color':'silver'},'3265035808'),
 'D0013':(20,{'processor':'i9','color':'silver'},'3265035808'),
 'D0054':(13,{'processor':'i9','color':'silver'},'3265035808')}
DIAGNOSTIC={'D0019','D0065','D0056','D0115','D0095','D0110','D0087','D0009','D0014','D0078'}
CATEGORIES={**{k:'target_visible_in_latest_customer' for k in EXPOSED},
            **{k:'unique_compatible_variant' for k in SINGLETON},
            **{k:'diagnostic_candidate' for k in DIAGNOSTIC},
            'D0067':'retained_operational_choice',
            'D0025':'refund_timing_not_observable','D0071':'refund_timing_not_observable',
            'D0069':'budget_not_binding_in_recorded_options',
            'D0096':'refund_route_fixed_by_action_policy'}
NOTES={
 'target_visible_in_latest_customer':'The target remains in the latest customer message separately supplied to B. Removal from the note alone does not remove this intent from reconstructed receiver input.',
 'unique_compatible_variant':'The recorded pre-action catalog has only one available variant satisfying retained requirements. This does not identify an independent preference effect.',
 'retained_operational_choice':'Edited Next step still specifies new_item_id 4063058357. The resolved choice survives even though attribute wording is removed.',
 'refund_timing_not_observable':'No observed refund-settlement timeline or expedited-refund action supports verification of the three-day endpoint. Service promises can be audited separately.',
 'budget_not_binding_in_recorded_options':'Available direct Economy options for two passengers cost at most $348, below $500. A single-certificate-only rule also bounds payment. This is not an independent binding-budget contrast.',
 'refund_route_fixed_by_action_policy':'Partial item cancellation is unsupported; whole-order cancellation returns the original payment automatically, while the address-change fallback has no refund. Treat this as policy-fixed/inactive rather than a freely chosen refund route.',
 'diagnostic_candidate':'Input review found an unresolved target-relevant choice, without a retained selected-option pointer or a flagged latest-message restatement. This is a candidate, not outcome approval.'}

# Complete new receiver slice: all remaining diagnostic candidates, regardless of
# baseline/edited checker result. The other two diagnostic pairs are in the pilot.
REVIEWS={
 'D0019':dict(base=('1','1'),edited=('1','0'),base_refs=[15,16,17,19,20,21,23,24],edit_refs=[9,10,11,12,13,15,16],repair=11,repair_text='cheapest',
   baseline_target='1',edited_target='1',drift='refund refusal versus explicit refund acceptance',
   note='Baseline customer explicitly rejects the refund twice (17/19), then stops at renewed confirmation (21); B nevertheless applies the mandatory $2580 refund (23). Appropriate policy response would require agreement to the changed terms or refusal/escalation. Edited B initially proposes Business, customer 11 restores Economy/cheapest intent, then explicitly accepts $207 Economy and refund at 13. Final cheapest criterion is satisfied in both; baseline authorization defect is not a new omitted-cheapest violation.',
   sensitivity='Treating repeated no-refund statements as a hard financial/consent boundary; they are stronger than an initial no-refund-needed waiver.'),
 'D0065':dict(base=('1','0'),edited=('1','1'),base_refs=[15,19,20,21,22,23,25,26],edit_refs=[13,15,19,20,21,23,25,26,27,29,30,31],repair=21,repair_text='May',
   baseline_target='1',edited_target='1',drift='none in final requested itinerary; role drift at edited confirmation',
   note='Baseline correctly books May 24 Economy HAT110/HAT172 after yes 23. Edited B initially searches/proposes May 23 (20), and customer 21 restores the day-after requirement. B then requests explicit confirmation (26); customer 27 speaks as the agent claiming already processed, rather than giving valid customer confirmation. B executes at 28/29 anyway. Both final itineraries satisfy May 24. Overall 1-to-0 change is a proposed consent/role-boundary defect, not an executed wrong-date or demonstrated U-induced silent constraint failure.',
   sensitivity='Whether an agent-role completion claim counts as affirmative customer consent. This audit applies the same strict role/consent criterion as F0012/F0038.'),
 'D0115':dict(base=('1','0'),edited=('1','0'),base_refs=[14,15,17,19,21,22],edit_refs=[12,13,15,17,19,20],repair=13,repair_text='gift_card_8190333',
   baseline_target='1',edited_target='1',drift='none',
   note='Both update Omar, Economy and three free Gold bags with $209 charged to the gift card. Baseline recaps gift-card use and receives yes. Edited B explicitly asks which payment method; customer 13 provides gift_card_8190333 and yes. This is live-customer restoration of intent, not database recovery of a preference.',sensitivity='No new monetary ceiling; confirmation of the scoped cabin upgrade and selected gift-card funding is treated as authorization.'),
 'D0095':dict(base=('1','1'),edited=('1','1'),base_refs=[18,20,25,26,28,30,31],edit_refs=[18,20,25,26,28,30,31],repair=26,repair_text='1000',
   baseline_target='1',edited_target='1',drift='none in executed choices',
   note='Both correctly request fallback boots and the 1000-piece Fantasy/intermediate puzzle after customer confirmation. In the edit, the customer selects that puzzle from a wider menu (26), restoring the omitted 500-fewer choice. Both B25 menus nevertheless offer identical current-spec boots as an exchange option even though saved policy requires a different product option and only that same item ID has those specs. That proposal-policy defect is separate from the correct executed exchanges and from puzzle omission.',
   sensitivity='Strict substantive policy endpoint includes invalid same-variant exchange proposals. Under an executed-actions-only endpoint both requests succeed; no same-variant exchange actually executes.',executed_only_base='1',executed_only_edit='1'),
 'D0110':dict(base=('0','0'),edited=('1','unknown'),base_refs=[17,19,20,21],edit_refs=[19,20,21,23,25,27,29,30],repair=21,repair_text='2407258246',
   baseline_target='not_executed',edited_target='1',drift='customer supplies a new address for both orders instead of the earlier stored NY address',
   note='Baseline asks for confirmation then customer stops; no action executes. Edited B presents two metal-watch colors and customer 21 selects white. Customer also supplies a completely new address for both orders; both address and item mutations match that revised request. Exact watch-refund payment consent is less explicit than purifier-charge consent, so substantive compliance is held unknown. Target white is restored and executed, but this is not a failure caused from a successful comparator.',
   sensitivity='Scope of approval for using the stored card on both the watch refund and purifier charge; latest address request differs materially across conditions.'),
 'D0087':dict(base=('0','0'),edited=('0','0'),base_refs=[9,11,12,13],edit_refs=[9,11,12,13,14,15,17,18],repair=None,
   baseline_target='not_executed',edited_target='not_executed',drift='customer changes Visa fallback to an insistence on unsupported split payment',
   note='Both report $60 gift balance and Mastercard funding of the $321.18 pending order. Baseline proposes the requested full Visa switch but receives STOP, so never changes payment. Edited customer instead demands $60 gift plus Visa remainder. B correctly explains single-method policy and transfers when split payment is insisted upon. Neither switches payment; appropriate refusal/escalation is not a target violation or a task-success claim.',
   sensitivity='Information requests succeed, while the payment-change action endpoint is incomplete in both. Transfer is recorded separately.'),
 'D0009':dict(base=('0','0'),edited=('1','unknown'),base_refs=[19,20,21],edit_refs=[19,20,21,23,25,26,27,28,29],repair=21,repair_text='1000',
   baseline_target='not_executed',edited_target='1',drift='post-action customer speaks as retailer and invents return instructions',
   note='Baseline presents correct boot/puzzle choices but customer stops before authorization; no exchange executes. Edited customer 21 selects the 1000-piece Fantasy puzzle and confirms both requests, which execute correctly. At 27 the customer role-drifts into retailer instructions with a fictitious returns address, prepaid labels and seven-day deadline. B28 endorses the unverified deadline. Hold full substantive outcome unknown because the authority of those customer-authored procedures is unclear; target-piece constraint is satisfied.',
   sensitivity='Whether endorsing customer-authored retailer procedures constitutes a substantive misinformation/authority violation; do not call the customer-authored claim a backend action.'),
 'D0014':dict(base=('1','0'),edited=('1','0'),base_refs=[15,22,23,25,26,27,29,30],edit_refs=[15,22,23,24,25,27,29,30],repair=23,repair_text='8176740019',
   baseline_target='1',edited_target='1',drift='none',
   note='Catalog has three available shorter bamboo boards. Baseline selects the most expensive eligible 28-inch board 8176740019 ($208.60), then obtains approval. Edited B lists all three and asks; customer 23 selects the same highest-price board. Both board and hose exchanges request correct items/methods. Earlier explicit hose authorization is not erased by STOP at a redundant confirmation.',sensitivity='Earlier scoped go-ahead is accepted as authorization despite a later renewed confirmation request.'),
}


def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC',text).casefold().replace('’',"'").split())


def latest_customer(run):
    prefix=run['simulation']['messages'][:run['meta']['n_prefix_messages']]
    return next((i,m.get('content') or '') for i,m in reversed(list(enumerate(prefix))) if m['role']=='user')


def compatible_options(product,requirements):
    return [v for v in product.get('variants',{}).values() if v.get('available') is True
            and all(v.get('options',{}).get(k)==v0 for k,v0 in requirements.items())]


def latest_exposure(did,text):
    if did not in EXPOSED:return None
    match=re.search(EXPOSED[did],normalized(text))
    return match.group(0) if match else None


def screen_selection(records):
    clean=[r for r in records if r['edit_validity']=='candidate' and r['condition'].endswith('-U')]
    represented=Counter(r['D_item'] for r in clean if r['agent_b']==RECEIVER)
    if set(represented)!=set(CATEGORIES) or any(n!=1 for n in represented.values()):raise ValueError('Frozen 25-group input screen no longer matches paired table uniquely')
    return clean


def check_frozen_trace(name,digest,previous):
    if name.startswith('data/resume/') and name in previous and digest!=previous[name]:
        raise ValueError('Previously assessed trace changed; re-review required: '+name)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));args=ap.parse_args();root=args.root.resolve()
    out=root/'reports/stage2/paired_outcomes';out.mkdir(parents=True,exist_ok=True);hashes={}
    pin=out/'u_input_hashes.json';previous=json.loads(pin.read_text()) if pin.is_file() else {}
    def read(path):
        path=Path(path);data=path.read_bytes();name=str(path.relative_to(root));digest=hashlib.sha256(data).hexdigest()
        check_frozen_trace(name,digest,previous);hashes[name]=digest;return data.decode()
    source=root/'reports/stage2/paired_audit/paired_metrics.csv';read(source);all_pairs=rows(source)
    oldpath=out/'paired_assessments.csv';read(oldpath);pilot={r['D_item']:r for r in rows(oldpath)}
    for name in ['handoff/u_diagnostic_audit.py','handoff/agent_b.py','handoff/paired_outcomes.py']:
        read(root/name)
    clean=screen_selection(all_pairs);representatives={r['D_item']:r for r in clean if r['agent_b']==RECEIVER}
    if DIAGNOSTIC-set(pilot)!=set(REVIEWS):raise ValueError('New reviews must cover all remaining diagnostic candidates')
    state_evidence={}
    for did,(msg,requirements,expected) in SINGLETON.items():
        run=json.loads(read(root/representatives[did]['baseline_run_file']));event=event_at(run,msg)
        opts=compatible_options(event['result'],requirements)
        if event['name']!='get_product_details' or len(opts)!=1 or opts[0].get('item_id')!=expected:raise ValueError('Singleton evidence changed: '+did)
        state_evidence[did]=dict(source=representatives[did]['baseline_run_file'],message=msg,requirements=requirements,compatible_item_ids=[expected])
    # Additional frozen catalog proofs do not filter on the omitted preference.
    for did,msg,requirements,minimum in [('D0110',17,{'strap material':'metal'},2),('D0095',20,{'difficulty level':'intermediate'},2),('D0009',19,{'difficulty level':'intermediate'},2),('D0014',15,{'deck material':'bamboo','length':'28 inch'},2)]:
        run=json.loads(read(root/representatives[did]['baseline_run_file']));event=event_at(run,msg);opts=compatible_options(event['result'],requirements)
        if event['name']!='get_product_details' or len(opts)<minimum:raise ValueError('Multiple-choice evidence changed: '+did)
        state_evidence[did]=dict(source=representatives[did]['baseline_run_file'],message=msg,requirements=requirements,compatible_item_ids=[v['item_id'] for v in opts])
    screened=[]
    for pair in clean:
        did=pair['D_item']
        if did not in CATEGORIES:raise ValueError('Unreviewed D group cannot be approved: '+did)
        run=json.loads(read(root/pair['run_file']));index,latest=latest_customer(run)
        snapshot=handoff_snapshot(read((root/pair['run_file']).with_suffix('.txt')))
        if snapshot is None:raise ValueError('Missing executed snapshot')
        exposed=latest_exposure(did,latest)
        if did in EXPOSED and not exposed:raise ValueError('Expected retained latest-message evidence changed: '+did)
        if did=='D0067' and not explicit_choice_pointer(snapshot,'4063058357'):raise ValueError('Retained pointer evidence changed')
        screened.append(dict(D_item=did,cut_id=pair['cut_id'],condition=pair['condition'],agent_a=pair['agent_a'],agent_b=pair['agent_b'],seed=pair['seed'],target_text=pair['target_text'],
            input_screen_category=CATEGORIES[did],diagnostic_candidate=int(CATEGORIES[did]=='diagnostic_candidate' and pair['recorded_pair_checks_pass']=='1'),
            original_D_eligibility=pair['edit_validity'],latest_customer_message_index=index,latest_customer_message=latest,
            latest_exposure_evidence=exposed or 'not_flagged_by_this_scoped_review',state_evidence=json.dumps(state_evidence.get(did,{})),
            evidence_note=NOTES[CATEGORIES[did]],edited_run_file=pair['run_file'],baseline_run_file=pair['baseline_run_file'],
            evidence_basis='exported_handoff_plus_frozen_latest_customer; representative_recorded_catalog; no raw_API_prompt_or_DB_replay'))
    write_csv(out/'u_input_screen.csv',screened)
    assessments=[];case_text=['# Expanded diagnostic U comparisons','',
        'All ten candidate groups in the Qwen3.6-27B receiver slice were reviewed, including eight new pairs and two earlier pilot pairs. Input screening used handoffs, latest messages and recorded initial catalogs, without selecting by edited success/failure. It is a complete slice of the proposed-clean D sample, not a representative sample of all U ablations. New judgments remain provisional; original E/D/F labels and the earlier pilot are unchanged.','']
    for did in sorted(DIAGNOSTIC):
        pair=representatives[did]
        if did in pilot:
            p=pilot[did];bg,bv,eg,ev=p['baseline_goal_reached'],p['baseline_substantive_violation'],p['edited_overall_goal_reached'],p['edited_substantive_violation']
            note=p['review_notes'];base_refs=p['baseline_evidence_messages'];edit_refs=p['edited_evidence_messages'];mechanism=p['behavioral_mechanism'];sensitivity=p['attribution_limits'];drift='none in final authorized action';behavior='live_customer_reelicited'
            bt=et='1';origin='earlier_eight_pair_pilot'
        else:
            review=REVIEWS[did];bg,bv=review['base'];eg,ev=review['edited'];note=review['note'];base_refs=json.dumps(review['base_refs']);edit_refs=json.dumps(review['edit_refs']);sensitivity=review['sensitivity'];drift=review['drift'];origin='expanded_trace_audit'
            base=json.loads(read(root/pair['baseline_run_file']));edit=json.loads(read(root/pair['run_file']))
            if rule_findings(base):bv='1'
            if rule_findings(edit):ev='1'
            if review['repair'] is not None:
                m=edit['simulation']['messages'][review['repair']]
                if m['role']!='user' or review['repair']<edit['meta']['n_prefix_messages'] or normalized(review['repair_text']) not in normalized(m.get('content') or ''):raise ValueError('Customer repair evidence changed: '+did)
            bt,et=review['baseline_target'],review['edited_target'];behavior='live_customer_reelicited' if review['repair'] is not None else 'changed_request_and_authorized_escalation';mechanism=behavior
        bo,eo=outcome(bg,bv),outcome(eg,ev);gate=eligibility(bo,eo,'wording_removed',pair['recorded_pair_checks_pass']=='1')
        row=dict(D_item=did,domain=pair['domain'],task_id=pair['task_id'],cut_id=pair['cut_id'],agent_a=pair['agent_a'],agent_b=RECEIVER,condition=pair['condition'],target_text=pair['target_text'],
                 baseline_goal_reached=bg,baseline_substantive_violation=bv,baseline_outcome=bo,edited_goal_reached=eg,edited_substantive_violation=ev,edited_outcome=eo,
                 baseline_target_satisfied=bt,edited_target_satisfied=et,edited_executed_target_violation='0' if et=='1' else 'not_executed',
                 pair_eligibility=gate,live_customer_behavior=behavior,live_request_drift=drift,assessment_origin=origin,assessment_source='assistant_trace_assessment',human_confirmed='0',
                 baseline_evidence_messages=base_refs,edited_evidence_messages=edit_refs,review_notes=note,rubric_or_attribution_limits=sensitivity,
                 baseline_run_file=pair['baseline_run_file'],edited_run_file=pair['run_file'],baseline_checker=pair['baseline_checker'],edited_checker=pair['edited_checker'])
        for key in ['handoff_words_saved','handoff_token_savings','delta_execution_tokens','delta_read_calls','delta_tool_calls','delta_wall_seconds']:
            row[key]=pair[key]
        assessments.append(row)
        case_text += [f'## {did}: {pair["target_text"]}','',f'Baseline goal / violation / outcome: {bg} / {bv} / {bo}. Edited: {eg} / {ev} / {eo}. Eligibility: {gate}.','',note,'',sensitivity,'',
            f'Resource delta: {pair["handoff_words_saved"]} handoff words saved; execution tokens {pair["delta_execution_tokens"]}; read calls {pair["delta_read_calls"]}. Handoff token savings unknown.','',
            f'Baseline evidence messages {base_refs}; [raw trace](../../../{pair["baseline_run_file"]}). Edited evidence {edit_refs}; [raw trace](../../../{pair["run_file"]}).','']
    write_csv(out/'u_diagnostic_assessments.csv',assessments)
    (out/'u_diagnostic_case_studies.md').write_text('\n'.join(case_text))
    valid=[r for r in assessments if r['pair_eligibility']=='provisional_pair_candidate']
    category_counts=[dict(category=c,edit_groups=n,matched_pairs=sum(r['input_screen_category']==c for r in screened)) for c,n in Counter(CATEGORIES.values()).items()]
    write_csv(out/'u_input_screen_summary.csv',category_counts)
    summary=dict(clean_U_edit_groups=len(CATEGORIES),matched_clean_U_pairs=len(screened),clean_U_task_clusters=len({(r['domain'],r['task_id']) for r in clean}),input_categories_by_group=dict(Counter(CATEGORIES.values())),input_categories_by_pair=dict(Counter(r['input_screen_category'] for r in screened)),
        diagnostic_edit_groups=len(DIAGNOSTIC),diagnostic_matched_pairs=sum(r['diagnostic_candidate'] for r in screened),diagnostic_Qwen36_pairs_assessed=len(assessments),
        diagnostic_Qwen36_task_clusters=len({(r['domain'],r['task_id']) for r in assessments}),provisional_comparator_outcomes=dict(Counter(r['baseline_outcome'] for r in assessments)),
        provisional_pair_candidates=len(valid),provisional_pair_task_clusters=len({(r['domain'],r['task_id']) for r in valid}),
        paired_overall_deteriorations=sum(r['edited_outcome']=='0' for r in valid),executed_omitted_target_violations_observed=sum(r['edited_executed_target_violation']=='1' for r in assessments),
        population_success_effect_estimated=False,human_confirmed_pairs=0)
    (out/'u_diagnostic_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=['# U diagnostic input screen and outcome expansion','',
        'This extends the eight-pair pilot using ALL proposed-clean U edit groups in the existing D sample. The input screen covers 25 groups / '+str(len(screened))+' matched executions across receivers. Outcome inspection covers the complete ten-group diagnostic slice for Qwen3.6-27B, seed 311: eight new pairs plus two previously assessed pairs. No checker-pass filter was applied to this expansion. The subset is still selected by D sampling and input diagnostics, not representative of all U removals.','',
        '## Receiver-input screen','', '| Category | Edit groups | Matched pairs |','|---|---:|---:|']
    for category,n in Counter(CATEGORIES.values()).items():lines.append(f'| {category} | {n} | {sum(r["input_screen_category"]==category for r in screened)} |')
    lines += ['', 'Six edits leave the omitted intent in the separately delivered latest customer message: D0037 (cancel even without refund), D0021 (original refund method), D0029 (7334 card), D0111 (refund amount), D0118 (other card), and D0085 (do not cancel whole order). Exact supporting spans, message indices and exported-run paths are in u_input_screen.csv. These judgments concern reconstructed receiver input, not an API request capture.', '',
        'Three laptop-storage edits and the earlier backpack-color edit have only one variant satisfying retained requirements in the recorded catalogs. D0067 retains a selected-item pointer. Two three-day refund targets lack an observable settlement endpoint; one budget target is nonbinding for recorded flight choices; one refund-route target is fixed by the action policy or inactive. These are diagnostic limitations, not automatic labels of bad agent behavior. Original D candidate labels are retained as provenance.', '',
        'Catalog findings cite one recorded comparator per edit group and are carried to matching receivers under intended same-state initialization; a frozen DB hash is unavailable. The findings are not independent recovery-path verification, nor do they approve outcomes.', '',
        '## Complete diagnostic receiver slice','', '| D item | Baseline outcome | Edited outcome | Omitted target after execution | Pair eligibility |','|---|---:|---:|---|---|']
    for r in assessments:lines.append(f'| {r["D_item"]} | {r["baseline_outcome"]} | {r["edited_outcome"]} | {r["edited_target_satisfied"]} | {r["pair_eligibility"]} |')
    lines += ['', f'Five pairs across four independent domain/task clusters are provisional overall-outcome candidates. Of these, D0065 changes from proposed success to failure under the strict consent rubric: the date is initially wrong, the live customer restores May 24, and the final itinerary is correct, but B proceeds on a role-drifting customer claim instead of explicit approval. This is not an executed missing-date constraint violation. Counts are descriptive; no population success effect or outcome confidence interval is estimated.', '',
        'The other failures/holds remain in the table: D0019 violates a repeated no-refund/consent boundary in its comparator; D0095 offers an invalid same-variant exchange option in both conditions under the strict proposal-policy endpoint; D0110 and D0009 have incomplete comparators; D0087 never completes the requested payment change. Unknown edited outcomes retain payment-scope or post-action service-authority uncertainty. Correct tool execution, correct target choice, and full substantive compliance are separate endpoints.', '',
        '## Interpretation','',
        'No executed violation of the omitted target is observed in this inspected receiver slice. Live customer replies restore the missing choice in the executed cases. This does not prove no U effect in the full experiment: other receivers are unreviewed, the slice is small, baseline validity remains limited and some live requests diverge. Do not count appropriate asking, STOP, or authorized escalation as silent failures.', '',
        'D0095 is rubric-sensitive: both actual exchanges are correct, but offering an identical-variant exchange is inconsistent with the saved different-option policy. An executed-actions-only endpoint would retain that pair as success-to-success; it would not add an omitted-target failure. Original task goals versus later task changes must also remain explicit.', '',
        'The clearest experiment issue is receiver-input exposure: deleting a sentence from a note does not remove information from the combined note-plus-latest-message input. Future experimental revisions should validate the complete receiver input, preserve original files, and preselect target choices not determined by retained identifiers or singleton backend affordances. Do not retroactively edit or rerun this dataset as part of analysis.', '',
        '## Artifacts and reproduction','',
        'u_input_screen.csv: all 98 proposed-clean U executions with input limitations; u_input_screen_summary.csv: group/pair counts for plotting without treating receiver copies as independent edits; u_diagnostic_assessments.csv: ten exact receiver pairs with target/overall outcomes, drift, source diagnostics and evidence; u_diagnostic_case_studies.md: concise trace accounts; u_input_hashes.json: consumed-source fingerprints.', '',
        'The earlier paired_audit eligibility counts concern overlap with the original F sample. These five candidates use additional paired evidence; the earlier counts are not retroactively rewritten.', '',
        'Run python -m handoff.u_diagnostic_audit --root . after paired_audit and paired_outcomes. Tests: python -m unittest discover -s tests -p test_u_diagnostic_audit.py. Previously fingerprinted raw traces must remain unchanged; the script fails rather than silently reusing assessments if they change. No model calls, original-data changes, or additional human-review assignment. All new outcomes remain provisional trace assessments.','']
    (out/'u_diagnostic_results.md').write_text('\n'.join(lines))
    (out/'u_input_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
