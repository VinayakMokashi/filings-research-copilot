# judge-agreement: doc-agent-v4-full--qwen3.8-27b-f1--vs--qwen-3.8-27b-f1 (dev)

91 questions, 95% bootstrap intervals (10,000 resamples), 2026-12-03 13:20 UTC

| Metric | Mean | 95% interval |
|---|---|---|
| agree | 0.967 | 0.923 to 1.000 |
| first_positive | 0.648 | 0.549 to 0.747 |
| second_positive | 0.637 | 0.538 to 0.736 |
| cohens_kappa | 0.928 | 0.837 to 1.000 |

## By question type

| Question type | Questions | agree | first_positive | second_positive |
|---|---|---|---|---|
| domain-relevant | 32 | 0.969 (0.91 to 1.00) | 0.406 (0.25 to 0.56) | 0.375 (0.22 to 0.53) |
| metrics-generated | 30 | 1.000 (1.00 to 1.00) | 0.900 (0.80 to 1.00) | 0.900 (0.80 to 1.00) |
| novel-generated | 29 | 0.931 (0.83 to 1.00) | 0.655 (0.48 to 0.83) | 0.655 (0.48 to 0.83) |

## System

```json
{
  "answers_run": "doc-agent-v4-full",
  "confusion": {
    "qwen3.8-27b-f1 False, qwen-3.8-27b-f1 False": 31,
    "qwen3.8-27b-f1 False, qwen-3.8-27b-f1 True": 1,
    "qwen3.8-27b-f1 True, qwen-3.8-27b-f1 False": 2,
    "qwen3.8-27b-f1 True, qwen-3.8-27b-f1 True": 57
  },
  "disagreements": [
    "financebench_id_01226",
    "financebench_id_01858",
    "financebench_id_01912"
  ],
  "errors": {
    "qwen-3.8-27b-f1": 0,
    "qwen3.8-27b-f1": 0
  },
  "first": "qwen3.8-27b-f1",
  "left_out_without_a_model_call": 3,
  "positive_difference_mcnemar_p": 1.0,
  "second": "qwen-3.8-27b-f1",
  "suite": "faithfulness"
}
```
