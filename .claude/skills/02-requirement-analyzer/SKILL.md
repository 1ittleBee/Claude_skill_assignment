---
name: requirement-analyzer
description: Extracts structured requirements (project metadata, goals, stakeholders, functional and non-functional requirements, constraints, assumptions, risks) from raw meeting videos, meeting notes, client documents, or voice transcripts. Use when the input is unstructured requirements material - including a recorded discovery meeting video - and downstream skills need clean JSON for PRD and story generation.
allowedTools: Read, Write, Bash
---

# Requirement Analyzer

Converts a free-form requirements source into a validated JSON file that the rest of the pipeline can consume. Accepts text, Markdown, PDF, DOCX, and **video / audio files** (transcribed locally with Whisper before extraction).

## Supported Input Formats

| Extension | How it's read |
|---|---|
| `.txt`, `.md` | Read directly as UTF-8 text. |
| `.pdf` | Extracted with PyPDF2. |
| `.docx`, `.doc` | Extracted with python-docx. |
| `.mp4`, `.mov`, `.avi`, `.mkv`, `.webm`, `.m4v`, `.flv`, `.wmv` | Audio track extracted and transcribed with local **faster-whisper**. Transcript is also saved next to the video (e.g. `meeting.mp4` -> `meeting.transcript.txt`) for reuse. |

## Step-by-step

1. **Read the input file** to confirm its type. The helper script auto-detects by extension - just pass the path through.
2. **Install dependencies** by running `pip install -r requirements.txt` from this skill's folder. The first time a video is processed, faster-whisper will also download the chosen model (~150MB for `base`, cached at `~/.cache/huggingface/`).
3. **Run the analyzer helper** with `python analyzer.py --input <path> --output <path-to-output.json>`. For video, optionally pass `--whisper-model small` to trade speed for accuracy. The helper transcribes video if needed, calls the configured LLM provider, validates the result with Pydantic, and writes a JSON file conforming to the schema below.
4. **Read the output JSON** to confirm it parsed cleanly. If the helper exited non-zero, surface the error to the orchestrator and stop.
5. **Hand the JSON path** to the next stage (`prd-generator`).

## Whisper Model Configuration

For video inputs the helper transcribes with `faster-whisper` (runs locally, no API cost). Configure via env vars or flags:

| Setting | Default | Options |
|---|---|---|
| `WHISPER_MODEL` / `--whisper-model` | `base` | `tiny`, `base`, `small`, `medium`, `large-v3` |
| `WHISPER_DEVICE` | `cpu` | `cpu` or `cuda` (if you have an NVIDIA GPU) |
| `WHISPER_COMPUTE` | `int8` | `int8`, `float16`, `float32` |

For a 1-hour discovery meeting on a typical laptop, `base` on CPU finishes in roughly 10-15 minutes. Use `small` or `medium` for better accuracy at the cost of speed.

## LLM Provider Configuration

The helper reads provider choice from the `LLM_PROVIDER` environment variable. Set `LLM_PROVIDER=anthropic` (default) or `LLM_PROVIDER=openai`, then provide the matching API key (`ANTHROPIC_API_KEY` or `OPENAI_API_KEY`). If no key is set, the helper falls back to a deterministic domain-aware demo extractor so the pipeline can still be exercised offline.

## Output Schema

```json
{
  "project_name": "string",
  "client": "string",
  "goals": ["string"],
  "stakeholders": ["string"],
  "functional_requirements": ["string"],
  "non_functional_requirements": ["string"],
  "constraints": ["string"],
  "assumptions": ["string"],
  "risks": ["string"],
  "_metadata": {
    "source_file": "string",
    "input_type": "text | pdf | docx | video",
    "input_chars": 0,
    "extracted_at": "ISO-8601 string",
    "skill": "requirement-analyzer",
    "version": "1.1"
  }
}
```

For video inputs `_metadata` also includes `transcript_source` (`faster-whisper`), `whisper_model`, and `transcript_file`.

## Concrete Examples

Text input:
```
pip install -r requirements.txt
python analyzer.py \
  --input ../project-initiation-orchestrator/samples/meeting_notes.txt \
  --output artifacts/fashionhub/analyzed.json
```

Video input (a 1-hour discovery meeting):
```
pip install -r requirements.txt
python analyzer.py \
  --input /path/to/discovery-meeting.mp4 \
  --output artifacts/fashionhub/analyzed.json \
  --whisper-model base
# transcript is auto-saved to /path/to/discovery-meeting.transcript.txt
```

## Notes

- Do not modify the JSON schema. Downstream skills depend on these exact field names.
- Empty lists are valid (means the source mentioned nothing for that category). Never invent entries.
- If the helper returns a `_llm_error` or `_llm_warning` field in `_metadata`, the orchestrator should log it but continue.
- For video, the orchestrator should pass the **transcript file path** (not the video path) to subsequent skills to avoid re-transcribing.
