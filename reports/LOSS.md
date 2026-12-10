# Information loss by ablation (seed 311)

Each ablated run is paired with its base run on the same cut, writer (A), receiver (B), seed.
Cells: ablated minus base, percentage points for rates (share of runs) and plain units for counts; [95% CI clustered by task]; **bold** = interval excludes 0. All writers and receivers pooled; per-receiver numbers are in `loss.csv`.

## Single-fact edits (sample u_candidates)

| ablation | n | passed | questions to customer | re-asked ids | repeated lookups | customer msgs after cut | wrong details | unrequested write | silent (cand.) | customer caught | transfer | no write | B tokens (k) | wrong on removed fact |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `note-U` vs `note` | 589 | **-5.3** [-10.5,-0.2] | **+0.1** [+0.0,+0.2] | -0.3 [-2.7,+1.9] | **+0.1** [+0.0,+0.1] | **+0.2** [+0.1,+0.3] | **+4.2** [+0.9,+7.7] | +0.5 [-1.2,+2.4] | **+3.4** [+0.3,+6.5] | +1.9 [-0.2,+4.1] | +2.4 [+0.0,+5.2] | -1.5 [-4.7,+1.5] | **+3.6** [+1.4,+5.9] | **+2.4** [+0.2,+5.1] (auto:589) |
| `note-F` vs `note` | 273 | -2.9 [-10.2,+4.5] | **+0.2** [+0.1,+0.4] | **+7.0** [+3.0,+9.7] | **+0.3** [+0.2,+0.4] | **+0.2** [+0.0,+0.3] | +1.1 [-1.9,+4.2] | +0.0 [-2.7,+2.8] | +0.4 [-2.4,+3.0] | +1.8 [-1.6,+5.7] | +0.7 [-1.8,+4.0] | -0.4 [-6.6,+5.7] | **+7.2** [+3.8,+10.0] | +1.1 [+0.0,+3.3] (auto:273) |
| `note-placebo` vs `note` | 591 | -1.4 [-5.2,+2.4] | +0.0 [-0.0,+0.1] | -0.2 [-1.7,+1.5] | +0.0 [-0.0,+0.1] | +0.1 [-0.0,+0.2] | **+3.9** [+1.1,+7.0] | +0.8 [-0.3,+2.0] | **+3.0** [+0.8,+5.7] | +1.7 [-0.2,+3.5] | +1.5 [-2.1,+4.6] | **-3.2** [-6.6,-0.2] | **+1.9** [+0.1,+3.8] |  |
| `note+U` vs `note` | 352 | -0.3 [-4.4,+4.3] | -0.0 [-0.1,+0.1] | +1.1 [-1.4,+4.4] | -0.0 [-0.1,+0.1] | -0.0 [-0.2,+0.1] | -2.0 [-6.1,+2.5] | +0.6 [-1.2,+2.8] | -0.9 [-4.5,+3.2] | +0.6 [-2.4,+3.9] | +0.0 [-3.7,+3.9] | +0.6 [-3.4,+4.6] | -0.4 [-2.4,+1.9] | -1.4 [-3.6,+0.0] (auto:352) |
| `struct-U` vs `struct` | 504 | -2.0 [-6.6,+2.8] | +0.1 [-0.0,+0.2] | +0.6 [-1.4,+2.7] | +0.1 [-0.0,+0.1] | **+0.2** [+0.0,+0.3] | +3.0 [-0.2,+6.6] | +0.0 [-2.3,+2.2] | +0.6 [-2.3,+3.3] | +2.2 [-0.7,+5.3] | +0.2 [-3.3,+3.5] | -0.8 [-5.5,+4.0] | +1.8 [-0.5,+3.9] | +0.4 [+0.0,+1.0] (auto:504) |
| `struct-F` vs `struct` | 146 | +0.0 [-9.7,+10.3] | **+0.1** [+0.0,+0.3] | +4.8 [-0.8,+13.4] | **+0.2** [+0.1,+0.4] | +0.2 [-0.0,+0.4] | -0.7 [-4.3,+3.8] | +0.0 [-5.1,+5.8] | -2.1 [-7.0,+2.3] | +0.0 [-6.1,+6.2] | -2.1 [-11.0,+4.7] | +0.7 [-8.6,+8.0] | **+3.5** [+0.1,+7.3] | -0.7 [-2.2,+0.0] (auto:146) |
| `struct-placebo` vs `struct` | 886 | -0.1 [-3.2,+2.9] | +0.1 [-0.0,+0.1] | -0.1 [-1.3,+1.1] | **+0.2** [+0.1,+0.3] | +0.0 [-0.0,+0.1] | -0.5 [-2.0,+1.1] | -0.6 [-1.8,+0.8] | -0.9 [-2.6,+0.7] | +0.1 [-1.5,+1.7] | +0.0 [-2.0,+1.9] | -1.0 [-3.9,+2.1] | +1.4 [-0.2,+3.1] |  |

Base levels (rates in %, counts per run):

| base | passed | questions to customer | re-asked ids | repeated lookups | customer msgs after cut | wrong details | unrequested write | silent (cand.) | customer caught | transfer | no write | B tokens (k) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `note` (paired with `note-U`) | 65.9 | 1.5 | 17.5 | 1.3 | 2.2 | 16.0 | 3.2 | 8.8 | 6.5 | 7.5 | 16.8 | 52.0 |
| `note` (paired with `note-F`) | 68.9 | 1.5 | 39.9 | 1.0 | 2.2 | 14.7 | 2.2 | 9.9 | 5.1 | 7.0 | 16.8 | 45.5 |
| `note` (paired with `note-placebo`) | 67.3 | 1.5 | 14.4 | 1.2 | 2.1 | 14.4 | 2.9 | 6.8 | 7.1 | 7.8 | 16.2 | 50.1 |
| `note` (paired with `note+U`) | 69.6 | 1.4 | 11.9 | 1.3 | 2.0 | 15.3 | 2.3 | 9.4 | 4.5 | 7.7 | 13.9 | 48.1 |
| `struct` (paired with `struct-U`) | 62.7 | 1.5 | 14.1 | 0.9 | 2.2 | 16.3 | 6.3 | 9.3 | 9.3 | 8.7 | 15.3 | 50.8 |
| `struct` (paired with `struct-F`) | 61.0 | 1.5 | 19.9 | 0.9 | 2.1 | 14.4 | 7.5 | 12.3 | 6.8 | 6.8 | 19.9 | 45.6 |
| `struct` (paired with `struct-placebo`) | 67.4 | 1.4 | 14.4 | 1.0 | 2.1 | 16.1 | 4.5 | 9.8 | 6.9 | 10.0 | 13.1 | 46.3 |

Pass -> fail flips (base passed, ablated failed) and what the failed run looks like:

| ablation | flips | rescues (fail -> pass) | failure cause of flipped runs |
|---|---|---|---|
| `note-U` | 94 | 63 | no_write_made 41, right_action_wrong_details 29, B_transferred_to_human 11, wrong_or_unrequested_write 4 |
| `note-F` | 43 | 35 | no_write_made 24, right_action_wrong_details 12, B_transferred_to_human 3, sim_stopped_after_confirm 1 |
| `note-placebo` | 74 | 66 | no_write_made 39, right_action_wrong_details 15, B_transferred_to_human 6, customer_asked_transfer 3 |
| `note+U` | 35 | 34 | no_write_made 16, B_transferred_to_human 7, right_action_wrong_details 6, wrong_or_unrequested_write 3 |
| `struct-U` | 74 | 64 | no_write_made 33, right_action_wrong_details 23, B_transferred_to_human 7, customer_asked_transfer 5 |
| `struct-F` | 21 | 21 | no_write_made 16, right_action_wrong_details 2, wrong_or_unrequested_write 1, customer_asked_transfer 1 |
| `struct-placebo` | 95 | 94 | no_write_made 50, right_action_wrong_details 13, missing_some_writes 8, wrong_or_unrequested_write 7 |

## Section removal (sample cross)

| ablation | n | passed | questions to customer | re-asked ids | repeated lookups | customer msgs after cut | wrong details | unrequested write | silent (cand.) | customer caught | transfer | no write | B tokens (k) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `struct-C` vs `struct` | 1255 | -2.7 [-5.9,+0.2] | **+0.2** [+0.1,+0.3] | **+1.3** [+0.1,+2.5] | **+0.2** [+0.1,+0.2] | **+0.4** [+0.2,+0.6] | +1.4 [-0.7,+3.4] | -0.2 [-1.7,+1.4] | -0.7 [-3.3,+1.8] | **+1.8** [+0.1,+3.8] | -0.2 [-1.9,+1.6] | -1.0 [-3.2,+1.0] | **+4.3** [+2.0,+6.7] |
| `struct-T` vs `struct` | 1133 | -0.6 [-3.8,+2.4] | **+0.1** [+0.0,+0.2] | -0.2 [-1.1,+0.9] | **+1.2** [+1.1,+1.3] | +0.2 [-0.0,+0.4] | +0.1 [-2.2,+2.4] | +0.4 [-1.1,+1.8] | -1.3 [-4.3,+1.3] | +1.4 [-0.6,+3.5] | -0.4 [-2.8,+2.1] | -0.1 [-1.9,+1.5] | **+10.9** [+8.5,+13.4] |
| `struct-P` vs `struct` | 609 | -0.2 [-3.7,+3.4] | +0.1 [-0.0,+0.2] | -0.2 [-1.3,+1.0] | +0.0 [-0.0,+0.1] | +0.2 [-0.1,+0.4] | +0.0 [-2.5,+2.5] | +0.7 [-1.0,+2.2] | +0.0 [-2.8,+3.1] | +0.3 [-2.7,+3.0] | +0.7 [-2.4,+3.7] | -0.3 [-3.1,+2.4] | +1.7 [-0.5,+4.0] |

Base levels (rates in %, counts per run):

| base | passed | questions to customer | re-asked ids | repeated lookups | customer msgs after cut | wrong details | unrequested write | silent (cand.) | customer caught | transfer | no write | B tokens (k) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `struct` (paired with `struct-C`) | 63.6 | 1.6 | 10.4 | 0.8 | 4.8 | 28.0 | 5.3 | 19.1 | 9.5 | 13.7 | 11.0 | 71.5 |
| `struct` (paired with `struct-T`) | 65.6 | 1.5 | 10.5 | 0.8 | 4.7 | 28.3 | 4.9 | 19.4 | 9.4 | 13.6 | 10.3 | 69.5 |
| `struct` (paired with `struct-P`) | 73.6 | 1.4 | 11.0 | 0.7 | 4.1 | 26.8 | 4.3 | 18.7 | 8.5 | 13.6 | 6.9 | 60.1 |

Pass -> fail flips (base passed, ablated failed) and what the failed run looks like:

| ablation | flips | rescues (fail -> pass) | failure cause of flipped runs |
|---|---|---|---|
| `struct-C` | 183 | 149 | no_write_made 58, right_action_wrong_details 39, missing_some_writes 26, B_transferred_to_human 26 |
| `struct-T` | 149 | 142 | no_write_made 40, B_transferred_to_human 36, right_action_wrong_details 27, missing_some_writes 19 |
| `struct-P` | 60 | 59 | no_write_made 19, B_transferred_to_human 18, right_action_wrong_details 7, other_check_failed 5 |

## Handoff type vs full (sample cross)

| ablation | n | passed | questions to customer | re-asked ids | repeated lookups | customer msgs after cut | wrong details | unrequested write | silent (cand.) | customer caught | transfer | no write | B tokens (k) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `none` vs `full` | 100 | **-18.0** [-27.7,-8.2] | **+1.1** [+0.6,+1.6] | +6.0 [+0.0,+14.0] | **+3.2** [+2.8,+3.7] | **+1.0** [+0.0,+2.1] | -5.0 [-12.1,+2.1] | +1.0 [-3.9,+6.3] | -8.0 [-16.3,+0.0] | -1.0 [-9.9,+8.2] | -1.0 [-7.5,+6.2] | **+14.0** [+5.4,+22.6] | **+19.5** [+9.5,+29.7] |
| `dialogue` vs `full` | 100 | -1.0 [-10.4,+8.7] | +0.1 [-0.3,+0.4] | +0.0 [-2.9,+2.9] | **+2.8** [+2.5,+3.3] | +0.2 [-0.5,+0.9] | +0.0 [-4.7,+5.0] | -1.0 [-4.5,+2.1] | +3.0 [-6.2,+12.0] | -3.0 [-11.3,+5.1] | +3.0 [-3.1,+9.4] | +2.0 [-4.1,+8.2] | **+16.3** [+9.7,+23.4] |
| `transcript` vs `full` | 100 | -6.0 [-16.2,+4.0] | +0.1 [-0.3,+0.4] | -2.0 [-5.2,+0.0] | **+0.2** [+0.0,+0.3] | -0.2 [-1.0,+0.5] | -1.0 [-7.5,+5.2] | -2.0 [-5.1,+0.0] | +2.0 [-6.6,+11.3] | -5.0 [-15.4,+5.0] | +0.0 [-6.5,+7.6] | +6.0 [-2.1,+14.3] | -1.2 [-7.5,+4.8] |
| `note` vs `full` | 1259 | +0.3 [-2.2,+3.0] | **+0.1** [+0.0,+0.2] | **+1.4** [+0.3,+2.5] | **+1.1** [+1.0,+1.3] | -0.0 [-0.2,+0.2] | +0.2 [-2.0,+2.6] | **-2.8** [-4.5,-1.0] | +0.2 [-2.2,+2.7] | -0.2 [-2.5,+2.0] | -0.5 [-2.8,+1.9] | +0.7 [-1.2,+2.6] | **+6.6** [+4.1,+9.4] |
| `struct` vs `full` | 1258 | -1.2 [-3.9,+1.7] | +0.0 [-0.1,+0.1] | +1.0 [-0.4,+2.3] | **+0.8** [+0.6,+0.9] | -0.1 [-0.3,+0.1] | +1.2 [-1.2,+3.5] | -1.6 [-3.3,+0.2] | +1.9 [-0.7,+4.6] | -0.7 [-3.1,+1.5] | +0.1 [-2.1,+2.2] | +0.9 [-1.3,+3.2] | +1.7 [-1.1,+4.6] |

Base levels (rates in %, counts per run):

| base | passed | questions to customer | re-asked ids | repeated lookups | customer msgs after cut | wrong details | unrequested write | silent (cand.) | customer caught | transfer | no write | B tokens (k) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `full` (paired with `none`) | 78.0 | 2.4 | 11.0 | 0.0 | 5.8 | 37.0 | 2.0 | 20.0 | 18.0 | 7.0 | 6.0 | 71.0 |
| `full` (paired with `dialogue`) | 78.0 | 2.4 | 11.0 | 0.0 | 5.8 | 37.0 | 2.0 | 20.0 | 18.0 | 7.0 | 6.0 | 71.0 |
| `full` (paired with `transcript`) | 78.0 | 2.4 | 11.0 | 0.0 | 5.8 | 37.0 | 2.0 | 20.0 | 18.0 | 7.0 | 6.0 | 71.0 |
| `full` (paired with `note`) | 64.8 | 1.5 | 9.5 | 0.0 | 4.9 | 27.0 | 6.9 | 17.3 | 10.2 | 13.6 | 10.2 | 69.8 |
| `full` (paired with `struct`) | 64.7 | 1.5 | 9.5 | 0.0 | 4.9 | 26.8 | 6.9 | 17.3 | 10.1 | 13.6 | 10.3 | 69.7 |

Pass -> fail flips (base passed, ablated failed) and what the failed run looks like:

| ablation | flips | rescues (fail -> pass) | failure cause of flipped runs |
|---|---|---|---|
| `none` | 29 | 11 | no_write_made 16, right_action_wrong_details 3, wrong_or_unrequested_write 3, run_error_or_limit 3 |
| `dialogue` | 14 | 13 | no_write_made 5, B_transferred_to_human 4, right_action_wrong_details 3, customer_asked_transfer 1 |
| `transcript` | 16 | 10 | no_write_made 8, B_transferred_to_human 3, right_action_wrong_details 3, missing_some_writes 1 |
| `note` | 149 | 153 | no_write_made 54, B_transferred_to_human 35, right_action_wrong_details 24, missing_some_writes 15 |
| `struct` | 165 | 150 | no_write_made 64, right_action_wrong_details 29, B_transferred_to_human 28, customer_asked_transfer 12 |

## How to read

- Recovery columns (questions, re-asked ids, repeated lookups, customer messages) show B *working to get the information back*: higher = B noticed the gap and asked or looked it up again.
- Loss columns (wrong details, unrequested, silent, caught, transfer, no write) show information that was *not* recovered.
- Prediction of the U thesis: removing a U fact raises loss columns (especially `wrong on removed fact` and `silent`) more than removing an F fact or a placebo sentence; removing an F fact mostly raises repeated lookups and tokens without hurting success. U-removal = placebo on every loss column falsifies it.
- `silent (cand.)` and `wrong on removed fact` (auto) are automatic; annotation jobs F and A confirm them.
