# Story Format Template

The canonical structure for every user story produced by this skill. The
LLM and the offline renderer both conform to this. Do not deviate - the
downstream estimator and the Google Sheet tracker both rely on these
fields being present and shaped this way.

## Epic

```json
{
  "epic_id": "EPIC-001",
  "name": "Short, human-friendly name (3-6 words)",
  "description": "One-sentence description of the feature area"
}
```

- `epic_id` is a zero-padded sequence: `EPIC-001`, `EPIC-002`, ...
- `name` is a noun phrase, not a verb. Example: "User Management", not "Manage Users".

## User Story

```json
{
  "story_id": "US-001",
  "epic_id": "EPIC-001",
  "title": "Short action phrase (3-6 words)",
  "story": "As a <role>, I want <capability>, so that <benefit>.",
  "acceptance_criteria": [
    "Given <precondition>, when <action>, then <expected result>."
  ],
  "priority_hint": "Critical | High | Medium | Low"
}
```

- `story_id` is a zero-padded sequence: `US-001`, `US-002`, ...
- `story` follows the canonical "As a / I want / So that" structure. No
  exceptions. Roles must be concrete (e.g. "registered customer"), not
  generic ("user").
- `acceptance_criteria` is a list of 2-5 testable conditions. Use
  Given/When/Then. Avoid vague qualifiers ("should work well",
  "fast enough") - state the threshold (e.g. "loads in under 2
  seconds").
- `priority_hint` is the writer's guess. The estimator may override.

## Example Story

```json
{
  "story_id": "US-001",
  "epic_id": "EPIC-001",
  "title": "User Registration",
  "story": "As a new customer, I want to register with my email and password, so that I can create an account and start shopping.",
  "acceptance_criteria": [
    "Given I am on the registration page, when I submit a unique email and a password with 8+ characters including 1 number, then my account is created and a confirmation email is sent.",
    "Given I try to register with an email that already exists, when I submit, then I see an error 'Email already registered' and no account is created.",
    "Given my account is created, when I click the link in the confirmation email, then my email is verified and I am redirected to the login page."
  ],
  "priority_hint": "High"
}
```
