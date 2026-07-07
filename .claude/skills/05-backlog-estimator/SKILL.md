---
name: backlog-estimator
description: Assigns Fibonacci story points (1, 2, 3, 5, 8, 13), priority (Critical, High, Medium, Low), and complexity (Low, Medium, High) to every user story in a backlog JSON. Use when the user-story-generator has produced a backlog and the team needs effort estimates and final prioritization for sprint planning.
allowedTools: Read, Write, Bash
---

# Backlog Estimator

Enriches the user-story backlog with three fields per story: `story_points`, `priority`, and `complexity`. The detailed estimation rubric lives in `estimation_heuristics.md` (progressive disclosure - the orchestrator only loads it when this skill runs).

## Step-by-step

1. **Read the input backlog JSON** to confirm it matches the schema produced by `user-story-generator` (epics + user_stories arrays).
2. **Read `estimation_heuristics.md`** to load the rubric the LLM must follow. The rubric defines when each Fibonacci value applies and how priority is assigned.
3. **Install dependencies** by running `pip install -r requirements.txt` from this skill's folder.
4. **Run the helper** with `python estimator.py --input <path-to-backlog.json> --output <path-to-backlog-estimated.json>`. The helper preserves the original schema and adds `story_points`, `priority`, and `complexity` to each user story.
5. **Read the output JSON** to confirm every story now has all three new fields and no field is null. If any are missing, the helper exits non-zero.
6. **Hand the enriched backlog path** to the next stage (`google-sheet-tracker`).

## Output Schema (per story, added fields)

```json
{
  "story_id": "US-001",
  "...": "all original fields preserved",
  "story_points": 5,
  "priority": "High",
  "complexity": "Medium"
}
```

## Concrete Example

```
pip install -r requirements.txt
python estimator.py \
  --input artifacts/fashionhub/backlog.json \
  --output artifacts/fashionhub/backlog-estimated.json
```

## Notes

- The helper accepts the same `LLM_PROVIDER` env var as upstream skills.
- If the LLM is unavailable, the helper applies a deterministic estimator
  that uses acceptance-criteria count and keyword complexity (payment,
  integration, security) to assign points. Less accurate but
  deterministic and reproducible.
- Do not change the original story fields. Only add `story_points`,
  `priority`, and `complexity`.
