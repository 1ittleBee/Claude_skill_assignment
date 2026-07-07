# Project Initiation Assistant

A six-skill pipeline that turns raw discovery meeting input into a development-ready backlog.

## Pipeline

```
raw input (.txt / .md / .pdf / .docx / .mp4 / .mov)
        |
        v
[1] project-initiation-orchestrator  (entry point)
[2] requirement-analyzer             -> analyzed.json
[3] prd-generator                    -> prd.md
[4] user-story-generator             -> backlog.json
[5] backlog-estimator                -> backlog-estimated.json
[6] google-sheet-tracker             -> shareable Sheet URL
```

## Skills

Each skill lives in its own folder under `.claude/skills/` and is self-contained:

| # | Skill | Purpose |
|---|---|---|
| 1 | project-initiation-orchestrator | Routes between the other five skills |
| 2 | requirement-analyzer | Extracts structured requirements from text / PDF / DOCX / video |
| 3 | prd-generator | Builds a complete Product Requirements Document |
| 4 | user-story-generator | Decomposes the PRD into epics + user stories + acceptance criteria |
| 5 | backlog-estimator | Assigns story points, priority, and complexity |
| 6 | google-sheet-tracker | Auto-populates a Google Sheets project tracker |

See each folder's `SKILL.md` for details.

## Requirements

- Python 3.10+
- pip

Install all skill dependencies in one shot:

```bash
pip install -r .claude/skills/02-requirement-analyzer/requirements.txt \
            -r .claude/skills/03-prd-generator/requirements.txt \
            -r .claude/skills/04-user-story-generator/requirements.txt \
            -r .claude/skills/05-backlog-estimator/requirements.txt \
            -r .claude/skills/06-google-sheet-tracker/requirements.txt
```

## Environment

Set your LLM provider and key before running:

```bash
# Windows (PowerShell)
$env:LLM_PROVIDER = "anthropic"     # or "openai"
$env:ANTHROPIC_API_KEY = "sk-ant-..." 
# $env:OPENAI_API_KEY = "sk-..."     # if using OpenAI
```

If no key is set, each helper falls back to a deterministic demo extractor so the pipeline still runs offline.

For video inputs, faster-whisper downloads its model to `~/.cache/huggingface/` on first use (~150 MB for `base`).

## Quick Start

1. Drop a discovery meeting file (notes, PDF, or video) anywhere
2. Open this folder in Claude Code / Puku CLI
3. Invoke the orchestrator skill and point it at your input file
4. Follow the chain through all six skills
5. Get a shareable Google Sheet URL at the end

## Input Formats Supported

- `.txt`, `.md` (meeting notes)
- `.pdf` (client documents)
- `.docx`, `.doc`
- `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm` (discovery meeting videos — auto-transcribed with faster-whisper)

## Output Artifacts

Each run produces:
- `analyzed.json` — structured requirements
- `prd.md` — full PRD
- `backlog.json` — epics + user stories + AC + estimates
- Google Sheet URL — shareable project tracker

## License

Internal use.