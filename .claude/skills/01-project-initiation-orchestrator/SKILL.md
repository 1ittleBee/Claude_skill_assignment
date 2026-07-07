---
name: project-initiation-orchestrator
description: Orchestrates the end-to-end Project Initiation Assistant pipeline. Reads raw meeting videos, meeting notes, requirement documents, or voice transcripts, then invokes requirement-analyzer, prd-generator, user-story-generator, backlog-estimator, and google-sheet-tracker in sequence to produce a complete PRD, epic list, user stories, acceptance criteria, effort estimates, and an auto-populated Google Sheet tracker. Use when the user provides raw requirements input - including a recorded discovery meeting video - and asks for a development-ready backlog, project tracker, or wants to kick off a new software project.
allowedTools: Read, Write, Edit, Bash, Glob, Grep
---

# Project Initiation Orchestrator

Drives the five-stage pipeline that turns raw client input - including 1-hour discovery meeting **videos** - into a development-ready backlog. Each stage is a sub-skill with its own `SKILL.md`; this orchestrator only routes between them and persists the chain of artifacts.

## Stage Flow

```
raw input (.txt / .md / .pdf / .docx / .mp4 / .mov / .avi)
        |
        v
[1] requirement-analyzer      -> analyzed.json
[2] prd-generator              -> prd.md
[3] user-story-generator       -> backlog.json (epics + stories + AC)
[4] backlog-estimator          -> backlog.json (with story points + priority)
[5] google-sheet-tracker       -> spreadsheet URL
```

## Step-by-step

1. Read the `samples/` folder to confirm available raw inputs, or accept a user-provided path. Supported input types: meeting notes (`.txt`, `.md`), client documents (`.pdf`, `.docx`), voice transcripts, **and discovery meeting videos (`.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`)**. All formats are handled uniformly by `requirement-analyzer` — for video, the helper transcribes locally with faster-whisper before extracting.
2. Create a working artifacts directory for this run (e.g. `artifacts/<project-slug>/`). Persist all intermediate files there.
3. **Invoke `requirement-analyzer`**: read its `SKILL.md`, follow its instructions, capture the `analyzed.json` it produces. For video, use the transcript path (not the video path) when invoking downstream skills.
4. **Invoke `prd-generator`**: hand it the analyzer's JSON, capture `prd.md`.
5. **Invoke `user-story-generator`**: hand it the PRD, capture `backlog.json` (epics + user stories + acceptance criteria).
6. **Invoke `backlog-estimator`**: hand it the story backlog, capture the enriched `backlog.json` (now with story points, priority, complexity).
7. **Invoke `google-sheet-tracker`**: hand it the enriched backlog plus project metadata, capture the shareable spreadsheet URL.
8. Report the final URL to the user along with a short summary of what was generated.

## Concrete Examples

Input: `samples/meeting_notes.txt` (FashionHub discovery meeting, text)
Output artifacts in `artifacts/fashionhub/`:
- `analyzed.json`, `prd.md`, `backlog.json`
- Google Sheet URL containing four tabs: Project Overview, Epics, User Stories, Risks

Input: `/path/to/discovery-meeting.mp4` (any 1-hour video)
Output: same as above; the helper also writes `discovery-meeting.transcript.txt` next to the video for reuse.

## Notes

- Each sub-skill is self-contained: its own folder, its own `SKILL.md`, its own helper scripts and `requirements.txt`. Read each sub-skill's `SKILL.md` only when that stage is reached (progressive disclosure).
- If a stage fails, stop the chain and surface the error. Do not silently skip stages.
- Do not invent data. If the raw input is too thin to populate a field, leave it as an empty list or `null` and continue.
