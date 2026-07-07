"""
prd-generator helper script.

Converts an analyzed.json (output of requirement-analyzer) into a complete
Product Requirements Document as Markdown. Calls the configured LLM
provider, falling back to a deterministic renderer offline.

Run:
    python prd_generator.py --input analyzed.json --output prd.md
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("prd_generator")


REQUIRED_SECTIONS = [
    "# Document Information",  # adapted from "# <name> - PRD" header
    "## Vision",
    "## Stakeholders",
    "## Goals",
    "## Scope",
    "## Functional Requirements",
    "## Non-Functional Requirements",
    "## Constraints",
    "## Assumptions",
    "## Risks",
]


SYSTEM_PROMPT = """You are a senior Product Manager. You will receive structured
requirements JSON. Convert it into a complete Product Requirements Document in
Markdown. Use these exact section headers (in order):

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

Rules:
- Expand each list item into 1-2 concise sentences when useful.
- Add any reasonable success metrics you can infer (avoid invention: write
  "TBD - confirm with client" if not in the source).
- For Open Questions, list anything implied but not stated.
- Output Markdown only - no commentary, no fences."""


def build_user_message(data: dict) -> str:
    safe = {k: v for k, v in data.items() if not k.startswith("_")}
    return (
        "Generate the PRD from this requirements JSON. Return Markdown only.\n\n"
        f"JSON:\n```json\n{json.dumps(safe, indent=2, ensure_ascii=False)}\n```"
    )


def call_llm(data: dict) -> tuple[Optional[str], Optional[str]]:
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    user_msg = build_user_message(data)

    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            return None, "ANTHROPIC_API_KEY not set"
        try:
            from anthropic import Anthropic
        except ImportError:
            return None, "anthropic package not installed"
        client = Anthropic(api_key=api_key)
        model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
        resp = client.messages.create(
            model=model, max_tokens=6000, temperature=0.2,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
        return resp.content[0].text, None

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            return None, "OPENAI_API_KEY not set"
        try:
            from openai import OpenAI
        except ImportError:
            return None, "openai package not installed"
        client = OpenAI(api_key=api_key)
        model = os.getenv("OPENAI_MODEL", "gpt-4o")
        resp = client.chat.completions.create(
            model=model, max_tokens=6000, temperature=0.2,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
        )
        return resp.choices[0].message.content, None

    return None, f"Unknown LLM_PROVIDER: {provider}"


# ---------- Deterministic offline renderer ----------

def render_prd(data: dict) -> str:
    p = data.get("project_name", "Untitled Project")
    client = data.get("client", "Unknown Client")
    today = datetime.now().strftime("%Y-%m-%d")

    def bullets(items: list[str], empty_msg: str = "_(none specified)_") -> str:
        if not items:
            return empty_msg + "\n"
        return "\n".join(f"- {x}" for x in items) + "\n"

    md = f"""# {p} - Product Requirements Document

## 1. Document Information

| Field | Value |
|---|---|
| Project Name | {p} |
| Client | {client} |
| Date | {today} |
| Version | 1.0 |
| Prepared By | Project Initiation Assistant |

## 2. Vision & Objective

{client} requires {p} to deliver a modern, well-structured software solution
addressing the goals and requirements captured below. The objective is to
ship a development-ready scope within the agreed timeline and budget.

## 3. Stakeholders

{bullets(data.get('stakeholders', []))}
## 4. Goals & Success Metrics

### Goals
{bullets(data.get('goals', []))}
### Success Metrics
- TBD - confirm measurable KPIs with client during discovery (e.g. conversion
  rate, adoption %, response time, error rate).

## 5. Scope

### In Scope
{bullets(data.get('functional_requirements', []))}
### Out of Scope
- TBD - confirm with client. Default: features not listed in the source
  requirements.

## 6. Functional Requirements

{bullets(data.get('functional_requirements', []))}
## 7. Non-Functional Requirements

{bullets(data.get('non_functional_requirements', []))}
## 8. Constraints

{bullets(data.get('constraints', []))}
## 9. Assumptions

{bullets(data.get('assumptions', []))}
## 10. Risks

{bullets(data.get('risks', []))}
## 11. Open Questions

- _Confirm measurable success metrics with the client._
- _Confirm sign-off on the constraints list (budget, timeline, tech stack)._
- _Confirm dependency access (APIs, credentials, third-party accounts)._
"""
    return md


def validate_sections(md: str) -> bool:
    return all(s in md for s in [
        "## 1. Document Information",
        "## 2. Vision",
        "## 3. Stakeholders",
        "## 4. Goals",
        "## 5. Scope",
        "## 6. Functional Requirements",
        "## 7. Non-Functional Requirements",
        "## 8. Constraints",
        "## 9. Assumptions",
        "## 10. Risks",
    ])


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate PRD Markdown from analyzed.json")
    parser.add_argument("--input", required=True, help="Path to analyzed.json")
    parser.add_argument("--output", required=True, help="Path to output .md")
    parser.add_argument("--mock", action="store_true", help="Force offline renderer")
    args = parser.parse_args()

    in_path = Path(args.input)
    out_path = Path(args.output)

    if not in_path.exists():
        logger.error(f"Input not found: {in_path}")
        return 1

    data = json.loads(in_path.read_text(encoding="utf-8"))
    logger.info(f"Loaded {in_path} - project={data.get('project_name')}")

    md = None
    if not args.mock:
        md, err = call_llm(data)
        if md and validate_sections(md):
            logger.info("LLM produced PRD with all required sections")
        else:
            logger.warning(f"LLM unavailable or invalid ({err}); using offline renderer")
            md = None

    if md is None:
        md = render_prd(data)

    if not validate_sections(md):
        logger.error("Output is missing required sections - cannot continue")
        return 2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    logger.info(f"Wrote {out_path}")
    print(f"prd:    {out_path}")
    print(f"sections: {len(re.findall(r'^## ', md, re.MULTILINE))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
