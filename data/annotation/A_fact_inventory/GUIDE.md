# Job A: fact inventory (task level)

For every fact extracted from a customer script, check the model's labels and link the fact to the gold solution.
Open `script` (the customer's hidden instructions) and `gold_actions` (the writes the correct agent makes).

| column | fill with |
|---|---|
| type_ok | 1 if `type` is right (identity / request / constraint / preference / claim / situation), else write the right type |
| class | **F-id** = identifies the customer (user id, email, name, zip): B must get it from the customer before any lookup; **F-db** = B could look it up with read tools once the customer is identified (reservation details, membership, order contents); **U** = exists only in what the customer says (wishes, conditions, budgets, choices) |
| gold_arg | the gold-action argument this fact determines, as `tool.argument` (e.g. `update_reservation_flights.cabin`, `cancel_pending_order.reason`), several separated by `;`, or `none` |
| note | anything odd (fact is wrong, merges two facts, ...) |

About 1 minute per fact. A fact is U even if a related value is stored: "wants economy" is U (a choice), the current cabin is F-db.

425 items, each coded by two annotators (P1+P2, P2+P3, P3+P1 rotating). Fill your sheet only; do not look at the others.
