# OUTPUT_SCHEMA.md

Each analyzed issue should return:

```json
{
  "issue_id": "SC-1007",
  "human_intervention_needed": "needed",
  "reason": "Critical component shortage is projected to stop production within 24 hours.",
  "severity": "critical",
  "confidence": 0.94,
  "recommended_next_action": "Escalate to supply planner and procurement lead immediately."
}
```

Field rules:

- `issue_id`: string copied from input
- `human_intervention_needed`: `needed` or `not_needed`
- `reason`: short evidence-based explanation
- `severity`: `critical`, `high`, `medium`, or `low`
- `confidence`: float from `0.0` to `1.0`
- `recommended_next_action`: short operational next step
