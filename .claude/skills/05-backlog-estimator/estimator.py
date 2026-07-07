"""
backlog-estimator helper script.

Reads the backlog JSON from user-story-generator and adds story_points,
priority, and complexity to each user story. Calls the configured LLM
provider, falling back to a deterministic estimator offline.

Run:
    python estimator.py --input backlog.json --output backlog-estimated.json
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Optional

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("estimator")


FIB = [1, 2, 3, 5, 8, 13]
COMPLEX_KEYWORDS = [
    "payment", "stripe", "paypal", "card", "integration", "erp", "fhir",
    "api", "security", "encryption", "auth", "permission", "real-time",
    "websocket", "live", "video", "streaming", "recording", "compliance",
    "hipaa", "gdpr", "dpdp", "coppa",
]


# ---------- LLM call ----------

SYSTEM_PROMPT = """You are a senior engineering manager estimating a backlog.
You will receive a backlog JSON (epics + user_stories). For every user story,
ADD these three fields using the rubric below, and return the SAME JSON
structure (no other changes):

- "story_points": one of 1, 2, 3, 5, 8, 13 (Fibonacci)
- "priority": one of "Critical", "High", "Medium", "Low"
- "complexity": one of "Low", "Medium", "High"

Rubric:
- Story points reflect effort + uncertainty. Default to 5 when uncertain.
- Bump by one Fibonacci step if the story mentions payment, integration,
  ERP/FHIR, security, real-time, video, or compliance (HIPAA/GDPR/etc.).
- "Critical" = blocks MVP. Payments, auth, core data model.
- "High" = required for MVP. Customer-facing core flow.
- "Medium" = required for MVP but later in priority order.
- "Low" = nice-to-have, can wait for later release.
- Complexity reflects number of components touched and third-party
  dependencies.

Return JSON only, no commentary."""


def call_llm(backlog: dict) -> tuple[Optional[dict], Optional[str]]:
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    user_msg = (
        "Add story_points, priority, complexity to each user story and "
        "return the full backlog JSON.\n\n"
        f"```json\n{json.dumps(backlog, indent=2)[:30_000]}\n```"
    )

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
            model=model, max_tokens=8000, temperature=0.1,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
        return _extract_json(resp.content[0].text), None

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
            model=model, max_tokens=8000, temperature=0.1,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
        )
        return _extract_json(resp.choices[0].message.content), None

    return None, f"Unknown LLM_PROVIDER: {provider}"


def _extract_json(text: str) -> Optional[dict]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for pat in (r"```json\s*(\{.*?\})\s*```", r"```\s*(\{.*?\})\s*```", r"(\{.*\})"):
        m = re.search(pat, text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                continue
    return None


# ---------- Offline deterministic estimator ----------

def _bump(points: int) -> int:
    """Bump to the next Fibonacci step (capped at 13)."""
    for f in FIB:
        if f > points:
            return f
    return 13


def _has_complex_keyword(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in COMPLEX_KEYWORDS)


def estimate_offline(story: dict) -> tuple[int, str, str]:
    text = " ".join([
        story.get("title", ""),
        story.get("story", ""),
        " ".join(story.get("acceptance_criteria", [])),
    ])
    ac_count = len(story.get("acceptance_criteria", []))

    # Base points from AC count
    if ac_count <= 2:
        base = 3
    elif ac_count <= 3:
        base = 5
    elif ac_count <= 5:
        base = 8
    else:
        base = 13

    if _has_complex_keyword(text):
        base = _bump(base)

    # Priority hint respected lightly; first 5 stories default to High
    hint = story.get("priority_hint", "Medium")
    if ac_count >= 5 or _has_complex_keyword(text):
        priority = "Critical" if hint in ("Critical",) else "High"
    elif ac_count <= 2 and not _has_complex_keyword(text):
        priority = "Medium" if hint == "Low" else "High"
    else:
        priority = hint if hint in ("Critical", "High", "Medium", "Low") else "Medium"

    # Complexity
    if ac_count >= 5 or _has_complex_keyword(text):
        complexity = "High"
    elif ac_count >= 3:
        complexity = "Medium"
    else:
        complexity = "Low"

    return base, priority, complexity


def add_estimates(backlog: dict) -> dict:
    out = json.loads(json.dumps(backlog))  # deep copy
    for s in out.get("user_stories", []):
        pts, prio, comp = estimate_offline(s)
        s["story_points"] = pts
        s["priority"] = prio
        s["complexity"] = comp
    return out


# ---------- Validation ----------

def validate(backlog: dict) -> bool:
    if not isinstance(backlog, dict):
        return False
    stories = backlog.get("user_stories")
    if not isinstance(stories, list) or not stories:
        return False
    for s in stories:
        if s.get("story_points") not in FIB:
            logger.error(f"{s.get('story_id')}: invalid story_points {s.get('story_points')}")
            return False
        if s.get("priority") not in ("Critical", "High", "Medium", "Low"):
            logger.error(f"{s.get('story_id')}: invalid priority {s.get('priority')}")
            return False
        if s.get("complexity") not in ("Low", "Medium", "High"):
            logger.error(f"{s.get('story_id')}: invalid complexity {s.get('complexity')}")
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Enrich backlog with story points / priority / complexity")
    parser.add_argument("--input", required=True, help="Path to backlog .json")
    parser.add_argument("--output", required=True, help="Path to output .json")
    parser.add_argument("--mock", action="store_true", help="Force offline estimator")
    args = parser.parse_args()

    in_path = Path(args.input)
    out_path = Path(args.output)

    if not in_path.exists():
        logger.error(f"Input not found: {in_path}")
        return 1

    backlog = json.loads(in_path.read_text(encoding="utf-8"))
    stories = backlog.get("user_stories", [])
    logger.info(f"Loaded {in_path}: {len(stories)} stories")

    enriched = None
    if not args.mock:
        enriched, err = call_llm(backlog)
        if enriched and validate(enriched):
            logger.info("LLM produced valid enriched backlog")
        else:
            logger.warning(f"LLM unavailable or invalid ({err}); using offline estimator")
            enriched = None

    if enriched is None:
        enriched = add_estimates(backlog)

    if not validate(enriched):
        logger.error("Enriched backlog failed validation")
        return 2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(enriched, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Wrote {out_path}")
    print(f"backlog: {out_path}")
    print(f"stories: {len(enriched['user_stories'])}")
    total_points = sum(s.get("story_points", 0) for s in enriched["user_stories"])
    print(f"total points: {total_points}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
