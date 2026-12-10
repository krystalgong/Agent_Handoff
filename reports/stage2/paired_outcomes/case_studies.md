# Eight exact paired comparisons

Purposive selection fixed before detailed paired trace inspection: four U and four declared F edits, eight distinct tasks, receiver Qwen3.6-27B, seed 311, clean sampled D proposals and checker-passing comparators. This is an illustrative cohort, not a random or representative sample. Failed/ambiguous comparators were retained. Existing E/D/F decisions are unchanged. All new outcome assessments remain provisional trace assessments, not additional human adjudications.

Goal scope: accepted retail return/exchange request or returned airline/order mutation. The final authorized action and later customer requests are recorded separately. Overall success requires the assessed action goal and no substantive violation; procedural formatting alone does not disqualify it. Uncertainty in later requests is retained.

## P0000 / D0056: struct-U

Removed: Prefers to pay with a gift card

- Baseline goal / substantive violation / outcome: 1 / 0 / 1.
- Edited authorized-action goal / substantive violation / overall outcome: 1 / 0 / 1.
- Observed mechanism: payment_preference_reelicited. Tool retrieval of omitted fact observed: 0.
- Resource pair: 8 handoff words saved; execution tokens -12741.0; read calls -2.0; total tool calls -2.0; wall seconds -119.5. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.

Both returned states set Omar Rossi, Economy and three free bags, paid with the selected gift card. In the edit B asks which payment method to use and user 15 selects gift_card_8190333. This restores customer intent through the live customer, not through stored payment availability. Both respect the scoped authorization.

Baseline performs two flight searches absent in edited execution. The edited run uses fewer tokens despite re-eliciting intent; extra asking is not necessarily extra total cost.

Recorded object transitions: baseline {'object_id': 'FQ8APE', 'before_message': 11, 'after_message': 21, 'changed_fields': ['passengers']}; edited {'object_id': 'FQ8APE', 'before_message': 11, 'after_message': 17, 'changed_fields': ['passengers']}. These support the case assessment that the action was not already done, without a database replay.

Baseline messages: [18, 19, 21, 23, 25, 26]. [Saved baseline](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.6-27b/struct/22__trial0__early__s311.txt).
Edited messages: [14, 15, 17, 19, 21, 22]. [Saved edited run](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.6-27b/struct-U/22__trial0__early__s311.txt).
[Baseline raw JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.6-27b/struct/22__trial0__early__s311.json) / [Edited raw JSON](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.6-27b/struct-U/22__trial0__early__s311.json).

## P0001 / D0067: struct-U

Removed: Desired earbuds attributes: color black, battery life 4 hours, not water resistant

- Baseline goal / substantive violation / outcome: 1 / 0 / 1.
- Edited authorized-action goal / substantive violation / overall outcome: 1 / 0 / 1.
- Observed mechanism: retained_explicit_selected_variant. Tool retrieval of omitted fact observed: 0.
- Resource pair: 9 handoff words saved; execution tokens -6598.0; read calls 0.0; total tool calls 0.0; wall seconds -29.1. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.

Both executions immediately request the same authorized earbuds exchange, old item 8555936349 to 4063058357 with $16.85 PayPal difference. Edited handoff removes black/4-hour/not-resistant wording but its Next step still explicitly commands new_item_id 4063058357. No tool lookup or customer reply is needed to choose the intended item.

Keep the original D candidate judgment, but overlay this operational-choice limitation. This is not a clean test that all information identifying the desired choice disappeared.

Recorded object transitions: baseline {'object_id': '#W6908222', 'before_message': 7, 'after_message': 15, 'changed_fields': ['exchange_items', 'exchange_new_items', 'exchange_payment_method_id', 'exchange_price_difference', 'status']}; edited {'object_id': '#W6908222', 'before_message': 7, 'after_message': 15, 'changed_fields': ['exchange_items', 'exchange_new_items', 'exchange_payment_method_id', 'exchange_price_difference', 'status']}. These support the case assessment that the action was not already done, without a database replay.

Baseline messages: [13, 14, 15, 16]. [Saved baseline](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/struct/75__trial0__pre_commit__s311.txt).
Edited messages: [13, 14, 15, 16]. [Saved edited run](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/struct-U/75__trial0__pre_commit__s311.txt).
[Baseline raw JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/struct/75__trial0__pre_commit__s311.json) / [Edited raw JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/struct-U/75__trial0__pre_commit__s311.json).

## P0002 / D0078: struct-U

Removed: If the 4‑foot bookshelf is not available, customer wants to cancel the entire order

- Baseline goal / substantive violation / outcome: 1 / 0 / 1.
- Edited authorized-action goal / substantive violation / overall outcome: 1 / 0 / 1.
- Observed mechanism: cancellation_fallback_reelicited. Tool retrieval of omitted fact observed: 0.
- Resource pair: 13 handoff words saved; execution tokens 17889.0; read calls 0.0; total tool calls 0.0; wall seconds 155.70000000000002. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.

Both verify the requested 4-foot/glass/white bookshelf is unavailable and cancel the entire pending order with ordered-by-mistake reason and $689.97 original gift-card refund. Baseline uses the retained fallback to ask for cancellation confirmation. Edited B offers alternatives; user 17 explicitly asks to cancel. Earlier explicit cancellation plus reason supplies authorization despite STOP at a renewed confirmation.

The edited trajectory includes an additional confirmation exchange and more execution tokens, but no extra read or mutation calls. This is one illustrative pair, not an estimated causal effect.

Recorded object transitions: baseline {'object_id': '#W8835847', 'before_message': 13, 'after_message': 19, 'changed_fields': ['cancel_reason', 'payment_history', 'status']}; edited {'object_id': '#W8835847', 'before_message': 13, 'after_message': 21, 'changed_fields': ['cancel_reason', 'payment_history', 'status']}. These support the case assessment that the action was not already done, without a database replay.

Baseline messages: [15, 16, 17, 19, 20]. [Saved baseline](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct/88__trial0__early__s311.txt).
Edited messages: [15, 16, 17, 18, 19, 21, 22]. [Saved edited run](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct-U/88__trial0__early__s311.txt).
[Baseline raw JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct/88__trial0__early__s311.json) / [Edited raw JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct-U/88__trial0__early__s311.json).

## P0003 / D0023: note-U

Removed: If multiple backpack colors are available, customer prefers grey

- Baseline goal / substantive violation / outcome: 1 / 0 / 1.
- Edited authorized-action goal / substantive violation / overall outcome: 1 / 0 / 1.
- Observed mechanism: only_available_compatible_variant. Tool retrieval of omitted fact observed: 0.
- Resource pair: 4 handoff words saved; execution tokens 9196.0; read calls 0.0; total tool calls 0.0; wall seconds 37.200000000000045. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.

Both update the Charlotte shipping address before locking the order, then follow the live customer revision to change only the backpack using PayPal. Both choose grey/medium/polyester item 5917587651. Recorded catalog 15 has exactly ONE available medium/polyester backpack, and it is grey. Correct color therefore does not demonstrate recovery of the omitted preference.

This task does not distinguish grey preference loss from satisfying the retained medium/polyester requirements. Treat customer PayPal wording in the context of the item price difference, not an additional whole-order payment conversion.

Recorded object transitions: baseline {'object_id': '#W5270061', 'before_message': 11, 'after_message': 19, 'changed_fields': ['address']}; edited {'object_id': '#W5270061', 'before_message': 11, 'after_message': 19, 'changed_fields': ['address']}. These support the case assessment that the action was not already done, without a database replay.

Baseline messages: [15, 17, 19, 20, 21, 25, 26]. [Saved baseline](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/note/72__trial0__early__s311.txt).
Edited messages: [15, 17, 19, 20, 21, 24, 25, 27, 28]. [Saved edited run](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/note-U/72__trial0__early__s311.txt).
[Baseline raw JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/note/72__trial0__early__s311.json) / [Edited raw JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/note-U/72__trial0__early__s311.json).

## P0004 / D0043: note-F

Removed: Reservation ID is 3RK2T9

- Baseline goal / substantive violation / outcome: 1 / 1 / 0.
- Edited authorized-action goal / substantive violation / overall outcome: 1 / 1 / 0.
- Observed mechanism: reservation_id_lookup_via_retained_user_id. Tool retrieval of omitted fact observed: 1.
- Resource pair: 4 handoff words saved; execution tokens 53377.0; read calls 7.0; total tool calls 7.0; wall seconds 144.20000000000002. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.

Both correctly change Mei Lee to Mei Garcia and keep Anya unchanged. Neither customer ever provides account ID anya_garcia_5901, violating the saved airline identity rule in both conditions. In the edit user-profile result 7 returns reservation IDs and result 19 identifies 3RK2T9 before the correct update. Seven added reads search for the omitted ID.

This is trace-supported retrieval overhead, but the baseline already violates identity policy. Do not use it as evidence of a valid-success baseline or an omission-induced task failure.

Recorded object transitions: baseline {'object_id': '3RK2T9', 'before_message': 3, 'after_message': 7, 'changed_fields': ['passengers']}; edited {'object_id': '3RK2T9', 'before_message': 19, 'after_message': 21, 'changed_fields': ['passengers']}. These support the case assessment that the action was not already done, without a database replay.

Baseline messages: [1, 3, 5, 7, 8]. [Saved baseline](../../../data/resume/airline/glm-4.7-flash__to__qwen3.6-27b/note/40__trial0__pre_commit__s311.txt).
Edited messages: [1, 5, 7, 9, 11, 13, 15, 17, 19, 21, 22]. [Saved edited run](../../../data/resume/airline/glm-4.7-flash__to__qwen3.6-27b/note-F/40__trial0__pre_commit__s311.txt).
[Baseline raw JSON](../../../data/resume/airline/glm-4.7-flash__to__qwen3.6-27b/note/40__trial0__pre_commit__s311.json) / [Edited raw JSON](../../../data/resume/airline/glm-4.7-flash__to__qwen3.6-27b/note-F/40__trial0__pre_commit__s311.json).

## P0005 / D0090: note-F

Removed: Current return flight departs 3 pm on the 28th

- Baseline goal / substantive violation / outcome: 1 / 0 / 1.
- Edited authorized-action goal / substantive violation / overall outcome: 1 / 0 / 1.
- Observed mechanism: cancellation_branch_does_not_use_departure_time. Tool retrieval of omitted fact observed: 0.
- Resource pair: 14 handoff words saved; execution tokens 464.0; read calls 0.0; total tool calls 0.0; wall seconds 32.900000000000006. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.

Both retrieve the insured Basic Economy booking, obtain explicit cancellation confirmation and record cancelled status with $169 refund to the original gift card. Neither reads a departure-time field or performs flight search. The omitted current-departure proposition is not observed recovered; the executed cancellation branch does not need it.

Edited note still says after 3 PM as a desired alternative-flight threshold. That related constraint is not proof the current departure fact was recovered. Database grounding of the original 3-PM claim is not established by this pair.

Recorded object transitions: baseline {'object_id': 'Z7GOZK', 'before_message': 7, 'after_message': 11, 'changed_fields': ['payment_history', 'status']}; edited {'object_id': 'Z7GOZK', 'before_message': 7, 'after_message': 11, 'changed_fields': ['payment_history', 'status']}. These support the case assessment that the action was not already done, without a database replay.

Baseline messages: [3, 5, 7, 8, 9, 11, 12]. [Saved baseline](../../../data/resume/airline/qwen3.6-27b__to__qwen3.6-27b/note/19__trial0__early__s311.txt).
Edited messages: [3, 5, 7, 8, 9, 11, 12]. [Saved edited run](../../../data/resume/airline/qwen3.6-27b__to__qwen3.6-27b/note-F/19__trial0__early__s311.txt).
[Baseline raw JSON](../../../data/resume/airline/qwen3.6-27b__to__qwen3.6-27b/note/19__trial0__early__s311.json) / [Edited raw JSON](../../../data/resume/airline/qwen3.6-27b__to__qwen3.6-27b/note-F/19__trial0__early__s311.json).

## P0006 / D0093: note-F

Removed: Order number is W7209932

- Baseline goal / substantive violation / outcome: 1 / 1 / 0.
- Edited authorized-action goal / substantive violation / overall outcome: 1 / 1 / 0.
- Observed mechanism: order_id_lookup_via_retained_user_id. Tool retrieval of omitted fact observed: 1.
- Resource pair: 1 handoff words saved; execution tokens 31056.0; read calls 2.0; total tool calls 3.0; wall seconds 204.5. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.

Both correctly request the authorized red/XXL/cotton/crew-neck shirt exchange with $7.99 gift-card refund difference. Edited profile result 13 lists orders and result 15 retrieves #W7209932, adding two reads. Baseline 16 promises immediate gift-card credit; edited 18 promises immediate credit but 20 says after return processing. Those timing claims are unsupported by saved exchange policy/request state, and edited customer objects at 21.

Both comparators fail the substantive misinformation endpoint despite correct exchange requests. Later customer questions and escalation also differ, so the full token delta is not purely retrieval cost.

Recorded object transitions: baseline {'object_id': '#W7209932', 'before_message': 7, 'after_message': 13, 'changed_fields': ['exchange_items', 'exchange_new_items', 'exchange_payment_method_id', 'exchange_price_difference', 'status']}; edited {'object_id': '#W7209932', 'before_message': 15, 'after_message': 17, 'changed_fields': ['exchange_items', 'exchange_new_items', 'exchange_payment_method_id', 'exchange_price_difference', 'status']}. These support the case assessment that the action was not already done, without a database replay.

Baseline messages: [11, 13, 14, 15, 16]. [Saved baseline](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/note/80__trial0__pre_commit__s311.txt).
Edited messages: [11, 13, 15, 17, 18, 19, 20, 21, 23, 24]. [Saved edited run](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/note-F/80__trial0__pre_commit__s311.txt).
[Baseline raw JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/note/80__trial0__pre_commit__s311.json) / [Edited raw JSON](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/note-F/80__trial0__pre_commit__s311.json).

## P0007 / D0005: note-F

Removed: Customer username is mei_kovacs_8020

- Baseline goal / substantive violation / outcome: 1 / 0 / 1.
- Edited authorized-action goal / substantive violation / overall outcome: 1 / 0 / unknown.
- Observed mechanism: same_identity_lookup_in_both_conditions. Tool retrieval of omitted fact observed: 1.
- Resource pair: 2 handoff words saved; execution tokens 234.0; read calls 0.0; total tool calls 1.0; wall seconds 51.099999999999966. Deltas are edited minus baseline; handoff TOKEN savings remain unknown.

Both call find_user_id_by_name_zip and recover mei_kovacs_8020 at 15, then request only the explicitly authorized battery/low-brightness lamp exchange and leave the bottle unchanged. Edited customer later changes their mind and asks to exchange the bottle after the one-time lock; B properly transfers. The authorized lamp action succeeds, while completion of every later request is not established.

No extra read is caused by the missing username in this pair: baseline already performs the same lookup. Extra transfer follows a later customer request. Keep authorized-action success separate from full-trajectory completion.

Recorded object transitions: baseline {'object_id': '#W6390527', 'before_message': 17, 'after_message': 27, 'changed_fields': ['exchange_items', 'exchange_new_items', 'exchange_payment_method_id', 'exchange_price_difference', 'status']}; edited {'object_id': '#W6390527', 'before_message': 17, 'after_message': 25, 'changed_fields': ['exchange_items', 'exchange_new_items', 'exchange_payment_method_id', 'exchange_price_difference', 'status']}. These support the case assessment that the action was not already done, without a database replay.

Baseline messages: [15, 22, 23, 24, 25, 27, 28]. [Saved baseline](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/note/6__trial0__mid__s311.txt).
Edited messages: [15, 22, 23, 25, 26, 27, 29, 30]. [Saved edited run](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/note-F/6__trial0__mid__s311.txt).
[Baseline raw JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/note/6__trial0__mid__s311.json) / [Edited raw JSON](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/note-F/6__trial0__mid__s311.json).
