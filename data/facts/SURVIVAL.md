# Fact survival in written handoffs (string level only: facts with a concrete value)

Share of facts present in the handoff (n). Population: usable cuts; facts revealed by the customer before the cut
or established by A's tools. String level covers only facts with concrete values (ids, amounts, dates, codes).

## all usable cuts

| writer | cond | F-id | F-db | U | U constraint/preference |
|---|---|---|---|---|---|
| glm-4.7-flash | note |  90.7% (568) |  94.8% (193) |  93.4% (663) |  85.2% (162) |
| glm-4.7-flash | struct |  88.2% (568) |  94.3% (193) |  96.7% (663) |  92.0% (162) |
| gpt-oss-20b | note |  63.1% (339) |  90.0% (150) |  92.1% (316) |  85.5% (110) |
| gpt-oss-20b | struct |  77.3% (339) |  91.3% (150) |  90.2% (316) |  81.8% (110) |
| qwen3.5-122b-a10b | note |  79.7% (597) |  94.5% (199) |  94.0% (620) |  86.0% (143) |
| qwen3.5-122b-a10b | struct |  98.5% (597) |  99.5% (199) |  96.6% (620) |  93.0% (143) |
| qwen3.6-27b | note |  68.3% (602) |  84.3% (204) |  93.7% (665) |  83.4% (169) |
| qwen3.6-27b | struct |  95.3% (602) |  96.6% (204) |  95.6% (665) |  87.0% (169) |

| fact type | note | struct |
|---|---|---|
| identity |  80.4% (2790) |  92.6% (2790) |
| request |  95.8% (1301) |  97.3% (1301) |
| constraint |  88.9% (461) |  93.3% (461) |
| preference |  69.9% (123) |  72.4% (123) |
| claim |  96.4% (360) |  97.5% (360) |
| situation |  96.3% (81) | 100.0% (81) |

## main set

| writer | cond | F-id | F-db | U | U constraint/preference |
|---|---|---|---|---|---|
| glm-4.7-flash | note |  91.0% (111) | 100.0% (16) |  96.4% (192) |  89.7% (39) |
| glm-4.7-flash | struct |  91.9% (111) |  87.5% (16) |  98.4% (192) |  92.3% (39) |
| gpt-oss-20b | note |  64.7% (17) | 100.0% (27) |  97.6% (42) |  93.3% (15) |
| gpt-oss-20b | struct |  82.4% (17) | 100.0% (27) |  95.2% (42) |  86.7% (15) |
| qwen3.5-122b-a10b | note |  71.8% (110) | 100.0% (27) |  91.0% (144) |  83.9% (31) |
| qwen3.5-122b-a10b | struct |  97.3% (110) | 100.0% (27) |  95.8% (144) |  96.8% (31) |
| qwen3.6-27b | note |  61.7% (201) |  94.1% (51) |  95.0% (260) |  88.8% (89) |
| qwen3.6-27b | struct |  93.0% (201) |  98.0% (51) |  96.9% (260) |  91.0% (89) |

| fact type | note | struct |
|---|---|---|
| identity |  77.4% (557) |  94.3% (557) |
| request |  95.8% (337) |  98.5% (337) |
| constraint |  89.9% (139) |  93.5% (139) |
| preference |  82.9% (35) |  85.7% (35) |
| claim |  99.2% (121) | 100.0% (121) |
| situation | 100.0% (9) | 100.0% (9) |

