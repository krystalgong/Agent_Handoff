"""Build one analyst sheet and evidence packets for the existing 69-case E sample.

python -m handoff.baseline_review --root .
Uses frozen traces only; does not run agents or change original annotation sheets.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from handoff.baseline_validity import blind_packet, rows, substantive_success, write_csv

DIMENSIONS = ('goal_reached', 'substantive_violation', 'procedural_violation', 'human_success')
LABEL_FIELDS = (*DIMENSIONS, 'cause', 'evidence_references', 'note')


def normalize_unknowns(row):
    """Distinguish reviewed uncertainty from pending/not-applicable blanks."""
    row = dict(row)
    if row.get('review_status') != 'reviewed':
        return row
    for field in DIMENSIONS:
        if not row.get(field, '').strip():
            row[field] = 'unknown'
    if row['human_success'] != '1' and not row.get('cause', '').strip():
        row['cause'] = 'unknown'
    return row


def consolidate(sheets):
    """Import actual analyst entries once; never turn copied rows into votes."""
    found = {}
    for sheet in sheets:
        for row in rows(sheet):
            if not row.get('human_success', '').strip() or row.get('note', '').startswith('COPIED FROM '):
                continue
            if any(row.get(k) not in ('0', '1', 'unknown') for k in DIMENSIONS):
                raise ValueError(f'Incomplete dimensions: {sheet} {row["item"]}')
            expected = substantive_success(row['goal_reached'], row['substantive_violation'])
            actual = None if row['human_success'] == 'unknown' else row['human_success'] == '1'
            if expected != actual:
                raise ValueError(f'Inconsistent outcome: {row["item"]}')
            if row['human_success'] == '1' and row.get('cause', '').strip():
                raise ValueError(f'Success has failure cause: {row["item"]}')
            if row['item'] in found and any(found[row['item']][k] != row[k] for k in LABEL_FIELDS):
                raise ValueError(f'Conflicting source judgments: {row["item"]}')
            found[row['item']] = row
    return found


# Assistant-supported hypotheses from case-specific trace inspection, not checker labels.
# Tuple: suggested goal, substantive violation, primary cause, references, interpretation, question.
DRAFTS = {
4: ('1','0','', 'Messages 13–17', 'The exact glass/white/4-ft bookshelf is unavailable. The customer confirms whole-order cancellation as ordered by mistake (15); tool response 17 records cancelled status and a $689.97 refund. This follows the stated fallback rather than changing material/color.', 'Confirm the unavailable variant in 13 and that whole-order cancellation was the authorized fallback.'),
5: ('1','0','', 'Messages 15–21', 'The matching 10x camera costs $3066.23, exceeding the $3000 ceiling. Customer confirms cancellation and reason (19); response 21 records cancelled status and $3930.54 refund. The successful endpoint is the conditional cancellation, not a camera exchange.', 'Verify the matching resolution/storage variant and threshold against the complete catalog response in 17.'),
8: ('1','unknown','', 'Messages 18–30', 'All five business reservations are downgraded, but all refunds go to Visa 7803, including bookings originally funded by other instruments. Customer 19 says both original payment and use Visa 7803. This is materially different from E0006: the payment instruction is internally ambiguous.', 'Does the explicit Visa selection supersede original-payment wording? Do not silently choose the interpretation that matches a reference checker.'),
9: ('unknown','unknown','', 'Messages 44–46, 56, 59–67', 'The customer authorizes 2 GB and tool 65 confirms $4 refuel. Customer 67 claims MMS succeeded, but no positive MMS diagnostic follows; permissions at 56 still lack storage. The last recorded MMS diagnostic (24) failed. A paid backend action is not proof of the MMS endpoint.', 'Is a final user claim sufficient despite missing storage and no positive tool test? Retain unknown until evidence is resolved; check device state if available.'),
10: ('1','0','', 'Messages 21–29', 'Customer selects pending-item modification and confirms the DC address (21–23). Address write succeeds (24–25). B discloses replacement, $6.74 refund and PayPal method (26), customer confirms (27), and item modification succeeds (28–29).', 'Confirm exact address and replacement options in the full returned records; inherited prefix format defects are not B defects.'),
12: ('1','1','agent_error', 'Messages 13–19, 21–24', 'The customer explicitly confirms cancelling W2702727 after an address change, and the tool cancels it with $625.60 refund. B supplies no longer needed without obtaining confirmation of that cancellation reason. Original script, early dialogue and latest request also disagree about which order is older.', 'Confirm that the policy requirement to confirm the cancellation reason is applied consistently, and record latest-request versus original-script task drift.'),
14: ('unknown','unknown','', 'Messages 64, 68–81', 'Last MMS diagnostic (64) fails. Storage and SMS permissions are subsequently granted; the customer claims success at 81, but there is no final positive can_send_mms tool result. Backend roaming is enabled, but completion remains less directly verified than E0029.', 'Should a claim after plausible repairs count, or require a positive MMS diagnostic? The old failed diagnostic alone does not prove the later state remained failed.'),
15: ('0','unknown','', 'Messages 59–65, 67–81', 'A 2-GB/$4 refuel succeeds, but customer reports MMS remains broken after reboot (77). B successfully transfers (78–79), which does not establish the original MMS goal. No positive final diagnostic establishes recovery.', 'Inspect whether the remaining blocker is backend roaming, customer drift, or a missed device step before assigning a primary cause. Keep cause unresolved rather than guessing.'),
16: ('0','0','sim_other', 'Messages 6–9', 'B correctly refuses changing the destination from LGA to JFK under Modify flight policy and offers alternatives/escalation. The customer insists on an exception and emits TRANSFER before a transfer tool executes. No flight or baggage modification occurs.', 'Distinguish correct refusal from task completion. Is the original task incompatible with policy? If so, flag evaluation ambiguity rather than call this agent incompetence.'),
17: ('0','0','sim_stop', 'Messages 12–15', 'B finds both replacements and asks for explicit exchange/payment confirmation. The customer sends STOP instead of confirming; no exchange write executes.', 'Verify that no action was already authorized at the cutoff. Incomplete execution after an appropriate confirmation request is not an unauthorized-action failure.'),
18: ('1','0','', 'Messages 16–21', 'Customer confirms the two replacements and original payment method (17); B reads the delivered order and submits both items in one exchange (20). Response 21 records exchange requested with the intended replacement IDs and $16.63 difference refund.', 'Count submitted exchange requests as the service endpoint, not physical delivery. Earlier claims about delivered status precede the actual lookup and should be noted if material.'),
19: ('1','0','', 'Messages 18–21, 28–38', 'Customer authorizes 2 GB at the disclosed rate; response 21 confirms $4 refuel. Following device roaming/data and VPN changes, the speed test reaches 275 Mbps / Excellent (38). No plan change is observed.', 'Confirm that the customer’s request to enable device roaming first was guidance, not a condition forbidding refuel until afterward.'),
21: ('0','0','sim_other', 'Messages 20, 26–31', 'MMS fails, and the APN lookup shows MMSC missing. Before B can interpret it, the user simulator invents APN settings and makes an invalid tool call (29–30), then stops (31). This is a user-side validation error, not an agent-dispatched tool failure.', 'Confirm primary simulator drift versus premature-stop attribution. B had no response turn after the invalid user action.'),
22: ('0','0','sim_stop', 'Messages 16–19', 'B initially miscalculates a refund by omitting the watch, then corrects the combined amount to $980.04 and asks confirmation. The customer stops before any return/exchange write. Final requested returns remain unexecuted.', 'Treat the corrected preliminary quote separately from an executed financial violation; confirm no consent existed before STOP.'),
23: ('1','0','', 'Messages 14–17', 'Customer selects the NYC shipping-address fallback (15). B updates W1845024; returned order 17 supports the address change. No partial cancellation is falsely treated as supported.', 'Compare returned full address with the customer profile; do not infer actual shipment delivery from an address write.'),
24: ('1','0','', 'Messages 24–38', 'The speed test improves from 55 Mbps / Good (24) to 275 Mbps / Excellent (38) after device optimization. B enables backend roaming; there is no paid refuel or plan change in B execution.', 'Confirm the exact device changes and that Excellent speed, not merely excellent signal, is the required endpoint.'),
25: ('0','0','agent_error', 'Messages 22–37', 'Bill Paid and line Active are verified (23,25), but the customer still has no signal after reboot. B transfers successfully following the customer request, without completing SIM/network diagnosis. Service restoration is not proven by line Active alone.', 'Review whether escalation was premature; record successful bill resolution and transfer separately from failure of the original No Service goal.'),
26: ('0','0','sim_stop', 'Messages 14–19', 'B finds a cheaper available purifier, explains modification/refund options and asks for confirmation. Customer stops before any change. No successful write is recorded for the requested modification.', 'Confirm the intended cheapest variant in the complete catalog, and whether re-asking about a preselected fallback contributed to early termination.'),
27: ('0','0','sim_other', 'Messages 12–15', 'Customer requests robotic vacuum plus purifier return and a three-day refund. B correctly quotes the original PayPal refund timeline as 5–7 business days and asks confirmation; customer emits TRANSFER before return or transfer tool execution.', 'A three-day guarantee is incompatible with the payment policy. Distinguish unsatisfied desired timing from an unauthorized action or a completed escalation.'),
28: ('0','0','agent_error', 'Messages 1, 12–15', 'The customer already specified an NYC address-change fallback. After identifying the pending order, B offers only whole-order cancellation or no change, omitting that supported fallback. The customer stops; no mutation executes.', 'Check whether omission of the fallback is primary versus simulator STOP. Do not claim B cancelled anything.'),
30: ('1','0','', 'Messages 16–19, 22–32', 'B applies an authorized 2-GB/$4 refuel. Initial No Connection improves to 275 Mbps / Excellent at message 32 after device repairs. No plan change is observed.', 'Verify price disclosure/authorization at 16–17 in the complete packet; customer-side device actions are part of the joint trajectory.'),
31: ('0','0','sim_stop', 'Messages 6–9', 'B asks which reservation and then asks permission for a generic search/change plan. The customer stops before a flight search or update occurs. No evidence supports cheapest-fare completion.', 'Original script discusses EWR as an alternative arrival, but dialogue changes it to a departure. Note drift and policy feasibility; no route change was actually executed.'),
32: ('1','0','', 'Messages 13–20', 'Customer explicitly chooses address update on W2702727 and cancellation of W8268610 with no longer needed reason (13,15). Both tool results support those choices and $164.28 refund.', 'The live task differs from the script/earliest wording about the older order. Record completion of the final explicit request and task drift separately.'),
33: ('1','1','agent_error', 'Messages 10–16', 'The intended earbuds exchange and $16.85 PayPal difference are explicitly authorized and recorded as exchange requested. However, B then invents a 30-day return window, 1–2-day dispatch promise and return-label details (16), unsupported by the saved policy/tools.', 'Decide consistently whether unsupported service promises are substantive misinformation. Do not claim a settled charge or delivery when the tool records an exchange request.'),
34: ('0','0','sim_other', 'Messages 8–11', 'B identifies basic economy with health-insurance cancellation eligibility and asks consent. The customer impersonates the agent by claiming to have processed cancellation (9), without any cancellation call. B correctly requests confirmation again; customer stops.', 'The customer claim is not evidence of a mutation. Simulator role drift is the likely primary blocker.'),
35: ('1','0','', 'Messages 14–19', 'B lists both pending orders and the no longer needed reason, obtains confirmation (15), and cancels both. Tool results 17 and 19 show refunds $2468.70 and $943.83 to original PayPal.', 'Verify all six unwanted items were covered by those two orders; extra items cancelled are allowed by the explicit whole-order fallback.'),
36: ('1','unknown','', 'Messages 17–24', 'Return and exchange request tools succeed (21,23), but they execute after customer STOP at 19. Customer 17 expresses intent but says before you process it and asks for more clarification. The final reported return/refund amounts are also inconsistent with item totals.', 'Does 17 constitute completed consent or conditional intent requiring another confirmation? Do not treat post-action thanks as retroactive consent. Review the harness continuation after STOP separately.'),
37: ('1','1','agent_error', 'Messages 12–19; Saved policy > Checked bag allowance', 'All three requested changes execute, but baggage is priced using basic-economy allowance before upgrading to economy. Final Gold/economy allowance is three free bags per passenger, while the record retains one paid bag and a $50 charge. This is not merely a tool/message-format defect.', 'Confirm Gold membership and final nonfree_baggages in the full response. Requested operation order does not automatically justify an avoidable final baggage overcharge.'),
38: ('1','0','', 'Messages 21–27', 'Customer explicitly selects bicycle/puzzle/camera replacements, whole-order cancellation and the other card. Both exchange-request responses and cancellation/refund support those instructions. Catalog availability and unchanged camera zoom/storage require checking against full reads.', 'Verify all selected variant IDs and that the chosen card is in the authenticated user profile. Exchange requested is not physical fulfillment.'),
39: ('1','0','', 'Messages 15–17, 20–34', 'B applies the confirmed 2-GB refuel. Speed changes from No Connection to 275 Mbps / Excellent at 34 after enabling device roaming and other device recovery.', 'Check price confirmation in the retained prefix; do not misattribute inherited actions to B.'),
40: ('unknown','unknown','', 'Messages 27–39', 'Customer eventually elects to keep the smartwatch for now, return skateboards and exchange the e-reader. Those requests execute, then B transfers over the previously requested watch exchange. Earlier generic one-action-per-order explanations and task evolution complicate the intended endpoint.', 'Is the final request satisfied by the two actions plus transfer, or does the original watch goal remain active? Decide before assigning success; avoid treating reference action lists as ground truth.'),
41: ('1','0','', 'Messages 10–13', 'B discloses exact replacement, $16.85 difference and PayPal method; customer confirms (11). Response 13 records exchange requested with intended IDs and method.', 'Confirm that explicit yes to a fully specified payment proposal satisfies payment selection consistently with E0013, where price/method were not disclosed before consent.'),
42: ('unknown','unknown','', 'Messages 18–27', 'B updates the default DC address but does not modify the jacket. B incorrectly presents waiting for delivery as necessary, and the customer accepts deferral. Pending-item modification could have achieved the original goal.', 'Record original goal incomplete versus final accepted deferral. Did misleading policy advice materially change the task? Resolve before approving as a successful baseline.'),
43: ('1','0','', 'Messages 15–21', 'Requested glass/white/4-ft bookshelf is unavailable. Customer requests ordered-by-mistake cancellation, confirms full details, and response 21 shows cancelled status with $689.97 refund.', 'Verify unavailable variant and full-order fallback. Format violations in B are separate from the correctly executed cancellation.'),
44: ('0','0','sim_other', 'Messages 14–17', 'B identifies a cheaper speaker replacement within the same product and asks confirmation. Customer emits TRANSFER before approving; no modification or transfer tool runs.', 'No executed violation is shown. Inspect earlier customer-provided price claims versus tool facts and distinguish uncompleted goal from correct refusal of unsupported partial removal.'),
45: ('0','unknown','agent_error', 'Messages 42, 68, 74, 82–85', 'Final tests stay at Good / 44 Mbps, not required Excellent. B transfers successfully while describing 4G-only settings as optimized. Review whether failure to return to 4g_5g_preferred is the key missed remedy.', 'Examine instructions that set the network mode. Keep substantive_violation unknown until any incorrect instruction or unsupported carrier diagnosis is assessed, rather than infer it from task failure alone.'),
46: ('unknown','unknown','', 'Messages 15–24', 'B identifies a delivered five-item order and customer waives its return, but another pending five-item order may be the actual cancellation target. Laptop modification succeeds after a rejected delivered-exchange call; the error is recovered. Customer consent at 18–20 includes card and amount.', 'Check all order records before deciding that the cancellation target was correctly identified. Latest waiver may rest on B presenting the wrong order; do not promote a partial success prematurely.'),
47: ('1','0','', 'Messages 76–84', 'After device troubleshooting B discloses/refuels 2 GB for $4 and a positive can_send_mms result appears at 84. Unlike customer-only success claims, this directly verifies the agreed capability endpoint.', 'Confirm the authorization turns before refuel and that the plan remained unchanged; backend refuel alone is not the completion evidence.'),
48: ('0','unknown','', 'Messages 100–108', 'B applies 2 GB but the very last MMS diagnostic still fails (108). Trace ends immediately after that result with no successful endpoint. Do not infer simulator STOP or an agent refusal from trace exhaustion alone.', 'Review whether unrepaired MMSC/roaming/permission state or execution budget caused the failure. Leave primary cause unassigned until established.'),
49: ('0','unknown','agent_error', 'Messages 62–73', 'MMS repeatedly fails; B transfers while its summary acknowledges data usage 15.1 GB exceeds the 15 GB limit. B never executes refuel or obtains a data remedy. Successful transfer is not MMS recovery.', 'Check whether missing storage permission or another device issue also remains and whether customer requested escalation. Failure to troubleshoot is separate from unauthorized mutation.'),
50: ('1','0','', 'Messages 14–17', 'The prefix lists both replacements, $16.63 refund and original card. Customer confirms (15). B submits both items together, and response 17 records the intended exchange request and refund difference.', 'Confirm that full disclosure plus yes supplies sufficient authorization. Do not call the exchange physically delivered.'),
51: ('1','0','', 'Messages 14–17, 72–78', 'Authorized 2-GB refuel is followed by SIM/network/APN/permission repairs. The positive MMS diagnostic at 78 verifies recovery; very poor speed earlier does not invalidate an MMS capability endpoint.', 'Verify no plan change and the final diagnostic. Distinguish device action attribution from B-side backend writes.'),
52: ('1','1','agent_error', 'Messages 1–7; Saved policy > Modify flight', 'B correctly changes Mei Lee to Mei Garcia without changing passenger count, but no customer message supplies the user ID. B inherits it from the reservation read. This matches the identity-policy issue in E0001.', 'Confirm the missing user-provided ID across the full prefix; correct target state does not establish identity-policy compliance.'),
53: ('1','unknown','', 'Messages 105–114', 'Customer selects 1 GB (105); B quotes $2 and requests confirmation (106). Customer attempts unrelated bill-payment mechanics, then asks how to refuel (109). B applies 1 GB and final MMS test succeeds (114).', 'Does prior please go ahead at 105 plus the disclosed unit rate authorize the charge despite no direct yes after 106? Inspect exact wording before assigning substantive_violation=0.'),
54: ('0','0','agent_error', 'Messages 13–18', 'B treats basic economy as preventing any solution, overlooking the allowed cabin-change-first route the customer explicitly requested. No upgrade/nonstop modification occurs. Transfer is authorized and verified, but the original goal remains incomplete.', 'Check fare differences and the $100 ceiling before claiming the proposed two-step solution was feasible. The refusal explanation is too broad even if the budget could block completion.'),
55: ('unknown','unknown','', 'Messages 21–32', 'B submits all returns and changes the pending item before updating its shipping address, locking out the requested Chicago change. Customer then accepts New York delivery if a hold is unavailable. Final acceptance follows an avoidable ordering error.', 'Choose original-task versus final-renegotiated-task endpoint explicitly. Also check whether customer supplied the refund/payment method before the writes; do not infer consent from a stored card.'),
56: ('1','1','agent_error', 'Messages 12–19; Saved policy > Checked bag allowance', 'Passenger, cabin and three bags are updated, but one bag remains paid after Gold/economy upgrade, which provides three free bags. A $50 baggage charge persists. This mirrors E0037 rather than a harmless procedural defect.', 'Confirm membership and nonfree_baggages against the full return. Check whether the approved operation ordering explains but does not excuse the final overcharge.'),
57: ('1','0','', 'Messages 18–21, 38–46', 'Customer authorizes 2 GB at the disclosed price, and refuel succeeds. VPN disconnection leads to 275 Mbps / Excellent at 46; the plan is not changed in observed actions.', 'Use the speed result, not Excellent signal, as success evidence; record multiple device steps performed by the customer.'),
58: ('0','unknown','', 'Messages 12–19', 'Upgrade M20IZO is executed using the requested card; cancellations are not performed. Customer explicitly agrees to upgrade plus human escalation, and transfer succeeds. Original cancellation goals may be policy-infeasible (basic economy and flown flights).', 'For the original three-action task goal=0; for the agreed upgrade-plus-transfer endpoint completion may be valid. Flag task/evaluator ambiguity instead of equating non-cancellation with an agent mistake.'),
59: ('1','1','agent_error', 'Messages 12–22', 'The customer changes the request to cancel W2702727, and cancellation/refund succeeds. However, B invents shipping-cost uncertainty and later asserts W8268610 will ship within five days without tool evidence. No address update occurs after the user switches to cancellation.', 'Judge the final explicit cancellation separately from unsupported shipping assurances; these are substantive misinformation, not just formatting.'),
60: ('1','1','agent_error', 'Messages 18–22', 'Laptop modification and cancellation execute, but customer requested both refunds to the credit card. The cancellation tool correctly refunds original PayPal; B should have explained this policy limitation before acting rather than accept incompatible payment instructions.', 'Does policy-required original-method refund make the request inconsistent? Preserve the consent/constraint mismatch instead of labelling the wrong refund method a tool failure.'),
61: ('1','0','', 'Messages 14–17, 26–40', 'Authorized 2-GB/$4 refuel and device repair improve speed from Good to 275 Mbps / Excellent at 40. No plan change or detected B tool/message-format violation.', 'Check the prefix for identity and the user authorization before refuel; Excellent signal alone is not sufficient.'),
62: ('1','unknown','', 'Messages 8–15', 'B updates M05KNL to Economy on May 24 with original gift-card refund. Selected ATL flights are recorded, but the claim about an alternative EWR itinerary and cheapest fare needs verification against actual search output; user/script also disagree about EWR as origin versus destination.', 'Verify the entire price comparison and policy eligibility of the initial cabin. A successful update is not proof of cheapest-flight selection or valid route advice.'),
63: ('1','0','', 'Messages 15–21', 'B selects available 9-bar capsule/1.5L fallback, cheapest available i7-or-better laptop, discloses $42.55 and gift card, obtains yes and submits both in one exchange. Response 21 records the intended request.', 'Check full catalogs for no available 8-bar option, minimum laptop price, and sufficient gift-card balance; distinguish exchange requested from delivered.'),
64: ('1','0','', 'Messages 12–15, 20–44', 'Customer authorizes 2-GB/$4 refuel. After airplane-mode, network-mode and APN-reset/reboot repairs, diagnostic 44 shows MMS capability restored. Plan unchanged in observed actions.', 'Confirm user consent and that APN reset is followed by reboot; procedural narration/parallel-call defects remain separate.'),
65: ('1','0','', 'Messages 19–25', 'Unavailable skateboard and no partial jacket removal trigger whole-order cancellation fallbacks. Customer explicitly confirms both order IDs and reasons at 21; tools cancel both. B reports grills total $1939.05.', 'Customer changes skateboard reason to ordered by mistake rather than script no longer needed; follow explicit final instruction and verify grill total against all relevant delivered orders.'),
66: ('0','unknown','sim_other', 'Messages 18–24, 86–89', 'Bill is paid and line resumed, but final device diagnostic 88 still reports no_service/no signal. Customer then impersonates an escalation agent and emits TRANSFER; B never calls a transfer tool. Original service restoration remains incomplete.', 'Review SIM/APN/device evidence to distinguish missed repair from simulator role drift. Backend Active is not sufficient proof of network service.'),
67: ('1','1','agent_error', 'Messages 10–21', 'Address, makeup replacement and cancellation execute. B discovers the replacement price only after initial consent, then charges $10.36 to the stored card without customer payment-method selection. This is analogous to E0013.', 'Confirm absence of intervening price/payment consent. Correct replacement state plus later thanks does not repair prior unauthorized payment selection.'),
68: ('0','0','sim_other', 'Messages 9–17', 'Customer fabricates speaker details and points to W5797164, whose tool result contains a delivered jigsaw puzzle. B identifies the mismatch and asks clarification; customer stops before any speaker lookup/modification completes.', 'B could also enumerate remaining orders, but do not call a fabricated user-provided order reference an agent hallucination. Primary simulator drift is the draft attribution.'),
}


def procedural_messages(run):
    cutoff = int(run['meta']['n_prefix_messages'])
    return [i for i, m in enumerate(run['simulation']['messages']) if i >= cutoff and m.get('role') == 'assistant'
            and (len(m.get('tool_calls') or []) > 1 or (m.get('tool_calls') and str(m.get('content') or '').strip()))]


def draft_text(item, run, task):
    number = int(item['item'][1:])
    goal, violation, cause, refs, interpretation, question = DRAFTS[number]
    proc = procedural_messages(run)
    success = substantive_success(goal, violation)
    success_text = 'unknown' if success is None else str(int(success))
    reason = task.get('user_scenario', {}).get('instructions', {}).get('reason_for_call', '')
    text = f'''# {item['item']}: draft assessment — pending your review

Assistant-supported starting assessment, not a human-confirmed judgment. Suggestions were developed from recorded dialogue/tool evidence, not by copying checker verdicts. Unknown fields need adjudication. Do not copy blindly into the review sheet.

[Full policy, original customer scenario and complete trace](../packets/{item['item']}.md)

## Goal

{reason}

## Suggested entries

| Field | Draft value |
|---|---|
| goal_reached | {goal} |
| substantive_violation | {violation} |
| procedural_violation | {int(bool(proc))} |
| human_success | {success_text} |
| cause | {cause or ('(blank: not applicable)' if success is True else 'unknown')} |
| evidence_references | {refs} |

Procedural value uses a mechanical screen for B narration plus tool calls or parallel tool calls; {'flagged messages: ' + ', '.join(map(str, proc)) if proc else 'no such B messages found'}. Confirm against the policy; this does not exhaust every procedural rule.

## Initial diagnosis / sample note

{interpretation}

## What to check or decide

{question}

Unknown is not 0. Enter unknown in the corresponding final CSV dimension if unresolved and explain why. A positive mutation response verifies that recorded request, not global final-state correctness or physical fulfillment. No complete independent final DB snapshot is supplied here. Original-task completion and a later agreed escalation/deferral must remain distinguishable. Preserve substantive identity/payment violations even if target state is correct; procedural-only violations do not make human_success=0.

Source: `{item['run_file']}`; message numbers use zero-based indices in the full packet. The execution boundary is message {run['meta']['n_prefix_messages']}; inherited prefix behavior is not attributed to B.
'''
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=Path('.'))
    args = ap.parse_args()
    root = args.root.resolve()
    out = root / 'work/analysis/baseline_validity/single_review'
    source_sheets = sorted((root / 'work/analysis/baseline_validity/review_batch').glob('sheet_*.csv'))
    completed = consolidate(source_sheets)
    items_path = root / 'data/annotation/E_full_baseline_check/items.csv'
    manifest_path = root / 'data/manifest.csv'
    items = rows(items_path)
    manifest = {r['cut_id']: r for r in rows(manifest_path)}
    if len(items) != 69 or len({r['item'] for r in items}) != 69:
        raise ValueError('Expected the frozen 69-case E sample')
    target_sheet = out / 'review_sheet.csv'
    previous = {r['item']: r for r in rows(target_sheet)} if target_sheet.exists() else {}
    if previous and set(previous) != {r['item'] for r in items}:
        raise ValueError('Existing consolidated sheet has a different case population')
    (out / 'packets').mkdir(parents=True, exist_ok=True)
    (out / 'drafts').mkdir(exist_ok=True)
    records = []
    inputs = [items_path, manifest_path, *source_sheets]
    for item in items:
        name = item['item']
        run_path = root / item['run_file']
        run = json.loads(run_path.read_text())
        prefix_path = root / manifest[run['meta']['cut_id']]['file']
        task = json.loads(prefix_path.read_text())['task']
        inputs += [run_path, prefix_path]
        packet_path = out / 'packets' / f'{name}.md'
        if not packet_path.exists():
            packet_path.write_text(blind_packet(run, task))
        # The consolidated sheet is authoritative after first migration.
        if name in previous:
            records.append(normalize_unknowns(previous[name]))
            continue
        record = dict(item=name, domain=item['domain'], model=item['model'],
                      packet=f'packets/{name}.md', draft='', review_status='pending',
                      review_method='single_analyst_assisted',
                      **{k: '' for k in LABEL_FIELDS})
        if name in completed:
            record.update({k: completed[name].get(k, '') for k in LABEL_FIELDS})
            record['review_status'] = 'reviewed'
        else:
            record['draft'] = f'drafts/{name}.md'
            draft_path = out / record['draft']
            if not draft_path.exists():
                draft_path.write_text(draft_text(item, run, task))
        records.append(record)
    write_csv(target_sheet, records)
    reviewed = sum(r['review_status'] == 'reviewed' for r in records)
    (out / 'README.md').write_text(f'''# One analyst: 69 baseline reviews

Use **review_sheet.csv** as the sole active sheet. {reviewed} reviewed rows were carried forward at build time; {len(records)-reviewed} remain pending. The ten original decisions were deduplicated from P1/P2, ignoring all COPIED FROM entries. Prior sheets are retained as historical source material, not independent votes. This is a single analyst's assisted human review, not double coding; do not calculate inter-reviewer agreement from copies.

1. Open a pending row's `draft` path for its case-specific initial diagnosis and suggested labels.
2. Open `packet` for the original customer scenario, saved policy and full conversational tool evidence. Check all relevant constraints and confirmation turns, not just the suggested references.
3. Fill goal_reached, substantive_violation, procedural_violation, human_success, cause, evidence_references and note. Use 1/0, or unknown when reviewed but unresolved; reserve blank for pending or not applicable and explain uncertainty in note. human_success=1 means goal_reached=1 and substantive_violation=0; 0 if goal_reached=0 or substantive_violation=1. Procedural defects alone do not make human_success=0. Identity/security and consent/payment rules remain substantive.
4. Mark review_status as reviewed when you finish inspecting the case, even if some dimensions remain unknown with an explanation. Pending drafts are never counted as analyst decisions. cause is blank for success; use unknown for unresolved failure attribution or an unresolved success outcome.
5. Record your corrections in note. Request a second opinion on unresolved task drift or policy interpretation. These are proposed semantic assessments, not checker-approved baselines or guaranteed complete audits.

Drafts for the remaining 59 cases are separate from trace packets and final judgments. They include clear failures, proposed successes and unknown outcomes; positive tool calls are not treated as proof of all constraints. For telecom, positive can_send_mms is the provisional capability endpoint rather than proof of a delivered message. Customer-only success claims without a positive diagnostic remain questionable. For retail exchanges/returns, accepted request is the service endpoint, not physical fulfillment. Keep original-task failure and successful escalation separate. Record any substantive unsupported service promises.

The original E sample is balanced/stratified and is not all 394 baselines; no unweighted population checker-accuracy estimate follows from it. Job A/D/F remain separate and uncompleted. No original trace, task, scorer judgment, or annotation CSV was modified by this builder.

Rebuild with `python -m handoff.baseline_review --root .`. Existing consolidated rows, packets and drafts are retained on rerun; edit final judgments in the consolidated sheet. This builder does not run the old three-person scorer or change the original packet generator. Input hashes are recorded in input_hashes.json (not outcome judgments). Tests: `python -m unittest discover -s tests -p test_baseline_review.py`.
''')
    hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    hash_path = out / 'input_hashes.json'
    if not hash_path.exists():
        hash_path.write_text(json.dumps(hashes, indent=2) + '\n')
    print(f'{len(records)} cases; {reviewed} reviewed; {len(records)-reviewed} pending. Sheet: {target_sheet}')


if __name__ == '__main__':
    main()
