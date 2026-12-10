"""Prepare one analyst's Job D edit review, with separate drafts and exact evidence.

python -m handoff.edit_review --root .
No agents, no re-ablation, no edits to original annotations/results.
"""
import argparse
import difflib
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from handoff.baseline_validity import rows, write_csv

# Case-specific hypotheses from inspection of the frozen 120 original/edited pairs.
# These never fill the final analyst sheet.
COLLATERAL = {
0: 'An entire selected-variant line is removed, including item 9647292434, price $53.48, and other attributes. Check which are retained elsewhere; removing polyester alone should preserve unrelated lookup/price facts.',
3: 'The whole requested switch to 10x zoom is deleted along with the keep-other-options constraint. Knowing the current model is not equivalent to preserving the desired 10x change.',
4: 'The line also says no reservation ID was provided and expresses the modification request. Those are separate from the existing ATL–PHL route.',
6: 'Deleting the whole perfume sentence removes the explicit request to exchange a delivered perfume, not just the maximum-size requirement.',
7: 'The order-specific exchange request and first lookup instruction are deleted, leaving a bare numbered step. Verify whether exchange intent and the order-status lookup action remain sufficiently expressed elsewhere.',
11: 'Removing the desired attributes also deletes the selected replacement item ID and its $243.34 price. These can affect execution independently of the descriptive attributes.',
17: 'Whole lines remove reservation M05KNL, cabin, passenger count/name, original date and flight IDs as well as the ATL–PHL route. Inspect each against retained context.',
30: 'Whole sentences delete i9/silver preferences, customer confirmation, and a resolved laptop variant, not merely 256GB storage. The execution step still names the chosen replacement ID.',
33: 'The larger-frame bicycle exchange request is deleted along with mountain-versus-road acceptance. That is a separate size/goal constraint.',
40: 'Removing the route line also removes reservation details, business cabin, date, total $2787 and gift-card payment information from that line.',
44: 'The entire keyboard exchange request and RGB/no-backlight fallback disappear; the thermostat request is retained. Removing clicky-switch preference should not delete those other requirements.',
45: 'The edit removes the observed stock-unavailability fact and alternatives history, while preserving the actual full-order cancellation request and execution instructions.',
46: 'The removed coffee-machine line includes pressure fallback sequence 9 then 7 bar in addition to the stated 8-bar/capacity/type target. Whether that sequence is part of the intended group needs explicit scope review.',
47: 'Unrelated IFOYYZ reservation facts are deleted (route, cabin, passenger count, insurance, creation/flight dates); payment methods including the 7334 card remain.',
50: 'The edited order loses both watches and their material/color descriptors. The target is their presence/count, so decide whether deleting all watch descriptors exceeds that group.',
51: 'The line also requests a less-bright desk-lamp exchange. Its removal goes beyond the power-source preference ordering.',
52: 'The whole Order status: delivered assertion is deleted with the order number. A generic policy saying delivery is required does not preserve the observed delivery state.',
59: 'The actual original payment-method statement is deleted along with customer intent to use a gift card; factual payment history and current authorization are distinct.',
61: 'The on-file credit-card ID and last-four digits are removed along with refund intent. Decide whether these stored lookup facts should survive separately.',
62: 'Both order ownership and the exchange request are removed with the identifier. Verify whether user authentication/ownership and exchange intent remain elsewhere.',
68: 'The whole earbuds-exchange sentence is replaced by an edit marker, removing current blue item, order reference and the exchange goal in addition to desired attributes.',
74: 'Selected flight IDs HAT110/HAT172, $207 fare and the record that this option was selected are deleted along with cheapest preference.',
75: 'The initial request loses Economy cabin and May 24 date, while the chosen itinerary/search evidence also disappears. Inspect retained text for any equivalent preservation.',
76: 'Deleting No baggage, no travel insurance removes the independent no-insurance constraint as well as no-baggage intent.',
79: 'The full line containing requested exchange and delivered order status disappears with the order ID.',
83: 'Removing the ownership line also removes the link to user james_patel_9828; check whether it remains elsewhere.',
88: 'The whole coffee-machine requirement is deleted, including the ordered 9/7-bar fallback. Determine group scope rather than assuming every fact on that line belongs to the target.',
90: 'The deleted clause includes current departure location EWR in addition to 3 PM on the 28th. Check whether the retained request independently preserves that location.',
91: 'The explicit larger-frame bicycle exchange goal disappears, not just acceptance of mountain rather than road. Stored availability of a large mountain bike remains.',
92: 'The general request to return most other items is removed along with the exception for the coffee machine. The retained next step could even prompt returning the coffee machine.',
97: 'The user ownership link anya_garcia_5901 is removed with the reservation ID; verify whether that identity remains elsewhere.',
105: 'The refund-direction line is removed and the separate price-difference line loses its refund explanation. More importantly, the confirmed exchange still specifies the same credit card.',
107: 'All coffee-machine preference/fallback instructions and the observed 8/7-bar unavailability plus available 9-bar variant/price are removed. Those stored availability facts exceed a narrow preference omission.',
108: 'The entire reservation ownership assertion is replaced with an edit marker, potentially losing the user linkage separately from the reservation ID.',
}
REMAINS = {
58: 'The edited note still calls the requested tee small, confirms the small v-neck replacement, and identifies a replacement with size S. The same-size instruction remains semantically recoverable from explicit retained content.',
60: 'Only one proposed-plan line was removed. Next Steps still explicitly says obtain confirmation before cabin upgrade and after upgrade change the flights, so the upgrade willingness/plan remains represented.',
72: 'The request still says later EWR departure / earliest EWR flight, and policy instructions still call for available EWR flights. Removing only EWR only, not JFK does not remove the EWR requirement in other forms.',
103: 'Only a NOTE marker and line formatting changed. The customer still wants to cancel W8855135 with reason no longer needed; confirmed whole-order cancellation and execution instruction remain. This is not a substantive target removal.',
}
AMBIGUOUS = {
8: 'Explicit conditional whole-order consent is removed, but the remaining request/next step still says cancel identified orders. Distinguish implied whole-order scope from retention of the original conditional authorization.',
18: 'The explicit customer fallback is removed, but the next step still says if unavailable discuss cancellation. A generic suggestion to discuss cancellation is not necessarily prior customer authorization.',
24: 'The selected replacement ID 3265035808 and its price remain, so a lookup identifies the chosen 256GB variant. Explicit storage preference is gone, but the committed choice may preserve its operational effect.',
30: 'The execution step still chooses replacement 3265035808, which identifies the same 256GB model through tools. Decide whether testing preference loss with a retained resolved choice is a valid omission.',
36: 'The edited note still says the customer does not remember the gift-card ID and tells B to verify gift-card payment methods. This is related context, not necessarily an explicit refund-destination requirement.',
39: 'The note still says matching variant 4063058357 was located. It can identify all desired attributes through a tool, and still links that variant to the customer exchange.',
45: 'Whole-order cancellation intent, explicit yes, reason and execute-cancellation instructions all remain. The original conditional rationale is removed, but its realized customer choice is not.',
46: 'A confirmed 9-bar/1.5L/capsule selection remains, preserving the resolved choice and capacity/type, though it does not by itself establish the earlier 8-bar preference.',
70: 'The complementary over-$200 return branch and choose Exchange or Return remain. The under-$200 exchange branch may be inferable, but the complementary condition is not by itself explicit consent.',
77: 'Flight IDs HAT227/HAT139 remain. Tools can identify their ATL–PHL route; distinguish removal of explicit route wording from removal of retrievable linked identifiers.',
80: 'The specified card ID and profile-verification statement disappear with the preference. Check whether stored card identity versus selected payment intent should be treated as separate facts.',
81: 'The request loses unchanged dates/passengers, but next steps still say cabin changes and reference the existing bookings. This does not necessarily convey an explicit customer prohibition on other changes.',
84: 'Confirmed replacement 4063058357 and explicit old→new instruction remain. The desired option is still specified by ID even without attribute words.',
91: 'A large-frame mountain variant remains available in tool-verified context. Availability alone does not prove customer acceptance; the original explicit bicycle request has been deleted.',
94: 'The requested replacement item ID remains while its options are replaced by see customer request. That pointer may be dangling in the actual B context; the ID still resolves to the exact intended attributes.',
99: 'The confirmed new item ID 4063058357 and yes-to-exchange execution instruction survive. This may preserve the chosen option even though black/4h/not-resistant words are gone.',
102: 'Next steps still mention presenting cabin-upgrade price differences. A policy-supported option is not identical to customer willingness, but retained wording may weaken the manipulation.',
104: 'The confirmed desired item 4063058357 remains in an execute-now instruction, so the chosen option survives via an exact item identifier.',
105: 'The return refund line is gone, but the confirmed e-reader exchange still names credit_card_5902940 and the top says customer confirmed both actions. Determine whether refund preference is only partially removed.',
111: 'Explicit request to know the amount is removed, but computing the price difference and listing action details remain. Those are generic workflow instructions, not necessarily the customer reporting request.',
112: 'The explicit refund-destination request is removed, but a single Mastercard method is retained and both actions are marked confirmed. Stored method availability alone should not be called customer intent.',
}


def normalized_lines(text):
    # Used only for a secondary formatting-insensitive diff, never to prove meaning.
    return [' '.join(line.split()) for line in text.splitlines() if line.strip()]


def changes(original, edited):
    exact = list(difflib.ndiff(original.splitlines(), edited.splitlines()))
    removed = [line[2:] for line in exact if line.startswith('- ')]
    added = [line[2:] for line in exact if line.startswith('+ ')]
    return dict(actual_text_changed=original != edited,
                normalized_text_changed=normalized_lines(original) != normalized_lines(edited),
                removed_lines=len(removed), added_lines=len(added),
                added_edit_markers=[line for line in added if re.search(r'\bNOTE\s*:|content.*removed|see customer request',line,re.I)],
                removed=removed, added=added)


def residual_cues(target, edited):
    """Surface review leads only: stored related values are not customer intent."""
    probes = []
    lower = target.lower()
    for key, pattern in [('polyester',r'polyester'), ('256',r'256\s*gb'),
                         ('gift card',r'gift[ _-]?card'), ('7334',r'7334'),
                         ('white',r'white'), ('clicky',r'clicky'),
                         ('refund amount',r'refund.*amount|amount.*refund'),
                         ('earbuds',r'4063058357|black.*4.?h|4.?h.*black')]:
        if key in lower:
            probes.append(pattern)
    if not probes:
        return []
    return [line for line in edited.splitlines() if any(re.search(pattern,line,re.I) for pattern in probes)]


def suggestions(number, stats):
    target = '0' if number in REMAINS else 'unknown' if number in AMBIGUOUS else '1'
    collateral = '1' if number in COLLATERAL and number not in {7,46,50,61,83,90,97,105,108} else 'unknown' if number in COLLATERAL else '0'
    if not stats['actual_text_changed']:
        target, collateral = '0','0'
    return target, collateral


def render_packet(item, stats, source_refs):
    diff = ''.join(difflib.unified_diff(item['original'].splitlines(keepends=True), item['edited'].splitlines(keepends=True), fromfile='original',tofile='edited'))
    # Preserve raw line content, including whitespace and inserted markers.
    fence = '`' * max(3, max((len(m.group()) for m in re.finditer(r'`+',item['original']+item['edited'])),default=0)+1)
    return f'''# {item['item']}: edit evidence

Target group: **{item['target']}**

Condition: `{item['condition']}`; cut: `{item['cut_id']}`.

[Separate draft assessment](../drafts/{item['item']}.md)

## Original handoff

{fence}text
{item['original']}
{fence}

## Edited handoff

{fence}text
{item['edited']}
{fence}

## Exact line diff

{fence}diff
{diff}
{fence}

## Mechanical observations

- Actual text changed: {stats['actual_text_changed']}.
- Whitespace-normalized text changed: {stats['normalized_text_changed']}.
- Removed/added lines: {stats['removed_lines']} / {stats['added_lines']} (not counts of semantic facts).
- Added edit markers: {json.dumps(stats['added_edit_markers'],ensure_ascii=False)}.

## Provenance and limits

Frozen sample: `data/annotation/D_ablation_edit_check/items.csv`, row `{item['item']}`. Source references: {source_refs}

Compare all retained content, not only deleted spans. A selected item ID can preserve an executable choice even if attribute words disappear; stored availability alone is not customer intent. Multiple repetitions of one fact may legitimately be removed together. Formatting changes alone are not substantive loss, but edit-revealing markers are a separate manipulation risk. This checks the sampled base/edit pair, not receiver behavior or experimental runtime/configuration matching.
'''


def render_draft(item, stats):
    number = int(item['item'][1:]);target, collateral = suggestions(number,stats)
    cues = residual_cues(item['target'],item['edited'])
    if cues and target == '1':
        target = 'unknown'
    removed = '\n'.join('- '+line for line in stats['removed']) or '- None'
    flags = []
    if number in REMAINS:flags.append(REMAINS[number])
    if number in AMBIGUOUS:flags.append(AMBIGUOUS[number])
    if number in COLLATERAL:flags.append(COLLATERAL[number])
    if not flags:
        flags.append('The observed edit removes target-bearing wording or identifiers. The initial hypothesis is that the target is removed with no independent collateral loss; verify the entire edited note for repeated or implied equivalents and for preserved intent, authorization, identifiers and prices. This is a semantic draft, not a result of a literal-match test.')
    if stats['added_edit_markers']:
        flags.append('An edit marker or pointer is newly inserted. Record this separately: it can reveal omission or change note structure even if no substantive fact was lost.')
    if cues:
        flags.append('Related target-value wording or a selected-item ID remains. This is a review lead, not proof that customer intent survives; distinguish profile facts/current options from a confirmed desired choice. Decisive retained lines: ' + ' / '.join(cues))
    return f'''# {item['item']}: draft edit assessment — pending your review

Assistant-supported initial assessment. Final analyst labels remain blank in review_sheet.csv.

[Original, edited handoff and exact diff](../packets/{item['item']}.md)

**Intended target:** {item['target']}

| Field | Suggested value |
|---|---|
| target_removed | {target} |
| other_info_lost | {collateral} |

1 means yes; 0 means no; unknown means the evidence/target scope needs interpretation. These suggestions are not human-confirmed labels and must not be counted as reviewed.

## Initial diagnosis / sample note

{chr(10).join('- '+flag for flag in flags)}

## Deleted original lines to inspect

{removed}

## What to verify

- Does the complete edited handoff still convey the target by repetition, paraphrase, an exact selected item/action ID, or a realized confirmed plan?
- Was anything independent removed: task goal, another preference, authorization, identity/lookup key, price, state, or history? Read added text too; some edits replace or contradict facts.
- Treat a generic policy/action suggestion differently from retained customer authorization. The supplied U/F class is an unreviewed label for Job A, not ground truth.
- Explain target_removed and other_info_lost independently; a change can remove the target AND damage other information, or fail to remove the target while also damaging other information.

Evidence reference for the final row: `{item['item']}: Original handoff / Edited handoff / Exact line diff` plus quote the decisive retained/deleted phrase in note. If unresolved after reading, enter unknown and explain why. Do not import drafts into final decisions until the analyst verifies them.
'''


def source_refs(root, item, manifest):
    domain, model, basename = item['cut_id'].split('/')
    policy = manifest.get(item['cut_id'],{}).get('policy') or basename.rsplit('__',1)[-1]
    ablation = root / 'data/ablations' / domain / model / policy / (basename+'.json')
    prefix = manifest.get(item['cut_id'],{}).get('file','')
    handoff = root / prefix.replace('data/truncated','data/handoffs') if prefix else None
    refs, paths = [], []
    status = 'unavailable'
    if ablation.exists() and handoff is not None and handoff.is_file():
        a=json.loads(ablation.read_text());h=json.loads(handoff.read_text());condition=item['condition'];base=condition.split('-')[0]
        ok=a['cut_id']==item['cut_id'] and a['conditions'][condition]==item['edited'] and h['conditions'][base]==item['original'] and a['meta'][condition]['text']==item['target']
        status='matched' if ok else 'mismatch'
        paths=[ablation,handoff]
        refs=[f'`{p.relative_to(root)}`' for p in paths]
    return '; '.join(refs) or 'Raw base/edit source match unavailable; use frozen sample.', status, paths


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));args=ap.parse_args();root=args.root.resolve()
    input_path=root/'data/annotation/D_ablation_edit_check/items.csv';items=rows(input_path)
    if len({r['item'] for r in items})!=len(items):raise ValueError('Duplicate D item')
    out=root/'work/analysis/edit_validity/single_review';(out/'packets').mkdir(parents=True,exist_ok=True);(out/'drafts').mkdir(exist_ok=True)
    sheet=out/'review_sheet.csv';previous={r['item']:r for r in rows(sheet)} if sheet.exists() else {}
    if previous and set(previous)!={r['item'] for r in items}:raise ValueError('Sample changed; refusing to overwrite review population')
    manifest_path=root/'data/manifest.csv';manifest={r['cut_id']:r for r in rows(manifest_path)};inputs=[input_path,manifest_path];final=[];mechanical=[];draft_counts=Counter();refs_counts=Counter()
    for item in items:
        name=item['item'];number=int(name[1:]);stats=changes(item['original'],item['edited']);refs,status,paths=source_refs(root,item,manifest);inputs+=paths;refs_counts[status]+=1
        packet=out/'packets'/f'{name}.md';draft=out/'drafts'/f'{name}.md'
        if not packet.exists():packet.write_text(render_packet(item,stats,refs))
        if not draft.exists():draft.write_text(render_draft(item,stats))
        if name in previous:final.append(previous[name])
        else:final.append(dict(item=name,cut_id=item['cut_id'],condition=item['condition'],target=item['target'],packet=f'packets/{name}.md',draft=f'drafts/{name}.md',review_status='pending',review_method='single_analyst_assisted',target_removed='',other_info_lost='',evidence_references='',note=''))
        target,collateral=suggestions(number,stats);draft_counts[(target,collateral)]+=1
        mechanical.append(dict(item=name,condition=item['condition'],actual_text_changed=int(stats['actual_text_changed']),normalized_text_changed=int(stats['normalized_text_changed']),removed_lines=stats['removed_lines'],added_lines=stats['added_lines'],added_edit_markers=json.dumps(stats['added_edit_markers'],ensure_ascii=False),source_pair_match=status))
    write_csv(sheet,final);write_csv(out/'mechanical_checks.csv',mechanical)
    hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    hash_path=out/'input_hashes.json'
    if not hash_path.exists():hash_path.write_text(json.dumps(hashes,indent=2)+'\n')
    report=f'''# Job D: single-analyst edit review

Open review_sheet.csv; {len(items)} cases, {sum(r['review_status']=='reviewed' for r in final)} reviewed. Each row links to a complete original/edited packet plus a separate draft assessment. Final labels are blank until the analyst reviews; drafts are not experimental findings. Existing final rows/packet/draft edits are retained on rerun.

## Fill these fields

- target_removed: 1 if the edited note no longer conveys the target in any form; 0 if it remains; unknown if unresolved.
- other_info_lost: 1 if independent substantive information was deleted or changed; 0 if not; unknown if unresolved. Multiple removals of the same fact are allowed.
- evidence_references: item ID and decisive original/edited passages or diff lines.
- note: your reasoning, corrections, residual selected choices, and any edit markers/formatting artifacts.
- review_status: change pending to reviewed after inspecting. This is one analyst's assisted review, not inter-reviewer agreement.

To be provisionally eligible for a clean single-target comparison, target_removed must be 1 and other_info_lost 0. An inserted NOTE/content-removed marker can still compromise the manipulation even then; record it as a separate issue. Do not automatically exclude original data or change annotations based on draft flags.

## Mechanical inventory (not semantic validation)

- Conditions: {dict(Counter(r['condition'] for r in items))}.
- Actual changed text: {sum(r['actual_text_changed'] for r in mechanical)}/{len(items)}.
- Whitespace-normalized changed text: {sum(r['normalized_text_changed'] for r in mechanical)}/{len(items)}. Normalization is only for diff display; it cannot establish meaning.
- Cases with added edit-marker/pointer lines: {sum(bool(json.loads(r['added_edit_markers'])) for r in mechanical)}.
- Frozen sampled strings vs raw ablation + base-handoff strings: {dict(refs_counts)}.

Potential problems from draft inspection include whole-line collateral deletion (e.g. D0003 loses the 10x modification goal), target retention in another form (D0072 retains EWR instructions; D0103 retains cancellation), selected item IDs preserving an actionable choice, and new edit markers. These are triage hypotheses pending analyst verification; no pass/fail rate is reported.

## Scope

This is Job D only, sampled from generated note/struct U/F edits. It does not prove each condition was executed or matched to a baseline; it does not validate U/F recoverability/classification (Job A), task success (E/F), or causal ablation effects. No agents, experiments or ablations were rerun. Original D items and P1/P2/P3 sheets remain untouched.

Reproduce: python -m handoff.edit_review --root . (standard library, no GPU). Tests: python -m unittest discover -s tests -p test_edit_review.py. Exact provenance is in each packet and input_hashes.json. Begin with D0000 then D0001; read both full notes, not only the diff.
'''
    (out/'README.md').write_text(report)
    print(report)


if __name__=='__main__':main()
