# Prompt Evaluation Report

- Evaluation date: 2026-09-25 07:24:44 UTC
- Model: openai/gpt-oss-120b
- Number of emails evaluated: 8
- Number of positive examples: 5
- Number of negative examples: 3

## Prompt comparison

| Version | Description | Accuracy | Precision | Recall | F1 |
| --- | --- | ---: | ---: | ---: | ---: |
| v1 | Baseline production prompt exactly as currently used by the live classifier. | 1.000 | 1.000 | 1.000 | 1.000 |
| v2 | Improved placement definition, positive/negative criteria, edge-case handling, and stricter JSON output requirements. | 1.000 | 1.000 | 1.000 | 1.000 |
| v3 | V2 with a few carefully selected, sanitized examples drawn from human-labeled database emails. | 1.000 | 1.000 | 1.000 | 1.000 |

## Notes

- This framework reads existing emails from the production database and never writes back to the `emails` table.
- Ground-truth labels come from a separate human-labeled JSONL file instead of the model output itself.
- Precision matters because false positives push non-placement emails into the downstream workflow.
- Recall matters because false negatives may cause missed placement opportunities.
