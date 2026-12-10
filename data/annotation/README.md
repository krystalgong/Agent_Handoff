# Stage-2 human annotation: what to label and how

Three annotators: **P1, P2, P3**. Every item is labelled by **two** of you (pairs rotate P1+P2, P2+P3, P3+P1, so
everyone gets the same load). Where the two disagree, the third person decides. Agreement (Cohen's kappa) is
reported in the paper.

## What the project is (one paragraph for annotators)

Agent A (an LLM customer-service agent) talks with a simulated customer in an airline, retail or telecom scenario.
We stop A at a cut point before it changes anything and hand the conversation to Agent B, giving B either A's full
history or a short handoff note/summary written by A. B then finishes the conversation with the same customer.
We want to know which information has to survive the handoff. Two kinds of facts matter:
**F** facts B could look up again in the database (reservation details, order contents), and **U** facts that exist
only in what the customer said (wishes, conditions, budgets: "do not charge my Visa"). The labels below check
(a) that our automatic fact labels and edits are right, and (b) whether B's runs really succeeded or failed silently.

## The jobs, in priority order

| priority | job | folder | question | items | min / item | per person |
|---|---|---|---|---|---|---|
| 1 | **E** | `E_full_baseline_check/` | With A's full history, did B really succeed? (checks the baseline and tau2's checker) | 69 | 4 | 46 items, ~3.1 h |
| 2 | **D** | `D_ablation_edit_check/` | Did our edit remove exactly one fact from the handoff, and nothing else? | 120 | 1 | 80 items, ~1.3 h |
| 3 | **A** | `A_fact_inventory/` | Is each fact U / F-id / F-db, and which field of the correct action does it control? | 425 | 1 | ~283 items, ~4.7 h |
| 4 | **F** | `F_outcome_check/` | Did B reach the goal? Did it break a customer condition? Silently? | 120 | 4 | 80 items, ~5.3 h |
| 5 | G | `G_failure_categories/` | Why did a failed run fail? (codebook agreed together first) | 120 | 3 | 80 items, ~4 h |
| 6 | B | `B_revealed_audit/` | Had the customer already said this fact before the cut? | 200 | 0.5 | ~133 items, ~1.1 h |
| 7 | C | `C_survival_audit/` | Does the handoff note still convey this fact? | 240 | 0.5 | 160 items, ~1.3 h |

**Total per person: about 21 hours** (jobs E, D, A, F only: about 14.5 hours). Jobs 1-4 answer the advisor's comments directly. Jobs B and C
check automatic labels that we have already verified another way, so drop them first if time is short.

Why each matters:
- **E**: the advisor asked for humans to check the full-handoff baselines and for a check of tau2's success checker
  (in the midterm it passed a $1,250 charge against an $899 consent). E includes passes and failures, so we can count
  how often the checker is too lenient or too strict.
- **D**: the single-fact results are only meaningful if the edit removed the target fact and nothing else.
- **A**: gives the U/F class used in every analysis, and `gold_arg`, which links a removed fact to the field B gets
  wrong (the key column of the information-loss table).
- **F**: confirms the automatic "silent failure" flag. The U thesis predicts silent failures after a U fact is removed.

## How to label

1. Open your folder, read `GUIDE.md` (2 minutes; it has the exact codes).
2. Open **your own** sheet `sheet_P1.csv` / `sheet_P2.csv` / `sheet_P3.csv` in Excel, Numbers or Google Sheets.
3. Every row has paths such as `files/...txt`: open those files from the same folder (they are plain text).
4. Fill the empty columns at the right. Use `1` / `0` or the codes in the guide. Leave `note` empty unless something is odd.
5. Save **as CSV** under the same name. Do not change the `item` column, reorder rows or delete rows.
6. Do not look at the other sheets or discuss items until both of you have finished a job.

The sheets never show the model's or checker's answer, and job F does not show which handoff B received.

## When a job is done

```bash
./run.sh annotate status       # progress per sheet
./run.sh annotate score E      # agreement (kappa) + adjudicate.csv listing every disagreement
```

The third person opens `adjudicate.csv`, fills `decision` for each row, and saves it. Scoring job E (and F) also
writes the checker audit to `agreement.json`: how often tau2's reward agrees with the human judgement.

## Sharing

Each job folder is self-contained (`files/` holds every transcript it refers to). To send a job to an annotator,
zip the folder, e.g. `cd data/annotation && zip -r E_full_baseline_check.zip E_full_baseline_check`.
Return the filled sheet by putting it back in the same folder.

### Revised E rubric

Job E now records goal_reached, substantive_violation, and procedural_violation separately. human_success means goal completion without substantive violations; procedural-only defects remain separately reportable. Fully compliant success additionally requires no procedural violation. Identity/security and consent/payment requirements remain substantive. See E_full_baseline_check/GUIDE.md. Prior labels require explicit review under this definition; none are automatically converted. Job F retains its existing all-policy violation definition and must not be pooled with revised E success without harmonizing endpoints.
