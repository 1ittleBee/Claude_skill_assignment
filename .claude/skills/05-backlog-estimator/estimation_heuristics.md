# Estimation Heuristics

The rubric the estimator must follow. Both the LLM path and the offline
deterministic path apply these rules.

## Story Points (Fibonacci)

Use the Fibonacci sequence: 1, 2, 3, 5, 8, 13. No other values.

| Points | Meaning | Typical signal |
|---|---|---|
| 1 | Trivial | One-line change, single component, no edge cases. |
| 2 | Small | Single component, few edge cases, ~hours of work. |
| 3 | Medium-small | One component, some validation, ~half a day. |
| 5 | Medium | 1-2 components, multiple acceptance criteria, ~1-2 days. |
| 8 | Large | 2-3 components, integration touch-points, ~3-5 days. |
| 13 | Very large | Cross-cutting, multiple integrations, ~1-2 weeks. Split if possible. |

Default to **5** when uncertain. Round up rather than down.

## Complexity

| Complexity | Trigger |
|---|---|
| Low | Single component, no third-party integration, no security. |
| Medium | 1-2 components, some validation, well-understood domain. |
| High | 3+ components, third-party integration, security, payments, scale. |

## Priority

| Priority | Trigger |
|---|---|
| Critical | Blocks the MVP launch. Payments, auth, core data model. |
| High | Required for MVP. Customer-facing core flow. |
| Medium | Required for MVP but can ship after the core flow. |
| Low | Nice-to-have. Can wait for a later release. |

## Keyword Adjustments

When the story text or acceptance criteria mention any of these, bump
the estimated points by one Fibonacci step (e.g. 3 -> 5, 5 -> 8):

- `payment`, `stripe`, `paypal`, `card`
- `integration`, `ERP`, `FHIR`, `API`
- `security`, `encryption`, `auth`, `permission`
- `real-time`, `websocket`, `live`
- `video`, `streaming`, `recording`
- `compliance`, `HIPAA`, `GDPR`, `DPDP`, `COPPA`

## Output

Each user story in the backlog JSON gets these three fields added:

```json
{
  "story_points": 5,
  "priority": "High",
  "complexity": "Medium"
}
```

All other original fields are preserved unchanged.
