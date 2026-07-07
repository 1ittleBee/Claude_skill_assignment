"""
user-story-generator helper script.

Reads a PRD Markdown and produces a JSON backlog (epics + user_stories +
acceptance_criteria) following the schema in story_template.md.

Run:
    python story_generator.py --input prd.md --output backlog.json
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
logger = logging.getLogger("story_generator")


# ---------- PRD parsing ----------

def extract_section(text: str, header_regex: str) -> str:
    """Extract the body of a Markdown section given a regex for its header."""
    m = re.search(rf"^{header_regex}\s*$(.*?)(?=^## |\Z)",
                  text, re.MULTILINE | re.DOTALL | re.IGNORECASE)
    return m.group(1).strip() if m else ""


def extract_bullets(section: str) -> list[str]:
    items = []
    for line in section.splitlines():
        line = line.strip()
        if line.startswith(("-", "*")):
            items.append(line.lstrip("-*").strip())
    return [i for i in items if i]


def parse_prd(md: str) -> dict:
    fr_section = extract_section(md, r"##\s*6\.\s*Functional Requirements")
    nfr_section = extract_section(md, r"##\s*7\.\s*Non-Functional Requirements")
    goals_section = extract_section(md, r"##\s*4\.\s*Goals")
    stakeholders_section = extract_section(md, r"##\s*3\.\s*Stakeholders")
    project = re.search(r"^#\s+(.+?)\s*-\s*Product Requirements Document",
                        md, re.MULTILINE)
    return {
        "project_name": project.group(1).strip() if project else "Untitled Project",
        "goals": extract_bullets(goals_section),
        "stakeholders": extract_bullets(stakeholders_section),
        "functional_requirements": extract_bullets(fr_section),
        "non_functional_requirements": extract_bullets(nfr_section),
    }


# ---------- LLM call ----------

SYSTEM_PROMPT = """You are a senior Agile coach. Read the PRD (provided as
plain text) and produce a JSON backlog.

Output ONLY this JSON shape (no fences, no commentary):
{
  "epics": [
    {"epic_id": "EPIC-001", "name": "...", "description": "..."}
  ],
  "user_stories": [
    {
      "story_id": "US-001",
      "epic_id": "EPIC-001",
      "title": "...",
      "story": "As a <role>, I want <capability>, so that <benefit>.",
      "acceptance_criteria": ["Given ... when ... then ..."],
      "priority_hint": "Critical | High | Medium | Low"
    }
  ]
}

Rules:
- Group every functional requirement into an epic (e.g. EPIC-001 User
  Management, EPIC-002 Product Catalog, etc.). 4-8 epics total.
- For each functional requirement, produce exactly one user story.
- Each story: concrete role, concrete capability, concrete benefit.
- 2-5 acceptance criteria per story, all in Given/When/Then.
- Sequence IDs: EPIC-001, EPIC-002, ...; US-001, US-002, ... .
- Do not invent features not in the PRD."""


def build_user_message(prd_text: str) -> str:
    return f"Generate the backlog JSON from this PRD:\n\n{prd_text[:30_000]}"


def call_llm(prd_text: str) -> tuple[Optional[dict], Optional[str]]:
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    user_msg = build_user_message(prd_text)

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
            model=model, max_tokens=8000, temperature=0.2,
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
            model=model, max_tokens=8000, temperature=0.2,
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


# ---------- Deterministic offline renderer ----------

EPIC_KEYWORDS = [
    ("EPIC-001", "User Management",
     "Account, profile, and authentication features for end users.",
     ("user", "login", "register", "password", "profile", "wishlist", "account", "otp")),
    ("EPIC-002", "Product Catalog",
     "Product browsing, search, filtering, and detail views.",
     ("catalog", "product", "search", "filter", "browse", "review", "sort")),
    ("EPIC-003", "Shopping Cart and Checkout",
     "Cart management, checkout flow, and order confirmation.",
     ("cart", "checkout", "coupon", "guest", "invoice")),
    ("EPIC-004", "Payment Integration",
     "Payment gateway integration, multi-currency, refunds.",
     ("payment", "paypal", "stripe", "cod", "currency", "refund", "card")),
    ("EPIC-005", "Order Management",
     "Order history, tracking, status updates, and cancellation.",
     ("order", "track", "history", "shipped", "delivered", "reorder", "cancel")),
    ("EPIC-006", "Admin Dashboard",
     "Internal tools for managing products, users, orders, and reports.",
     ("admin", "dashboard", "report", "analytics", "inventory", "bulk")),
    ("EPIC-007", "Non-Functional and Platform",
     "Performance, security, accessibility, and compliance.",
     ("performance", "security", "responsive", "gdpr", "hipaa", "encryption", "load")),
    ("EPIC-008", "Notifications",
     "Email, SMS, and in-app notification flows.",
     ("notification", "email", "sms", "reminder", "push")),
]


def _pick_epic(req: str) -> tuple[str, str, str]:
    t = req.lower()
    for eid, name, desc, kws in EPIC_KEYWORDS:
        if any(k in t for k in kws):
            return eid, name, desc
    return EPIC_KEYWORDS[0][0], EPIC_KEYWORDS[0][1], EPIC_KEYWORDS[0][2]


def _role_for(req: str) -> str:
    t = req.lower()
    if "admin" in t:
        return "admin"
    if "doctor" in t:
        return "doctor"
    if "teacher" in t:
        return "teacher"
    if "parent" in t:
        return "parent"
    if any(k in t for k in ("customer", "shopper", "buyer")):
        return "customer"
    if "patient" in t:
        return "patient"
    if "student" in t:
        return "student"
    return "user"


def render_offline(frs: list[str]) -> dict:
    used = set()
    epics: list[dict] = []
    stories: list[dict] = []

    # Always include all epics that have at least one FR, plus the others as
    # placeholders. This keeps the backlog stable for downstream skills.
    epic_map: dict[str, dict] = {}
    for eid, name, desc, _ in EPIC_KEYWORDS:
        epic_map[eid] = {"epic_id": eid, "name": name, "description": desc}

    for i, req in enumerate(frs, start=1):
        eid, _, _ = _pick_epic(req)
        role = _role_for(req)
        story = (
            f"As a {role}, I want the system to support: {req.lower()}, "
            f"so that the project's goal is met."
        )
        ac = [
            f"Given the {role} requests this feature, when they use it, then it behaves as described.",
            f"Given invalid input, when the {role} submits, then a clear error is shown.",
        ]
        stories.append({
            "story_id": f"US-{i:03d}",
            "epic_id": eid,
            "title": req[:60].rstrip(",. "),
            "story": story,
            "acceptance_criteria": ac,
            "priority_hint": "High" if i <= 5 else "Medium",
        })
        used.add(eid)

    # Emit only epics that received at least one story, plus a generic "Other"
    # for the rest, so downstream has a stable list.
    for eid, name, desc, _ in EPIC_KEYWORDS:
        if eid in used:
            epics.append(epic_map[eid])

    if not epics:
        epics.append(epic_map["EPIC-001"])

    return {"epics": epics, "user_stories": stories}


# ---------- Validation ----------

def validate(backlog: dict) -> bool:
    if not isinstance(backlog, dict):
        return False
    if not isinstance(backlog.get("epics"), list) or not backlog["epics"]:
        return False
    if not isinstance(backlog.get("user_stories"), list) or not backlog["user_stories"]:
        return False
    for s in backlog["user_stories"]:
        for k in ("story_id", "epic_id", "title", "story", "acceptance_criteria"):
            if k not in s:
                logger.error(f"Story missing key: {k}")
                return False
    return True


# ---------- Main ----------

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate backlog JSON from PRD")
    parser.add_argument("--input", required=True, help="Path to PRD .md")
    parser.add_argument("--output", required=True, help="Path to output .json")
    parser.add_argument("--mock", action="store_true", help="Force offline renderer")
    args = parser.parse_args()

    in_path = Path(args.input)
    out_path = Path(args.output)

    if not in_path.exists():
        logger.error(f"Input not found: {in_path}")
        return 1

    md = in_path.read_text(encoding="utf-8")
    parsed = parse_prd(md)
    logger.info(f"Parsed PRD: {len(parsed['functional_requirements'])} functional reqs")

    backlog = None
    if not args.mock:
        backlog, err = call_llm(md)
        if backlog and validate(backlog):
            logger.info("LLM produced valid backlog")
        else:
            logger.warning(f"LLM unavailable or invalid ({err}); using offline renderer")
            backlog = None

    if backlog is None:
        backlog = render_offline(parsed["functional_requirements"])

    if not validate(backlog):
        logger.error("Backlog failed validation")
        return 2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(backlog, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info(f"Wrote {out_path}")
    print(f"backlog: {out_path}")
    print(f"epics:   {len(backlog['epics'])}")
    print(f"stories: {len(backlog['user_stories'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
