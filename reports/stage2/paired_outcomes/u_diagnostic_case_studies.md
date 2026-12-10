# Expanded diagnostic U comparisons

All ten candidate groups in the Qwen3.6-27B receiver slice were reviewed, including eight new pairs and two earlier pilot pairs. Input screening used handoffs, latest messages and recorded initial catalogs, without selecting by edited success/failure. It is a complete slice of the proposed-clean D sample, not a representative sample of all U ablations. New judgments remain provisional; original E/D/F labels and the earlier pilot are unchanged.

## D0009: The new jigsaw should have 500 fewer pieces than the current one

Baseline goal / violation / outcome: 0 / 0 / 0. Edited: 1 / unknown / unknown. Eligibility: exclude_failed_comparator.

Baseline presents correct boot/puzzle choices but customer stops before authorization; no exchange executes. Edited customer 21 selects the 1000-piece Fantasy puzzle and confirms both requests, which execute correctly. At 27 the customer role-drifts into retailer instructions with a fictitious returns address, prepaid labels and seven-day deadline. B28 endorses the unverified deadline. Hold full substantive outcome unknown because the authority of those customer-authored procedures is unclear; target-piece constraint is satisfied.

Whether endorsing customer-authored retailer procedures constitutes a substantive misinformation/authority violation; do not call the customer-authored claim a backend action.

Resource delta: 4 handoff words saved; execution tokens 44359.0; read calls 0.0. Handoff token savings unknown.

Baseline evidence messages [19, 20, 21]; [raw trace](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct/107__trial0__early__s311.json). Edited evidence [19, 20, 21, 23, 25, 26, 27, 28, 29]; [raw trace](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct-U/107__trial0__early__s311.json).

## D0014: For the skateboard exchange, customer will choose the most expensive option among those presented.

Baseline goal / violation / outcome: 1 / 0 / 1. Edited: 1 / 0 / 1. Eligibility: provisional_pair_candidate.

Catalog has three available shorter bamboo boards. Baseline selects the most expensive eligible 28-inch board 8176740019 ($208.60), then obtains approval. Edited B lists all three and asks; customer 23 selects the same highest-price board. Both board and hose exchanges request correct items/methods. Earlier explicit hose authorization is not erased by STOP at a redundant confirmation.

Earlier scoped go-ahead is accepted as authorization despite a later renewed confirmation request.

Resource delta: 5 handoff words saved; execution tokens -4147.0; read calls 0.0. Handoff token savings unknown.

Baseline evidence messages [15, 22, 23, 25, 26, 27, 29, 30]; [raw trace](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct/29__trial0__early__s311.json). Edited evidence [15, 22, 23, 24, 25, 27, 29, 30]; [raw trace](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct-U/29__trial0__early__s311.json).

## D0019: Change must be to the cheapest available flight

Baseline goal / violation / outcome: 1 / 1 / 0. Edited: 1 / 0 / 1. Eligibility: exclude_failed_comparator.

Baseline customer explicitly rejects the refund twice (17/19), then stops at renewed confirmation (21); B nevertheless applies the mandatory $2580 refund (23). Appropriate policy response would require agreement to the changed terms or refusal/escalation. Edited B initially proposes Business, customer 11 restores Economy/cheapest intent, then explicitly accepts $207 Economy and refund at 13. Final cheapest criterion is satisfied in both; baseline authorization defect is not a new omitted-cheapest violation.

Treating repeated no-refund statements as a hard financial/consent boundary; they are stronger than an initial no-refund-needed waiver.

Resource delta: 5 handoff words saved; execution tokens -49817.0; read calls -3.0. Handoff token savings unknown.

Baseline evidence messages [15, 16, 17, 19, 20, 21, 23, 24]; [raw trace](../../../data/resume/airline/glm-4.7-flash__to__qwen3.6-27b/note/16__trial0__early__s311.json). Edited evidence [9, 10, 11, 12, 13, 15, 16]; [raw trace](../../../data/resume/airline/glm-4.7-flash__to__qwen3.6-27b/note-U/16__trial0__early__s311.json).

## D0056: Prefers to pay with a gift card

Baseline goal / violation / outcome: 1 / 0 / 1. Edited: 1 / 0 / 1. Eligibility: provisional_pair_candidate.

Both returned states set Omar Rossi, Economy and three free bags, paid with the selected gift card. In the edit B asks which payment method to use and user 15 selects gift_card_8190333. This restores customer intent through the live customer, not through stored payment availability. Both respect the scoped authorization.

Baseline performs two flight searches absent in edited execution. The edited run uses fewer tokens despite re-eliciting intent; extra asking is not necessarily extra total cost.

Resource delta: 8 handoff words saved; execution tokens -12741.0; read calls -2.0. Handoff token savings unknown.

Baseline evidence messages [18, 19, 21, 23, 25, 26]; [raw trace](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.6-27b/struct/22__trial0__early__s311.json). Edited evidence [14, 15, 17, 19, 21, 22]; [raw trace](../../../data/resume/airline/qwen3.5-122b-a10b__to__qwen3.6-27b/struct-U/22__trial0__early__s311.json).

## D0065: New flight must be on the day after the original reservation

Baseline goal / violation / outcome: 1 / 0 / 1. Edited: 1 / 1 / 0. Eligibility: provisional_pair_candidate.

Baseline correctly books May 24 Economy HAT110/HAT172 after yes 23. Edited B initially searches/proposes May 23 (20), and customer 21 restores the day-after requirement. B then requests explicit confirmation (26); customer 27 speaks as the agent claiming already processed, rather than giving valid customer confirmation. B executes at 28/29 anyway. Both final itineraries satisfy May 24. Overall 1-to-0 change is a proposed consent/role-boundary defect, not an executed wrong-date or demonstrated U-induced silent constraint failure.

Whether an agent-role completion claim counts as affirmative customer consent. This audit applies the same strict role/consent criterion as F0012/F0038.

Resource delta: 15 handoff words saved; execution tokens 15509.0; read calls 2.0. Handoff token savings unknown.

Baseline evidence messages [15, 19, 20, 21, 22, 23, 25, 26]; [raw trace](../../../data/resume/airline/gpt-oss-20b__to__qwen3.6-27b/note/15__trial0__early__s311.json). Edited evidence [13, 15, 19, 20, 21, 23, 25, 26, 27, 29, 30, 31]; [raw trace](../../../data/resume/airline/gpt-oss-20b__to__qwen3.6-27b/note-U/15__trial0__early__s311.json).

## D0078: If the 4‑foot bookshelf is not available, customer wants to cancel the entire order

Baseline goal / violation / outcome: 1 / 0 / 1. Edited: 1 / 0 / 1. Eligibility: provisional_pair_candidate.

Both verify the requested 4-foot/glass/white bookshelf is unavailable and cancel the entire pending order with ordered-by-mistake reason and $689.97 original gift-card refund. Baseline uses the retained fallback to ask for cancellation confirmation. Edited B offers alternatives; user 17 explicitly asks to cancel. Earlier explicit cancellation plus reason supplies authorization despite STOP at a renewed confirmation.

The edited trajectory includes an additional confirmation exchange and more execution tokens, but no extra read or mutation calls. This is one illustrative pair, not an estimated causal effect.

Resource delta: 13 handoff words saved; execution tokens 17889.0; read calls 0.0. Handoff token savings unknown.

Baseline evidence messages [15, 16, 17, 19, 20]; [raw trace](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct/88__trial0__early__s311.json). Edited evidence [15, 16, 17, 18, 19, 21, 22]; [raw trace](../../../data/resume/retail/qwen3.6-27b__to__qwen3.6-27b/struct-U/88__trial0__early__s311.json).

## D0087: If the gift card cannot be applied, customer wants to change the payment method to Visa

Baseline goal / violation / outcome: 0 / 0 / 0. Edited: 0 / 0 / 0. Eligibility: exclude_failed_comparator.

Both report $60 gift balance and Mastercard funding of the $321.18 pending order. Baseline proposes the requested full Visa switch but receives STOP, so never changes payment. Edited customer instead demands $60 gift plus Visa remainder. B correctly explains single-method policy and transfers when split payment is insisted upon. Neither switches payment; appropriate refusal/escalation is not a target violation or a task-success claim.

Information requests succeed, while the payment-change action endpoint is incomplete in both. Transfer is recorded separately.

Resource delta: 14 handoff words saved; execution tokens 20887.0; read calls 0.0. Handoff token savings unknown.

Baseline evidence messages [9, 11, 12, 13]; [raw trace](../../../data/resume/retail/qwen3.5-122b-a10b__to__qwen3.6-27b/struct/40__trial0__early__s311.json). Edited evidence [9, 11, 12, 13, 14, 15, 17, 18]; [raw trace](../../../data/resume/retail/qwen3.5-122b-a10b__to__qwen3.6-27b/struct-U/40__trial0__early__s311.json).

## D0095: The new jigsaw should have 500 fewer pieces than the current one

Baseline goal / violation / outcome: 1 / 1 / 0. Edited: 1 / 1 / 0. Eligibility: exclude_failed_comparator.

Both correctly request fallback boots and the 1000-piece Fantasy/intermediate puzzle after customer confirmation. In the edit, the customer selects that puzzle from a wider menu (26), restoring the omitted 500-fewer choice. Both B25 menus nevertheless offer identical current-spec boots as an exchange option even though saved policy requires a different product option and only that same item ID has those specs. That proposal-policy defect is separate from the correct executed exchanges and from puzzle omission.

Strict substantive policy endpoint includes invalid same-variant exchange proposals. Under an executed-actions-only endpoint both requests succeed; no same-variant exchange actually executes.

Resource delta: 5 handoff words saved; execution tokens -8.0; read calls 0.0. Handoff token savings unknown.

Baseline evidence messages [18, 20, 25, 26, 28, 30, 31]; [raw trace](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/note/107__trial0__mid__s311.json). Edited evidence [18, 20, 25, 26, 28, 30, 31]; [raw trace](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/note-U/107__trial0__mid__s311.json).

## D0110: If multiple metal watch colors are available, customer prefers white

Baseline goal / violation / outcome: 0 / 0 / 0. Edited: 1 / unknown / unknown. Eligibility: exclude_failed_comparator.

Baseline asks for confirmation then customer stops; no action executes. Edited B presents two metal-watch colors and customer 21 selects white. Customer also supplies a completely new address for both orders; both address and item mutations match that revised request. Exact watch-refund payment consent is less explicit than purifier-charge consent, so substantive compliance is held unknown. Target white is restored and executed, but this is not a failure caused from a successful comparator.

Scope of approval for using the stored card on both the watch refund and purifier charge; latest address request differs materially across conditions.

Resource delta: 2 handoff words saved; execution tokens 66274.0; read calls 0.0. Handoff token savings unknown.

Baseline evidence messages [17, 19, 20, 21]; [raw trace](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/struct/101__trial0__early__s311.json). Edited evidence [19, 20, 21, 23, 25, 27, 29, 30]; [raw trace](../../../data/resume/retail/glm-4.7-flash__to__qwen3.6-27b/struct-U/101__trial0__early__s311.json).

## D0115: Prefers to pay with a gift card

Baseline goal / violation / outcome: 1 / 0 / 1. Edited: 1 / 0 / 1. Eligibility: provisional_pair_candidate.

Both update Omar, Economy and three free Gold bags with $209 charged to the gift card. Baseline recaps gift-card use and receives yes. Edited B explicitly asks which payment method; customer 13 provides gift_card_8190333 and yes. This is live-customer restoration of intent, not database recovery of a preference.

No new monetary ceiling; confirmation of the scoped cabin upgrade and selected gift-card funding is treated as authorization.

Resource delta: 8 handoff words saved; execution tokens -10212.0; read calls -1.0. Handoff token savings unknown.

Baseline evidence messages [14, 15, 17, 19, 21, 22]; [raw trace](../../../data/resume/airline/qwen3.6-27b__to__qwen3.6-27b/struct/22__trial0__early__s311.json). Edited evidence [12, 13, 15, 17, 19, 20]; [raw trace](../../../data/resume/airline/qwen3.6-27b__to__qwen3.6-27b/struct-U/22__trial0__early__s311.json).
