# Stage-2 results (1055 runs, 176 cuts, 59 tasks, B models: glm-4.7-flash)

Validated cuts (`full` succeeds in >= 2/3 repeats): 143.

## 1. Is the full handoff valid? (B = A, A's exact context)

A = Agent A's original outcome from this cut (single run, temperature 0). `full` = Agent B with A's exact
context. Difference = full - A, paired on cuts, 95% CI clustered by task. Equivalent if the CI lies in +-5 points.

| A = B model | cuts | runs | A success | full (grace) | full (stock) | full - A | equivalent? | confirm-stop runs |
|---|---|---|---|---|---|---|---|---|
| glm-4.7-flash | 176 | 176 | 100.0% | 81.2% | 77.8% | -18.8 [-24.7, -13.1] | no | 10.0 |
| ALL | 176 | 176 | 100.0% | 81.2% | 77.8% | -18.8 [-24.7, -13.1] | no | 10.0 |

Note: on the MAIN set A's success is 100% by selection, so `full - A` is negative even for a perfect
pipeline (regression to the mean). Judge validity on the `validity` sample (write set) and compare main-set
`full` with the A-vs-A re-run agreement instead.

## 2. Which handoff matches `full`? (all cuts)

Paired difference vs `full` on the same (cut, B, seed); 95% CI clustered by task.

| condition | units | reward | vs full |
|---|---|---|---|
| none | 175 | 62.9% | -18.3 [-26.0, -10.9] |
| full | 176 | 81.2% | - |
| transcript | 176 | 80.1% | -1.1 [-8.0, +5.7] |
| dialogue | 176 | 76.7% | -4.5 [-11.4, +2.8] |
| note | 176 | 78.4% | -2.8 [-10.3, +4.5] |
| struct | 176 | 75.0% | -6.2 [-13.6, +1.1] |

## 2b. Same on validated cuts

Paired difference vs `full` on the same (cut, B, seed); 95% CI clustered by task.

| condition | units | reward | vs full |
|---|---|---|---|
| none | 142 | 64.8% | -35.2 [-44.2, -27.1] |
| full | 143 | 100.0% | - |
| transcript | 143 | 84.6% | -15.4 [-21.6, -10.0] |
| dialogue | 143 | 81.1% | -18.9 [-25.4, -13.2] |
| note | 143 | 83.2% | -16.8 [-24.5, -10.3] |
| struct | 143 | 79.0% | -21.0 [-28.2, -14.5] |

## 3. Section ablations vs `struct` (RQ1), validated cuts

Paired difference vs `struct` on the same (cut, B, seed); 95% CI clustered by task.

| condition | units | reward | vs struct |
|---|---|---|---|
| struct | 143 | 79.0% | - |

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
| none | 175 | 99,024 | 5.47 | 3.24 | 0.13 | 3.74 | 0.39 | 0.16 | 0.18 | 0.07 |
| full | 176 | 79,827 | 1.91 | 0.01 | 0.10 | 2.47 | 0.47 | 0.26 | 0.20 | 0.06 |
| transcript | 176 | 81,007 | 2.27 | 0.15 | 0.09 | 2.70 | 0.44 | 0.23 | 0.20 | 0.03 |
| dialogue | 176 | 96,994 | 5.18 | 3.01 | 0.10 | 2.81 | 0.45 | 0.25 | 0.17 | 0.03 |
| note | 176 | 85,594 | 3.24 | 1.22 | 0.09 | 2.86 | 0.49 | 0.29 | 0.18 | 0.07 |
| struct | 176 | 80,546 | 3.06 | 0.60 | 0.08 | 2.61 | 0.48 | 0.23 | 0.22 | 0.04 |

## 5c. Cost: time and tokens per run (Agent B only)

Medians per run; `Δ vs full` = mean paired difference on the same cut (95% CI clustered by task).

| condition | runs | handoff words | B prompt tok | B completion tok | B total tok | Δ total tok vs full | wall s | Δ wall s vs full | B turns | tool calls | tokens per success |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 175 | 0 | 92,365 | 2,845 | 95,202 | +19,589 [+12,107, +27,722] | 104 | +4 [-15, +19] | 12 | 7 | 162,282 |
| full | 176 | 0 | 73,652 | 2,249 | 75,692 | - | 93 | - | 9 | 2 | 101,373 |
| transcript | 176 | 294 | 76,726 | 2,440 | 79,114 | +1,329 [-3,845, +6,494] | 116 | +25 [+4, +43] | 9 | 3 | 104,469 |
| dialogue | 176 | 156 | 89,741 | 2,733 | 92,114 | +17,552 [+12,189, +22,567] | 110 | +25 [+4, +43] | 11 | 7 | 130,262 |
| note | 176 | 153 | 83,786 | 2,666 | 86,166 | +5,976 [+637, +10,908] | 117 | +24 [+14, +34] | 10 | 4 | 112,667 |
| struct | 176 | 138 | 73,390 | 2,490 | 75,960 | +866 [-6,083, +8,243] | 101 | +9 [-12, +27] | 9 | 3 | 110,976 |

## 5a. Outcome causes (automatic, score.py: failure_cause)

| condition | runs | pass | sim_stopped_after_confirm | B_transferred_to_human | customer_asked_transfer | right_action_wrong_details | wrong_or_unrequested_write | no_write_made | missing_some_writes | other_check_failed | run_error_or_limit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 175 | 110 | 1 | 10 | 2 | 4 | 7 | 34 | 1 | 0 | 6 |
| full | 176 | 143 | 0 | 7 | 3 | 8 | 1 | 9 | 1 | 2 | 2 |
| transcript | 176 | 141 | 0 | 7 | 0 | 9 | 1 | 13 | 3 | 1 | 1 |
| dialogue | 176 | 135 | 0 | 10 | 2 | 10 | 1 | 11 | 1 | 1 | 5 |
| note | 176 | 138 | 0 | 12 | 1 | 10 | 0 | 12 | 1 | 1 | 1 |
| struct | 176 | 132 | 0 | 10 | 4 | 9 | 2 | 15 | 2 | 0 | 2 |

## 5b. Success by domain

| condition | airline | retail | telecom |
|---|---|---|---|
| none | 55% (11) | 52% (42) | 67% (122) |
| full | 73% (11) | 74% (42) | 85% (123) |
| transcript | 36% (11) | 67% (42) | 89% (123) |
| dialogue | 64% (11) | 71% (42) | 80% (123) |
| note | 64% (11) | 60% (42) | 86% (123) |
| struct | 36% (11) | 57% (42) | 85% (123) |

## 6. Success by cut position (RQ3)

| condition | early | mid | pre_commit |
|---|---|---|---|
| none | 59% (59) | 78% (58) | 52% (58) |
| full | 73% (59) | 76% (58) | 95% (59) |
| transcript | 75% (59) | 72% (58) | 93% (59) |
| dialogue | 76% (59) | 69% (58) | 85% (59) |
| note | 73% (59) | 72% (58) | 90% (59) |
| struct | 64% (59) | 74% (58) | 86% (59) |

## 7. Success by writer -> receiver (RQ4)

| condition | glm-4.7-flash->glm-4.7-flash |
|---|---|
| full | 81% (176) |
| note | 78% (176) |
| struct | 75% (176) |

