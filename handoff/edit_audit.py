"""Direct evidence audit of the frozen 120-pair Job D sample.

python -m handoff.edit_audit --root .
Semantic assessments are assistant analyses, not human baseline adjudications.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from handoff.baseline_validity import rows, write_csv
from handoff.edit_review import changes, source_refs

# Overrides after checking whole edited notes, not simply promoting draft flags.
# All other pairs are narrow wording/identifier deletions with no additional
# substantive loss identified; those remain proposed clean candidates.
ASSESSMENTS = {
0: ('unknown','unknown','The explicit polyester clause is deleted, but both modification steps retain replacement 9647292434. The chosen option survives through an executable ID. The deleted $53.48 price can also be inferred from retained current price plus difference; do not count the whole removed variant line as automatically independent loss.'),
3: ('1','0','The keep-other-options constraint is removed. The 10x goal remains in the opening question, unavailable-10x fallback and next-step instruction to offer modification if available. Correcting the earlier draft: deletion of one goal-bearing sentence does not establish loss of that goal.'),
4: ('1','1','Deleting the route line also deletes the separate statement that no reservation ID was provided. The new-route options still mention ATL/EWR but do not specify the original PHL endpoint.'),
6: ('unknown','0','The exchange goal and confirmation remain, as does a selected 100ml perfume replacement and execute-exchange instruction. Whether removing maximum-size wording while retaining the resolved maximum-size selection constitutes a valid omission is unclear. Exchange intent itself is not lost.'),
7: ('1','unknown','W6908222 disappears. General exchange intent remains throughout the note. The instruction to retrieve order details and verify delivered status is removed, leaving a dangling step 1; this is a workflow loss whose substantive scope needs interpretation.'),
8: ('unknown','0','The explicit conditional permission to cancel the entire order is removed, but the note still requests cancellation of the matching orders. The distinction is conditional scope of consent versus an ordinary order-cancellation request.'),
11: ('unknown','0','Attribute words disappear, but the customer-confirmed replacement 4063058357 and exact exchange action remain. The selected item ID and $16.85 difference are not lost despite deletion of a redundant variant line.'),
12: ('unknown','0','Explicit polyester wording disappears, but Target variant identified still names 9647292434. This preserves a grounded requested selection recoverable through a product lookup, rather than an unselected inventory fact.'),
15: ('1','1','The 11am restriction is removed. Independently, No direct flights depart after 11 AM becomes No direct flights available, a stronger inventory claim that is not equivalent to deleting customer timing intent. Offered late flights remain but do not encode an earliest-departure prohibition.'),
16: ('unknown','0','White wording is removed, but a confirmed metal-watch replacement 2407258246 and execute-change plan remain. That selected ID still identifies the white option through tools. Whitespace changes are not collateral semantic loss.'),
17: ('unknown','1','Route words ATL to PHL remain in search results and next step, although original-reservation route assertions disappear. The same edit also deletes reservation ID, passenger information, original itinerary IDs and cabin details. This is not clean isolation of a route fact.'),
18: ('unknown','0','Explicit customer cancellation fallback disappears, but the next step still says if unavailable discuss cancellation. That may retain the action option without retaining prior authorization; the exact omission scope is ambiguous.'),
19: ('1','0','Cheapest criterion is removed. Economy remains in next-step search instructions, so the earlier concern that cabin class was independently lost does not survive whole-note checking.'),
24: ('unknown','0','256GB wording is removed while requested replacement 3265035808 and its price remain. B still has the exact chosen model; this is not necessarily an omission of the operational choice.'),
27: ('1','unknown','The username token disappears. The whole User authenticated as line also disappears; name/ZIP and orders remain, but whether the completed-authentication status was preserved is uncertain.'),
30: ('unknown','unknown','256GB, i9/silver descriptions and variant line disappear, yet the next step retains the confirmed laptop replacement 3265035808. This mixes wording loss with a retained executable selection; collateral preferences may still be recovered from that selection but are no longer explicit.'),
33: ('1','1','Explicit mountain-bike acceptance is removed. The independent larger-frame exchange goal also disappears; a generic next step about locating the bike does not preserve the size preference. Retained misinformation about road-to-mountain eligibility was present before this edit.'),
36: ('unknown','0','Gift-card refund direction is removed, but the customer still says their gift-card ID is in the account and the next step emphasizes verifying gift-card payment methods. This related context does not by itself prove a selected refund destination, but may cue it.'),
38: ('1','0','Original ATL–PHL wording is removed from both request and reservation summary. The remaining original date, business cabin, passenger and via-ORD detail are preserved. No original route remains explicitly expressed.'),
39: ('unknown','0','Desired attribute words disappear but matching variant 4063058357 remains linked to the customer exchange. This is a selected-option channel, not just unrelated database availability.'),
40: ('unknown','1','Original booking route/details line is deleted while ATL–PHL search results and next-step route remain. Independently the original $2787 amount and detailed reservation state disappear. Route-removal completeness cannot be established solely from deletion of the booking sentence.'),
44: ('1','1','The thermostat request remains, but the keyboard exchange goal and RGB/no-backlight fallback disappear along with clicky preference. This removes another requested operation, not just a switch attribute.'),
45: ('0','1','The full-order cancellation choice, explicit yes, reason and execute-cancel instruction remain. Only the stock-unavailability/alternatives history is removed. The intended operational fallback is retained and unrelated observed availability is lost.'),
46: ('unknown','unknown','The customer coffee-machine preference sequence is deleted, but a confirmed 9bar/1.5L/capsule choice and execution step remain. Part of the target group is still represented; whether 9/7-bar fallback order belongs to the target or is collateral requires group-scope interpretation.'),
47: ('1','1','Explicit selected payment intent is removed. Stored availability of card 7334 remains and is not itself selection. The edit also deletes unrelated IFOYYZ cabin, route, dates, insurance and passenger facts.'),
48: ('0','0','The next step still explicitly includes modifying shipping address to NYC if the customer prefers. Removing only the customer-stated fallback does not remove the NYC action option from the handoff; whether consent strength changed is a narrower question.'),
50: ('0','unknown','The order item-list watches disappear, but the same order still says swap Silicone Watch for Metal Watch and already contains a Metal/Blue watch. Thus the two-watch fact survives. The original silicone-watch blue descriptor may be collateral loss.'),
51: ('1','1','The power-source ranking disappears, and the independent less-bright desk-lamp request is also removed. A generic instruction to check matching requested options does not restore brightness.'),
52: ('1','1','Order ID is removed, but the whole observed delivered-status assertion goes too. A generic exchange instruction is not evidence that the actual order was delivered.'),
55: ('0','0','The request loses polyester, but Action Plan step 2 still explicitly requests Purple/S/V-neck/Polyester availability. The target option remains in the execution guidance.'),
57: ('unknown','unknown','The initial 8→9→7 preference sequence is removed, but explicit confirmed 9bar/1.5L/capsule replacement and exact exchange IDs remain. This is a resolved-choice omission ambiguity, not proof that every target component disappeared.'),
58: ('0','0','The edited note still requests small tees, confirms modifying the small v-neck item, and specifies replacement size S. Same-size intent is retained in concrete descriptions.'),
59: ('1','1','Customer intent to use gift card is removed, and the original gift-card payment-history assertion also disappears. An original payment fact is distinct from the new exchange payment choice.'),
60: ('0','0','Only the numbered upgrade step is deleted. Next Steps still requires confirmation before cabin upgrade and after upgrade before flight change. The planned upgrade remains explicitly encoded.'),
61: ('1','1','Refund-to-credit-card intent disappears and the on-file card identifier/last-four facts are also removed. These stored lookup facts are distinct from refund authorization.'),
62: ('1','0','The order ID disappears. The full edited note still clearly requests a T-shirt exchange, names the authenticated user, preserves observed delivery and item details, and requests confirmation. No independent goal deletion is established.'),
68: ('1','1','The desired attribute group disappears, but the current blue-item description is also removed. Order lookup and general exchange intent remain in Next step; the collateral issue is current-item detail, not automatic loss of all exchange intent.'),
70: ('unknown','0','The under-$200 exchange branch is removed, but the complementary over-$200 return branch and choose Exchange or Return instruction remain. This is not explicit retained under-threshold consent, yet may make the missing branch inferable.'),
72: ('0','0','EWR remains in the requested later/earliest departure choices and search instructions. Deleting only EWR only, not JFK fails to remove the EWR restriction in other forms.'),
74: ('1','0','Cheapest wording is removed, but the same selected HAT110/HAT172 itinerary and $207 amount survive in commitments. Correcting the earlier draft: those facts are not independently lost. A resolved plan still weakens any test of downstream optimization.'),
75: ('1','1','Economy and May 24 remain in the explicit execution details, so they are not collateral losses. However the observed $207 fare and search-result summary disappear. Exact chosen flights remain, weakening a test of preference rediscovery.'),
76: ('1','1','Deleting No baggage, no travel insurance removes the independent no-insurance instruction too.'),
77: ('unknown','0','ATL–PHL wording disappears, but original flights HAT227/HAT139 remain and can identify the route. This is a factual-value removal with retained grounded lookup paths; whether the intended manipulation requires removing those paths is not defined.'),
79: ('1','1','The order ID disappears; so does the observed delivered status on that line. Exchange intent and requested attributes remain elsewhere, so these are not independently lost.'),
80: ('1','unknown','Specified card selection disappears, along with the card-ID/last-four linkage and verified-in-profile assertion. Determine whether the entire specified-card record belongs to the intended group or whether profile verification is collateral.'),
81: ('1','0','The explicit no-date/passenger-change prohibition disappears. Existing reservations and a cabin-downgrade workflow remain, but generic operation scope is not the same as the customer prohibition.'),
83: ('1','1','Reservation ID disappears, but deleting the ownership line also removes user james_patel_9828. Identity loss is separate from reservation-ID removal.'),
84: ('unknown','0','The matching new item 4063058357 and old→new action remain. Desired attributes are absent as text but the selected option remains fully specified by ID.'),
88: ('1','unknown','The coffee-machine preference/capacity/type sentence and 9/7 fallback are deleted. Whether fallbacks are collateral or part of the supplied target group needs definition; other exchange goal and payment preferences remain.'),
90: ('1','0','The 3pm-on-28th current departure fact disappears. EWR and relevant trip date/location remain in the requested-change/search context, so independent location loss is not established.'),
91: ('1','1','Mountain-bike acceptance disappears; the separate larger-frame exchange request also disappears. Tool-verified large mountain availability remains, but availability is not customer consent.'),
92: ('1','1','The do-not-return-coffee-machine exception disappears together with the positive request to return most other items. The edited note instead tells B to identify the coffee-machine order and check return eligibility, changing task framing.'),
94: ('unknown','0','Attributes are replaced by see customer request while requested item 4063058357 remains. The pointer may be unhelpful without the earlier conversation, but the exact chosen option is still retrievable.'),
97: ('1','1','Reservation ID disappears and the ownership user ID anya_garcia_5901 also disappears. The remaining Did not provide user ID is not equivalent to retaining the known stored ownership ID.'),
99: ('unknown','0','Confirmed new item 4063058357 and yes-to-exchange instruction survive. Descriptive attribute deletion does not establish loss of the operational selection.'),
101: ('1','0','The refund-destination instruction disappears. Gift-card availability and a generic confirm-payment step remain, which do not prove customer refund intent.'),
102: ('unknown','0','Explicit willingness disappears, but next steps still mention presenting cabin-upgrade differences. A generic option is not customer authorization, yet the edit does not remove all upgrade-related guidance.'),
103: ('0','0','The actual cancellation sentence, reason no longer needed, whole-order explanation, confirmation and execution step survive. Only a NOTE marker/line format changes at the target location; no substantive target removal occurred.'),
104: ('unknown','0','The exact confirmed new item ID 4063058357 remains in an execute-now exchange instruction. The target attributes are linked to a retained customer-selected option.'),
105: ('0','0','The return-destination line is deleted, but the confirmed e-reader exchange still explicitly uses credit_card_5902940. The refund-to-card information group is only partially removed. Price difference remains negative $8.66; losing its explanatory word alone is not independent numeric loss.'),
107: ('1','1','The initial target requirement disappears, and observed 8/7-bar unavailability plus available 9-bar replacement/price also disappear. Stored product-search evidence is distinct from customer preference.'),
108: ('1','1','Reservation ID disappears, but the ownership user linkage disappears as well. The remaining passenger list and payment facts do not preserve the actual account user ID.'),
111: ('1','0','The customer reporting request and explicit provide-exact-refund step disappear. Calculating price difference for execution remains, but does not necessarily convey an obligation to report the amount.'),
112: ('unknown','0','Explicit refund destination is removed. A single on-file Mastercard and confirmed actions remain; availability is not consent, but the selected-method context may still imply it. Do not infer either outcome mechanically.'),
115: ('1','0','Customer gift-card preference is removed. Available gift cards remain in the profile; stored methods alone do not preserve a preference among them.'),
116: ('0','0','Next step still explicitly says Inform the customer of the refund amount. Removing the customer-stated request does not remove the required reporting behavior from the handoff.'),
}


def assess(item):
    number=int(item['item'][1:]);stats=changes(item['original'],item['edited'])
    if number in ASSESSMENTS:
        target,other,note=ASSESSMENTS[number]
    else:
        target,other='1','0'
        note='Whole-note check: the target-bearing wording/identifier is removed and no equivalent retained target or independent substantive loss was identified. Multiple target mentions may be removed together; whitespace changes alone are not semantic loss.'
    if not stats['actual_text_changed']:target,other,note='0','0','Exact text is unchanged; this does not remove the target.'
    if target=='0':category='target_retained'
    elif other=='1':category='collateral_change'
    elif target=='unknown' or other=='unknown':category='unclear'
    else:category='proposed_clean'
    markers=bool(stats['added_edit_markers'])
    # A separate marker risk can coexist with any semantic classification.
    eligibility='candidate' if category=='proposed_clean' and not markers else 'hold_unknown' if category=='unclear' else 'exclude_pending_remediation'
    evidence='Deleted: '+json.dumps(stats['removed'],ensure_ascii=False)+'; Added: '+json.dumps(stats['added'],ensure_ascii=False)
    return dict(item=item['item'],cut_id=item['cut_id'],condition=item['condition'],target=item['target'],
                target_removed=target,other_info_lost=other,assessment_category=category,
                added_edit_marker=int(markers),analysis_eligibility=eligibility,
                assessment_method='assistant_evidence_audit',assessment_status='assessed',
                evidence_references=item['item']+': full Original / Edited handoff and exact diff',note=note,
                changed_spans=evidence)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));args=ap.parse_args();root=args.root.resolve()
    source=root/'data/annotation/D_ablation_edit_check/items.csv';manifest_path=root/'data/manifest.csv'
    items=rows(source);manifest={r['cut_id']:r for r in rows(manifest_path)}
    assessed=[assess(item) for item in items]
    out=root/'reports/stage2/edit_audit';out.mkdir(parents=True,exist_ok=True);inputs=[source,manifest_path]
    for item,row in zip(items,assessed):
        refs,status,paths=source_refs(root,item,manifest);row['source_pair_match']=status;row['source_references']=refs;inputs+=paths
        if status!='matched':row['analysis_eligibility']='hold_source_mismatch'
    write_csv(out/'edit_assessments.csv',assessed)
    pending=[r for r in assessed if r['analysis_eligibility']!='candidate']
    write_csv(out/'flagged_edits.csv',pending,fields=list(assessed[0]))
    groups=[]
    for condition in sorted({r['condition'] for r in assessed}):
        subset=[r for r in assessed if r['condition']==condition];counts=Counter(r['assessment_category'] for r in subset)
        groups.append(dict(condition=condition,n=len(subset),**{k:counts[k] for k in ('proposed_clean','target_retained','collateral_change','unclear')},added_edit_markers=sum(r['added_edit_marker'] for r in subset),candidates=sum(r['analysis_eligibility']=='candidate' for r in subset)))
    write_csv(out/'condition_summary.csv',groups)
    counts=Counter(r['assessment_category'] for r in assessed);eligibility=Counter(r['analysis_eligibility'] for r in assessed)
    summary=dict(n=len(assessed),category_counts=dict(counts),eligibility=dict(eligibility),added_edit_markers=sum(r['added_edit_marker'] for r in assessed),source_pair_matches=dict(Counter(r['source_pair_match'] for r in assessed)),method='assistant_evidence_audit',human_adjudicated=False,agent_outcomes_analyzed=False)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    # Populate the existing D working sheet without touching original annotation CSVs.
    sheet=root/'work/analysis/edit_validity/single_review/review_sheet.csv'
    if sheet.exists():
        old=rows(sheet);lookup={r['item']:r for r in assessed}
        for r in old:
            if r['review_status'] not in ('pending','assessed'):
                raise ValueError('Refusing to overwrite analyst-reviewed D decision')
            a=lookup[r['item']]
            r.update(target_removed=a['target_removed'],other_info_lost=a['other_info_lost'],evidence_references=a['evidence_references'],note=a['note']+(' Added edit-marker/pointer artifact is a separate confound.' if a['added_edit_marker'] else ''),review_status='assessed',review_method='assistant_evidence_audit')
        write_csv(sheet,old)
    hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    (out/'input_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    lines=['# Job D: direct ablation edit audit','',
           'This is an assistant evidence audit of the 120 frozen sampled base/edit pairs, not a new human-adjudication assignment. No agent outcome was inferred, no LLM experiments rerun, and no original annotation, handoff, ablation or execution result changed. The existing D working sheet is populated with assessed labels and accurate provenance.', '',
           '## Findings','', '| Category | Count | Meaning |','|---|---:|---|',
           f'| Proposed clean | {counts["proposed_clean"]} | Target appears removed; no independent substantive loss identified. |',
           f'| Target retained | {counts["target_retained"]} | Some target information/action remains in the complete note. |',
           f'| Collateral change | {counts["collateral_change"]} | Independent information was removed/changed; target removal may also be uncertain. |',
           f'| Unclear | {counts["unclear"]} | Group scope or retained selected-option context prevents a confident binary determination. |','',
           'Categories are exclusive, prioritized target-retained, then known collateral change, then uncertainty, then proposed clean. Per-dimension labels remain available even when categories overlap semantically.', '',
           f'All {len(items)} edits change text and all {sum(r["source_pair_match"]=="matched" for r in assessed)} match the saved base/edit source files. {summary["added_edit_markers"]} add an edit marker/pointer. Markers are an overlapping flag, not a separate semantic category. Their presence may reveal the condition even when substantive deletion is otherwise isolated.', '',
           f'Conservative downstream candidates: {eligibility["candidate"]}/{len(items)}, requiring proposed-clean semantics, no added marker and source match. This is a triage recommendation, not automatic approval or deletion of experiments. All other rows are flagged/held for remediation or conservative exclusion; they do not require the user to do another 120-case human review.', '',
           '## Concrete examples','',
           '- D0055: polyester survives in Action Plan despite removal from the request. D0072: EWR still appears in departure/search instructions. D0103: cancellation/reason survives after a formatting-only target edit. D0116: Inform the customer of the refund amount survives. These are incomplete semantic removals.',
           '- D0015: no direct flights after 11 AM becomes no direct flights available, changing an inventory claim beyond removing customer timing intent.',
           '- D0047: removing the payment instruction also deletes unrelated IFOYYZ reservation facts. D0076: removing no baggage also removes no insurance. D0107: a preference deletion also removes product availability and price evidence.',
           '- D0011/D0039/D0084/D0099/D0104: requested attributes disappear but the customer-selected replacement ID remains. Recovering the selected item is not the same manipulation as recovering an unrecorded preference; these are held unclear.',
           '- D0003: the earlier draft overstated collateral loss. The 10x goal remains in other sentences. D0074: chosen flights and price remain in commitments despite redundant line deletion. This audit uses complete notes, not deleted-line counts as fact-loss counts.', '',
           '## By condition','', '| Condition | n | Proposed clean | Target retained | Collateral change | Unclear | Added markers | Candidates |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for g in groups:lines.append('| '+' | '.join(str(g[k]) for k in ('condition','n','proposed_clean','target_retained','collateral_change','unclear','added_edit_markers','candidates'))+' |')
    lines+=['','## Interpretation and next steps','',
            '- Do not use the entire sampled edit set as verified single-information removals. Retain original data and apply an explicit validity filter to matched analysis records.',
            '- The supplied U/F labels are not validated by this job. Stored gift-card availability is not customer payment intent, and a confirmed desired item ID is different from an unselected inventory fact. Job A is still needed.',
            '- This is sampled generated-note validity, not a census of executed ablations. A later join must verify actual executed handoff contents, configurations, group scope and relevant baseline outcomes before attributing resource/outcome differences to omissions.',
            '- No causality or silent-failure frequency is estimated. Receiver outcomes belong to Job F; baseline human decisions remain separate. Unknown labels are retained instead of manufactured certainty.',
            '- Proposed candidates are assistant-reviewed and subject to the documented rubric; no peer-review statistic is claimed. The next independent work is the Job A fact/classification audit, then F outcome analysis.', '',
            'Artifacts: edit_assessments.csv (all rows and exact changed spans), flagged_edits.csv (non-candidates), condition_summary.csv, summary.json, input_hashes.json. Full original/edited packets remain at work/analysis/edit_validity/single_review/packets/. The working review_sheet.csv is populated as assessed/assistant_evidence_audit, not reviewed by a human.', '',
            'Run: python -m handoff.edit_audit --root . (standard library, no GPUs). Tests: python -m unittest discover -s tests -p test_edit_audit.py. Existing analyst-reviewed rows are protected against overwrite.','']
    (out/'README.md').write_text('\n'.join(lines))
    for p in inputs:
        if hashlib.sha256(p.read_bytes()).hexdigest()!=hashes[str(p.relative_to(root))]:raise RuntimeError('Input changed during audit')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
