# judge-agreement: doc-agent-v4-full--qwen3.8-27b-p2--vs--qwen-3.8-27b-p2 (dev)

94 questions, 95% bootstrap intervals (10,000 resamples), 2026-12-03 13:20 UTC

| Metric | Mean | 95% interval |
|---|---|---|
| agree | 0.989 | 0.968 to 1.000 |
| first_positive | 0.691 | 0.596 to 0.787 |
| second_positive | 0.681 | 0.585 to 0.777 |
| cohens_kappa | 0.975 | 0.915 to 1.000 |

## By question type

| Question type | Questions | agree | first_positive | second_positive |
|---|---|---|---|---|
| domain-relevant | 32 | 0.969 (0.91 to 1.00) | 0.625 (0.47 to 0.78) | 0.594 (0.41 to 0.75) |
| metrics-generated | 31 | 1.000 (1.00 to 1.00) | 0.935 (0.84 to 1.00) | 0.935 (0.84 to 1.00) |
| novel-generated | 31 | 1.000 (1.00 to 1.00) | 0.516 (0.35 to 0.68) | 0.516 (0.35 to 0.68) |

## System

```json
{
  "answers_run": "doc-agent-v4-full",
  "confusion": {
    "qwen3.8-27b-p2 correct, qwen-3.8-27b-p2 correct": 64,
    "qwen3.8-27b-p2 correct, qwen-3.8-27b-p2 incorrect": 1,
    "qwen3.8-27b-p2 incorrect, qwen-3.8-27b-p2 incorrect": 29
  },
  "disagreements": [
    "financebench_id_00684"
  ],
  "errors": {
    "qwen-3.8-27b-p2": 0,
    "qwen3.8-27b-p2": 0
  },
  "first": "qwen3.8-27b-p2",
  "left_out_without_a_model_call": 6,
  "positive_difference_mcnemar_p": 1.0,
  "second": "qwen-3.8-27b-p2",
  "suite": "correctness"
}
```
