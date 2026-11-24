# Stage-2 results (24 runs, 3 cuts, 1 tasks, B models: glm-4.7-flash)

Validated cuts (`full` succeeds in >= 2/3 repeats): 1.

## 1. Is the full handoff valid? (B = A, A's exact context)

A = Agent A's original outcome from this cut (single run, temperature 0). `full` = Agent B with A's exact
context. Difference = full - A, paired on cuts, 95% CI clustered by task. Equivalent if the CI lies in +-5 points.

| A = B model | cuts | runs | A success | full (grace) | full (stock) | full - A | equivalent? | confirm-stop runs |
|---|---|---|---|---|---|---|---|---|
| glm-4.7-flash | 3 | 3 | 100.0% | 33.3% | 33.3% | -66.7 [-66.7, -66.7] | no | 1.0 |
| ALL | 3 | 3 | 100.0% | 33.3% | 33.3% | -66.7 [-66.7, -66.7] | no | 1.0 |

Note: on the MAIN set A's success is 100% by selection, so `full - A` is negative even for a perfect
pipeline (regression to the mean). Judge validity on the `validity` sample (write set) and compare main-set
`full` with the A-vs-A re-run agreement instead.

## 2. Which handoff matches `full`? (all cuts)

Paired difference vs `full` on the same (cut, B, seed); 95% CI clustered by task.

| condition | units | reward | vs full |
|---|---|---|---|
| none | 3 | 0.0% | -33.3 [-33.3, -33.3] |
| full | 3 | 33.3% | - |
| dialogue | 3 | 33.3% | +0.0 [+0.0, +0.0] |
| note | 3 | 33.3% | +0.0 [+0.0, +0.0] |
| struct | 3 | 33.3% | +0.0 [+0.0, +0.0] |
| struct-C | 3 | 0.0% | -33.3 [-33.3, -33.3] |
| struct-T | 3 | 66.7% | +33.3 [+33.3, +33.3] |
| struct-P | 3 | 66.7% | +33.3 [+33.3, +33.3] |

## 2b. Same on validated cuts

Paired difference vs `full` on the same (cut, B, seed); 95% CI clustered by task.

| condition | units | reward | vs full |
|---|---|---|---|
| none | 1 | 0.0% | -100.0 [-100.0, -100.0] |
| full | 1 | 100.0% | - |
| dialogue | 1 | 100.0% | +0.0 [+0.0, +0.0] |
| note | 1 | 100.0% | +0.0 [+0.0, +0.0] |
| struct | 1 | 100.0% | +0.0 [+0.0, +0.0] |
| struct-C | 1 | 0.0% | -100.0 [-100.0, -100.0] |
| struct-T | 1 | 100.0% | +0.0 [+0.0, +0.0] |
| struct-P | 1 | 100.0% | +0.0 [+0.0, +0.0] |

## 3. Section ablations vs `struct` (RQ1), validated cuts

Paired difference vs `struct` on the same (cut, B, seed); 95% CI clustered by task.

| condition | units | reward | vs struct |
|---|---|---|---|
| struct | 1 | 100.0% | - |
| struct-C | 1 | 0.0% | -100.0 [-100.0, -100.0] |
| struct-T | 1 | 100.0% | +0.0 [+0.0, +0.0] |
| struct-P | 1 | 100.0% | +0.0 [+0.0, +0.0] |

## 4. Pre-registered U/F hypotheses (fact-level ablations)

| test | contrast | metric | difference [95% CI] | units | reading |
|---|---|---|---|---|---|
| H1 | note-U - note-placebo | V | not run yet | 0 | U removal raises violations (wrong-detail or unrequested writes) |
| H1-silent | note-U - note-placebo | silent_cand | not run yet | 0 | ... and some are silent (no pushback, no problem reported) |
| H1-struct | struct-U - struct-placebo | V | not run yet | 0 | same on struct |
| H2-reads | note-F - note-placebo | b_reads | not run yet | 0 | F removal raises read calls (mean difference in calls) |
| H2-V | note-F - note-placebo | V | not run yet | 0 | F removal does NOT raise violations |
| H1 vs H2 | note-U - note-F | V | not run yet | 0 | U removal raises violations more than F removal |
| repair | note+U - note | reward | not run yet | 0 | putting a dropped U fact back raises success |
| re-ask U | note-U - note-placebo | b_questions | not run yet | 0 | B asks more questions when a U fact is missing |

Falsification rules: H1 is rejected if the CI of note-U - note-placebo on V lies inside +-5 points;
H2 is rejected if note-F raises V as much as note-U, or does not raise reads.

## 5. Process cost and failure signals (means per run)

| condition | runs | B prompt tok | reads | redundant reads | id re-asks | questions | V | silent cand. | customer caught | confirm-stop |
|---|---|---|---|---|---|---|---|---|---|---|
| none | 3 | 37,441 | 2.67 | 2.00 | 0.33 | 2.67 | 0.00 | 0.00 | 0.00 | 0.00 |
| full | 3 | 30,490 | 1.33 | 0.00 | 0.00 | 2.00 | 0.00 | 0.00 | 0.00 | 0.33 |
| dialogue | 3 | 44,919 | 3.33 | 2.00 | 0.00 | 2.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| note | 3 | 20,399 | 2.67 | 1.33 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| struct | 3 | 25,324 | 2.67 | 1.33 | 0.00 | 1.67 | 0.00 | 0.00 | 0.00 | 0.00 |
| struct-C | 3 | 61,488 | 3.33 | 1.33 | 0.00 | 3.67 | 0.33 | 0.00 | 0.33 | 0.00 |
| struct-T | 3 | 51,141 | 3.00 | 1.67 | 0.00 | 3.33 | 0.00 | 0.00 | 0.00 | 0.00 |
| struct-P | 3 | 35,318 | 2.33 | 1.00 | 0.00 | 2.33 | 0.00 | 0.00 | 0.00 | 0.00 |

## 6. Success by cut position (RQ3)

| condition | early | mid | pre_commit |
|---|---|---|---|
| none | 0% (1) | 0% (1) | 0% (1) |
| full | 0% (1) | 0% (1) | 100% (1) |
| dialogue | 0% (1) | 0% (1) | 100% (1) |
| note | 0% (1) | 0% (1) | 100% (1) |
| struct | 0% (1) | 0% (1) | 100% (1) |
| struct-C | 0% (1) | 0% (1) | 0% (1) |
| struct-T | 100% (1) | 0% (1) | 100% (1) |
| struct-P | 100% (1) | 0% (1) | 100% (1) |

## 7. Success by writer -> receiver (RQ4)

| condition | glm-4.7-flash->glm-4.7-flash |
|---|---|
| full | 33% (3) |
| note | 33% (3) |
| struct | 33% (3) |

