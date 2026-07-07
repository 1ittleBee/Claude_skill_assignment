---
name: user-story-generator
description: Decomposes a PRD Markdown into epics, user stories in the standard 'As a / I want / So that' format, and testable acceptance criteria. Use when the prd-generator has produced a PRD and the team needs a structured backlog ready for estimation and prioritization.
allowedTools: Read, Write, Bash
---

# User Story Generator

Reads the PRD Markdown produced by `prd-generator` and emits a JSON backlog of epics + user stories + acceptance criteria. Story format and the canonical example live in `story_template.md` (loaded only when this skill is invoked - progressive disclosure).

## Step-by-step

1. **Read the PRD Markdown** to confirm the sections produced by `prd-generator` are present (Goals, Scope, Functional Requirements, Non-Functional Requirements, Constraints).
2. **Read `story_template.md`** to load the canonical story format the LLM must follow. This file is the source of truth for the JSON schema.
3. **Install dependencies** by running `pip install -r requirements.txt` from this skill's folder.
4. **Run the helper** with `python story_generator.py --input <path-to-prd.md> --output <path-to-backlog.json>`. The helper extracts the functional requirements, groups them into epics, generates user stories for each, and writes a validated JSON backlog.
5. **Read the output JSON** to confirm it contains `epics` and `user_stories` arrays, each story follows the template, and acceptance criteria are concrete (not vague).
6. **Hand the backlog path** to the next stage (`backlog-estimator`).

## Output Schema

```json
{
  "epics": [
    {"epic_id": "EPIC-001", "name": "string", "description": "string"}
  ],
  "user_stories": [
    {
      "story_id": "US-001",
      "epic_id": "EPIC-001",
      "title": "short title",
      "story": "As a <role> I want <capability> so that <benefit>.",
      "acceptance_criteria": ["Given ... When ... Then ..."],
      "priority_hint": "Critical | High | Medium | Low"
    }
  ]
}
```

## Concrete Example

```
pip install -r requirements.txt
python story_generator.py \
  --input artifacts/fashionhub/prd.md \
  --output artifacts/fashionhub/backlog.json
```

## Notes

- The helper accepts the same `LLM_PROVIDER` env var as upstream skills.
- If the LLM is unavailable, the helper applies a deterministic splitter
  that turns each functional requirement into one story grouped by simple
  keyword matching into epics (User, Catalog, Cart, Payment, Order, Admin).
  Useful for demos and offline tests.
- The `priority_hint` is the estimator's input - leave it as the helper
  decides. The estimator may override it.
