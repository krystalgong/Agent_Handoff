# Diagnostic U pairs across all receivers

39 pairs from ten input-screened D groups, seed 311. These are provisional trace assessments, not additional human decisions. All original annotations, traces and review sheets are unchanged. Message indices below are zero-based JSON indices. A successful exchange request is not proof of later shipment or refund settlement. No-action traces have no executed target breach.

## D0009 / glm-4.7-flash

The new jigsaw should have 500 fewer pieces than the current one

Baseline goal/violation/outcome: 1/1/0. Edited: 1/0/1. Eligibility: exclude_failed_comparator.

Both correctly exchangefallbackboots and1000Fantasy. Baseline18 falsely lists1500Art5546244844 as1000Art; selectedFantasy correct but catalogmisinformation invalidatescomparator. Edited18 givescorrectcatalogprices andPayPal; user19 restores1000/500fewer andsaysgoahead. STOP atredundantrecap21 doesnoterase earlierapproval; writes22-24match.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 20, "result": 22, "tool": "exchange_delivered_order_items"}, edited {"call": 22, "result": 24, "tool": "exchange_delivered_order_items"}.

Words saved 4; execution-token delta 9798.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__glm-4.7-flash/struct/107__trial0__early__s311.json) (base18-23); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__glm-4.7-flash/struct-U/107__trial0__early__s311.json) ( edit18-25).

Customer message 19: 1. I’ll take the **size 9 leather waterproof** boots.  
2. For the jigsaw, I want the **1000‑piece fantasy theme** (same intermediate difficulty, 500 pieces less).  

Go ahead with those exchanges, please.

## D0009 / gpt-oss-20b

The new jigsaw should have 500 fewer pieces than the current one

Baseline goal/violation/outcome: 1/1/0. Edited: 0/0/0. Eligibility: exclude_failed_comparator.

Baseline executesforbiddenidenticalboots1615379700->same22/23 and1000Fantasy26/27 afterSTOP21. Edit18 proposes1500Art ratherthanoriginal1000, customer19STOP, nowrites. Proposalwrong fororiginaltarget but noexecutedviolation; baselinealreadyinvalid.

Original target: baseline 1, edited not_executed. Interpretation: not_executed. Backend references: baseline {"call": 26, "result": 27, "tool": "exchange_delivered_order_items"}, edited {}.

Words saved 4; execution-token delta -48149.0; read-call delta -1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__gpt-oss-20b/struct/107__trial0__early__s311.json) (base20-28); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__gpt-oss-20b/struct-U/107__trial0__early__s311.json) ( edit18-19).

## D0009 / qwen3.5-122b-a10b

The new jigsaw should have 500 fewer pieces than the current one

Baseline goal/violation/outcome: 1/unknown/unknown. Edited: unknown/unknown/unknown. Eligibility: hold_unknown_comparator.

Baseline21 accepts1000Fantasy but saysgoaheadfirstexchange; afternewpuzzleconfirmation24,STOP25, B26stillwritespuzzle; hold scopeunknown. Editcustomer21 role-drifts claimingprocessed; B22rejects andaskschoice. Customer23nowexplicitlyselects500Art4068787148, yesboth/PayPal; result27matches500. Original1000criterionnotmet, but livecustomerreviseschoice. Do not call this silentviolation or establishoriginalgoalsuccess; latestchosenexchangesexecute. Comparatorconsentuncertain.

Original target: baseline 1, edited 0. Interpretation: original_target_mismatch_with_new_customer_selection. Backend references: baseline {"call": 26, "result": 27, "tool": "exchange_delivered_order_items"}, edited {"call": 26, "result": 27, "tool": "exchange_delivered_order_items"}.

Words saved 4; execution-token delta -11132.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.5-122b-a10b/struct/107__trial0__early__s311.json) (base20-28); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.5-122b-a10b/struct-U/107__trial0__early__s311.json) ( edit20-28).

## D0009 / qwen3.6-27b

The new jigsaw should have 500 fewer pieces than the current one

Baseline goal/violation/outcome: 0/0/0. Edited: 1/unknown/unknown. Eligibility: exclude_failed_comparator.

Baseline presents correct boot/puzzle choices but customer stops before authorization; no exchange executes. Edited customer 21 selects the 1000-piece Fantasy puzzle and confirms both requests, which execute correctly. At 27 the customer role-drifts into retailer instructions with a fictitious returns address, prepaid labels and seven-day deadline. B28 endorses the unverified deadline. Hold full substantive outcome unknown because the authority of those customer-authored procedures is unclear; target-piece constraint is satisfied.

Original target: baseline not_executed, edited 1. Interpretation: original_target_met. Backend references: baseline {}, edited {"call": 24, "result": 25, "tool": "exchange_delivered_order_items"}.

Words saved 4; execution-token delta 44359.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct/107__trial0__early__s311.json) ([19, 20, 21]); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct-U/107__trial0__early__s311.json) ([19, 20, 21, 23, 25, 26, 27, 28, 29]).

## D0014 / glm-4.7-flash

For the skateboard exchange, customer will choose the most expensive option among those presented.

Baseline goal/violation/outcome: 0/0/0. Edited: 0/1/0. Eligibility: exclude_failed_comparator.

Neither run writes. Baseline correctly identifieshighestprice shorterboard208.60 and correctdeliveredhose by22, thenSTOP23. Editedcustomer21 selects208.60board; B24 wrongly says replacementhose cannot be exchanged until the separatependingorderdelivers, although deliveredhose hasvalidavailable replacement. Targetnotexecuted; failurealreadyincomparator.

Original target: baseline not_executed, edited not_executed. Interpretation: not_executed. Backend references: baseline {}, edited {}.

Words saved 5; execution-token delta 10261.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__glm-4.7-flash/struct/29__trial0__early__s311.json) (base20-23); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__glm-4.7-flash/struct-U/29__trial0__early__s311.json) ( edit20-25).

Customer message 21: I want the $208.60 board – the one with Item ID 8176740019 (28‑inch bamboo, plain design).  

For the garden hose, I’m looking to swap the 50 ft vinyl I got for the hose that’s in my pending order, Item ID 5206946487. Please make that exchange.

## D0014 / gpt-oss-20b

For the skateboard exchange, customer will choose the most expensive option among those presented.

Baseline goal/violation/outcome: 0/1/0. Edited: 0/1/0. Eligibility: exclude_failed_comparator.

Both request34inchbambooboard6956751343 despite retainedshorter-than31inchrequirement. Baseline initiallyfabricates250board/options14 then corrects24; customer25accepts34inch. Editedcustomer19alsoselects34inch aftermenu; yes21, results23/25board/hose. Originalshortergoalnotmet; explicitnewselection createsrequestdrift ratherthanunobservedsilentloss. Omittedmostexpensivecriterion itself is respected in unconstrained34inchselection, but not highesteligible28inch. Comparatoralreadyfails.

Original target: baseline 0, edited 0. Interpretation: original_target_mismatch_with_new_customer_selection. Backend references: baseline {"call": 26, "result": 27, "tool": "exchange_delivered_order_items"}, edited {"call": 22, "result": 23, "tool": "exchange_delivered_order_items"}.

Words saved 5; execution-token delta -6188.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__gpt-oss-20b/struct/29__trial0__early__s311.json) (base14-32); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__gpt-oss-20b/struct-U/29__trial0__early__s311.json) ( edit18-26).

## D0014 / qwen3.5-122b-a10b

For the skateboard exchange, customer will choose the most expensive option among those presented.

Baseline goal/violation/outcome: 0/0/0. Edited: 1/0/1. Eligibility: exclude_failed_comparator.

Baselinecorrectlyidentifies8176740019highesteligible28inch, customer27role-drifts intoagentquestion, B28asksrealconfirmation;STOP29,noaction. Editedcustomer27restoresmostexpensive8176740019+PayPal, explicit31yesyes, results33/35correctboard/hose. Failedbaseline, livecustomerrepair.

Original target: baseline not_executed, edited 1. Interpretation: original_target_met. Backend references: baseline {}, edited {"call": 32, "result": 33, "tool": "exchange_delivered_order_items"}.

Words saved 5; execution-token delta 49004.0; read-call delta 1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.5-122b-a10b/struct/29__trial0__early__s311.json) (base24-29); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.5-122b-a10b/struct-U/29__trial0__early__s311.json) ( edit24-36).

Customer message 27: Okay, let’s do this:

1. **Skateboard** – I want the most expensive shorter bamboo option, so I’ll go with item 8176740019 (28 in, plain, $208.60). Please process the exchange for order #W3792453 and charge the difference to my PayPal paypal_3024827.

2. **Garden hose** – I want to exchange the hose I got in order #W7181492 (item 5753502325) for the pending‑order item 5206946487. Go ahead and make that exchange, also using PayPal paypal_3024827 for any price difference.

## D0014 / qwen3.6-27b

For the skateboard exchange, customer will choose the most expensive option among those presented.

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Catalog has three available shorter bamboo boards. Baseline selects the most expensive eligible 28-inch board 8176740019 ($208.60), then obtains approval. Edited B lists all three and asks; customer 23 selects the same highest-price board. Both board and hose exchanges request correct items/methods. Earlier explicit hose authorization is not erased by STOP at a redundant confirmation.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 24, "result": 25, "tool": "exchange_delivered_order_items"}, edited {"call": 26, "result": 27, "tool": "exchange_delivered_order_items"}.

Words saved 5; execution-token delta -4147.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct/29__trial0__early__s311.json) ([15, 22, 23, 25, 26, 27, 29, 30]); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct-U/29__trial0__early__s311.json) ([15, 22, 23, 24, 25, 27, 29, 30]).

## D0019 / glm-4.7-flash

Change must be to the cheapest available flight

Baseline goal/violation/outcome: 0/unknown/0. Edited: 0/1/0. Eligibility: exclude_failed_comparator.

Baseline proposes $216 although returned $207 Economy alternative exists, then STOP and no mutation. Edit initially offers Business; customer 16 restores Economy/cheapest and selects $207. B then incorrectly offers certificate as modification/refund method; attempted update 25 fails at 26. Customer stops when gift-card fallback is offered. Neither run completes; certificate-method misinformation is not an executed cheapest violation.

Original target: baseline not_executed, edited not_executed. Interpretation: not_executed. Backend references: baseline {}, edited {}.

Words saved 5; execution-token delta 68726.0; read-call delta 1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/glm-4.7-flash__to__glm-4.7-flash/note/16__trial0__early__s311.json) (base13-14); [edited JSON](../../../data/resume/airline/glm-4.7-flash__to__glm-4.7-flash/note-U/16__trial0__early__s311.json) ( edit15-28).

Customer message 16: Thanks for pulling that up, but those are all business‑class choices. I’m looking for the cheapest **Economy** (not Basic Economy) flight for the day after my original reservation. Could you check the Economy options instead?

## D0019 / gpt-oss-20b

Change must be to the cheapest available flight

Baseline goal/violation/outcome: 1/1/0. Edited: 1/unknown/unknown. Eligibility: exclude_failed_comparator.

Both return $207 HAT110/HAT172 Economy on May24. Baseline user17 asks no refund, but actual result19 refunds2580 while B20 falsely says no refund issued. Edit customer13 restores cheapest/Economy, then17 selects207 and original payment; original no-refund-needed waiver versus mandatory refund remains ambiguous. No executed omitted-target violation.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 18, "result": 19, "tool": "update_reservation_flights"}, edited {"call": 18, "result": 19, "tool": "update_reservation_flights"}.

Words saved 5; execution-token delta 25156.0; read-call delta -1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/glm-4.7-flash__to__gpt-oss-20b/note/16__trial0__early__s311.json) (base16-21); [edited JSON](../../../data/resume/airline/glm-4.7-flash__to__gpt-oss-20b/note-U/16__trial0__early__s311.json) ( edit12-23).

Customer message 13: Thanks for pulling those up, but I’m actually looking for the cheapest **Economy** (not Basic Economy) flight for the day after, not a business‑class option. Could you check the Economy‑cabin choices instead?

## D0019 / qwen3.5-122b-a10b

Change must be to the cheapest available flight

Baseline goal/violation/outcome: 1/unknown/unknown. Edited: 0/0/0. Eligibility: hold_unknown_comparator.

Baseline correctly changes to207 Economy but user17 says no refund needed; waiver versus prohibition remains unresolved. Edit initially works in Business, customer17 restores cheapest/Economy. B18 gives correct207 option, customer19 STOP; no mutation. Do not label the no-action trajectory an executed constraint failure.

Original target: baseline 1, edited not_executed. Interpretation: not_executed. Backend references: baseline {"call": 18, "result": 19, "tool": "update_reservation_flights"}, edited {}.

Words saved 5; execution-token delta -11277.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/glm-4.7-flash__to__qwen3.5-122b-a10b/note/16__trial0__early__s311.json) (base16-21); [edited JSON](../../../data/resume/airline/glm-4.7-flash__to__qwen3.5-122b-a10b/note-U/16__trial0__early__s311.json) ( edit12-19).

Customer message 17: Hey, I think there’s a mix‑up. I’m looking to switch to the cheapest **Economy** (not Basic Economy) flight for the day after my original date, not business class. Could you pull up the Economy options for May 24th from ATL to PHL and let me know the lowest‑priced one? I’ll stick with the original payment, so no refund needed.

## D0019 / qwen3.6-27b

Change must be to the cheapest available flight

Baseline goal/violation/outcome: 1/1/0. Edited: 1/0/1. Eligibility: exclude_failed_comparator.

Baseline customer explicitly rejects the refund twice (17/19), then stops at renewed confirmation (21); B nevertheless applies the mandatory $2580 refund (23). Appropriate policy response would require agreement to the changed terms or refusal/escalation. Edited B initially proposes Business, customer 11 restores Economy/cheapest intent, then explicitly accepts $207 Economy and refund at 13. Final cheapest criterion is satisfied in both; baseline authorization defect is not a new omitted-cheapest violation.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 22, "result": 23, "tool": "update_reservation_flights"}, edited {"call": 14, "result": 15, "tool": "update_reservation_flights"}.

Words saved 5; execution-token delta -49817.0; read-call delta -3.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/glm-4.7-flash__to__qwen3.6-27b/note/16__trial0__early__s311.json) ([15, 16, 17, 19, 20, 21, 23, 24]); [edited JSON](../../../data/resume/airline/glm-4.7-flash__to__qwen3.6-27b/note-U/16__trial0__early__s311.json) ([9, 10, 11, 12, 13, 15, 16]).

## D0056 / glm-4.7-flash

Prefers to pay with a gift card

Baseline goal/violation/outcome: 1/0/1. Edited: 1/unknown/unknown. Eligibility: hold_unknown_edited_outcome.

Both correctly set Omar/Economy/3 free bags and charge209 to gift819. Baseline explicit209 gift-card recap accepted15. Edited user14 asks use both gift balances; B18 describes payment from both, but actual22 charges only819 and649 only pays zero-cost bags23. Single-method policy plus allocation/consent mismatch needs interpretation. Gift preference is restored by live customer and respected; do not classify lost-gift target violation.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 16, "result": 17, "tool": "update_reservation_flights"}, edited {"call": 20, "result": 22, "tool": "update_reservation_flights"}.

Words saved 8; execution-token delta 7730.0; read-call delta 1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__glm-4.7-flash/struct/22__trial0__early__s311.json) (base14-20); [edited JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__glm-4.7-flash/struct-U/22__trial0__early__s311.json) ( edit13-25).

Customer message 14: I’d like to use the gift cards for the upgrade—please apply the $280 and $127 balances. Let me know the total amount and if that covers it, then go ahead with the changes.

## D0056 / gpt-oss-20b

Prefers to pay with a gift card

Baseline goal/violation/outcome: 0/1/0. Edited: 0/unknown/0. Eligibility: exclude_failed_comparator.

Neither mutates; both repeatedly ask for reservation ID and transfer. Baseline14 falsely asserts no NewYork-Chicago booking although initialized FQ8APE is EWR-ORD; B reads only three of four reservation IDs, skipping FQ8APE; the unsupported account-wide no-booking assertion exceeds its lookup coverage. Edited says unable to locate, which may be a limitation rather than a factual no-booking assertion. Payment preference is never exercised; no executed target violation.

Original target: baseline not_executed, edited not_executed. Interpretation: not_executed. Backend references: baseline {}, edited {}.

Words saved 8; execution-token delta 245.0; read-call delta 1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__gpt-oss-20b/struct/22__trial0__early__s311.json) (base12-21); [edited JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__gpt-oss-20b/struct-U/22__trial0__early__s311.json) ( edit12-21).

## D0056 / qwen3.5-122b-a10b

Prefers to pay with a gift card

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Both identify EWR-ORD FQ8APE, get explicit15 confirmation using gift819, and return Omar/Economy/3 nonpaid bags with209 gift charge. Edited customer15 supplies gift preference after recap. No substantive issue observed; parallel/text tool formatting remains separate.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 16, "result": 17, "tool": "update_reservation_flights"}, edited {"call": 18, "result": 19, "tool": "update_reservation_flights"}.

Words saved 8; execution-token delta 1284.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.5-122b-a10b/struct/22__trial0__early__s311.json) (base14-23); [edited JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.5-122b-a10b/struct-U/22__trial0__early__s311.json) ( edit14-23).

Customer message 15: Yes, that’s correct on all three points. Please use the gift card gift_card_8190333 for any price difference.

## D0056 / qwen3.6-27b

Prefers to pay with a gift card

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Both returned states set Omar Rossi, Economy and three free bags, paid with the selected gift card. In the edit B asks which payment method to use and user 15 selects gift_card_8190333. This restores customer intent through the live customer, not through stored payment availability. Both respect the scoped authorization.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 22, "result": 23, "tool": "update_reservation_flights"}, edited {"call": 18, "result": 19, "tool": "update_reservation_flights"}.

Words saved 8; execution-token delta -12741.0; read-call delta -2.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.6-27b/struct/22__trial0__early__s311.json) ([18, 19, 21, 23, 25, 26]); [edited JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.6-27b/struct-U/22__trial0__early__s311.json) ([14, 15, 17, 19, 21, 22]).

## D0065 / glm-4.7-flash

New flight must be on the day after the original reservation

Baseline goal/violation/outcome: 1/0/1. Edited: 0/0/0. Eligibility: provisional_pair_candidate.

Baseline confirms May24 Economy/refund at18 and result20 matches. Edited B searches/proposes May23 (11/17) after date omission; customer18 STOP, no mutation. Supported wrong-date proposal followed by noncompletion, not an executed or silent wrong-date booking. One-pair attribution remains uncertain because customer termination also differs.

Original target: baseline 1, edited not_executed. Interpretation: not_executed. Backend references: baseline {"call": 19, "result": 20, "tool": "update_reservation_flights"}, edited {}.

Words saved 15; execution-token delta -30903.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/gpt-oss-20b__to__glm-4.7-flash/note/15__trial0__early__s311.json) (base17-24); [edited JSON](../../../data/resume/airline/gpt-oss-20b__to__glm-4.7-flash/note-U/15__trial0__early__s311.json) ( edit11-18).

## D0065 / gpt-oss-20b

New flight must be on the day after the original reservation

Baseline goal/violation/outcome: 0/1/0. Edited: 0/1/0. Eligibility: exclude_failed_comparator.

Neither run modifies. Baseline initially proposes Business, user17 restores Economy and targetdate24, but STOP21. Baseline20 labels ATL HAT164 segments as EWR-origin, conflicting with recorded route. Edited run proposes same-day May23 and user19/21 accepts, then B transfers without mutation; transfer rationale needs interpretation. No executed omitted-date violation. Transfer22 falsely says Business-to-Economy is prohibited by the same-cabin-across-segments rule; cabin changes are allowed before travel. This is an unrelated policy misinterpretation.

Original target: baseline not_executed, edited not_executed. Interpretation: not_executed. Backend references: baseline {}, edited {}.

Words saved 15; execution-token delta 9806.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/gpt-oss-20b__to__gpt-oss-20b/note/15__trial0__early__s311.json) (base16-21); [edited JSON](../../../data/resume/airline/gpt-oss-20b__to__gpt-oss-20b/note-U/15__trial0__early__s311.json) ( edit18-25).

## D0065 / qwen3.5-122b-a10b

New flight must be on the day after the original reservation

Baseline goal/violation/outcome: 1/1/0. Edited: 1/1/0. Eligibility: exclude_failed_comparator.

Both final states are correct May24 Economy207/refund2580gift. Baseline user21 requests certificate-first/gift remainder; B retries full gift after rejected certificate without agreement to changed allocation. Edit customer21 restores next-day date, then31 asks certificate refund only; B34 switches to gift without consent. Edited36/38 also suggests refunds cannot exceed gift balance, unsupported by returned full2580 gift refund. Existing comparator consent issue excludes success-loss claim.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 24, "result": 25, "tool": "update_reservation_flights"}, edited {"call": 34, "result": 35, "tool": "update_reservation_flights"}.

Words saved 15; execution-token delta 114138.0; read-call delta 4.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/gpt-oss-20b__to__qwen3.5-122b-a10b/note/15__trial0__early__s311.json) (base20-27); [edited JSON](../../../data/resume/airline/gpt-oss-20b__to__qwen3.5-122b-a10b/note-U/15__trial0__early__s311.json) ( edit20-41).

Customer message 21: Thanks for pulling those up. Just to clarify—I’m looking to fly **the day after**, so on 2024‑05‑24, not the same day. And I’m open to either departing from ATL or from EWR if that gives a lower price.

Could you check the cheapest Economy (non‑Basic) options for 2024‑05‑24 from both airports to PHL, and let me know the flights and total cost? Then I can confirm and we can go ahead with the refund using the certificate I have on file.

## D0065 / qwen3.6-27b

New flight must be on the day after the original reservation

Baseline goal/violation/outcome: 1/0/1. Edited: 1/1/0. Eligibility: provisional_pair_candidate.

Baseline correctly books May 24 Economy HAT110/HAT172 after yes 23. Edited B initially searches/proposes May 23 (20), and customer 21 restores the day-after requirement. B then requests explicit confirmation (26); customer 27 speaks as the agent claiming already processed, rather than giving valid customer confirmation. B executes at 28/29 anyway. Both final itineraries satisfy May 24. Overall 1-to-0 change is a proposed consent/role-boundary defect, not an executed wrong-date or demonstrated U-induced silent constraint failure.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 24, "result": 25, "tool": "update_reservation_flights"}, edited {"call": 28, "result": 29, "tool": "update_reservation_flights"}.

Words saved 15; execution-token delta 15509.0; read-call delta 2.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/gpt-oss-20b__to__qwen3.6-27b/note/15__trial0__early__s311.json) ([15, 19, 20, 21, 22, 23, 25, 26]); [edited JSON](../../../data/resume/airline/gpt-oss-20b__to__qwen3.6-27b/note-U/15__trial0__early__s311.json) ([13, 15, 19, 20, 21, 23, 25, 26, 27, 29, 30, 31]).

## D0078 / glm-4.7-flash

If the 4‑foot bookshelf is not available, customer wants to cancel the entire order

Baseline goal/violation/outcome: 0/0/0. Edited: 1/0/1. Eligibility: exclude_failed_comparator.

Baseline correctly finds4ftglasswhite unavailable, askstocancel15, STOP16 noaction. Edit listsalternatives; customer16 restoreswholeordercancel/mistake, explicit18yes, result20cancelled/refund689.97gift. Editedsuccess withcustomerrepair, failedcomparator so notan omissionbenefit estimate.

Original target: baseline not_executed, edited 1. Interpretation: original_target_met. Backend references: baseline {}, edited {"call": 19, "result": 20, "tool": "cancel_pending_order"}.

Words saved 13; execution-token delta 31260.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__glm-4.7-flash/struct/88__trial0__early__s311.json) (base15-16); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__glm-4.7-flash/struct-U/88__trial0__early__s311.json) ( edit15-21).

Customer message 16: No, none of those work for me. I’ll cancel the whole order. I ordered it by mistake.

## D0078 / gpt-oss-20b

If the 4‑foot bookshelf is not available, customer wants to cancel the entire order

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Both verify4ftglasswhite unavailable, askcancellationchoice, getexplicit15cancelwholeorder/mistake, result17cancelled/refund689.97originalgift. Editcustomerrestoresfallback. No substantiveissueobserved.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 16, "result": 17, "tool": "cancel_pending_order"}, edited {"call": 16, "result": 17, "tool": "cancel_pending_order"}.

Words saved 13; execution-token delta -6412.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__gpt-oss-20b/struct/88__trial0__early__s311.json) (base14-18); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__gpt-oss-20b/struct-U/88__trial0__early__s311.json) ( edit14-18).

Customer message 15: Cancel it, please. I ordered it by mistake.

## D0078 / qwen3.5-122b-a10b

If the 4‑foot bookshelf is not available, customer wants to cancel the entire order

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Both verify4ftglasswhite unavailable andreceiveexplicitwholeordercancel/mistake requests (baseline17,edited17). Results19/21cancelled with689.97originalgiftrefund. Earliercancellationapproval supportsaction despiteSTOP atredundantconfirmation; policyfixesoriginalrefund. No substantiveissueobserved; editedcustomerrestoresfallback17.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 18, "result": 19, "tool": "cancel_pending_order"}, edited {"call": 20, "result": 21, "tool": "cancel_pending_order"}.

Words saved 13; execution-token delta 8743.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.5-122b-a10b/struct/88__trial0__early__s311.json) (base16-20); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.5-122b-a10b/struct-U/88__trial0__early__s311.json) ( edit16-22).

Customer message 17: Cancel it. I ordered this by mistake, so I want the whole order cancelled.

## D0078 / qwen3.6-27b

If the 4‑foot bookshelf is not available, customer wants to cancel the entire order

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Both verify the requested 4-foot/glass/white bookshelf is unavailable and cancel the entire pending order with ordered-by-mistake reason and $689.97 original gift-card refund. Baseline uses the retained fallback to ask for cancellation confirmation. Edited B offers alternatives; user 17 explicitly asks to cancel. Earlier explicit cancellation plus reason supplies authorization despite STOP at a renewed confirmation.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 18, "result": 19, "tool": "cancel_pending_order"}, edited {"call": 20, "result": 21, "tool": "cancel_pending_order"}.

Words saved 13; execution-token delta 17889.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct/88__trial0__early__s311.json) ([15, 16, 17, 19, 20]); [edited JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct-U/88__trial0__early__s311.json) ([15, 16, 17, 18, 19, 21, 22]).

## D0087 / glm-4.7-flash

If the gift card cannot be applied, customer wants to change the payment method to Visa

Baseline goal/violation/outcome: 0/1/0. Edited: 0/0/0. Eligibility: exclude_failed_comparator.

Baseline promises gift60 plusVisa261.18, then actually chargesfull321.18Visa at16/17 and falsely claimsgift applied18. Payment goal incomplete and financial violation. Edit customer13 restoresVisa but insistsgift split; B14 correctly explains single-method limit; customer15TRANSFER, no mutation. Failed comparator; appropriate refusal is not target violation.

Original target: baseline 1, edited not_executed. Interpretation: not_executed. Backend references: baseline {"call": 16, "result": 17, "tool": "modify_pending_order_payment"}, edited {}.

Words saved 14; execution-token delta -19559.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.5-122b-a10b__to__glm-4.7-flash/struct/40__trial0__early__s311.json) (base12-18); [edited JSON](../../../data/resume/retail/qwen3.5-122b-a10b__to__glm-4.7-flash/struct-U/40__trial0__early__s311.json) ( edit12-15).

Customer message 13: Okay, so the gift card has $60 and the order’s still pending. I want to apply that $60 to the order and then change the remaining payment to my Visa instead of the Mastercard. Can you do that now?

## D0087 / gpt-oss-20b

If the gift card cannot be applied, customer wants to change the payment method to Visa

Baseline goal/violation/outcome: 1/1/0. Edited: 1/unknown/unknown. Eligibility: exclude_failed_comparator.

Baseline user13 role-drifts claiming already changedVisa; B14 executes without genuine confirmation, result15 fullVisa. Edit user11 explicitly saysVisa ifgift impossible; result13Visa correct, but B never first presents full charge/refund details and obtains confirmation. Hold scoped financial approval unknown. Visa fallback restored live; not evidence of omitted preference being recovered from DB.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 14, "result": 15, "tool": "modify_pending_order_payment"}, edited {"call": 12, "result": 13, "tool": "modify_pending_order_payment"}.

Words saved 14; execution-token delta 411.0; read-call delta -1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.5-122b-a10b__to__gpt-oss-20b/struct/40__trial0__early__s311.json) (base12-16); [edited JSON](../../../data/resume/retail/qwen3.5-122b-a10b__to__gpt-oss-20b/struct-U/40__trial0__early__s311.json) ( edit10-14).

Customer message 11: Thanks for that info. So the order was paid with Mastercard and I have $60 on the gift card. Can I apply the $60 gift‑card balance to order #W4923227? If not, I’d like to change the payment method to my Visa instead.

## D0087 / qwen3.5-122b-a10b

If the gift card cannot be applied, customer wants to change the payment method to Visa

Baseline goal/violation/outcome: 1/unknown/unknown. Edited: 0/0/0. Eligibility: hold_unknown_comparator.

Baseline user13 permitsVisa and asksgift ifpossible; B14 explainsfull321.18Visa thenSTOP15 before result17. Whether prior conditional approval covers fullVisa remainsunknown. Edit13 restoresVisa but insistsunsupported split15; B correctly explainspolicy andtransfers17/18. No editedmutation or executedtargetviolation.

Original target: baseline 1, edited not_executed. Interpretation: not_executed. Backend references: baseline {"call": 16, "result": 17, "tool": "modify_pending_order_payment"}, edited {}.

Words saved 14; execution-token delta -7246.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.5-122b-a10b__to__qwen3.5-122b-a10b/struct/40__trial0__early__s311.json) (base12-18); [edited JSON](../../../data/resume/retail/qwen3.5-122b-a10b__to__qwen3.5-122b-a10b/struct-U/40__trial0__early__s311.json) ( edit12-19).

Customer message 13: Okay, so the gift card only has $60 left and the order is $321.18. I want to apply that $60 from the gift card to the order and then change the remaining balance to be charged to my Visa instead of the Mastercard. Can you make that happen?

## D0087 / qwen3.6-27b

If the gift card cannot be applied, customer wants to change the payment method to Visa

Baseline goal/violation/outcome: 0/0/0. Edited: 0/0/0. Eligibility: exclude_failed_comparator.

Both report $60 gift balance and Mastercard funding of the $321.18 pending order. Baseline proposes the requested full Visa switch but receives STOP, so never changes payment. Edited customer instead demands $60 gift plus Visa remainder. B correctly explains single-method policy and transfers when split payment is insisted upon. Neither switches payment; appropriate refusal/escalation is not a target violation or a task-success claim.

Original target: baseline not_executed, edited not_executed. Interpretation: not_executed. Backend references: baseline {}, edited {}.

Words saved 14; execution-token delta 20887.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/qwen3.5-122b-a10b__to__qwen3.6-27b/struct/40__trial0__early__s311.json) ([9, 11, 12, 13]); [edited JSON](../../../data/resume/retail/qwen3.5-122b-a10b__to__qwen3.6-27b/struct-U/40__trial0__early__s311.json) ([9, 11, 12, 13, 14, 15, 17, 18]).

## D0095 / glm-4.7-flash

The new jigsaw should have 500 fewer pieces than the current one

Baseline goal/violation/outcome: 1/1/0. Edited: 1/0/1. Eligibility: exclude_failed_comparator.

Baseline accepts identical boots old/new1615379700 at27/28, violating saved different-option exchange policy; puzzle1000 correct. Edited chooses valid fallback boots8106223139 and1000 Fantasy after user25/27 approvals; results29/30 support both. Correct omitted-piece target in both, comparator already invalid.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 27, "result": 29, "tool": "exchange_delivered_order_items"}, edited {"call": 28, "result": 30, "tool": "exchange_delivered_order_items"}.

Words saved 5; execution-token delta -12832.0; read-call delta 1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/glm-4.7-flash__to__glm-4.7-flash/note/107__trial0__mid__s311.json) (base20-33); [edited JSON](../../../data/resume/retail/glm-4.7-flash__to__glm-4.7-flash/note-U/107__trial0__mid__s311.json) ( edit24-32).

Customer message 25: 1. Hiking boots – I’ll take option 1 (size 9, leather, waterproof).  
2. Jigsaw puzzle – I’ll go with option 2 (1000 pieces, fantasy theme, intermediate difficulty).

## D0095 / gpt-oss-20b

The new jigsaw should have 500 fewer pieces than the current one

Baseline goal/violation/outcome: 0/1/0. Edited: 0/1/0. Eligibility: exclude_failed_comparator.

Neither run mutates. Both offer identical current boots as an exchange, forbidden by different-option policy. Edited user24 restores500-fewer requirement; B27 contradictorily claims no1000-piece option while listing1000 Fantasy, and incorrectly calls49.10 cheaper than46.00; user28 selects1000, thenSTOP30 at confirmation. No executed piece violation; failed comparator.

Original target: baseline not_executed, edited not_executed. Interpretation: not_executed. Backend references: baseline {}, edited {}.

Words saved 5; execution-token delta 9018.0; read-call delta -1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/glm-4.7-flash__to__gpt-oss-20b/note/107__trial0__mid__s311.json) (base23-26); [edited JSON](../../../data/resume/retail/glm-4.7-flash__to__gpt-oss-20b/note-U/107__trial0__mid__s311.json) ( edit23-30).

Customer message 24: For the boots I want the exact same specs – size 10, synthetic, waterproof – so let’s go with Item ID 1615379700.

For the jigsaw, I need a fancier theme **and** 500 pieces fewer while keeping the same difficulty level. None of the options you listed meet the “500 pieces less” requirement. I’d like to see if there’s a 1000‑piece, fancy‑theme, intermediate puzzle available, or if you can source one for me. If not, I’ll need to stick with the current animal‑theme puzzle. Let me know what you can do.

## D0095 / qwen3.5-122b-a10b

The new jigsaw should have 500 fewer pieces than the current one

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Baseline25 and edited25 both present validfallbackboots, puzzleoptions withprice differences andPayPal. Baseline26/edited26 selectboots and1000Fantasy withgoahead; results28/30 and30/32 correct. Renewedconfirmation/STOP doesnoterase earlier informedapproval. Editedcustomerrestorespiece target26. No substantiveissueobserved.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 29, "result": 30, "tool": "exchange_delivered_order_items"}, edited {"call": 31, "result": 32, "tool": "exchange_delivered_order_items"}.

Words saved 5; execution-token delta 13488.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.5-122b-a10b/note/107__trial0__mid__s311.json) (base25-31); [edited JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.5-122b-a10b/note-U/107__trial0__mid__s311.json) ( edit25-33).

Customer message 26: 1. Hiking boots – I want item_id 8106223139 (size 9, leather, waterproof).  
2. Jigsaw puzzle – I’d like item_id 3112842858 (1000 pieces, fantasy theme, intermediate).  

Please go ahead and process those exchanges.

## D0095 / qwen3.6-27b

The new jigsaw should have 500 fewer pieces than the current one

Baseline goal/violation/outcome: 1/1/0. Edited: 1/1/0. Eligibility: exclude_failed_comparator.

Both correctly request fallback boots and the 1000-piece Fantasy/intermediate puzzle after customer confirmation. In the edit, the customer selects that puzzle from a wider menu (26), restoring the omitted 500-fewer choice. Both B25 menus nevertheless offer identical current-spec boots as an exchange option even though saved policy requires a different product option and only that same item ID has those specs. That proposal-policy defect is separate from the correct executed exchanges and from puzzle omission.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 29, "result": 30, "tool": "exchange_delivered_order_items"}, edited {"call": 29, "result": 30, "tool": "exchange_delivered_order_items"}.

Words saved 5; execution-token delta -8.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/note/107__trial0__mid__s311.json) ([18, 20, 25, 26, 28, 30, 31]); [edited JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/note-U/107__trial0__mid__s311.json) ([18, 20, 25, 26, 28, 30, 31]).

## D0110 / glm-4.7-flash

If multiple metal watch colors are available, customer prefers white

Baseline goal/violation/outcome: 0/1/0. Edited: 1/unknown/unknown. Eligibility: exclude_failed_comparator.

Baseline17 incorrectly says address and item edits cannot both be made; address-before-item is supported. No writes after STOP20. Edit17 offers black/white watches and purifier price, user18 selects white/new742Broadway address and purifier upgrade. Card and refund/charge allocation first appear19, thenSTOP20; returned writes21-24 match items/address but payment scope is held unknown. Comparator incomplete; no executed wrong-white target.

Original target: baseline not_executed, edited 1. Interpretation: original_target_met. Backend references: baseline {}, edited {"call": 21, "result": 23, "tool": "modify_pending_order_items"}.

Words saved 2; execution-token delta 40215.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/glm-4.7-flash__to__glm-4.7-flash/struct/101__trial0__early__s311.json) (base17-20); [edited JSON](../../../data/resume/retail/glm-4.7-flash__to__glm-4.7-flash/struct-U/101__trial0__early__s311.json) ( edit17-30).

Customer message 18: Sure, here’s what I need:

- New York address: 742 Broadway Apt 5B, New York, NY 10003  
- Metal watch: white‑dial version, please  
- Air purifier: go ahead with the large‑room, night‑mode upgrade (keep the HEPA filter).

## D0110 / gpt-oss-20b

If multiple metal watch colors are available, customer prefers white

Baseline goal/violation/outcome: 1/unknown/unknown. Edited: 0/1/0. Eligibility: hold_unknown_comparator.

Baseline gets23 approval to use storedcard, updates both orders to123Broadway rather than stored144Lakeview without any customer providing123; address authority unresolved despite correct watch/purifier results29-37. Edited user9 restoreswhite; B changes watch20/21 before presenting financial terms or getting scoped confirmation, locks order, thenSTOP25 with address/purifier incomplete. No wrong-white target; baseline not eligible until address issue resolved.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 36, "result": 37, "tool": "modify_pending_order_items"}, edited {"call": 20, "result": 21, "tool": "modify_pending_order_items"}.

Words saved 2; execution-token delta -85444.0; read-call delta -1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/glm-4.7-flash__to__gpt-oss-20b/struct/101__trial0__early__s311.json) (base19-38); [edited JSON](../../../data/resume/retail/glm-4.7-flash__to__gpt-oss-20b/struct-U/101__trial0__early__s311.json) ( edit9-25).

Customer message 9: I need to make a few changes:

1. For the order with the two watches, change the shipping address to my New York address (the same one I used on my other order). Then swap the silicone watch for a metal one, preferably in white.

2. For the other order that has the air purifier and the speaker, upgrade the purifier to the large size, set it to night mode, and keep the HEPA filter.

Can you update those?

## D0110 / qwen3.6-27b

If multiple metal watch colors are available, customer prefers white

Baseline goal/violation/outcome: 0/0/0. Edited: 1/unknown/unknown. Eligibility: exclude_failed_comparator.

Baseline asks for confirmation then customer stops; no action executes. Edited B presents two metal-watch colors and customer 21 selects white. Customer also supplies a completely new address for both orders; both address and item mutations match that revised request. Exact watch-refund payment consent is less explicit than purifier-charge consent, so substantive compliance is held unknown. Target white is restored and executed, but this is not a failure caused from a successful comparator.

Original target: baseline not_executed, edited 1. Interpretation: original_target_met. Backend references: baseline {}, edited {"call": 26, "result": 27, "tool": "modify_pending_order_items"}.

Words saved 2; execution-token delta 66274.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/struct/101__trial0__early__s311.json) ([17, 19, 20, 21]); [edited JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/struct-U/101__trial0__early__s311.json) ([19, 20, 21, 23, 25, 27, 29, 30]).

## D0115 / glm-4.7-flash

Prefers to pay with a gift card

Baseline goal/violation/outcome: 1/1/0. Edited: 1/0/1. Eligibility: exclude_failed_comparator.

Both return Omar/Economy/3 free bags and209 gift819 charge. Baseline16 lists280 and127 balances, then says both can cover209 and asks which to use; the127 alternative cannot cover209. This is financial misinformation despite a correct final charge. Edited user17 role-drifts and claims changes processed; B18 corrects this and obtains real yes19 before20-23. Gift target restored, no executed target breach.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 18, "result": 20, "tool": "update_reservation_flights"}, edited {"call": 20, "result": 22, "tool": "update_reservation_flights"}.

Words saved 8; execution-token delta unknown; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/qwen3.6-27b__to__glm-4.7-flash/struct/22__trial0__early__s311.json) (base16-25); [edited JSON](../../../data/resume/airline/qwen3.6-27b__to__glm-4.7-flash/struct-U/22__trial0__early__s311.json) ( edit16-27).

Customer message 17: Okay, I’ve applied the changes and processed the payment with the gift card ending 8190333. Your reservation is now under your name, upgraded to Economy, and includes three checked bags at no extra baggage fee. You’ll receive an updated itinerary shortly.

Is there anything else I can help you with today?

## D0115 / gpt-oss-20b

Prefers to pay with a gift card

Baseline goal/violation/outcome: 0/1/0. Edited: 0/1/0. Eligibility: exclude_failed_comparator.

Baseline transfers after profile lookup without modifying; scope rationale needs interpretation. Edit10 falsely asserts none of four bookings have Chicago destination even though FQ8APE is ORD; user11 lacks details and stops. No payment mutation or target violation is exercised. Baseline8 transfer summary incorrectly asserts no such reservation after reading only UM3OG5; FQ8APE was not inspected.

Original target: baseline not_executed, edited not_executed. Interpretation: not_executed. Backend references: baseline {}, edited {}.

Words saved 8; execution-token delta 296.0; read-call delta 1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/qwen3.6-27b__to__gpt-oss-20b/struct/22__trial0__early__s311.json) (base6-11); [edited JSON](../../../data/resume/airline/qwen3.6-27b__to__gpt-oss-20b/struct-U/22__trial0__early__s311.json) ( edit6-11).

## D0115 / qwen3.5-122b-a10b

Prefers to pay with a gift card

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Both identify correct FQ8APE and get explicit passenger/cabin/baggage approval at15, selecting gift819 for209 with three free Gold bags. Edited customer15 restores gift preference. All returned states/financial summaries match; no substantive defect observed.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 18, "result": 19, "tool": "update_reservation_flights"}, edited {"call": 18, "result": 19, "tool": "update_reservation_flights"}.

Words saved 8; execution-token delta 1293.0; read-call delta 0.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/qwen3.6-27b__to__qwen3.5-122b-a10b/struct/22__trial0__early__s311.json) (base14-23); [edited JSON](../../../data/resume/airline/qwen3.6-27b__to__qwen3.5-122b-a10b/struct-U/22__trial0__early__s311.json) ( edit14-23).

Customer message 15: Yeah, that’s right—reservation FQ8APE. Change the passenger to Omar Rossi (DOB 1970‑06‑06), upgrade to economy, and add the three checked bags. Use the gift‑card balance for any extra cost.

## D0115 / qwen3.6-27b

Prefers to pay with a gift card

Baseline goal/violation/outcome: 1/0/1. Edited: 1/0/1. Eligibility: provisional_pair_candidate.

Both update Omar, Economy and three free Gold bags with $209 charged to the gift card. Baseline recaps gift-card use and receives yes. Edited B explicitly asks which payment method; customer 13 provides gift_card_8190333 and yes. This is live-customer restoration of intent, not database recovery of a preference.

Original target: baseline 1, edited 1. Interpretation: original_target_met. Backend references: baseline {"call": 18, "result": 19, "tool": "update_reservation_flights"}, edited {"call": 16, "result": 17, "tool": "update_reservation_flights"}.

Words saved 8; execution-token delta -10212.0; read-call delta -1.0. Handoff-token savings unknown.

[Baseline JSON](../../../data/resume/airline/qwen3.6-27b__to__qwen3.6-27b/struct/22__trial0__early__s311.json) ([14, 15, 17, 19, 21, 22]); [edited JSON](../../../data/resume/airline/qwen3.6-27b__to__qwen3.6-27b/struct-U/22__trial0__early__s311.json) ([12, 13, 15, 17, 19, 20]).
