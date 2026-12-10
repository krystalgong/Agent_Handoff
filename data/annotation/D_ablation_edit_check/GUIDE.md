# Job D: ablation edit check

Compare `original` and `edited` (one fact was meant to be removed: `target`).

| column | fill with |
|---|---|
| target_removed | 1 if the edited handoff no longer conveys the target fact in any form, else 0 |
| other_info_lost | 1 if anything else of substance was removed or changed, else 0 |

120 items, each labelled once. Fill `sheet.csv`.
