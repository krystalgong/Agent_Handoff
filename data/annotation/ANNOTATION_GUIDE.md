# Human annotation: what to label and how

**One annotator** labels every item once, in one sheet per job (`sheet.csv`). There is no second coder, so the paper
reports the human labels and how often they agree with the automatic labels, not inter-annotator agreement.

## What the project is (one paragraph for annotators)

Agent A (an LLM customer-service agent) talks with a simulated customer in an airline, retail or telecom scenario.
We stop A at a cut point before it changes anything and hand the conversation to Agent B, giving B either A's full
history or a short handoff note/summary written by A. B then finishes the conversation with the same customer.
We want to know which information has to survive the handoff. Two kinds of facts matter:
**F** facts B could look up again in the database (reservation details, order contents), and **U** facts that exist
only in what the customer said (wishes, conditions, budgets: "do not charge my Visa"). The labels below check
(a) that our automatic fact labels and edits are right, and (b) whether B's runs really succeeded or failed silently.

## The jobs, in priority order

| priority | job | folder | question | items | min / item | time |
|---|---|---|---|---|---|---|
| 1 | **E** | `E_full_baseline_check/` | With A's full history, did B really succeed? (checks the baseline and tau2's checker) | 69 | 4 | ~4.6 h |
| 2 | **D** | `D_ablation_edit_check/` | Did our edit remove exactly one fact from the handoff, and nothing else? | 120 | 1 | ~2 h |
| 3 | **A** | `A_fact_inventory/` | Is each fact U / F-id / F-db, and which field of the correct action does it control? | 425 | 1 | ~7.1 h |
| 4 | **F** | `F_outcome_check/` | Did B reach the goal? Did it break a customer condition? Silently? | 120 | 4 | ~8 h |
| 5 | G | `G_failure_categories/` | Why did a failed run fail? (write the codebook first) | 120 | 3 | ~6 h |
| 6 | B | `B_revealed_audit/` | Had the customer already said this fact before the cut? | 200 | 0.5 | ~1.7 h |
| 7 | C | `C_survival_audit/` | Does the handoff note still convey this fact? | 240 | 0.5 | ~2 h |

**Total: about 31 hours** (jobs E, D, A, F only: about 22 hours; E and D alone: about 6.5 hours). Jobs 1-4 answer the
advisor's comments directly. Jobs B and C check automatic labels that we have already verified another way, so drop them
first if time is short.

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
2. Open `sheet.csv` in Excel, Numbers or Google Sheets.
3. Every row has paths such as `files/...txt`: open those files from the same folder (they are plain text).
4. Fill the empty columns at the right. Use `1` / `0` or the codes in the guide. Leave `note` empty unless something is odd.
5. Save **as CSV** under the same name. Do not change the `item` column, reorder rows or delete rows.
6. Label in the order given; do not look at `items.csv`, which holds the automatic labels used for scoring.

The sheets never show the model's or checker's answer, and job F does not show which handoff B received.

## When a job is done

```bash
./run.sh annotate status       # labelled / total per job
./run.sh annotate score E      # label counts and agreement with the automatic labels -> scores.json
```

For jobs E and F, `scores.json` also holds the checker audit: how often tau2's reward agrees with the human judgement
(checker too lenient = human says fail, checker says pass).

## Sharing

Each job folder is self-contained (`files/` holds every transcript it refers to). To send a job to the annotator,
zip the folder, e.g. `cd data/annotation && zip -r E_full_baseline_check.zip E_full_baseline_check`.
Return the filled sheet by putting it back in the same folder.
