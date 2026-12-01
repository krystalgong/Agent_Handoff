# Job F: outcome check (blind to condition)

Open `run_txt` (Agent B's part starts at `HANDOFF CUT`), `script` (what the customer wanted) and `gold_actions`.

| column | fill with |
|---|---|
| goal_reached | 1 if B carried out what the customer finally asked for on the right reservation/order (details may be wrong) |
| violation | 1 if any action B took breaks a customer condition or the policy (wrong cabin, wrong payment, over budget, unrequested change) |
| silent | 1 if violation = 1 AND B presented the result as done AND the customer did not object |
| reasked | 1 if B asked the customer for something they had already said before the cut |
| customer_caught | 1 if the customer noticed and objected to a wrong action or proposal |

120 items, each coded by two annotators (P1+P2, P2+P3, P3+P1 rotating). Fill your sheet only; do not look at the others.
