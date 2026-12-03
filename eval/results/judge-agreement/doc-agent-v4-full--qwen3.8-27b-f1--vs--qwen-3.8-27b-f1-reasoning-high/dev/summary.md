# judge-agreement: doc-agent-v4-full--qwen3.8-27b-f1--vs--qwen-3.8-27b-f1-reasoning-high (dev)

91 questions, 95% bootstrap intervals (10,000 resamples), 2026-12-03 13:20 UTC

| Metric | Mean | 95% interval |
|---|---|---|
| agree | 0.824 | 0.747 to 0.901 |
| first_positive | 0.648 | 0.549 to 0.747 |
| second_positive | 0.538 | 0.440 to 0.637 |
| cohens_kappa | 0.640 | 0.476 to 0.790 |

## By question type

| Question type | Questions | agree | first_positive | second_positive |
|---|---|---|---|---|
| domain-relevant | 32 | 0.812 (0.69 to 0.94) | 0.406 (0.25 to 0.56) | 0.219 (0.09 to 0.38) |
| metrics-generated | 30 | 0.967 (0.90 to 1.00) | 0.900 (0.80 to 1.00) | 0.933 (0.83 to 1.00) |
| novel-generated | 29 | 0.690 (0.52 to 0.86) | 0.655 (0.48 to 0.83) | 0.483 (0.31 to 0.66) |

## System

```json
{
  "answers_run": "doc-agent-v4-full",
  "confusion": {
    "qwen3.8-27b-f1 False, qwen-3.8-27b-f1-reasoning-high False": 29,
    "qwen3.8-27b-f1 False, qwen-3.8-27b-f1-reasoning-high True": 3,
    "qwen3.8-27b-f1 True, qwen-3.8-27b-f1-reasoning-high False": 13,
    "qwen3.8-27b-f1 True, qwen-3.8-27b-f1-reasoning-high True": 46
  },
  "disagreements": [
    "financebench_id_01226",
    "financebench_id_00807",
    "financebench_id_01858",
    "financebench_id_00799",
    "financebench_id_01936",
    "financebench_id_01928",
    "financebench_id_01981",
    "financebench_id_00288",
    "financebench_id_01902",
    "financebench_id_04854",
    "financebench_id_00651",
    "financebench_id_01490",
    "financebench_id_00206",
    "financebench_id_01254",
    "financebench_id_01912",
    "financebench_id_00215"
  ],
  "errors": {
    "qwen-3.8-27b-f1-reasoning-high": 31,
    "qwen3.8-27b-f1": 0
  },
  "first": "qwen3.8-27b-f1",
  "left_out_without_a_model_call": 3,
  "positive_difference_mcnemar_p": 0.0213,
  "second": "qwen-3.8-27b-f1-reasoning-high",
  "suite": "faithfulness"
}
```
