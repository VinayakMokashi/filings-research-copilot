# judge-agreement: doc-agent-v4-full--qwen3.8-27b-p2--vs--qwen-3.8-27b-p2-reasoning-high (dev)

94 questions, 95% bootstrap intervals (10,000 resamples), 2026-12-03 13:20 UTC

| Metric | Mean | 95% interval |
|---|---|---|
| agree | 0.936 | 0.883 to 0.979 |
| first_positive | 0.691 | 0.596 to 0.787 |
| second_positive | 0.649 | 0.553 to 0.745 |
| cohens_kappa | 0.856 | 0.731 to 0.953 |

## By question type

| Question type | Questions | agree | first_positive | second_positive |
|---|---|---|---|---|
| domain-relevant | 32 | 0.844 (0.72 to 0.97) | 0.625 (0.47 to 0.78) | 0.531 (0.34 to 0.69) |
| metrics-generated | 31 | 1.000 (1.00 to 1.00) | 0.935 (0.84 to 1.00) | 0.935 (0.84 to 1.00) |
| novel-generated | 31 | 0.968 (0.90 to 1.00) | 0.516 (0.35 to 0.68) | 0.484 (0.32 to 0.65) |

## System

```json
{
  "answers_run": "doc-agent-v4-full",
  "confusion": {
    "qwen3.8-27b-p2 correct, qwen-3.8-27b-p2-reasoning-high correct": 60,
    "qwen3.8-27b-p2 correct, qwen-3.8-27b-p2-reasoning-high incorrect": 5,
    "qwen3.8-27b-p2 incorrect, qwen-3.8-27b-p2-reasoning-high correct": 1,
    "qwen3.8-27b-p2 incorrect, qwen-3.8-27b-p2-reasoning-high incorrect": 28
  },
  "disagreements": [
    "financebench_id_00684",
    "financebench_id_00685",
    "financebench_id_00288",
    "financebench_id_00678",
    "financebench_id_00790",
    "financebench_id_01163"
  ],
  "errors": {
    "qwen-3.8-27b-p2-reasoning-high": 9,
    "qwen3.8-27b-p2": 0
  },
  "first": "qwen3.8-27b-p2",
  "left_out_without_a_model_call": 6,
  "positive_difference_mcnemar_p": 0.2188,
  "second": "qwen-3.8-27b-p2-reasoning-high",
  "suite": "correctness"
}
```
