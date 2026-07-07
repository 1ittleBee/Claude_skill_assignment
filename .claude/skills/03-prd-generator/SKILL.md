---
name: prd-generator
description: Generates a complete Product Requirements Document (PRD) as Markdown from the structured requirements JSON produced by requirement-analyzer. Use when the upstream analyzer has produced a validated JSON and the team needs a formal PRD ready for engineering handoff.
allowedTools: Read, Write, Bash
---

# PRD Generator

Converts the analyzer's `analyzed.json` into a complete Markdown PRD with the standard sections: Vision, Stakeholders, Goals, Scope, Functional Requirements, Non-Functional Requirements, Constraints, Assumptions, Risks, and Success Metrics.

## Step-by-step

1. **Read the input JSON** to confirm it is the output of `requirement-analyzer`. The schema must match what `requirement-analyzer` produces (project metadata, goals, stakeholders, etc.).
2. **Install dependencies** by running `pip install -r requirements.txt` from this skill's folder.
3. **Run the helper** with `python prd_generator.py --input <path-to-analyzed.json> --output <path-to-prd.md>`. The helper calls the configured LLM provider, validates that all required sections are present, and writes a Markdown file.
4. **Read the output Markdown** to confirm it has all the standard sections. If a section is missing or empty, the helper exits non-zero - surface the error.
5. **Hand the PRD path** to the next stage (`user-story-generator`).

## Output Structure

The PRD Markdown must contain these top-level sections (in order):

```
# <Project Name> - Product Requirements Document
## 1. Document Information
## 2. Vision & Objective
## 3. Stakeholders
## 4. Goals & Success Metrics
## 5. Scope
## 6. Functional Requirements
## 7. Non-Functional Requirements
## 8. Constraints
## 9. Assumptions
## 10. Risks
## 11. Open Questions
```

## Concrete Example

```
pip install -r requirements.txt
python prd_generator.py \
  --input artifacts/fashionhub/analyzed.json \
  --output artifacts/fashionhub/prd.md
```

## Notes

- The helper accepts the same `LLM_PROVIDER` env var as `requirement-analyzer` (`anthropic` or `openai`).
- If the LLM is unavailable, the helper falls back to a deterministic Markdown renderer that maps the JSON fields directly to sections. This is enough for demos and offline testing.
- Do not edit the PRD structure - downstream skills (story generator) parse it expecting these section headers.
