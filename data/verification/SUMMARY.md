# Verification summary

- full conversations: **1112**, truncated prefixes: **3225**, primary (clean + source reward 1): **1236**, usable (clean, any source outcome): **2703** (of which the task still needs a DB write: **1915**)

| domain/run | pass | warn | fail | mean reward |
|---|---|---|---|---|
| airline/glm-4.7-flash__user-gpt-oss-120b | 30 | 20 | 0 | 0.56 |
| airline/gpt-oss-20b__user-gpt-oss-120b | 24 | 26 | 0 | 0.48 |
| airline/qwen3.5-122b-a10b__user-gpt-oss-120b | 37 | 11 | 2 | 0.62 |
| airline/qwen3.6-27b__user-gpt-oss-120b | 42 | 8 | 0 | 0.7 |
| retail/glm-4.7-flash__user-gpt-oss-120b | 32 | 81 | 1 | 0.228 |
| retail/gpt-oss-20b__user-gpt-oss-120b | 24 | 89 | 1 | 0.149 |
| retail/qwen3.5-122b-a10b__user-gpt-oss-120b | 42 | 70 | 2 | 0.263 |
| retail/qwen3.6-27b__user-gpt-oss-120b | 57 | 55 | 2 | 0.386 |
| telecom/glm-4.7-flash__user-gpt-oss-120b | 82 | 30 | 2 | 0.772 |
| telecom/gpt-oss-20b__user-gpt-oss-120b | 10 | 75 | 29 | 0.237 |
| telecom/qwen3.5-122b-a10b__user-gpt-oss-120b | 72 | 38 | 4 | 0.658 |
| telecom/qwen3.6-27b__user-gpt-oss-120b | 89 | 20 | 5 | 0.728 |

| cut policy | pass | warn | fail |
|---|---|---|---|
| early | 659 | 432 | 0 |
| mid | 603 | 427 | 0 |
| pre_commit | 643 | 461 | 0 |

Agent tool-calling health (totals over all conversations of a run):

| domain/run | calls | unknown tool | text leaks | env errors | loops | empty turns |
|---|---|---|---|---|---|---|
| airline/glm-4.7-flash__user-gpt-oss-120b | 282 | 0 | 0 | 5 | 0 | 0 |
| airline/gpt-oss-20b__user-gpt-oss-120b | 144 | 0 | 0 | 12 | 2 | 0 |
| airline/qwen3.5-122b-a10b__user-gpt-oss-120b | 336 | 0 | 0 | 2 | 0 | 0 |
| airline/qwen3.6-27b__user-gpt-oss-120b | 276 | 0 | 0 | 3 | 0 | 0 |
| retail/glm-4.7-flash__user-gpt-oss-120b | 725 | 0 | 0 | 22 | 0 | 0 |
| retail/gpt-oss-20b__user-gpt-oss-120b | 468 | 7 | 0 | 89 | 0 | 0 |
| retail/qwen3.5-122b-a10b__user-gpt-oss-120b | 650 | 0 | 0 | 24 | 0 | 0 |
| retail/qwen3.6-27b__user-gpt-oss-120b | 694 | 0 | 0 | 16 | 0 | 0 |
| telecom/glm-4.7-flash__user-gpt-oss-120b | 719 | 0 | 0 | 2 | 2 | 0 |
| telecom/gpt-oss-20b__user-gpt-oss-120b | 1088 | 624 | 0 | 633 | 19 | 0 |
| telecom/qwen3.5-122b-a10b__user-gpt-oss-120b | 608 | 0 | 0 | 1 | 0 | 0 |
| telecom/qwen3.6-27b__user-gpt-oss-120b | 536 | 0 | 0 | 0 | 0 | 0 |

Non-passing checks: `T6_work_left:warn` ×1058, `T7_prefix_tools:warn` ×482, `F7_commit:warn` ×374, `F5_tool_errors:warn` ×277, `F8_tool_health:warn` ×220, `F2_termination:fail` ×48, `F6_user_sim:warn` ×8
