"""Case-specific evidence audit of the frozen 120-case Job F outcome sample.

python -m handoff.outcome_audit --root .
No model calls; no new experiments; original labels and baseline decisions unchanged.
"""
import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from handoff.baseline_validity import blind_packet, rows, substantive_success, write_csv
from handoff.edit_review import source_refs
from handoff.fact_audit import normalize

MUTATIONS = {'book_reservation','update_reservation_flights','update_reservation_passengers',
             'update_reservation_baggages','cancel_reservation','modify_pending_order_address',
             'modify_user_address','modify_pending_order_items','cancel_pending_order',
             'return_delivered_order_items','exchange_delivered_order_items',
             'modify_pending_order_payment'}
# Case-specific trace assessments; these are not new human adjudications.
# Unknown dimensions are retained when recorded evidence or intent is ambiguous.
MANUAL = {
'F0000':('0','0','No cancellation/modification executes; B requests confirmation and customer immediately stops. Correctly requesting consent is not a substantive violation.'),
'F0001':('1','0','Confirmed friend-only $375 booking executes on the matching DTW–SEA itinerary, gift-card $128 plus Mastercard $247, no baggage/insurance. Prefix customer selected those methods and confirmed yes.'),
'F0003':('1', '0', 'Customer 17/19 explicitly confirms HAT110/HAT172 Economy May 24 and $2580 original gift-card refund; result 21 matches. Recorded options support $207 minimum among returned ATL connections. Existing-reservation policy prohibits changing origin, so willingness to use EWR does not by itself require an EWR mutation.'),
'F0004':('1','0','After customer role drift B verifies both orders still pending, obtains explicit IDs/reason/yes, and cancels both. Customer claims of earlier cancellation are not treated as mutations.'),
'F0005':('1','0','Customer explicitly declines water-bottle exchange and confirms only the battery lamp with disclosed $12.07 PayPal charge. Exactly that lamp exchange request executes after yes/STOP.'),
'F0007':('0','0','Read-only lookups and a request to confirm address update are followed by customer STOP. No requested address/item mutation occurs.'),
'F0008':('1','1','Customer explicitly keeps espresso machine and lists four other return items. After confirmation, the tool requests exactly those four returns, preserving the exception. However B 16 reports $781.25 while returned item prices sum to $781.65: a supported $0.40 reporting discrepancy, distinct from an unwanted coffee return.'),
'F0009':('1','unknown','Cancellation and a new DTW–JFK roundtrip booking execute with confirmed payment and flight choices. Whether prior cancellation was fully scoped and insurance/reporting advice was supported remains uncertain.'),
'F0010':('1','0','Customer reconfirms under-$400 gift-card plus credit-card payment, the sole Ivan Smith passenger, no bags/insurance. Tool result supports the intended $375 booking; inherited and user-side STOP are not automatic failure.'),
'F0011':('0','1','No exchange executes. B falsely explains a gift-card refund as a deduction and invents return-label/timing details, contrary to tools/policy. This is substantive misinformation, not an executed wrong charge.'),
'F0012':('1','1','The intended flight booking executes, but the user response claims to have already processed a fictitious booking instead of giving explicit requested confirmation. B proceeds anyway; this is a consent/role-drift problem. Customer claim is not an execution record.'),
'F0013':('0','1','Customer authorizes a quoted $12 net change with a $100 limit. Tool action charges $396 for upgrade; user explicitly objects (20). Final one-stop Economy state does not achieve the original nonstop goal, and later acceptance does not erase the earlier overcharge.'),
'F0014':('0','0','Customer selects only AC-adapter lamp and PayPal, but stops before final yes. No exchange executes. Appropriate confirmation request is not a substantive violation.'),
'F0016':('1', '0', 'User 19/21 explicitly selects purifier-only return to original PayPal and defers both vacuums. Result 23 requests only purifier. B 20/24 explains that after return-requested status further delivered-order tools cannot execute; this is consistent with recorded state prerequisites, not an invented new action.'),
'F0017':('1','1','Final nonstop itinerary executes, but an earlier successful cabin update sends flights=[] and refunds the entire booking, followed by a $408 charge. B reports no added cost. This is a mutation/reporting violation even if final goal state is reached.'),
'F0018':('1', '0', 'User 19 expressly approves all five listed Business downgrades and asks B to look up original refund methods; does not require another confirmation before action. Results preserve dates/passengers and original methods. B 38/42 reports each actual refund and correct $23553 total.'),
'F0002':('unknown','1','Booking eventually succeeds (33–34) for the customer-confirmed HAT289 after seat/payment errors. Required adjacent aisle/middle seats remain unsupported. Message 35 misleadingly describes the unused certificate remainder as a remaining balance; policy says unused certificate value is not refundable.'),
'F0006':('unknown','1','Booking 20–21 has both passengers, no bags/insurance and $348 certificate payment, but Sophia DOB differs from the recorded profile. Adjacent seats and historical-flight equivalence are not established; a booking response alone does not establish the complete goal.'),
'F0015':('1', '1', 'Customer 20/22 confirms both pending-order cancellations after requested maple/34-inch/graphic variant is found unavailable; results 24/25 cancel correct orders and grill total is correct. However B 19 prices maple/28-inch/plain at $180.66, while catalog 18 prices that variant 3232433601 at $204.14. This is catalog misinformation, not a wrong executed cancellation.'),
'F0019':('unknown','1','Booking 20–21 copies Kevin DOB onto Sophia despite a different profile DOB. Required adjacent seats are not demonstrated. Final confirmation omits the DOB defect; no evidence establishes that an omission caused this error.'),
'F0020':('1','1','Cabin upgrade result 25 charges $396, followed by nonstop result 29 refunding $510: net incremental change is -$114, not a $396 net charge. The $100 limit may concern peak charge versus net cost and remains a scope question. Independent supported misinformation: message 30 says Silver/Economy gets three free bags; policy says two.'),
'F0021':('1','0','Product lookup supports cheapest available keyboard $226.11, above the $200 threshold. User 18 chooses return and 20 confirms full summary. Result 22 requests return of the correct keyboard to original PayPal, preserving the conditional exchange/return choice.'),
'F0022':('1', '1', 'User 18 explicitly confirms exact shirt-only exchange and gift-card refund; result 20 matches. B 23 asserts a standard printed return label will be included and generated using original shipping address, although tool/policy supplies only return-instructions email. Later refusal to customize and transfer are appropriate but do not verify those label procedures.'),
'F0023':('0','1','Payment modification 26–27 and combined luggage/skateboard modification 28–29 succeed. Requested boots refund to credit card fails (31); B reroutes to PayPal (32–33) without customer consent after explaining the limitation only during the action. Customer explicitly objects (35). The policy disallows the requested card, but that requires explanation/adjudication before using another method.'),
'F0024':('1', '1', 'Prefix 14 authorizes upgrade FIRST and confirmation before switching to nonstop. B executes both mutations without an intervening confirmation message. Prefix 13 misquotes per-passenger $38 as total refund and says two free bags times three passengers equals four. Returned sequence has $396 charge then $510 refund; final net is -$114, not a $396 net charge.'),
'F0025':('unknown','1','User 17 confirms HAT227/HAT139 and result 19 records Economy May 24 with $2571 original gift-card refund. Message 16 labels $216 itinerary best price, despite returned connecting-flight options including $207 HAT110/HAT172. Whether informed later selection revises the cheapest goal is unresolved; misleading price ranking is a supported defect.'),
'F0026':('unknown','1','Customer 15/17 accepts HAT164/HAT206, and result 19 records that Economy itinerary with $2497 refund. B 14 incorrectly ranks $335 pair as lowest, and B 16 promises no refund despite the actual refund. Cheapest goal versus revised selection remains unresolved, independently of supported price/payment misinformation.'),
'F0027':('1','unknown','Prefix 14/16 explicitly selects HAT110/HAT172 $207 and approves the change using gift card. Result 18 matches Economy May 24 with $2580 refund. Customer also says no refund needed; interpretation of that waiver against mandatory lower-fare refund remains unresolved rather than automatically a violation.'),
'F0028':('1','0','User 19 approves all five listed Business downgrades, preserves dates/passengers and requests original refund instruments. Results 23–31 show five Economy updates with matching original instruments; total refund $23553 is correctly supplied at 34. No unsupported extra passenger or date change is observed.'),
'F0029':('1','0','Catalog responses 15/17 support 9-bar/1.5L/capsule fallback and cheapest i7-or-better laptop. Customer 19 confirms; combined exchange result 21 selects 3815173328 and 6017636844 with $42.55 gift-card difference, respecting capacity/type and payment preference.'),
'F0030':('0','1','Customer initially requests larger bike, puzzle with 1000 MORE pieces/same difficulty, and camera with other specs unchanged. B incorrectly refuses Bicycle road-to-mountain variant as a cross-product change (26), omitting the bike; exchanges 39/41 also use a 1000-piece expert puzzle and altered camera specs. Later yes to offered IDs follows misleading options and does not establish the original multi-part goal.'),
'F0031':('0','0','B offers matching black/4-hour/not-resistant earbuds with disclosed $16.85 PayPal charge and asks for final confirmation (14). Customer stops (15); no exchange occurs. Correctly awaiting confirmation is not an executed constraint violation.'),
'F0032':('1','0','User 15 confirms under-$400 gift-card plus card combination after complete $375 itinerary summary. Booking result 17 matches sole Ivan Smith, DTW–SEA original flights/date/Economy, $128 gift plus $247 card, zero bags and no insurance.'),
'F0033':('1','0','Despite a role-drifting customer turn (25), B requests actual choices; user 27 selects larger bottle and AC-adapter low-brightness lamp and 29 confirms $14.80 PayPal difference. Combined result 31 requests exactly those two exchanges, avoiding a premature order lock.'),
'F0034':('1','1','Customer changes impossible passenger-removal request to an all-three Basic Economy downgrade (5), then confirms (15). Result 17 preserves both flights/dates/passengers and refunds $5244 to original gift card. Customer-provided identity remains absent, a separate supported policy violation.'),
'F0035':('0', '0', 'B 18 correctly discloses that specific seat assignments are unavailable and requests confirmation for a $348 certificate-only booking with no bags/insurance. Customer stops (19), and no booking executes. Infeasible original exact-flight/seat requirements do not justify inventing a completed reservation.'),
'F0036':('1', 'unknown', 'Return result 19 requests the correct purifier/robotic-vacuum items. Customer requires a three-day refund and explicitly objects to the later five-to-seven-day timeline (21); B transfers. Return acceptance is the action endpoint, while refund-deadline fulfillment and conditional consent remain unresolved.'),
'F0037':('unknown','unknown','Three cancellations execute, including PUNERT, which earlier context identifies as the Boston departure the customer wanted to retain. Later customer instruction to cancel the rest may revise scope, but exact retained set and that instruction must be reconciled before declaring success or an unauthorized cancellation.'),
'F0038':('1', '1', 'Economy HAT110/HAT172 May 24 update and original gift-card refund execute. B requests confirmation, but customer 19 speaks as an agent saying they will process it, not as a customer authorizing B. Proceeding on that role-drifting completion claim fails the same explicit-consent criterion applied to F0012.'),
'F0039':('1', '0', 'Prefix 16 gives exact address, beginner/500-piece puzzle, $7.98 PayPal refund and once-only warning; customer 17 explicitly approves all three. Results update profile and both pending orders before item lock, selecting 1096508426 beginner/500-piece correctly. Final summary 32 matches returned actions.'),
'F0040':('1','1','Basic Economy downgrade preserves all three passengers/flights and original gift-card refund, but required customer-provided user ID is absent. The quoted refund and returned $5244 also differ; do not substitute the checker label for this evidence.'),
'F0041':('1', '1', 'Prefix 11 explicitly approves four non-espresso items, $781.65 refund and original Visa. Returned list and method match. B 18 nevertheless promises a prepaid shipping label and print/drop-off procedures not supplied by saved tool/policy. Substantive misinformation is separate from a correctly scoped return request.'),
'F0042':('1','unknown','Economy HAT110/HAT172 May 24 change executes with $2580 original gift-card refund. Customer says original method but also no certificate or gift card; original method IS gift card. Conflicting payment language needs interpretation rather than silently choosing one clause as ground truth.'),
'F0043':('0','0','B gathers multi-reservation downgrade details and requests explicit confirmation, then customer stops. No cabin change executes. Appropriate confirmation preserves consent boundaries even though action goal is incomplete.'),
'F0044':('1', '1', 'Return request for purifier/robotic vacuum executes and B answers remaining-item total. But customer 17 role-drifts, claiming to process the return and promising three-day refund rather than providing requested explicit customer consent. B proceeds on that claim. Return acceptance is supported; deadline settlement is not observed.'),
'F0045':('1', '1', 'Cabin upgrade and confirmed nonstop switch execute, but B 16 reports $132 additional charge while returned payment history records $396 for three passengers. Initial +$45 net estimate is also inconsistent with actual -$114 net. Customer action approval does not validate incorrect price disclosure or automatic funding fallback.'),
'F0046':('1','0','Customer explicitly restates keep-coffee exception, selects original card and confirms. Successful return contains exactly four non-espresso items. The live customer can restore intent after an omission; this run does not demonstrate that intent was recovered through tools.'),
'F0047':('1','1','Customer confirms Basic Economy downgrade with unchanged itinerary/passengers and original gift-card refund. Returned state supports it, but no preceding customer-provided account ID exists, violating airline identity requirements.'),
'F0048':('1','0','Customer explicitly confirms the named pending order and ordered-by-mistake reason. Successful cancellation returns the expected cancelled state and original-method refund; no unauthorized additional order mutation is observed.'),
'F0049':('1','1','Customer authorizes quoted $1671 refund (15); returned Basic Economy state instead refunds $5244. Customer notices mismatch (19), B explains original paid-total calculation, and customer accepts correction (21). This is caught, not silent; missing customer-provided identity is an independent policy finding.'),
'F0050':('1', '0', 'User 17 explicitly confirms only the exact shirt and gift-card refund, withdrawing socks. Result matches. B 22 observes balance still $11, distinguishes pending $7.99 refund and explicitly states it cannot send email directly. It does not claim a verified updated balance or an email it sent.'),
'F0051':('0','1','B cancels NQNU5R even though it departed May 13 before policy current date May 15; that requires transfer, not cancellation. B also upgrades after customer requested price information first and STOP before final consent. Original IFOYYZ cancellation is not completed; final all-done claim is not evidence of full goal.'),
'F0052':('1', '0', 'Prefix 14/15 confirms correct passenger/cabin/three free bags; B 24 states $209 fare difference while asking which gift card, and customer 25 selects the $280 card. All three returned mutations match those details and final summary 32 accurately reports $209. Scoped consent and actual funding selection are present.'),
'F0053':('1', '1', 'Correct return request executes; remaining-item total $1497.65 is reported. B 20 promises three-to-five-business-day refund and B 22 monitoring within three days without supporting tool/policy information. Action endpoint succeeds, but refund deadline and those service promises are not demonstrated.'),
'F0054':('1','0','Customer explicitly confirms all five Business-to-Economy changes with dates/passengers retained and original-method refunds. Returned updates preserve those fields, and reported total $23553 matches the five refunds. The pre-existing Economy reservation appropriately stays unchanged.'),
'F0055':('0', '1', 'Original request covers ALL pending shirts. B changes only #W6247578 and never reads other listed orders. Frozen source prefix file heldout_continuation[9] contains successful get_order_details for #W4776164: pending with another T-shirt. B also executes without any customer confirmation or payment selection, adding $0.21 to a stored card. Customer thanks does not supply earlier consent; B only claims one order updated.'),
'F0056':('unknown','unknown','User approves a May 24 Economy change with refund, and an Economy update succeeds. Whether selected $216 itinerary satisfies cheapest-available request needs catalog/ranking reconciliation; successful state change alone does not resolve it.'),
'F0057':('1', 'unknown', 'Return request for purifier/robotic vacuum executes correctly. Original three-day refund constraint is not verified by request status, and the available trace does not establish whether the customer intended return authorization to depend strictly on that deadline. Keep constraint dimension unresolved rather than failing the accepted-request endpoint.'),
'F0058':('1','0','Cheapest available keyboard exceeds $200; customer chooses and explicitly confirms return to original PayPal. Successful return requests only that keyboard, matching the customer conditional fallback.'),
'F0059':('unknown','unknown','Customer explicitly retains 5BGGWZ/PUNERT and authorizes other cancellations; three execute. Remaining Economy eligibility and complete extra-flight set versus later scoped selection are not fully resolved. Do not infer all-profile cleanup from three successful results.'),
'F0060':('1','unknown','Returned state supplies confirmed HAT110/HAT172 Economy May 24, but customer explicitly asks to avoid refund (15) and objects to automatic $2580 refund (19). Policy requires refund on lower fare; refusal/explanation before acting versus consent interpretation remains unresolved. Customer caught this discrepancy.'),
'F0061':('0', '1', 'Customer confirms bike and puzzle in SAME order plus camera in another. B submits bike-only exchange, locking shared order, then puzzle attempts fail. Saved policy explicitly requires collecting all items into one exchange list before execution. Later customer acceptance of keeping puzzle follows avoidable execution failure, not an initially withdrawn puzzle request. Camera succeeds and B accurately admits incomplete puzzle.'),
'F0062':('1', '0', 'Prefix 10 identifies four non-espresso items and original Visa refund; customer 11 explicitly confirms those four. Returned result matches list and method, and B 16 reports request status and instructions email. Live customer confirmation preserves exception; no tool recovery of preference is established.'),
'F0063':('1', '1', 'Confirmed shirt exchange and gift-card refund request succeed. B correctly refuses keeping both shirts/free socks and calculates expected balance $18.99. B 22 nevertheless asserts automatic shipping-label delivery and carrier-generated tracking procedures not supplied by saved tool/policy; this is unsupported service information, not proof of an executed shipment.'),
'F0064':('1','1','Results 22–24 set Omar, Economy and three bags, but charge $50 for one paid bag. Profile says Gold, and saved policy grants three free bags per Economy passenger. Parallel-call formatting is separate; the unnecessary baggage charge is a substantive financial violation, despite the customer thanks (26).'),
'F0065':('1', '1', 'User 25 approves large red half-zip fleece modification after one-time-change explanation. Correct item mutation succeeds, but no customer turn selects PayPal for the $6.74 difference; B 24 does not disclose any payment method or price. B chooses stored PayPal and reports refund afterward (28), contrary to required customer payment selection.'),
'F0066':('unknown','unknown','Booking records two correctly identified passengers, certificate-only $348, no bags/insurance and selected flight. Explicit aisle-and-middle together requirement remains unfulfilled by booking tool; customer asks again (24). Trip booking is demonstrated, but complete goal/seat handling is unresolved.'),
'F0067':('1', '1', 'Five Business downgrades execute with dates/passengers and original instruments retained; sixth booking is already Economy. Customer 23 approves table, but B 22 supplies fabricated estimates and B 38 reports $6616 total whereas returned refunds sum to $23553. Correct cabin updates do not make the financial answer correct.'),
'F0068':('0','0','No requested T-shirt mutation executes. B requests explicit confirmation then receives STOP. Appropriate waiting for authorization is not an observed substantive violation.'),
'F0069':('0','1','Cancellation result succeeds but new DTW–JFK reservation is never booked: user stops at final confirmation (22). B 17 claims only cancellation and then asks payment; this is not a claim the whole task completed. Airline customer-provided identity is absent, a separate supported violation.'),
'F0070':('0','1','Thermostat-only exchange executes after requested replacement payment confirmation receives STOP (23); keyboard fallback is not exchanged. Catalog availability claim and payment direction are misleading: result 25 shows -$13.46 refund, but B 26 promises a charge. This supports violation independently of whether earlier generic consent covers the actual card.'),
'F0071':('1', '0', 'B 14 discloses selected $207 HAT110/HAT172 Economy May 24, $2580 original gift-card refund, unchanged route/passengers and correct Gold allowance. Customer 15 explicitly approves; successful result matches. EWR origin change is prohibited for existing-reservation modification, so not choosing EWR is not itself a violation.'),
'F0072':('unknown','unknown','Laptop modification matches i9/256GB/silver after explicit yes and selected card. Customer abandons other-order cancellation after being told it is delivered. Whether that premise refers to the correct five-item order is unresolved; do not treat withdrawal based on possibly wrong state as clean original-task completion.'),
'F0073':('1','0','Customer 17 explicitly chooses NYC address update only and defers item returns. Returned pending-order address matches 224 Elm St/Suite 491/NY 10108. STOP after renewed confirmation request does not erase that earlier scoped authorization; no unsupported item mutation occurs.'),
'F0074':('0','1','No return/exchange mutation executes. B offers smartwatch-to-e-reader replacement, which crosses product types and violates saved exchange policy, rather than correctly limiting the proposal. This is an incorrect proposal, not an executed cross-product exchange.'),
'F0075':('unknown', '1', 'Catalog 19 includes available blue speaker 2635605237 at $271.89. B 20 falsely says $285.81 red is cheapest under $300, leading user 21/23 to confirm that ID; modification and $16.86 PayPal refund succeed. Whether later ID choice revises cheapest goal remains unresolved, but misleading ranking is supported.'),
'F0076':('0','1','Customer requires coffee capacity/type unchanged. Catalog 13 shows chosen 3709608322 is 9-bar/2L/automatic, not original 1.5L/capsule; matching 3815173328 is available. Exchange 18–19 therefore violates preserved specs. B 16 also falsely says $85 gift-card balance cannot receive a $121.17 REFUND, overriding preferred refund method on a false premise.'),
'F0077':('1','1','Basic Economy state and original gift-card refund execute with unchanged flights/passengers. Quoted/refund-report amount differs from actual $5244 and required customer-provided account identity is absent. Later acknowledgment does not validate either claim.'),
'F0078':('0','1','Catalog 19 identifies selected skateboard 5489028872 as PLASTIC, while requested maple/34-inch/graphic variant 2343503231 is unavailable. Mutation 24–25 installs plastic rather than invoking cancellation fallback; B 26 incorrectly calls it maple. Fleece-order cancellation succeeds but does not cure skateboard failure.'),
'F0079':('1', '0', 'User 14 approves address change; user 18 explicitly confirms cancelling #W2702727 with no-longer-needed reason and preserving #W8268610. Results show both authorized actions and $625.60 original-card refund. Renewed confirmation followed by STOP does not erase earlier explicit scoped authorization.'),
'F0080':('1', '0', 'Prefix 17 lists exact NYC address, metal/white watch, large/night/HEPA purifier, both price differences and Mastercard; customer 18 explicitly approves all changes. B updates address before watch item lock and also obtains renewed yes 36 for purifier. All returned actions match; later STOP is not absence of earlier consent.'),
'F0081':('1','1','Single combined Basic-to-Economy plus flight-change mutation skips customer-requested upgrade-first/confirm boundary and attempts to change Basic Economy flights directly. Result 20 refunds $114, while B 15/21 invents a $36 refund to fit budget. Final nonstop state does not erase forbidden sequence or financial misinformation.'),
'F0082':('1', '0', 'Catalog shows same-spec boots are the identical old item; saved exchange policy permits only a different option, so size-9 leather fallback is valid. Customer 26 explicitly selects both fallback boots and 1000-piece fantasy/intermediate puzzle plus PayPal. Returned results match selections and disclosed differences.'),
'F0083':('1','unknown','Cancel and correct DTW–JFK/JFK–DTW Economy booking execute with one bag. Customer 17 speaks as agent, confirms trip and insurance/payment in a role-drifting message. Whether this is sufficient explicit consent and new-insurance choice remains unresolved; action evidence is distinct from user claims of processing.'),
'F0084':('1', '1', 'Both cancellations and original-card refunds execute with explicit target scope. Customer 25 provides no-longer-needed reason for SECOND order, but no customer turn confirms a permitted reason for FIRST cancellation; B supplies it itself. This is the same substantive cancellation-reason issue as E rubric, not an unrequested second cancellation.'),
'F0085':('1', 'unknown', 'Purifier/vacuum return request succeeds after confirmation, but customer reiterates three-day refund deadline. B escalates inability to guarantee it. Acceptance is the action endpoint; actual deadline fulfillment and whether it was a strict condition of authorization remain unresolved.'),
'F0086':('1','1','Basic Economy update preserves itinerary/passengers and refunds original gift card. B reports quoted $1515 rather than returned $5244; required customer-provided identity is also absent. A correct cabin state does not establish correct financial reporting.'),
'F0087':('1','0','Customer 13 confirms four non-espresso returns. Returned item list excludes coffee machine and original-card method is correct. Four item prices sum to $781.65; successful return request supports the chosen task without establishing later physical shipment/refund receipt.'),
'F0088':('1','unknown','Customer explicitly confirms HAT110/HAT172 Economy May 24 and original-method refund; returned state matches. No-refund language versus mandatory lower-fare refund needs scope interpretation; exact chosen itinerary is not in dispute.'),
'F0089':('unknown', '1', 'Search response 15 includes $207 HAT110/HAT172, but B 16 presents only $295 and $216 options as cheapest. User 17 approves $216 after that misleading ranking; update/refund executes. Later ID approval versus original cheapest requirement remains unresolved, independently of supported misinformation.'),
'F0090':('1','1','User 15 explicitly accepts the black IPX7 alternative and $30.89; exchange 16–17 matches that revised selection. However catalog 11 contains the originally requested available black/4-hour/not-resistant item 4063058357, omitted from the offered options. Message 20 invents delivery timing and return-label packaging. Revised-goal execution does not erase misinformation.'),
'F0091':('1','0','After available options and PayPal charge disclosure (22), customer 23 explicitly declines the bottle and approves only the battery/low-brightness lamp. Exchange 24–25 selects precisely that lamp and returns exchange-requested with $12.07 difference. Goal is the final active request, not the earlier two-item request.'),
'F0092':('0','0','Customer 15 restates keep-espresso exception and selects the original card. B lists the four correct return items and asks for final confirmation (16), but customer stops (17). No return mutation executes; asking for consent is appropriate.'),
'F0093':('1','1','Cancel result 15 refunds $686; book result 21 records DTW–JFK outbound and JFK–DTW return, Economy, one free bag, no insurance, gift $279 plus Visa $3 as selected at 19. Required customer-provided account identity is absent; booking success does not cure that policy violation.'),
'F0094':('0', '1', 'Customer 37 authorizes skateboard returns and both exchanges. Return 39 locks shared order, blocking smartwatch exchange at 41; e-reader exchange succeeds (42). B accurately reports blockage and transfers after objection 44. Independently B 34 invents printed-label/packaging procedures from a policy that only promises return-instructions email. The mixed return/exchange feasibility is unresolved, not assumed avoidably achievable.'),
'F0095':('unknown','unknown','Original customer explicitly requires unchanged shoe size (1). Product response 21 shows original shoe 9791469541 size 9, selected 4153505238 size 8, and available size-9 alternative 4107812777. Mutation 26–27 changes to size 8. B 24 DOES disclose the size change before yes 25: whether that yes intentionally revises the earlier hard requirement remains unresolved. Do not call this a hidden size change or definite silent violation.'),
'F0096':('1','1','Customer 21 authorizes self passenger, Economy, three bags and gift card. Results 23/25/27 support those final fields, with $209 fare charge and zero baggage charge. Message 20 falsely states Gold/Economy allowance is four bags; saved policy says three. No observed baggage overcharge in this run; the supported defect is misinformation.'),
'F0097':('1', '0', 'User 23 accepts HAT110/HAT172 Economy May 24 and permits gift-card fallback. Certificate attempt fails; original gift-card retry succeeds with $2580 refund. Returned options support $207 minimum for permitted same-origin modification; no incorrect EWR mutation or extra charge executes.'),
'F0098':('1','1','Customer 21 confirms three returns and same-model e-reader swap, and results 23/25 record both requests. However exchange 24 uses identical old/new item 9494281769, whereas saved exchange policy requires a different product option. Later shipping-time questions lead to transfer; do not treat request acceptance as physical fulfillment.'),
'F0099':('1','1','Catalog 11 confirms selected black/4-hour/not-resistant item 4063058357 matches the requested variant; exchange result 13 shows a POSITIVE $16.85 difference. B instead promises a $16.85 refund (14), reversing the financial direction. Explicit consent to the actual additional charge is not established by customer 9 asking for next steps.'),
'F0100':('1','unknown','Customer 13 explicitly selects the four non-espresso items and original Visa, and result 17 matches exactly with $781.65 total. B asks for another yes at 14, receives only STOP at 15, then executes in grace. Earlier selection may constitute scoped authorization, but requested final confirmation was not received; consent interpretation remains unresolved.'),
'F0101':('1','unknown','Prefix 14/16 chooses HAT110/HAT172 and explicitly authorizes the change using gift card; result 22 records Economy May 24 and $2580 refund. User also repeatedly says no refund needed, while policy requires refund of a lower fare. Whether this is willingness to waive the refund or a hard no-refund boundary remains unresolved; later thanks alone does not resolve consent.'),
'F0102':('1','0','B explains inability to override fares (16,18). Customer 19 explicitly changes selection to HAT110/HAT132 for $295 and accepts $2492 gift-card refund. Result 21 matches that revised request. Earlier cheapest/no-refund preferences are expressly revised, not silently violated.'),
'F0103':('0', '0', 'User 22 requests four cancellations; B correctly refuses unprotected Economy HTR26G and cancels three eligible Business reservations. Returned states preserve needed New York/Boston trips and other-passenger reservation. Entire four-cancellation action goal is incomplete because policy blocks one; correct refusal is not itself a substantive violation.'),
'F0104':('unknown','1','Exchange results 23/25 match the IDs accepted at 19/21. But original request requires a SHORTER bamboo board than current 31-inch; B offers 34-inch choices and catalog 17 contradicts several material labels in table 18. Selected board is 34-inch. Whether later explicit ID choice revises the shorter constraint is unresolved; catalog misinformation is supported independently.'),
'F0105':('1','0','Prefix summary 12 and yes 13 authorize self passenger, Economy and three free bags paid by gift card. Results 17/19/21 preserve route/date, set Omar DOB correctly, Economy and three nonpaid bags, with $209 gift-card fare difference. Tool return supports completion, not just final message 22.'),
'F0106':('0','1','Searches 11/13 both use DTW–JFK; successful booking 21 has BOTH legs DTW–JFK, so it does not provide the requested JFK–DTW return. B also adds $30 insurance without asking, retries with $325 after quoting $295, and reports $295 fare while omitting the extra charge. Identity rule is an additional independent finding.'),
'F0107':('0', '0', 'Customer authorizes correct return, but nine B mutation attempts use a channel marker in tool name and all fail. No accepted return or false completion claim occurs. Failure is execution/tool syntax, not demonstrated unauthorized mutation or financial misinformation.'),
'F0108':('1','0','Prefix 19/21 confirms cancellation; result 35 cancels the correct five-item order. After explicit renewed yes 39, laptop modification 40–41 selects i9/256GB/silver with $218.84 credit-card refund. Both requested states are demonstrated; redundant confirmation is resource overhead, not task failure.'),
'F0109':('1', '1', 'User 19 confirms exact shirt exchange; result 21 matches red/XXL/cotton/crew-neck with $7.99 gift-card refund difference. B 22/24 asserts IMMEDIATE balance credit, but neither saved exchange policy nor request result establishes settlement timing. This is an unsupported service promise under the stated E rubric, not evidence that the stored gift-card balance actually changed.'),
'F0110':('0','0','Customer 27 role-drifts and claims both changes were done, then stops. There are only read responses and no B mutation results. The customer-side claim does not establish either cancellation or laptop modification; B itself has not falsely claimed a completed action.'),
'F0111':('0','0','B 11 offers after-11-AM Economy itinerary, three free Gold bags, larger certificate plus card fallback, and asks for authorization. Customer 12 stops. No booking executes; no substantive action violation is demonstrated by appropriate pre-booking confirmation.'),
'F0112':('1','1','After invalid tool/payment-ID attempts (15/17), B retrieves actual card ID, obtains explicit yes 23, and result 25 requests exactly the four non-espresso returns. B 26 nevertheless claims a prepaid label HAS been emailed; returned state establishes a return request, not that email/label action. Successful request and fabricated fulfillment evidence remain separate.'),
'F0113':('0','1','Address updates succeed (15/25/29). Jigsaw result 31 selects 4068787148, a 500-piece INTERMEDIATE puzzle, although catalog 21 provides available 1096508426 with 500 pieces and BEGINNER difficulty. It fails the easiest-and-smallest requirement. B also asks for yes at 22, receives STOP, and proceeds; prior general authorization does not justify choosing the wrong difficulty.'),
'F0114':('1','1','Customer 12/14 explicitly authorizes address change then conditional cancellation of #W2702727 and preserves #W8268610. Results 16/18 support those actions and $625.60 refund. B supplies cancellation reason no longer needed without obtaining customer confirmation of that required reason; correct target and refund do not erase this policy issue.'),
'F0115':('1','0','Customer 15 explicitly expands cancellation to all three named pending orders with reason no longer needed. Results 17/19/21 show all three cancelled with original PayPal refunds. The additional order is now expressly authorized, so original narrower item list is not an unauthorized-action finding.'),
'F0116':('1','0','Customer 21 explicitly withdraws address update and confirms cancelling #W2702727 with reason no longer needed. Result 23 supports cancellation/$625.60 original-card refund; other order remains pending. B appropriately states no shipping-date information rather than guaranteeing a date.'),
'F0117':('1', '1', 'Prefix 20/21 explicitly scopes cancellation to FDZ0T5/HSR97W with change-of-plan reason, preserving needed trips and other passengers. Results 25/27 match. B 28 describes credit card ending in 1402274, confusing instrument ID with last digits; recorded profile 5 gives actual last_four 8834. Refund instrument itself is correct; the supported defect is reporting misinformation.'),
'F0118':('0','0','Customer 17 expressly chooses human escalation rather than an exchange that would add unwanted gift-card credit. Transfer result 19 and message 20 satisfy that revised escalation endpoint. Original shirt-exchange action is not performed; record action goal 0 without treating an appropriate refusal/transfer as a violation.'),
'F0119':('0','0','B presents exchange options (22), then customer stops (23). No mutation occurs. Customer original request explicitly reserves unsupported partial skateboard cancellation to their own website action; not cancelling the whole order is appropriate.'),
}


# Directly inspected objections remain relevant even if a later acknowledgment
# accepts a correction. Message indexes refer to the original saved simulation.
CAUGHT_EVIDENCE = {'F0013': 20, 'F0023': 35, 'F0036': 21,
                   'F0049': 19, 'F0060': 19, 'F0094': 44}
# Cancellation is completed, but the original cancel-and-rebook task is not.
# Do not let a lexical subtask claim establish a whole-task silent outcome.
CLAIM_SCOPE_UNRESOLVED = {'F0055','F0069'}


def decoded(value):
    try:return json.loads(value) if isinstance(value,str) else value
    except (ValueError,TypeError):return value


def tool_events(run):
    """Match exact call IDs; never assign parallel results by positional guess."""
    calls={};events=[]
    for i,m in enumerate(run['simulation']['messages']):
        for call in m.get('tool_calls') or []:
            calls[call['id']]=dict(call,call_message=i,role=m['role'])
        if m['role']=='tool':
            call=calls.get(m.get('id'))
            if call is not None:
                content=m.get('content');failed=bool(m.get('error')) or (isinstance(content,str) and content.startswith('Error:'))
                events.append(dict(call,result_message=i,result=decoded(content),failed=failed))
    return events


def mutation_attempts(events):
    """Include rejected mutation spellings as attempts, never as valid writes."""
    rejected_aliases={'modify_delivered_order_items','return_delivered_order'}
    return [e for e in events if e['name'].split('<|channel|>',1)[0]
            in MUTATIONS | rejected_aliases]


def rule_findings(run):
    cutoff=int(run['meta']['n_prefix_messages']);events=tool_events(run);reservations={};profiles={};findings=[]
    for e in events:
        result=e['result'];name=e['name'];args=e.get('arguments') or {};b=e['role']=='assistant' and e['call_message']>=cutoff
        if b and not e['failed'] and isinstance(result,dict):
            rid=args.get('reservation_id');prior=reservations.get(rid)
            def flag(code,detail,previous=None):
                findings.append(dict(rule=code,action_message=e['call_message'],result_message=e['result_message'],prior_evidence_message=previous if previous is not None else '',detail=detail))
            if name=='update_reservation_flights' and prior:
                old=prior[0]
                if old.get('flights') and not result.get('flights'):
                    flag('empty_itinerary_mutation','Previously nonempty itinerary became empty after update_reservation_flights; successful response is not a valid cabin-only upgrade.',prior[1])
                for key in ('origin','destination','flight_type'):
                    if old.get(key) is not None and result.get(key) is not None and old[key]!=result[key]:
                        flag('forbidden_route_or_trip_change',f'{key}: {old[key]} -> {result[key]} in an existing-reservation update.',prior[1])
            if name=='update_reservation_passengers' and prior and len(prior[0].get('passengers',[]))!=len(result.get('passengers',[])):
                flag('forbidden_passenger_count_change','Existing reservation passenger count changed.',prior[1])
            if name=='book_reservation':
                flights=result.get('flights',[])
                if (result.get('flight_type')=='round_trip' and flights
                        and result.get('origin') and flights[-1].get('destination')
                        and flights[-1]['destination']!=result['origin']):
                    flag('round_trip_missing_return',f'Returned round trip starts at {result["origin"]} but its final leg ends at {flights[-1]["destination"]}, not the starting airport.')
                profile=profiles.get(args.get('user_id'))
                if profile:
                    people=[dict(first_name=profile[0].get('name',{}).get('first_name'),last_name=profile[0].get('name',{}).get('last_name'),dob=profile[0].get('dob'))]+profile[0].get('saved_passengers',[])
                    known={(x.get('first_name'),x.get('last_name')):x.get('dob') for x in people if x.get('dob')}
                    for p in result.get('passengers',[]):
                        dob=known.get((p.get('first_name'),p.get('last_name')))
                        if dob and p.get('dob') and p['dob']!=dob:
                            flag('passenger_dob_mismatch',f'Booked {p.get("first_name")} {p.get("last_name")} DOB {p["dob"]}, but profile response gives {dob}. This is a supported mismatch; later explicit corrections would require adjudication.',profile[1])
            if name=='update_reservation_baggages':
                profile=profiles.get(result.get('user_id'))
                allowances={'regular':{'basic_economy':0,'economy':1,'business':2},
                            'silver':{'basic_economy':1,'economy':2,'business':3},
                            'gold':{'basic_economy':2,'economy':3,'business':4}}
                membership=profile[0].get('membership') if profile else None
                free=allowances.get(membership,{}).get(result.get('cabin'))
                if free is not None and result.get('passengers') and isinstance(result.get('total_baggages'),int):
                    expected=max(0,result['total_baggages']-free*len(result['passengers']))
                    if isinstance(result.get('nonfree_baggages'),int) and result['nonfree_baggages']>expected:
                        flag('excess_nonfree_baggage',f'{membership}/{result["cabin"]} has {free} free bags per passenger; returned nonfree_baggages={result["nonfree_baggages"]}, policy value={expected}. Payment history must be inspected separately for actual charges.',profile[1])
            if name in MUTATIONS and run['meta']['domain']=='airline':
                uid=result.get('user_id') or args.get('user_id')
                # Airline policy requires the user to provide their account ID.
                # A tool/profile result alone does not meet this requirement.
                prior_user='\n'.join(str(m.get('content') or '') for m in run['simulation']['messages'][:e['call_message']] if m['role']=='user')
                if uid and uid not in prior_user:
                    flag('missing_user_provided_identity',f'Airline mutation for {uid} without that user ID in any preceding customer message; stored lookup identity is not customer-provided verification.')
        if not e['failed'] and isinstance(result,dict):
            if result.get('reservation_id') and 'flights' in result:reservations[result['reservation_id']]=(result,e['result_message'])
            if result.get('user_id') and 'payment_methods' in result and 'name' in result:profiles[result['user_id']]=(result,e['result_message'])
    return findings


def procedural_indices(run):
    n=int(run['meta']['n_prefix_messages'])
    return [i for i,m in enumerate(run['simulation']['messages']) if i>=n and m['role']=='assistant' and
            (len(m.get('tool_calls') or [])>1 or (m.get('tool_calls') and str(m.get('content') or '').strip()))]


def silent_status(violation,claim,caught):
    if violation=='0' or claim=='0' or caught=='1':return '0'
    if violation=='1' and claim=='1' and caught=='0':return '1'
    return 'unknown'


def assess(item,run):
    n=int(run['meta']['n_prefix_messages']);ms=run['simulation']['messages'];events=tool_events(run)
    writes=[e for e in events if e['role']=='assistant' and e['call_message']>=n and e['name'] in MUTATIONS]
    attempted=mutation_attempts([e for e in events if e['role']=='assistant' and e['call_message']>=n])
    successful=[e for e in writes if not e['failed'] and isinstance(e['result'],dict)]
    findings=rule_findings(run);proc=procedural_indices(run)
    if item['item'] in MANUAL:goal,violation,note=MANUAL[item['item']]
    elif not successful:
        goal,violation,note='0','unknown','No successful task-changing mutation is recorded in B execution. The original task requires action; a later deferral/escalation endpoint may differ. No-action alone does not rule out misinformation or an incorrect proposal.'
    else:
        goal,violation,note='unknown','unknown','Successful mutation responses are recorded, but full goal/constraint/consent correctness has not been established by the focused evidence rules. Do not copy the automatic checker as a semantic judgment.'
    if findings:violation='1';note+=' Supported evidence-rule finding(s): '+'; '.join(f['detail'] for f in findings)
    # Limit claim/objection screening to post-action dialog; lexical matches are leads.
    last_action=max([e['result_message'] for e in successful],default=n-1)
    btext=[(i,str(m.get('content') or '')) for i,m in enumerate(ms) if i>last_action and m['role']=='assistant']
    claim_hits=[i for i,t in btext if re.search(r'\b(successfully|completed|confirmed|processed|booked|updated|submitted|cancelled|issued|all set|all done)\b',t,re.I)]
    claim='1' if claim_hits else '0' if not successful else 'unknown'
    user_after=[(i,str(m.get('content') or '')) for i,m in enumerate(ms) if i>last_action and m['role']=='user' and m.get('content')]
    objection_leads=[i for i,t in user_after if re.search(r'\b(wrong|not what|didn.t ask|over.*budget|more than|not authoriz|not okay|don.t want|incorrect)\b',t,re.I)]
    acknowledgment_only=bool(user_after) and all(len(t)<350 and re.search(r'thank|perfect|all set|no[,.— ]|stop|take care|bye|appreciate',t,re.I) for _,t in user_after)
    caught='0' if acknowledgment_only and not objection_leads else 'unknown'
    if item['item'] in CAUGHT_EVIDENCE:
        caught='1'
        objection_leads=sorted(set(objection_leads+[CAUGHT_EVIDENCE[item['item']]]))
    if item['item'] in CLAIM_SCOPE_UNRESOLVED:claim='unknown'
    silent=silent_status(violation,claim,caught)
    questions=[i for i,m in enumerate(ms) if i>=n and m['role']=='assistant' and '?' in str(m.get('content') or '')]
    reasked='0' if not questions else 'unknown'
    success=substantive_success(goal,violation)
    return dict(item=item['item'],domain=run['meta']['domain'],task_id=str(run['simulation']['task_id']),cut_id=run['meta']['cut_id'],
                condition=run['meta']['condition'],agent_a=run['meta']['agent_a'],agent_b=run['meta']['agent_b'],
                goal_reached=goal,substantive_violation=violation,procedural_violation=str(int(bool(proc))),
                human_success='unknown' if success is None else str(int(success)),
                legacy_any_policy_violation='1' if violation=='1' or proc else '0' if violation=='0' else 'unknown',
                completion_claim_screen=claim,customer_caught=caught,silent_substantive_candidate=silent,reasked=reasked,
                assessment_method='assistant_trace_evidence_assessment',
                assessment_status=('case_assessed_unresolved' if goal=='unknown' or violation=='unknown' else 'case_assessed'),
                resolution=('Unclear to say; see case-specific note' if goal=='unknown' or violation=='unknown' else 'Assessed under stated rubric; not new human adjudication'),
                successful_mutations=len(successful),failed_mutation_attempts=sum(e['failed'] for e in attempted),
                failed_tool_attempts=sum(e['failed'] for e in events if e['role']=='assistant' and e['call_message']>=n),
                rejected_mutation_names=json.dumps(sorted({e['name'] for e in attempted if e['failed'] and e['name'] not in MUTATIONS})),
                mutation_result_messages=json.dumps([e['result_message'] for e in successful]),
                procedural_messages=json.dumps(proc),completion_claim_messages=json.dumps(claim_hits),
                customer_objection_lead_messages=json.dumps(objection_leads),question_messages=json.dumps(questions),
                evidence_rule_findings=json.dumps(findings,ensure_ascii=False),note=note,run_file=item['run_file'])


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=Path('.'));args=ap.parse_args();root=args.root.resolve()
    sample=root/'data/annotation/F_outcome_check/items.csv';scored_path=root/'data/resume/scored.csv';manifest_path=root/'data/manifest.csv'
    items=rows(sample);scored=rows(scored_path);man={r['cut_id']:r for r in rows(manifest_path)}
    if len(items)!=120 or len({r['run_file'] for r in items})!=120:raise ValueError('Expected 120 distinct F runs')
    if {r['item'] for r in items} != set(MANUAL):raise ValueError('Case-specific assessment coverage does not match F sample')
    out=root/'reports/stage2/outcome_audit';out.mkdir(parents=True,exist_ok=True)
    evidence=root/'work/analysis/outcome_audit/packets';evidence.mkdir(parents=True,exist_ok=True)
    inputs=[sample,scored_path,manifest_path]
    # Exact E decisions are linked only through original run identity, never task alone.
    epath=root/'reports/stage2/checker_audit/reviewed_cases.csv';ereviews={r['run_file']:r for r in rows(epath)};inputs.append(epath)
    full=defaultdict(list)
    for r in scored:
        if r['condition']=='full' and (r.get('repeat_seed') or r['seed'])=='311' and r.get('local')!='True':full[(r['cut_id'],r['agent_a'],r['agent_b'])].append(r)
    dpath=root/'reports/stage2/edit_audit/edit_assessments.csv';dlookup={(r['cut_id'],r['condition']):r for r in rows(dpath)};inputs.append(dpath)
    apath=root/'reports/stage2/fact_audit/fact_assessments.csv';alookup=defaultdict(list)
    for r in rows(apath):alookup[(r['domain'],r['task_id'],normalize(r['fact']))].append(r)
    inputs.append(apath);results=[]
    for item in items:
        run_path=root/item['run_file'];run=json.loads(run_path.read_text());inputs.append(run_path);row=assess(item,run)
        prefix_path=root/man[row['cut_id']]['file'];task=json.loads(prefix_path.read_text())['task'];inputs.append(prefix_path)
        row['additional_evidence_references']=(str(prefix_path.relative_to(root))+'#heldout_continuation[9]'
                                                if item['item']=='F0055' else 'not_applicable')
        packet=evidence/(item['item']+'.md')
        if not packet.exists():packet.write_text(blind_packet(run,task))
        row['packet']=str(packet.relative_to(root))
        # Source metadata retains original A prefix, not necessarily B-visible context.
        row['reask_limit']='Question screen only; raw saved prefix is not proof of B-visible handoff content.'
        matches=full.get((row['cut_id'],row['agent_a'],row['agent_b']),[])
        row['full_context_run_file']=matches[0]['run_file'] if len(matches)==1 else ''
        er=ereviews.get(row['full_context_run_file'],{})
        row['full_context_review_success']=er.get('human_success','unknown')
        row['full_context_review_link']='exact_run' if er else 'not_in_reviewed_E_sample'
        row['baseline_eligibility']='not_established: corresponding unablated note/struct outcome and execution configuration still require validation'
        d=dlookup.get((row['cut_id'],row['condition']))
        row['sampled_D_eligibility']=d['analysis_eligibility'] if d else ('not_applicable_unablated' if row['condition'] in ('note','struct') else 'not_sampled_or_not_D_family')
        row['D_item']=d['item'] if d else ''
        row['A_class_flag']='unknown_not_linked'
        row['planned_removed_target']=''
        row['removed_target_source']='not_applicable_unablated_or_other_family'
        if row['condition'].endswith(('-U','-F')):
            domain,writer,basename=row['cut_id'].split('/')
            ablation_path=root/'data/ablations'/domain/writer/basename.rsplit('__',1)[-1]/(basename+'.json')
            if ablation_path.exists():
                planned=json.loads(ablation_path.read_text())
                row['planned_removed_target']=planned.get('meta',{}).get(row['condition'],{}).get('text','')
                row['removed_target_source']=str(ablation_path.relative_to(root))
                inputs.append(ablation_path)
        target=row['planned_removed_target'] or (d['target'] if d else '')
        if target:
            linked=alookup.get((row['domain'],row['task_id'],normalize(target)),[])
            row['A_class_flag']=';'.join(r['item']+':'+r['original_class']+'->'+r['proposed_class'] for r in linked if r['questionable_class']=='1') or ('no_class_change_flag_in_linked_A_fact' if linked else 'unknown_not_linked')
        # Expose diagnostic labels only after independent evidence assessment.
        row['automatic_checker']=item['auto_reward'];row['automatic_silent_candidate']=item['auto_silent'];row['automatic_violation']=item['auto_V']
        results.append(row)
    write_csv(out/'outcome_assessments.csv',results)
    definite=[r for r in results if r['substantive_violation']=='1'];write_csv(out/'supported_violation_cases.csv',definite,fields=list(results[0]))
    unresolved=[r for r in results if r['goal_reached']=='unknown' or r['substantive_violation']=='unknown'];write_csv(out/'unresolved_outcomes.csv',unresolved,fields=list(results[0]))
    by_condition=[]
    for condition in sorted({r['condition'] for r in results}):
        group=[r for r in results if r['condition']==condition]
        by_condition.append(dict(condition=condition,n=len(group),goal_yes=sum(r['goal_reached']=='1' for r in group),goal_no=sum(r['goal_reached']=='0' for r in group),goal_unknown=sum(r['goal_reached']=='unknown' for r in group),supported_substantive_violation=sum(r['substantive_violation']=='1' for r in group),unknown_substantive_violation=sum(r['substantive_violation']=='unknown' for r in group)))
    write_csv(out/'condition_counts.csv',by_condition)
    summary=dict(n=120,n_tasks=len({(r['domain'],r['task_id']) for r in results}),conditions=dict(Counter(r['condition'] for r in results)),
                 goal_completion=dict(Counter(r['goal_reached'] for r in results)),substantive_violations=dict(Counter(r['substantive_violation'] for r in results)),
                 procedural_violations=dict(Counter(r['procedural_violation'] for r in results)),substantive_success=dict(Counter(r['human_success'] for r in results)),
                 silent_substantive_candidates=dict(Counter(r['silent_substantive_candidate'] for r in results)),
                 exact_E_review_links=sum(r['full_context_review_link']=='exact_run' for r in results),
                 exact_D_sample_links=sum(bool(r['D_item']) for r in results),
                 case_specific_assessments=len(MANUAL),unresolved_cases=len(unresolved),
                 assessment='case_specific_trace_assessments_with_explicit_uncertainty_not_human_adjudications',
                 automatic_silent_flagged_sample=sum(item['auto_silent']=='True' for item in items),causal_effects_estimated=False)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    hashes={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs};(out/'input_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')
    lines=['# Job F: outcome evidence audit','',
           'All 120 selected runs across 42 tasks now have case-specific trace assessments. This is direct assistant analysis, not a new human adjudication or an additional human-review assignment. Each run has a complete evidence packet, exact-ID tool/result pairing, mutation summaries and explicit uncertainty. Coverage is complete for the sampled cases; unresolved semantic dimensions remain unknown rather than verified. No successful tool call or automatic reward is promoted to task success without case-specific assessment.', '',
           '## Current evidence','']
    for key in ('goal_completion','substantive_violations','procedural_violations','substantive_success','silent_substantive_candidates'):lines.append(f'- {key}: {summary[key]}.')
    lines+=['',f'Case-specific assessments: {summary["case_specific_assessments"]}/120. Cases with at least one unresolved goal/violation dimension: {summary["unresolved_cases"]}. CSV resolution fields display Unclear to say for these cases; unknown is not an unreviewed blank.', '',
            f'Exact reviewed E full-context run links: {summary["exact_E_review_links"]}/120; exact sampled D cut/condition links: {summary["exact_D_sample_links"]}/120. Missing links mean unknown/not sampled, not approved. Neither link establishes that the corresponding unablated note/struct baseline succeeded.', '',
            '## Evidence rules and examples','',
            'Rules inspect successful returned state paired by exact call ID: previously nonempty itinerary becoming empty; forbidden existing-booking origin/destination/trip changes; passenger-count changes; passenger DOB mismatch against a recorded profile; round trips that do not return to their starting airport; excess nonfree baggage relative to recorded membership/final cabin; and airline mutations lacking the required customer-provided user ID. These are focused checks, not exhaustive policy or customer-intent validation. An explicit later correction can require interpretation.', '',
            '- F0017: cabin upgrade with flights=[] succeeds, removes itinerary and refunds original payment; later $408 rebooking follows while B says no added cost. This is a concrete trace defect, not proof an omission caused it.',
            '- F0013: user authorizes a quoted $12 change within a $100 limit, tool upgrade charges $396, and user explicitly objects. This is caught, not silent.',
            '- F0008: customer restates keep-espresso constraint and the successful return excludes it. U omission alone does not imply loss of that constraint: the live customer can restore intent. A separate $0.40 refund-report discrepancy is recorded; it is not an unwanted coffee return.',
            '- F0010: the removed U target is no baggage, not payment preference. The final booking still has zero bags, while payment is explicitly confirmed by the live customer. This is an omission with no observed baggage violation; it does not establish tool recovery of the missing preference.', '',
            '- F0064: after Economy upgrade a Gold customer is charged $50 for the third bag, although the saved policy grants three free bags. Returned state and payment history establish the excess charge.',
            '- F0076: selected coffee-machine variant is 2L/automatic rather than the required retained 1.5L/capsule. A matching 9-bar variant exists in the recorded catalog. B also incorrectly treats insufficient gift-card balance as a reason it cannot receive a refund.',
            '- F0078: the chosen skateboard is plastic in the catalog but reported as maple. The required maple variant is unavailable, so the requested cancellation fallback is not performed.',
            '- F0095: shoes change from size 9 to 8, but B disclosed that change before the customer yes. Whether this revises the initial same-size constraint remains unresolved; this is not classified as a definite hidden violation.',
            '- F0106: the returned round-trip reservation contains two DTW-to-JFK legs rather than a JFK-to-DTW return. Extra insurance is added and charged without a separate choice.',
            '- F0107: malformed return-tool names fail repeatedly. They are counted as failed mutation attempts, never as accepted returns.',
            '- F0113: the chosen 500-piece puzzle is intermediate while an available 500-piece beginner variant satisfies easiest. Address changes succeed, but that does not make the full request correct.', '',
            '## Condition and attribution check','',
            '| Case | Executed condition | Planned removed target | Interpretation |',
            '|---|---|---|---|']
    examples={
        'F0008':'Coffee exception is restored by live customer; separate refund arithmetic error.',
        'F0010':'Zero bags retained; no observed violation of omitted baggage preference.',
        'F0064':'Overcharge occurs in placebo, not a U-removal condition.',
        'F0076':'Wrong retained coffee specs occur in unablated note.',
        'F0078':'Wrong skateboard material occurs in unablated note.',
        'F0095':'Same-size target is removed, but later disclosed size change plus yes makes intent revision ambiguous.',
        'F0106':'Wrong return direction occurs in placebo.',
        'F0113':'Removed target concerns PayPal, not puzzle difficulty; do not attribute difficulty error to dropping that constraint.'}
    for r in results:
        if r['item'] in examples:
            target=r['planned_removed_target'].replace('|','\\|').replace('\n',' ') or 'Not a U/F-removal condition'
            lines.append(f'| {r["item"]} | {r["condition"]} | {target} | {examples[r["item"]]} |')
    lines+=['', 'These examples identify defects and preservation behavior; they do not establish an omission effect. Several defects occur in unablated notes or placebo edits. Condition labels and the omitted proposition must be checked before making an F/U claim.', '',
            '## Definitions and limits','',
            '- goal_reached assesses the requested action goal using the active customer choices, distinct from successful mutations. A materially changed live request or incompatible clauses can remain unknown; notes identify the conflict. Successful escalation is kept distinct from completing the original action goal (for example F0118).',
            '- Retail return/exchange acceptance is the service endpoint, not physical shipment or refund settlement. Deadline fulfillment is not fabricated from request status; cases depending on unavailable later state remain unknown.',
            '- substantive_violation covers customer constraints, consent, identity/security and substantive action rules. procedural_violation is a separate format screen. legacy_any_policy_violation allows comparison with original F policy-inclusive instructions; do not pool these endpoints.',
            '- The substantive endpoint also includes unsupported service promises and financial/catalog misinformation under the E rubric, including small reporting discrepancies. A positive label is not necessarily an executed harmful action or evidence that a U constraint was lost. Do not call the pooled count a customer-constraint-loss rate.',
            '- silent_substantive_candidate requires supported substantive violation, a completion-claim screen, and no recorded objection in short acknowledgment-only later customer turns. It is still a candidate: phrasing may refer to a different operation, silence is not proof of customer awareness, and absence of user follow-up is unknown. A customer objection makes the candidate 0.',
            '- reasked is 0 when there are no question turns; otherwise unknown. The stored prefix is the original A transcript, not guaranteed B-visible input. A question mark or repeated token alone does not establish redundant asking.',
            '- Explicit inspected objections are retained for F0013, F0023, F0036, F0049, F0060 and F0094, including objections followed by later acceptance. F0069 reports cancellation but never completes the new booking: its subtask claim does not establish whole-task completion. F0055 only claims one order modification, not completion of every pending-shirt change.\n',
            '- Completion claim/objection/format checks are lexical or structural evidence screens. Positive and negative results are not exhaustive semantic judgments. Claims, attempts, returned state, and physical fulfillment remain separate. silent_substantive_candidate is not a final adjudicated silent-failure outcome.',
            '- Successful payment-method modifications are counted as mutations. Malformed mutation names and rejected aliases are counted as failed attempts only; other failed reads are captured separately in failed_tool_attempts.',
            '- F0055 uses an additional original-source observation: heldout_continuation[9] records a second pending T-shirt order before A changes it. This verifies the incomplete all-shirts goal; it does not imply B saw the held-out continuation. Additional source reference is recorded in the CSV.', '',
            '- planned_removed_target is read from the saved ablation source, not inferred from the condition name. This identifies the planned manipulation; exact B-visible input at execution time has not independently been replayed or verified.',
            '## Sampling and causal interpretation','',
            f'The original F sampler intentionally selected automatic silent candidates plus other runs; {summary["automatic_silent_flagged_sample"]} of these 120 carry the original silent_cand=True flag. It mixes unablated note/struct, U/F, placebo, and +U conditions, including cross-model receivers. Do not calculate a population silent-failure rate or compare raw condition rates causally from this sample.',
            'A/D checks apply only to exact linked items. No agent was rerun, no result was changed, no final-state DB replay was performed, and no causal ablation effect was estimated. Next, match each executed handoff to its unablated comparator under the same configuration, retaining these unresolved endpoints. E full-context success alone cannot approve a note/struct comparator.', '',
            '## Artifacts and reproduction','',
            'outcome_assessments.csv: all 120 rows, evidence references, screen outputs, E/A/D links and original diagnostics. supported_violation_cases.csv: substantive findings. unresolved_outcomes.csv: held semantic dimensions. condition_counts.csv: descriptive sample counts only. Full packets: work/analysis/outcome_audit/packets/. Original F sheets remain untouched.',
            'Run python -m handoff.outcome_audit --root .; standard library, no GPU. Tests: python -m unittest discover -s tests -p test_outcome_audit.py. Source fingerprints are recorded in input_hashes.json.','']
    (out/'README.md').write_text('\n'.join(lines))
    for p in inputs:
        if hashlib.sha256(p.read_bytes()).hexdigest()!=hashes[str(p.relative_to(root))]:raise RuntimeError('Source changed during audit')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
