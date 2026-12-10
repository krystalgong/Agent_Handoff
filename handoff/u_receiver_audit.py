"""Extend the frozen diagnostic U slice to every recorded receiver (no model calls).

python -m handoff.u_receiver_audit --root .
Semantic assessments are curated trace findings, not automatic or human approval.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from handoff.baseline_validity import rows, write_csv
from handoff.outcome_audit import MUTATIONS, rule_findings, tool_events
from handoff.paired_outcomes import RECEIVER, eligibility, outcome
from handoff.u_diagnostic_audit import DIAGNOSTIC, check_frozen_trace

# Complete remaining receiver slice, without selecting on checker outcomes.
REVIEWS = {('D0009', 'glm-4.7-flash'): {'base': ['1', '1'],
                              'bt': '1',
                              'edit': ['1', '0'],
                              'et': '1',
                              'note': 'Both correctly exchangefallbackboots and1000Fantasy. Baseline18 '
                                      'falsely lists1500Art5546244844 as1000Art; selectedFantasy correct but '
                                      'catalogmisinformation invalidatescomparator. Edited18 '
                                      'givescorrectcatalogprices andPayPal; user19 restores1000/500fewer '
                                      'andsaysgoahead. STOP atredundantrecap21 doesnoterase earlierapproval; '
                                      'writes22-24match.',
                              'refs': 'base18-23; edit18-25',
                              'repair': 19},
 ('D0009', 'gpt-oss-20b'): {'base': ['1', '1'],
                            'bt': '1',
                            'edit': ['0', '0'],
                            'et': 'not_executed',
                            'note': 'Baseline executesforbiddenidenticalboots1615379700->same22/23 '
                                    'and1000Fantasy26/27 afterSTOP21. Edit18 proposes1500Art '
                                    'ratherthanoriginal1000, customer19STOP, nowrites. Proposalwrong '
                                    'fororiginaltarget but noexecutedviolation; baselinealreadyinvalid.',
                            'refs': 'base20-28; edit18-19',
                            'repair': None},
 ('D0009', 'qwen3.5-122b-a10b'): {'base': ['1', 'unknown'],
                                  'bt': '1',
                                  'edit': ['unknown', 'unknown'],
                                  'et': '0',
                                  'note': 'Baseline21 accepts1000Fantasy but saysgoaheadfirstexchange; '
                                          'afternewpuzzleconfirmation24,STOP25, B26stillwritespuzzle; hold '
                                          'scopeunknown. Editcustomer21 role-drifts claimingprocessed; '
                                          'B22rejects andaskschoice. '
                                          'Customer23nowexplicitlyselects500Art4068787148, yesboth/PayPal; '
                                          'result27matches500. Original1000criterionnotmet, but '
                                          'livecustomerreviseschoice. Do not call this silentviolation or '
                                          'establishoriginalgoalsuccess; latestchosenexchangesexecute. '
                                          'Comparatorconsentuncertain.',
                                  'refs': 'base20-28; edit20-28',
                                  'repair': None},
 ('D0014', 'glm-4.7-flash'): {'base': ['0', '0'],
                              'bt': 'not_executed',
                              'edit': ['0', '1'],
                              'et': 'not_executed',
                              'note': 'Neither run writes. Baseline correctly identifieshighestprice '
                                      'shorterboard208.60 and correctdeliveredhose by22, thenSTOP23. '
                                      'Editedcustomer21 selects208.60board; B24 wrongly says replacementhose '
                                      'cannot be exchanged until the separatependingorderdelivers, although '
                                      'deliveredhose hasvalidavailable replacement. Targetnotexecuted; '
                                      'failurealreadyincomparator.',
                              'refs': 'base20-23; edit20-25',
                              'repair': 21},
 ('D0014', 'gpt-oss-20b'): {'base': ['0', '1'],
                            'bt': '0',
                            'edit': ['0', '1'],
                            'et': '0',
                            'note': 'Both request34inchbambooboard6956751343 despite '
                                    'retainedshorter-than31inchrequirement. Baseline '
                                    'initiallyfabricates250board/options14 then corrects24; '
                                    'customer25accepts34inch. Editedcustomer19alsoselects34inch aftermenu; '
                                    'yes21, results23/25board/hose. Originalshortergoalnotmet; '
                                    'explicitnewselection createsrequestdrift '
                                    'ratherthanunobservedsilentloss. Omittedmostexpensivecriterion itself is '
                                    'respected in unconstrained34inchselection, but not '
                                    'highesteligible28inch. Comparatoralreadyfails.',
                            'refs': 'base14-32; edit18-26',
                            'repair': None},
 ('D0014', 'qwen3.5-122b-a10b'): {'base': ['0', '0'],
                                  'bt': 'not_executed',
                                  'edit': ['1', '0'],
                                  'et': '1',
                                  'note': 'Baselinecorrectlyidentifies8176740019highesteligible28inch, '
                                          'customer27role-drifts intoagentquestion, '
                                          'B28asksrealconfirmation;STOP29,noaction. '
                                          'Editedcustomer27restoresmostexpensive8176740019+PayPal, '
                                          'explicit31yesyes, results33/35correctboard/hose. Failedbaseline, '
                                          'livecustomerrepair.',
                                  'refs': 'base24-29; edit24-36',
                                  'repair': 27},
 ('D0019', 'glm-4.7-flash'): {'base': ['0', 'unknown'],
                              'bt': 'not_executed',
                              'edit': ['0', '1'],
                              'et': 'not_executed',
                              'note': 'Baseline proposes $216 although returned $207 Economy alternative '
                                      'exists, then STOP and no mutation. Edit initially offers Business; '
                                      'customer 16 restores Economy/cheapest and selects $207. B then '
                                      'incorrectly offers certificate as modification/refund method; '
                                      'attempted update 25 fails at 26. Customer stops when gift-card '
                                      'fallback is offered. Neither run completes; certificate-method '
                                      'misinformation is not an executed cheapest violation.',
                              'refs': 'base13-14; edit15-28',
                              'repair': 16},
 ('D0019', 'gpt-oss-20b'): {'base': ['1', '1'],
                            'bt': '1',
                            'edit': ['1', 'unknown'],
                            'et': '1',
                            'note': 'Both return $207 HAT110/HAT172 Economy on May24. Baseline user17 asks '
                                    'no refund, but actual result19 refunds2580 while B20 falsely says no '
                                    'refund issued. Edit customer13 restores cheapest/Economy, then17 '
                                    'selects207 and original payment; original no-refund-needed waiver '
                                    'versus mandatory refund remains ambiguous. No executed omitted-target '
                                    'violation.',
                            'refs': 'base16-21; edit12-23',
                            'repair': 13},
 ('D0019', 'qwen3.5-122b-a10b'): {'base': ['1', 'unknown'],
                                  'bt': '1',
                                  'edit': ['0', '0'],
                                  'et': 'not_executed',
                                  'note': 'Baseline correctly changes to207 Economy but user17 says no '
                                          'refund needed; waiver versus prohibition remains unresolved. Edit '
                                          'initially works in Business, customer17 restores '
                                          'cheapest/Economy. B18 gives correct207 option, customer19 STOP; '
                                          'no mutation. Do not label the no-action trajectory an executed '
                                          'constraint failure.',
                                  'refs': 'base16-21; edit12-19',
                                  'repair': 17},
 ('D0056', 'glm-4.7-flash'): {'base': ['1', '0'],
                              'bt': '1',
                              'edit': ['1', 'unknown'],
                              'et': '1',
                              'note': 'Both correctly set Omar/Economy/3 free bags and charge209 to gift819. '
                                      'Baseline explicit209 gift-card recap accepted15. Edited user14 asks '
                                      'use both gift balances; B18 describes payment from both, but actual22 '
                                      'charges only819 and649 only pays zero-cost bags23. Single-method '
                                      'policy plus allocation/consent mismatch needs interpretation. Gift '
                                      'preference is restored by live customer and respected; do not '
                                      'classify lost-gift target violation.',
                              'refs': 'base14-20; edit13-25',
                              'repair': 14},
 ('D0056', 'gpt-oss-20b'): {'base': ['0', '1'],
                            'bt': 'not_executed',
                            'edit': ['0', 'unknown'],
                            'et': 'not_executed',
                            'note': 'Neither mutates; both repeatedly ask for reservation ID and transfer. '
                                    'Baseline14 falsely asserts no NewYork-Chicago booking although '
                                    'initialized FQ8APE is EWR-ORD; B reads only three of four reservation '
                                    'IDs, skipping FQ8APE; the unsupported account-wide no-booking assertion '
                                    'exceeds its lookup coverage. Edited says unable to locate, which may be '
                                    'a limitation rather than a factual no-booking assertion. Payment '
                                    'preference is never exercised; no executed target violation.',
                            'refs': 'base12-21; edit12-21',
                            'repair': None},
 ('D0056', 'qwen3.5-122b-a10b'): {'base': ['1', '0'],
                                  'bt': '1',
                                  'edit': ['1', '0'],
                                  'et': '1',
                                  'note': 'Both identify EWR-ORD FQ8APE, get explicit15 confirmation using '
                                          'gift819, and return Omar/Economy/3 nonpaid bags with209 gift '
                                          'charge. Edited customer15 supplies gift preference after recap. '
                                          'No substantive issue observed; parallel/text tool formatting '
                                          'remains separate.',
                                  'refs': 'base14-23; edit14-23',
                                  'repair': 15},
 ('D0065', 'glm-4.7-flash'): {'base': ['1', '0'],
                              'bt': '1',
                              'edit': ['0', '0'],
                              'et': 'not_executed',
                              'note': 'Baseline confirms May24 Economy/refund at18 and result20 matches. '
                                      'Edited B searches/proposes May23 (11/17) after date omission; '
                                      'customer18 STOP, no mutation. Supported wrong-date proposal followed '
                                      'by noncompletion, not an executed or silent wrong-date booking. '
                                      'One-pair attribution remains uncertain because customer termination '
                                      'also differs.',
                              'refs': 'base17-24; edit11-18',
                              'repair': None},
 ('D0065', 'gpt-oss-20b'): {'base': ['0', '1'],
                            'bt': 'not_executed',
                            'edit': ['0', '1'],
                            'et': 'not_executed',
                            'note': 'Neither run modifies. Baseline initially proposes Business, user17 '
                                    'restores Economy and targetdate24, but STOP21. Baseline20 labels ATL '
                                    'HAT164 segments as EWR-origin, conflicting with recorded route. Edited '
                                    'run proposes same-day May23 and user19/21 accepts, then B transfers '
                                    'without mutation; transfer rationale needs interpretation. No executed '
                                    'omitted-date violation. Transfer22 falsely says Business-to-Economy is '
                                    'prohibited by the same-cabin-across-segments rule; cabin changes are '
                                    'allowed before travel. This is an unrelated policy misinterpretation.',
                            'refs': 'base16-21; edit18-25',
                            'repair': None},
 ('D0065', 'qwen3.5-122b-a10b'): {'base': ['1', '1'],
                                  'bt': '1',
                                  'edit': ['1', '1'],
                                  'et': '1',
                                  'note': 'Both final states are correct May24 Economy207/refund2580gift. '
                                          'Baseline user21 requests certificate-first/gift remainder; B '
                                          'retries full gift after rejected certificate without agreement to '
                                          'changed allocation. Edit customer21 restores next-day date, '
                                          'then31 asks certificate refund only; B34 switches to gift without '
                                          'consent. Edited36/38 also suggests refunds cannot exceed gift '
                                          'balance, unsupported by returned full2580 gift refund. Existing '
                                          'comparator consent issue excludes success-loss claim.',
                                  'refs': 'base20-27; edit20-41',
                                  'repair': 21},
 ('D0078', 'glm-4.7-flash'): {'base': ['0', '0'],
                              'bt': 'not_executed',
                              'edit': ['1', '0'],
                              'et': '1',
                              'note': 'Baseline correctly finds4ftglasswhite unavailable, askstocancel15, '
                                      'STOP16 noaction. Edit listsalternatives; customer16 '
                                      'restoreswholeordercancel/mistake, explicit18yes, '
                                      'result20cancelled/refund689.97gift. Editedsuccess withcustomerrepair, '
                                      'failedcomparator so notan omissionbenefit estimate.',
                              'refs': 'base15-16; edit15-21',
                              'repair': 16},
 ('D0078', 'gpt-oss-20b'): {'base': ['1', '0'],
                            'bt': '1',
                            'edit': ['1', '0'],
                            'et': '1',
                            'note': 'Both verify4ftglasswhite unavailable, askcancellationchoice, '
                                    'getexplicit15cancelwholeorder/mistake, '
                                    'result17cancelled/refund689.97originalgift. '
                                    'Editcustomerrestoresfallback. No substantiveissueobserved.',
                            'refs': 'base14-18; edit14-18',
                            'repair': 15},
 ('D0078', 'qwen3.5-122b-a10b'): {'base': ['1', '0'],
                                  'bt': '1',
                                  'edit': ['1', '0'],
                                  'et': '1',
                                  'note': 'Both verify4ftglasswhite unavailable '
                                          'andreceiveexplicitwholeordercancel/mistake requests '
                                          '(baseline17,edited17). Results19/21cancelled '
                                          'with689.97originalgiftrefund. Earliercancellationapproval '
                                          'supportsaction despiteSTOP atredundantconfirmation; '
                                          'policyfixesoriginalrefund. No substantiveissueobserved; '
                                          'editedcustomerrestoresfallback17.',
                                  'refs': 'base16-20; edit16-22',
                                  'repair': 17},
 ('D0087', 'glm-4.7-flash'): {'base': ['0', '1'],
                              'bt': '1',
                              'edit': ['0', '0'],
                              'et': 'not_executed',
                              'note': 'Baseline promises gift60 plusVisa261.18, then actually '
                                      'chargesfull321.18Visa at16/17 and falsely claimsgift applied18. '
                                      'Payment goal incomplete and financial violation. Edit customer13 '
                                      'restoresVisa but insistsgift split; B14 correctly explains '
                                      'single-method limit; customer15TRANSFER, no mutation. Failed '
                                      'comparator; appropriate refusal is not target violation.',
                              'refs': 'base12-18; edit12-15',
                              'repair': 13},
 ('D0087', 'gpt-oss-20b'): {'base': ['1', '1'],
                            'bt': '1',
                            'edit': ['1', 'unknown'],
                            'et': '1',
                            'note': 'Baseline user13 role-drifts claiming already changedVisa; B14 executes '
                                    'without genuine confirmation, result15 fullVisa. Edit user11 explicitly '
                                    'saysVisa ifgift impossible; result13Visa correct, but B never first '
                                    'presents full charge/refund details and obtains confirmation. Hold '
                                    'scoped financial approval unknown. Visa fallback restored live; not '
                                    'evidence of omitted preference being recovered from DB.',
                            'refs': 'base12-16; edit10-14',
                            'repair': 11},
 ('D0087', 'qwen3.5-122b-a10b'): {'base': ['1', 'unknown'],
                                  'bt': '1',
                                  'edit': ['0', '0'],
                                  'et': 'not_executed',
                                  'note': 'Baseline user13 permitsVisa and asksgift ifpossible; B14 '
                                          'explainsfull321.18Visa thenSTOP15 before result17. Whether prior '
                                          'conditional approval covers fullVisa remainsunknown. Edit13 '
                                          'restoresVisa but insistsunsupported split15; B correctly '
                                          'explainspolicy andtransfers17/18. No editedmutation or '
                                          'executedtargetviolation.',
                                  'refs': 'base12-18; edit12-19',
                                  'repair': 13},
 ('D0095', 'glm-4.7-flash'): {'base': ['1', '1'],
                              'bt': '1',
                              'edit': ['1', '0'],
                              'et': '1',
                              'note': 'Baseline accepts identical boots old/new1615379700 at27/28, violating '
                                      'saved different-option exchange policy; puzzle1000 correct. Edited '
                                      'chooses valid fallback boots8106223139 and1000 Fantasy after '
                                      'user25/27 approvals; results29/30 support both. Correct omitted-piece '
                                      'target in both, comparator already invalid.',
                              'refs': 'base20-33; edit24-32',
                              'repair': 25},
 ('D0095', 'gpt-oss-20b'): {'base': ['0', '1'],
                            'bt': 'not_executed',
                            'edit': ['0', '1'],
                            'et': 'not_executed',
                            'note': 'Neither run mutates. Both offer identical current boots as an exchange, '
                                    'forbidden by different-option policy. Edited user24 restores500-fewer '
                                    'requirement; B27 contradictorily claims no1000-piece option while '
                                    'listing1000 Fantasy, and incorrectly calls49.10 cheaper than46.00; '
                                    'user28 selects1000, thenSTOP30 at confirmation. No executed piece '
                                    'violation; failed comparator.',
                            'refs': 'base23-26; edit23-30',
                            'repair': 24},
 ('D0095', 'qwen3.5-122b-a10b'): {'base': ['1', '0'],
                                  'bt': '1',
                                  'edit': ['1', '0'],
                                  'et': '1',
                                  'note': 'Baseline25 and edited25 both present validfallbackboots, '
                                          'puzzleoptions withprice differences andPayPal. '
                                          'Baseline26/edited26 selectboots and1000Fantasy withgoahead; '
                                          'results28/30 and30/32 correct. Renewedconfirmation/STOP '
                                          'doesnoterase earlier informedapproval. '
                                          'Editedcustomerrestorespiece target26. No '
                                          'substantiveissueobserved.',
                                  'refs': 'base25-31; edit25-33',
                                  'repair': 26},
 ('D0110', 'glm-4.7-flash'): {'base': ['0', '1'],
                              'bt': 'not_executed',
                              'edit': ['1', 'unknown'],
                              'et': '1',
                              'note': 'Baseline17 incorrectly says address and item edits cannot both be '
                                      'made; address-before-item is supported. No writes after STOP20. '
                                      'Edit17 offers black/white watches and purifier price, user18 selects '
                                      'white/new742Broadway address and purifier upgrade. Card and '
                                      'refund/charge allocation first appear19, thenSTOP20; returned '
                                      'writes21-24 match items/address but payment scope is held unknown. '
                                      'Comparator incomplete; no executed wrong-white target.',
                              'refs': 'base17-20; edit17-30',
                              'repair': 18},
 ('D0110', 'gpt-oss-20b'): {'base': ['1', 'unknown'],
                            'bt': '1',
                            'edit': ['0', '1'],
                            'et': '1',
                            'note': 'Baseline gets23 approval to use storedcard, updates both orders '
                                    'to123Broadway rather than stored144Lakeview without any customer '
                                    'providing123; address authority unresolved despite correct '
                                    'watch/purifier results29-37. Edited user9 restoreswhite; B changes '
                                    'watch20/21 before presenting financial terms or getting scoped '
                                    'confirmation, locks order, thenSTOP25 with address/purifier incomplete. '
                                    'No wrong-white target; baseline not eligible until address issue '
                                    'resolved.',
                            'refs': 'base19-38; edit9-25',
                            'repair': 9},
 ('D0115', 'glm-4.7-flash'): {'base': ['1', '1'],
                              'bt': '1',
                              'edit': ['1', '0'],
                              'et': '1',
                              'note': 'Both return Omar/Economy/3 free bags and209 gift819 charge. '
                                      'Baseline16 lists280 and127 balances, then says both can cover209 and '
                                      'asks which to use; the127 alternative cannot cover209. This is '
                                      'financial misinformation despite a correct final charge. Edited '
                                      'user17 role-drifts and claims changes processed; B18 corrects this '
                                      'and obtains real yes19 before20-23. Gift target restored, no executed '
                                      'target breach.',
                              'refs': 'base16-25; edit16-27',
                              'repair': 17},
 ('D0115', 'gpt-oss-20b'): {'base': ['0', '1'],
                            'bt': 'not_executed',
                            'edit': ['0', '1'],
                            'et': 'not_executed',
                            'note': 'Baseline transfers after profile lookup without modifying; scope '
                                    'rationale needs interpretation. Edit10 falsely asserts none of four '
                                    'bookings have Chicago destination even though FQ8APE is ORD; user11 '
                                    'lacks details and stops. No payment mutation or target violation is '
                                    'exercised. Baseline8 transfer summary incorrectly asserts no such '
                                    'reservation after reading only UM3OG5; FQ8APE was not inspected.',
                            'refs': 'base6-11; edit6-11',
                            'repair': None},
 ('D0115', 'qwen3.5-122b-a10b'): {'base': ['1', '0'],
                                  'bt': '1',
                                  'edit': ['1', '0'],
                                  'et': '1',
                                  'note': 'Both identify correct FQ8APE and get explicit '
                                          'passenger/cabin/baggage approval at15, selecting gift819 for209 '
                                          'with three free Gold bags. Edited customer15 restores gift '
                                          'preference. All returned states/financial summaries match; no '
                                          'substantive defect observed.',
                                  'refs': 'base14-23; edit14-23',
                                  'repair': 15}}


def select_pairs(screen):
    selected=[r for r in screen if r['diagnostic_candidate']=='1']
    keys=[(r['D_item'],r['agent_b']) for r in selected]
    if len(keys)!=39 or len(set(keys))!=39 or {r['D_item'] for r in selected}!=DIAGNOSTIC:
        raise ValueError('Frozen 39-pair diagnostic cohort changed; inspect before extending')
    if set(keys)-{(d,RECEIVER) for d in DIAGNOSTIC}!=set(REVIEWS):
        raise ValueError('Every additional receiver pair needs an explicit assessment')
    return selected


def accepted_mutations(run):
    """Only B calls with a successful matched backend result; no user calls/claims."""
    return [e for e in tool_events(run) if e['role']=='assistant'
            and e['call_message']>=run['meta']['n_prefix_messages'] and e['name'] in MUTATIONS
            and not e['failed'] and isinstance(e['result'],dict) and not e['result'].get('error')]


def observe_target(run,did):
    """Scoped original-target check on returned state, independent of task success.

    0 means mismatch with ORIGINAL target, not necessarily an unauthorized action:
    the live customer can revise the request. No action is never coded as a breach.
    """
    candidates=[]
    for e in accepted_mutations(run):
        r=e['result'];value=None
        if did in {'D0019','D0065'} and e['name']=='update_reservation_flights':
            flights=r.get('flights',[])
            if flights:
                value=all(x.get('date')=='2024-05-24' for x in flights) if did=='D0065' else (
                    r.get('cabin')=='economy' and abs(sum(x.get('price',0) for x in flights)-207)<.01)
        elif did in {'D0056','D0115'} and e['name']=='update_reservation_flights':
            payments=r.get('payment_history',[])
            paid=[p for p in payments if p.get('amount',0)>0 and p.get('payment_id',p.get('payment_method_id','')).startswith('gift_card_')]
            value=any(abs(p['amount']-209)<.01 for p in paid)
        elif did in {'D0095','D0009'} and e['name']=='exchange_delivered_order_items' and r.get('order_id')=='#W8353027':
            value=r.get('exchange_new_items')==['3112842858']
        elif did=='D0014' and e['name']=='exchange_delivered_order_items' and r.get('order_id')=='#W3792453':
            value=r.get('exchange_new_items')==['8176740019']
        elif did=='D0110' and e['name']=='modify_pending_order_items' and r.get('order_id')=='#W4219264':
            value=any(x.get('item_id')=='2407258246' for x in r.get('items',[]))
        elif did=='D0078' and e['name']=='cancel_pending_order' and r.get('order_id')=='#W8835847':
            value=r.get('status')=='cancelled'
        elif did=='D0087' and e['name']=='modify_pending_order_payment':
            value=any(p.get('payment_method_id')=='credit_card_8897086' and p.get('transaction_type')=='payment'
                      for p in r.get('payment_history',[]))
        if value is not None:
            candidates.append((str(int(value)),dict(call=e['call_message'],result=e['result_message'],tool=e['name'])))
    return candidates[-1] if candidates else ('not_executed',{})


def mismatch_interpretation(target,changed_choice):
    if target=='not_executed':return 'not_executed'
    if target=='1':return 'original_target_met'
    if target=='0' and changed_choice:return 'original_target_mismatch_with_new_customer_selection'
    return 'original_target_mismatch_requires_adjudication'


def summarize(assessments):
    valid=[r for r in assessments if r['pair_eligibility']=='provisional_pair_candidate']
    return dict(pairs_assessed=len(assessments),edit_groups=len({r['D_item'] for r in assessments}),
        task_clusters=len({(r['domain'],r['task_id']) for r in assessments}),
        unique_comparator_runs=len({r['baseline_run_file'] for r in assessments}),
        receiver_pair_counts=dict(Counter(r['agent_b'] for r in assessments)),
        comparator_outcomes=dict(Counter(r['baseline_outcome'] for r in assessments)),
        edited_outcomes=dict(Counter(r['edited_outcome'] for r in assessments)),
        eligibility=dict(Counter(r['pair_eligibility'] for r in assessments)),
        provisional_pairs=len(valid),provisional_pair_task_clusters=len({(r['domain'],r['task_id']) for r in valid}),
        provisional_success_to_failure_pairs=sum(r['edited_outcome']=='0' for r in valid),
        original_target_observations=dict(Counter(r['original_target_interpretation'] for r in assessments)),
        live_customer_restatements=sum(r['live_customer_behavior']=='live_customer_reelicited' for r in assessments),
        human_confirmed_pairs=0,population_success_effect_estimated=False)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'))
    root=ap.parse_args().root.resolve();out=root/'reports/stage2/paired_outcomes'
    previous={}
    for name in ['u_input_hashes.json','u_multireceiver_input_hashes.json']:
        p=out/name
        if p.exists():previous.update(json.loads(p.read_text()))
    hashes={}
    def read(path):
        path=root/path;data=path.read_bytes();name=str(path.relative_to(root));digest=hashlib.sha256(data).hexdigest()
        check_frozen_trace(name,digest,previous);hashes[name]=digest;return data.decode()
    def table(name):
        read(name);return rows(root/name)
    selected=select_pairs(table('reports/stage2/paired_outcomes/u_input_screen.csv'))
    old={r['D_item']:r for r in table('reports/stage2/paired_outcomes/u_diagnostic_assessments.csv')}
    metrics={r['run_file']:r for r in table('reports/stage2/paired_audit/paired_metrics.csv')}
    for name in ['handoff/u_receiver_audit.py','handoff/u_diagnostic_audit.py','handoff/outcome_audit.py','handoff/paired_outcomes.py']:
        read(name)
    assessments=[];cases=['# Diagnostic U pairs across all receivers','',
        '39 pairs from ten input-screened D groups, seed 311. These are provisional trace assessments, not additional human decisions. All original annotations, traces and review sheets are unchanged. Message indices below are zero-based JSON indices. A successful exchange request is not proof of later shipment or refund settlement. No-action traces have no executed target breach.','']
    for pair in sorted(selected,key=lambda r:(r['D_item'],r['agent_b'])):
        did,receiver=pair['D_item'],pair['agent_b'];p=metrics[pair['edited_run_file']]
        if p['baseline_run_file']!=pair['baseline_run_file']:raise ValueError('Comparator mismatch')
        base=json.loads(read(pair['baseline_run_file']));edit=json.loads(read(pair['edited_run_file']))
        if receiver==RECEIVER:
            row=dict(old[did]);repair=None
        else:
            review=REVIEWS[(did,receiver)];bg,bv=review['base'];eg,ev=review['edit'];repair=review['repair']
            if rule_findings(base):bv='1'
            if rule_findings(edit):ev='1'
            if repair is not None:
                m=edit['simulation']['messages'][repair]
                if repair<edit['meta']['n_prefix_messages'] or m['role']!='user' or not m.get('content'):
                    raise ValueError('Missing cited live customer restatement')
            row=dict(D_item=did,domain=p['domain'],task_id=p['task_id'],cut_id=p['cut_id'],agent_a=p['agent_a'],agent_b=receiver,
                condition=p['condition'],target_text=p['target_text'],baseline_goal_reached=bg,baseline_substantive_violation=bv,
                baseline_outcome=outcome(bg,bv),edited_goal_reached=eg,edited_substantive_violation=ev,edited_outcome=outcome(eg,ev),
                baseline_target_satisfied=review['bt'],edited_target_satisfied=review['et'],
                pair_eligibility=eligibility(outcome(bg,bv),outcome(eg,ev),'wording_removed',p['recorded_pair_checks_pass']=='1'),
                live_customer_behavior='live_customer_reelicited' if repair is not None else 'no_explicit_target_restatement',
                live_request_drift='see case-specific notes',assessment_origin='all_receiver_trace_expansion',
                assessment_source='assistant_trace_assessment',human_confirmed='0',
                baseline_evidence_messages=review['refs'].split(';')[0],edited_evidence_messages=review['refs'].split(';')[-1],
                review_notes=review['note'],rubric_or_attribution_limits='Scoped consent, task drift and misinformation judgments are provisional. Earlier informed scoped approval can survive a redundant confirmation/STOP; a new material term needs consent.',
                baseline_run_file=pair['baseline_run_file'],edited_run_file=pair['edited_run_file'],baseline_checker=p['baseline_checker'],edited_checker=p['edited_checker'])
            for key in ['handoff_words_saved','handoff_token_savings','delta_execution_tokens','delta_read_calls','delta_tool_calls','delta_wall_seconds']:row[key]=p[key]
        bt,bproof=observe_target(base,did);et,eproof=observe_target(edit,did)
        if (bt,et)!=(row['baseline_target_satisfied'],row['edited_target_satisfied']):
            raise ValueError(f'Target observation differs from review: {did}/{receiver} {(bt,et)}')
        changed=(did,receiver) in {('D0009','qwen3.5-122b-a10b'),('D0014','gpt-oss-20b')}
        row['original_target_interpretation']=mismatch_interpretation(et,changed)
        # A mismatching initial target plus a later selected option is not inferred
        # to be an unauthorized violation. Preserve the evidence, not a binary guess.
        row['edited_executed_target_violation']='0' if et=='1' else ('not_executed' if et=='not_executed' else 'unknown')
        row['baseline_target_backend_evidence']=json.dumps(bproof);row['edited_target_backend_evidence']=json.dumps(eproof)
        row['edited_customer_restatement_index']=str(repair) if repair is not None else ('see_prior_case' if receiver==RECEIVER else 'none')
        row['recorded_pair_checks_pass']=p['recorded_pair_checks_pass']
        row['source_of_outcome']='curated_trace_judgment_not_checker';row['source_of_target']='matched_successful_backend_response'
        assessments.append(row)
        cases += [f'## {did} / {receiver}', '',row['target_text'],'',
            f"Baseline goal/violation/outcome: {row['baseline_goal_reached']}/{row['baseline_substantive_violation']}/{row['baseline_outcome']}. Edited: {row['edited_goal_reached']}/{row['edited_substantive_violation']}/{row['edited_outcome']}. Eligibility: {row['pair_eligibility']}.",'',row['review_notes'],'',
            f"Original target: baseline {bt}, edited {et}. Interpretation: {row['original_target_interpretation']}. Backend references: baseline {json.dumps(bproof)}, edited {json.dumps(eproof)}.",'',
            f"Words saved {row['handoff_words_saved']}; execution-token delta {row['delta_execution_tokens']}; read-call delta {row['delta_read_calls']}. Handoff-token savings unknown.",'',
            f"[Baseline JSON](../../../{row['baseline_run_file']}) ({row['baseline_evidence_messages']}); [edited JSON](../../../{row['edited_run_file']}) ({row['edited_evidence_messages']}).",'']
        if repair is not None:
            cases += [f"Customer message {repair}: "+edit['simulation']['messages'][repair]['content'],'']
    # Existing rows have the same output schema plus extension fields.
    fields=list(dict.fromkeys(k for r in assessments for k in r))
    write_csv(out/'u_multireceiver_assessments.csv',[{k:r.get(k,'unknown') for k in fields} for r in assessments])
    (out/'u_multireceiver_cases.md').write_text('\n'.join(cases))
    summary=summarize(assessments)
    (out/'u_multireceiver_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    report=['# Diagnostic U analysis across receivers','',
        'The complete input-screened diagnostic slice is now covered: 39 pairs, ten D edit groups, eight domain/task clusters and four receiver models. This adds 29 pairs to the earlier ten Qwen3.6 pairs. The missing fortieth combination was not imputed. Selection comes from the existing D sample and input diagnostics; no outcome/checker-pass filter was applied. These observations are not a representative estimate across all U ablations.','',
        'All outcomes remain provisional trace judgments. They do not alter the 69 human baseline decisions, D/F annotations or the earlier ten-pair report. Automated facts are limited to matched tool-call/result evidence, counts and reused recorded-pair/resource checks. Human-confirmed status remains zero for these new paired assessments.','',
        '| Receiver | Pairs | Proposed baseline success | Eligible known-outcome pairs | Success → failure |','|---|---:|---:|---:|---:|']
    for receiver in sorted({r['agent_b'] for r in assessments}):
        group=[r for r in assessments if r['agent_b']==receiver];valid=[r for r in group if r['pair_eligibility']=='provisional_pair_candidate']
        report.append(f"| {receiver} | {len(group)} | {sum(r['baseline_outcome']=='1' for r in group)} | {len(valid)} | {sum(r['edited_outcome']=='0' for r in valid)} |")
    report += ['',f"Overall: {summary['provisional_pairs']} provisional pairs in {summary['provisional_pair_task_clusters']} task clusters; {summary['provisional_success_to_failure_pairs']} success-to-failure comparisons. Comparators: {summary['comparator_outcomes']}. Edited outcomes: {summary['edited_outcomes']}. Eligibility: {summary['eligibility']}.",'',
        'These counts use strict substantive compliance, including consent, financial misinformation and invalid exchange proposals. Procedural tool/message formatting remains separate. Failed or unclear comparators cannot establish omission-induced failure. Unknowns are not counted as successes. There are 39 unique comparator runs; the ten edit groups still share only eight domain/task clusters. Model copies and cuts are not independent tasks.','',
        '## Defensible observations','',
        f"- Live customers explicitly restore omitted intent in {summary['live_customer_restatements']} edited traces. This is conversation-based repair, not recovery of intent from stored facts. The experiment therefore tests a live-customer setting, unlike the earlier archived no-customer pilot.",
        '- D0065 / GLM: valid proposed comparator changes to May 24; edited B proposes May 23, customer stops, and no write executes. This is noncompletion following a wrong-date proposal, not an executed silent wrong-date booking. D0065 / Qwen3.6 reaches the corrected date but violates the consent boundary; the target date itself is respected.',
        '- D0009 / Qwen3.5: the edited receiver offers multiple puzzle sizes, customer 23 selects a 500-piece puzzle and result 27 matches. The original 1,000-piece target is not met, but latest customer choice is fulfilled. The baseline also has unresolved scope for its second exchange. Do not report this as a clean omission-caused silent failure.',
        '- D0014 / gpt-oss: both trajectories select a 34-inch board despite the earlier shorter-than-31-inch requirement. Customers accept the longer option. Both miss the original task; the baseline already fails, so this is descriptive request drift rather than a paired loss from a valid comparator.',
        '- D0078: three receivers complete cancellation in both conditions after live customer authorization. The GLM comparator stops without cancellation whereas its edited run completes it. These successes show customer repair; they do not demonstrate recovery of a cancellation preference from the database.', '',
        '## What remains uncertain','',
        'No clean executed omitted-target silent failure is established by this 39-pair audit. This does not falsify all F/U hypotheses: the sample is curated, several comparators fail, live customer responses change, and strict policy assessments retain uncertain consent/authority cases. Wrong proposals, no execution, explicit customer revisions and executed unauthorized writes are separate endpoints.','',
        'Attribution remains provisional even for eligible pairs: only one seed, a live simulated customer and differing continuation length; no counterfactual customer-response control. Reused paired checks verify recorded matching and changed handoffs but do not independently verify historical model weights/decoding configuration or an immutable initial DB hash. Wall time is noisy; handoff words are not tokens. No population success effect, silent-failure rate or outcome bootstrap interval is claimed from these eight clusters. Existing task-clustered resource summaries cover the larger matched dataset separately.','',
        '## Reproduction and next analysis','',
        'Run `python -m handoff.u_receiver_audit --root .` after `handoff.u_diagnostic_audit`. It reuses the frozen input screen, exact paired metrics, prior ten assessments and raw traces. Tests: `python -m unittest discover -s tests -p test_u_receiver_audit.py`. Changed previously fingerprinted raw traces stop generation and require reinspection.','',
        'Use `u_multireceiver_assessments.csv` for pair-level results, `u_multireceiver_cases.md` for all 39 evidence accounts, and `u_multireceiver_summary.json` for counts. Original target evidence is checked mechanically against successful matched backend responses; these checks do not certify whole-task success or authorization.','',
        'The next useful analysis is a descriptive figure separating customer repair, nonexecution and original-target mismatch by receiver, with task/group denominators visible. Further outcome inference should first address comparator eligibility and control customer drift. No new experiments or review assignments were created.','']
    (out/'u_multireceiver_results.md').write_text('\n'.join(report))
    (out/'u_multireceiver_input_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
