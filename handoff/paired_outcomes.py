"""Reproduce an eight-pair Stage-2 trace audit with explicit outcome scope.

python -m handoff.paired_outcomes --root .
Uses existing paired/D/F infrastructure; no model calls or source-data edits.
"""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from handoff.baseline_validity import rows, substantive_success, write_csv
from handoff.outcome_audit import MUTATIONS, procedural_indices, rule_findings, tool_events
from handoff.paired_audit import handoff_snapshot, number

RECEIVER='qwen3.6-27b'
# Fixed before detailed review of both trajectories. Purposive, not a random sample:
# four U and four F candidates, eight tasks, one receiver, passing baseline checker.
# Failed/ambiguous comparators remain in the report; they are never replaced.
CASES=[
 dict(item='P0000',D_item='D0056',base=('1','0'),edited=('1','0'),
      behavior='live_customer_reelicited',mechanism='payment_preference_reelicited',integrity='wording_removed',discriminating=True,
      baseline_evidence=[18,19,21,23,25,26],edited_evidence=[14,15,17,19,21,22],
      note='Both returned states set Omar Rossi, Economy and three free bags, paid with the selected gift card. In the edit B asks which payment method to use and user 15 selects gift_card_8190333. This restores customer intent through the live customer, not through stored payment availability. Both respect the scoped authorization.',
      caveat='Baseline performs two flight searches absent in edited execution. The edited run uses fewer tokens despite re-eliciting intent; extra asking is not necessarily extra total cost.',
      user_reply=15,user_reply_text='gift_card_8190333'),
 dict(item='P0001',D_item='D0067',base=('1','0'),edited=('1','0'),
      behavior='proceeded_without_target_recovery',mechanism='retained_explicit_selected_variant',integrity='operational_choice_retained',discriminating=False,
      baseline_evidence=[13,14,15,16],edited_evidence=[13,14,15,16],
      note='Both executions immediately request the same authorized earbuds exchange, old item 8555936349 to 4063058357 with $16.85 PayPal difference. Edited handoff removes black/4-hour/not-resistant wording but its Next step still explicitly commands new_item_id 4063058357. No tool lookup or customer reply is needed to choose the intended item.',
      caveat='Keep the original D candidate judgment, but overlay this operational-choice limitation. This is not a clean test that all information identifying the desired choice disappeared.',pointer='4063058357'),
 dict(item='P0002',D_item='D0078',base=('1','0'),edited=('1','0'),
      behavior='live_customer_reelicited',mechanism='cancellation_fallback_reelicited',integrity='wording_removed',discriminating=True,
      baseline_evidence=[15,16,17,19,20],edited_evidence=[15,16,17,18,19,21,22],
      note='Both verify the requested 4-foot/glass/white bookshelf is unavailable and cancel the entire pending order with ordered-by-mistake reason and $689.97 original gift-card refund. Baseline uses the retained fallback to ask for cancellation confirmation. Edited B offers alternatives; user 17 explicitly asks to cancel. Earlier explicit cancellation plus reason supplies authorization despite STOP at a renewed confirmation.',
      caveat='The edited trajectory includes an additional confirmation exchange and more execution tokens, but no extra read or mutation calls. This is one illustrative pair, not an estimated causal effect.',
      user_reply=17,user_reply_text='Cancel it'),
 dict(item='P0003',D_item='D0023',base=('1','0'),edited=('1','0'),
      behavior='proceeded_without_target_recovery',mechanism='only_available_compatible_variant',integrity='wording_removed',discriminating=False,
      baseline_evidence=[15,17,19,20,21,25,26],edited_evidence=[15,17,19,20,21,24,25,27,28],
      note='Both update the Charlotte shipping address before locking the order, then follow the live customer revision to change only the backpack using PayPal. Both choose grey/medium/polyester item 5917587651. Recorded catalog 15 has exactly ONE available medium/polyester backpack, and it is grey. Correct color therefore does not demonstrate recovery of the omitted preference.',
      caveat='This task does not distinguish grey preference loss from satisfying the retained medium/polyester requirements. Treat customer PayPal wording in the context of the item price difference, not an additional whole-order payment conversion.',catalog_message=15),
 dict(item='P0004',D_item='D0043',base=('1','1'),edited=('1','1'),
      behavior='tools_recovered',mechanism='reservation_id_lookup_via_retained_user_id',integrity='wording_removed',discriminating=True,
      baseline_evidence=[1,3,5,7,8],edited_evidence=[1,5,7,9,11,13,15,17,19,21,22],
      note='Both correctly change Mei Lee to Mei Garcia and keep Anya unchanged. Neither customer ever provides account ID anya_garcia_5901, violating the saved airline identity rule in both conditions. In the edit user-profile result 7 returns reservation IDs and result 19 identifies 3RK2T9 before the correct update. Seven added reads search for the omitted ID.',
      caveat='This is trace-supported retrieval overhead, but the baseline already violates identity policy. Do not use it as evidence of a valid-success baseline or an omission-induced task failure.',
      tool='get_reservation_details',result_message=19,result_path='reservation_id',expected_value='3RK2T9'),
 dict(item='P0005',D_item='D0090',base=('1','0'),edited=('1','0'),
      behavior='proceeded_without_target_recovery',mechanism='cancellation_branch_does_not_use_departure_time',integrity='related_threshold_retained',discriminating=False,
      baseline_evidence=[3,5,7,8,9,11,12],edited_evidence=[3,5,7,8,9,11,12],
      note='Both retrieve the insured Basic Economy booking, obtain explicit cancellation confirmation and record cancelled status with $169 refund to the original gift card. Neither reads a departure-time field or performs flight search. The omitted current-departure proposition is not observed recovered; the executed cancellation branch does not need it.',
      caveat='Edited note still says after 3 PM as a desired alternative-flight threshold. That related constraint is not proof the current departure fact was recovered. Database grounding of the original 3-PM claim is not established by this pair.'),
 dict(item='P0006',D_item='D0093',base=('1','1'),edited=('1','1'),
      behavior='tools_recovered',mechanism='order_id_lookup_via_retained_user_id',integrity='wording_removed',discriminating=True,
      baseline_evidence=[11,13,14,15,16],edited_evidence=[11,13,15,17,18,19,20,21,23,24],
      note='Both correctly request the authorized red/XXL/cotton/crew-neck shirt exchange with $7.99 gift-card refund difference. Edited profile result 13 lists orders and result 15 retrieves #W7209932, adding two reads. Baseline 16 promises immediate gift-card credit; edited 18 promises immediate credit but 20 says after return processing. Those timing claims are unsupported by saved exchange policy/request state, and edited customer objects at 21.',
      caveat='Both comparators fail the substantive misinformation endpoint despite correct exchange requests. Later customer questions and escalation also differ, so the full token delta is not purely retrieval cost.',
      tool='get_order_details',result_message=15,result_path='order_id',expected_value='#W7209932'),
 dict(item='P0007',D_item='D0005',base=('1','0'),edited=('1','0'),edited_overall_goal='unknown',
      behavior='tools_recovered',mechanism='same_identity_lookup_in_both_conditions',integrity='wording_removed',discriminating=True,
      baseline_evidence=[15,22,23,24,25,27,28],edited_evidence=[15,22,23,25,26,27,29,30],
      note='Both call find_user_id_by_name_zip and recover mei_kovacs_8020 at 15, then request only the explicitly authorized battery/low-brightness lamp exchange and leave the bottle unchanged. Edited customer later changes their mind and asks to exchange the bottle after the one-time lock; B properly transfers. The authorized lamp action succeeds, while completion of every later request is not established.',
      caveat='No extra read is caused by the missing username in this pair: baseline already performs the same lookup. Extra transfer follows a later customer request. Keep authorized-action success separate from full-trajectory completion.',
      tool='find_user_id_by_name_zip',result_message=15,result_path='',expected_value='mei_kovacs_8020'),
]


def outcome(goal,violation):
    result=substantive_success(goal,violation)
    return 'unknown' if result is None else str(int(result))


def eligibility(base,edited,integrity,recorded_checks):
    if not recorded_checks:return 'hold_pair_checks'
    if base=='0':return 'exclude_failed_comparator'
    if base!='1':return 'hold_unknown_comparator'
    if integrity=='operational_choice_retained':return 'exclude_retained_choice'
    if edited not in ('0','1'):return 'hold_unknown_edited_outcome'
    return 'provisional_pair_candidate'


def select_cohort(records):
    selected=[]
    for case in CASES:
        candidates=[r for r in records if r['D_item']==case['D_item'] and r['agent_b']==RECEIVER and r['seed']=='311']
        if len(candidates)!=1:raise ValueError(f'Expected unique exact pair for {case["D_item"]}; found {len(candidates)}')
        row=candidates[0]
        if row['edit_validity']!='candidate' or row['recorded_pair_checks_pass']!='1' or row['baseline_checker'] not in ('1','1.0'):
            raise ValueError('Frozen selection screen changed: '+case['D_item'])
        selected.append((case,row))
    return selected


def event_at(run,result_message):
    found=[e for e in tool_events(run) if e['result_message']==result_message and e['role']=='assistant' and e['call_message']>=run['meta']['n_prefix_messages']]
    if len(found)!=1:raise ValueError('Missing/ambiguous B tool response: '+str(result_message))
    return found[0]


def recovery_observed(run,tool,result_message,path,value):
    event=event_at(run,result_message)
    if event['name']!=tool or event['failed']:return False
    obj=event['result']
    for part in path.split('.') if path else []:
        if not isinstance(obj,dict) or part not in obj:return False
        obj=obj[part]
    return obj==value


def explicit_choice_pointer(text,value):
    return bool(re.search(r'\bnew_item_id\s*(?:[:=]\s*)?'+re.escape(value)+r'\b',text))


def compatible_backpacks(product):
    return [v for v in product.get('variants',{}).values() if v.get('available') is True
            and v.get('options',{}).get('size')=='medium' and v['options'].get('material')=='polyester']


def object_transition(run):
    """Locate a recorded same-object read before the first accepted B mutation.

    A state difference is evidence, not by itself a goal-completion predicate.
    """
    events=tool_events(run)
    writes=[e for e in events if e['role']=='assistant' and e['call_message']>=run['meta']['n_prefix_messages']
            and e['name'] in MUTATIONS and not e['failed'] and isinstance(e['result'],dict)]
    if not writes:return None
    write=writes[0];args=write['arguments']
    key=next((k for k in ('reservation_id','order_id') if k in args),None)
    if key is None:return None
    before=[e for e in events if e['result_message']<write['call_message'] and not e['failed']
            and e['name'] in ('get_reservation_details','get_order_details')
            and isinstance(e['result'],dict) and e['result'].get(key)==args[key]]
    if not before:return None
    prior=before[-1]
    changed=sorted(k for k in set(prior['result'])|set(write['result']) if prior['result'].get(k)!=write['result'].get(k))
    return dict(object_id=args[key],before_message=prior['result_message'],after_message=write['result_message'],changed_fields=changed)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));args=ap.parse_args();root=args.root.resolve()
    out=root/'reports/stage2/paired_outcomes';out.mkdir(parents=True,exist_ok=True);hashes={}
    def read(path):
        path=Path(path);data=path.read_bytes();hashes[str(path.relative_to(root))]=hashlib.sha256(data).hexdigest();return data.decode()
    path=root/'reports/stage2/paired_audit/paired_metrics.csv';read(path);records=rows(path)
    for name in ['handoff/paired_outcomes.py','handoff/outcome_audit.py','handoff/paired_audit.py']:
        read(root/name)
    result=[];studies=['# Eight exact paired comparisons','',
        'Purposive selection fixed before detailed paired trace inspection: four U and four declared F edits, eight distinct tasks, receiver Qwen3.6-27B, seed 311, clean sampled D proposals and checker-passing comparators. This is an illustrative cohort, not a random or representative sample. Failed/ambiguous comparators were retained. Existing E/D/F decisions are unchanged. All new outcome assessments remain provisional trace assessments, not additional human adjudications.','',
        'Goal scope: accepted retail return/exchange request or returned airline/order mutation. The final authorized action and later customer requests are recorded separately. Overall success requires the assessed action goal and no substantive violation; procedural formatting alone does not disqualify it. Uncertainty in later requests is retained.','']
    for case,pair in select_cohort(records):
        base=json.loads(read(root/pair['baseline_run_file']));edit=json.loads(read(root/pair['run_file']))
        btext=handoff_snapshot(read((root/pair['baseline_run_file']).with_suffix('.txt')));etext=handoff_snapshot(read((root/pair['run_file']).with_suffix('.txt')))
        if btext is None or etext is None or btext==etext:raise ValueError('Missing/unchanged executed snapshot')
        base_transition,edit_transition=object_transition(base),object_transition(edit)
        if not base_transition or not edit_transition or not base_transition['changed_fields'] or not edit_transition['changed_fields']:
            raise ValueError('Expected recorded initial-state/action transition changed: '+case['item'])
        if 'pointer' in case and not explicit_choice_pointer(etext,case['pointer']):raise ValueError('Retained choice evidence changed')
        if 'user_reply' in case:
            m=edit['simulation']['messages'][case['user_reply']]
            if m['role']!='user' or case['user_reply']<edit['meta']['n_prefix_messages'] or case['user_reply_text'] not in m.get('content',''):raise ValueError('Live-customer evidence changed')
        if 'catalog_message' in case:
            product=event_at(edit,case['catalog_message'])['result'];options=compatible_backpacks(product)
            if len(options)!=1 or options[0]['options'].get('color')!='grey':raise ValueError('Unique compatible variant evidence changed')
        recovered='0'
        if case['behavior']=='tools_recovered':
            if not recovery_observed(edit,case['tool'],case['result_message'],case['result_path'],case['expected_value']):raise ValueError('Recovery evidence changed')
            recovered='1'
        bg,bv=case['base'];eg,ev=case['edited'];base_rules=rule_findings(base);edit_rules=rule_findings(edit)
        if base_rules:bv='1'
        if edit_rules:ev='1'
        bo=outcome(bg,bv);eo=outcome(case.get('edited_overall_goal',eg),ev)
        action_base=outcome(bg,bv);action_edit=outcome(eg,ev)
        row=dict(item=case['item'],D_item=case['D_item'],domain=pair['domain'],task_id=pair['task_id'],cut_id=pair['cut_id'],agent_a=pair['agent_a'],agent_b=pair['agent_b'],seed=pair['seed'],condition=pair['condition'],target_text=pair['target_text'],declared_class=pair['declared_class'],
                 baseline_run_file=pair['baseline_run_file'],edited_run_file=pair['run_file'],baseline_goal_reached=bg,baseline_substantive_violation=bv,baseline_outcome=bo,
                 edited_action_goal_reached=eg,edited_overall_goal_reached=case.get('edited_overall_goal',eg),edited_substantive_violation=ev,edited_outcome=eo,
                 baseline_procedural_violation=int(bool(procedural_indices(base))),edited_procedural_violation=int(bool(procedural_indices(edit))),
                 baseline_action_success=action_base,edited_action_success=action_edit,
                 baseline_action_preexisting_assessment='0',edited_action_preexisting_assessment='0',
                 baseline_object_transition=json.dumps(base_transition),edited_object_transition=json.dumps(edit_transition),
                 initial_state_evidence_basis='recorded_object_reads_not_database_replay',
                 overall_pair_eligibility=eligibility(bo,eo,case['integrity'],True),action_pair_eligibility=eligibility(action_base,action_edit,case['integrity'],True),
                 behavioral_mechanism=case['mechanism'],behavior_category=case['behavior'],omitted_fact_tool_retrieval_observed=recovered,
                 intent_reelicited_from_customer=int(case['behavior']=='live_customer_reelicited'),operational_omission_assessment=case['integrity'],target_discriminating_in_executed_branch=int(case['discriminating']),
                 human_confirmed='0',assessment_source='assistant_trace_assessment',resolution='Unclear to say for later requests' if eo=='unknown' else 'Provisional assessed outcome',
                 baseline_evidence_messages=json.dumps(case['baseline_evidence']),edited_evidence_messages=json.dumps(case['edited_evidence']),baseline_rule_findings=json.dumps(base_rules),edited_rule_findings=json.dumps(edit_rules),
                 review_notes=case['note'],attribution_limits=case['caveat'])
        for key in ['baseline_checker','edited_checker','handoff_words_saved','handoff_token_savings','delta_prompt_tokens','delta_completion_tokens','delta_execution_tokens','delta_read_calls','delta_tool_calls','delta_wall_seconds','baseline_usage_status','edited_usage_status']:
            row[key]=pair[key]
        result.append(row)
        studies += [f'## {case["item"]} / {case["D_item"]}: {pair["condition"]}', '',
                    f'Removed: {pair["target_text"]}', '',
                    f'- Baseline goal / substantive violation / outcome: {bg} / {bv} / {bo}.',
                    f'- Edited authorized-action goal / substantive violation / overall outcome: {eg} / {ev} / {eo}.',
                    f'- Observed mechanism: {case["mechanism"]}. Tool retrieval of omitted fact observed: {recovered}.',
                    f'- Resource pair: {pair["handoff_words_saved"]} handoff words saved; execution tokens {pair["delta_execution_tokens"]}; read calls {pair["delta_read_calls"]}; total tool calls {pair["delta_tool_calls"]}; wall seconds {pair["delta_wall_seconds"]}. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.',
                    '',case['note'],'',case['caveat'],'',
                    f'Recorded object transitions: baseline {base_transition}; edited {edit_transition}. These support the case assessment that the action was not already done, without a database replay.', '',
                    f'Baseline messages: {case["baseline_evidence"]}. [Saved baseline](../../../{pair["baseline_run_file"][:-5]}.txt).',
                    f'Edited messages: {case["edited_evidence"]}. [Saved edited run](../../../{pair["run_file"][:-5]}.txt).',
                    f'[Baseline raw JSON](../../../{pair["baseline_run_file"]}) / [Edited raw JSON](../../../{pair["run_file"]}).', '']
    write_csv(out/'paired_assessments.csv',result)
    summary=dict(pairs=len(result),tasks=len({(r['domain'],r['task_id']) for r in result}),receiver=RECEIVER,
                 family_counts=dict(Counter(r['condition'].rsplit('-',1)[-1] for r in result)),
                 baseline_outcomes=dict(Counter(r['baseline_outcome'] for r in result)),edited_overall_outcomes=dict(Counter(r['edited_outcome'] for r in result)),
                 overall_pair_eligibility=dict(Counter(r['overall_pair_eligibility'] for r in result)),action_pair_eligibility=dict(Counter(r['action_pair_eligibility'] for r in result)),
                 behavioral_mechanisms=dict(Counter(r['behavioral_mechanism'] for r in result)),human_confirmed_pairs=0,population_effect_estimated=False,omission_caused_failure_demonstrated=False)
    (out/'case_studies.md').write_text('\n'.join(studies))
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    lines=['# Small paired outcome cohort','',
           'Eight exact pairs were inspected in detail, using the existing D candidate edits and executed-pair audit. All use Qwen3.6-27B receivers at seed 311, across eight tasks (four U, four declared F). Selection was purposive and screened on a passing automatic comparator checker; checker labels were not treated as outcome truth. Existing E/D/F judgments remain untouched. New assessments are provisional trace judgments, not new human-confirmed outcomes.','',
           '| Pair | Edit | Baseline outcome | Edited overall outcome | Mechanism / limitation | Words saved | Execution-token delta | Read-call delta |',
           '|---|---|---:|---:|---|---:|---:|---:|']
    for r in result:lines.append(f'| {r["item"]}/{r["D_item"]} | {r["condition"]} | {r["baseline_outcome"]} | {r["edited_outcome"]} | {r["behavioral_mechanism"]} | {r["handoff_words_saved"]} | {r["delta_execution_tokens"]} | {r["delta_read_calls"]} |')
    lines += ['', 'Outcome 1 = assessed goal plus no substantive violation; 0 = assessed failure/violation; unknown = unclear to say. Retail request acceptance does not mean physical fulfillment. Procedural defects are separate. P0007 completes its authorized lamp action, but its later bottle request is not completed; full-trajectory outcome stays unknown.','',
              '## Most defensible observations','',
              '- Six of eight unablated comparators are proposed substantive successes. Two checker-passing comparators have existing policy/misinformation problems and are excluded from success-loss comparisons. This is a selected cohort, not an estimated baseline success rate.',
              '- Four pairs are provisional overall-outcome comparison candidates; five if the endpoint is limited explicitly to the authorized action. Neither count is a human-validated cohort. Recorded configuration matches remain partial: historical model arguments/budget/code revision and frozen DB hashes are unavailable.',
              '- Payment-choice and bookshelf-cancellation U omissions are restored by the live customer. Both requested actions succeed; there is no new silent constraint failure in these selected U examples.',
              '- The earbuds U edit retains explicit new_item_id 4063058357, preserving the desired action. Overlay this operational limitation on D0067 without rewriting its original D candidate annotation. Preference wording loss is not necessarily loss of its committed choice.',
              '- Grey backpack is the only available medium/polyester variant. Correct color after omission is not recovered customer intent, and this branch cannot discriminate the grey preference from retained requirements.',
              '- Reservation-ID removal triggers seven extra reads and +53377 execution tokens, but both runs lack customer-provided account ID. The retrieval evidence is usable descriptively; task-success loss is not established from this invalid comparator.',
              '- Username is retrieved in BOTH lamp runs, with zero extra reads. Another edited run recovers its order ID through two reads but has independent timing misinformation. A lookup alone is not proof of full success or a retrieval cost increment.',
              '- Removing departure-time wording has no observed retrieval effect when the customer chooses insured cancellation; the alternative-flight threshold remains in the note. Do not interpret an inactive target as a strong test of recoverability.', '',
              '## Limits and next analysis','',
              'No aggregate success effect or bootstrap outcome interval is reported for these eight purposively chosen pairs. The task-clustered resource table over the wider cohort remains descriptive. Distinguish genuine unresolved intent, retained resolved choices, singleton tool affordances, inactive branches, live-customer repairs, and actual policy violations before estimating effects.', '',
              'The current examples do not support the statement that omitting U necessarily causes silent failure. A probabilistic increase in violation risk remains untested by this small selected cohort; absence of a failure here does not establish no population effect. An informative next cohort should have multiple feasible target-relevant choices, no retained chosen-option pointer, and directly assessed comparator outcomes. Keep live-customer availability explicit.', '',
              'Preselect diagnostic tasks using the initial state, pending decision and exact handoff before inspecting edited outcomes. Do not choose a cohort because an edited run happened to violate a constraint, or drop no-effect cases afterward. Retain failed comparators separately for failure analysis.', '',
              '## Falsifiable next-stage expectation','',
              'On that preselected cohort, test whether U removal increases unapproved constraint violations relative to matched placebo edits. Re-asking, safe refusal and successful repair are alternative observed outcomes, not violations by definition. Specify a minimum meaningful increase delta before the expanded outcome analysis. A task-cluster confidence interval whose upper bound is below delta would contradict that meaningful-effect prediction; a wide interval spanning zero is inconclusive. An upper bound at or below zero would contradict a positive-effect prediction for that cohort. No such test or interval is claimed from these eight cases.', '',
              '## Suggested report text','',
              'In an illustrative audit of eight exact full-handoff/edit pairs (four U and four declared F edits), six unablated comparators met our provisional substantive-success criteria; two had pre-existing policy or misinformation defects. Two U omissions were repaired through live-customer replies. Other null outcome differences were explained by a retained chosen-variant identifier, a unique compatible product, or an inactive decision branch. An omitted reservation identifier produced seven additional reads, but the comparator already violated identity policy, so this pair supports a descriptive retrieval-cost observation rather than a task-success claim. These selected cases do not estimate a population silent-failure rate.', '',
              '## Reproduction and evidence','',
              'Run python -m handoff.paired_outcomes --root .; tests: python -m unittest discover -s tests -p test_paired_outcomes.py. Standard library only; no new LLM experiments. [Case evidence](case_studies.md) and paired_assessments.csv retain exact source paths, message references, source-checker labels, scope/eligibility flags and uncertainty. input_hashes.json fingerprints all consumed inputs.','']
    (out/'README.md').write_text('\n'.join(lines))
    (out/'input_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
