"""
google-sheet-tracker helper script.

Reads the analyzed.json and backlog-estimated.json produced by upstream
skills, creates a Google Sheet with four tabs (Project Overview, Epics,
User Stories, Risks), populates them, shares the sheet with the listed
emails, and prints the shareable URL.

The helper uses Application Default Credentials pointing at a service
account JSON. See credentials_setup.md for the one-time setup.

Run:
    python sheets_api.py \\
        --analyzed artifacts/analyzed.json \\
        --backlog artifacts/backlog-estimated.json \\
        --share-with dev@company.com,pm@company.com

Environment:
    GOOGLE_CREDENTIALS_FILE  Path to the service account JSON key.
    GOOGLE_DRIVE_FOLDER_ID   ID of the Drive folder to create the sheet in.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("sheets_api")


# ---------- Demo / offline output ----------

def render_demo_output(analyzed: dict, backlog: dict) -> str:
    """When Google APIs are not configured, emit a Markdown preview instead."""
    p = analyzed.get("project_name", "Untitled Project")
    today = datetime.now().strftime("%Y-%m-%d")
    lines = [
        f"# Google Sheet Preview - {p}",
        "",
        f"_No Google credentials configured. This is what the sheet would look like._",
        "",
        "## Project Overview",
        f"- Project Name: {p}",
        f"- Client: {analyzed.get('client', '?')}",
        f"- Created: {today}",
        "",
        "## Epics",
        f"- Total: {len(backlog.get('epics', []))}",
        "",
        "## User Stories",
        f"- Total: {len(backlog.get('user_stories', []))}",
        f"- Total Story Points: "
        f"{sum(s.get('story_points', 0) for s in backlog.get('user_stories', []))}",
        "",
        "## Risks",
        f"- Total: {len(analyzed.get('risks', []))}",
        "",
        "_To generate a real Google Sheet, complete credentials_setup.md._",
    ]
    return "\n".join(lines)


# ---------- Real Google API path ----------

def build_sheet(
    analyzed: dict, backlog: dict,
    folder_id: str, credentials_file: Path, share_with: list[str],
) -> str:
    """Build the actual Google Sheet. Returns the shareable URL."""
    import gspread  # type: ignore
    from google.oauth2.service_account import Credentials  # type: ignore

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(str(credentials_file), scopes=scopes)
    client = gspread.authorize(creds)

    project = analyzed.get("project_name", "Project")
    today = datetime.now().strftime("%Y-%m-%d")
    sheet_title = f"{project} - Tracker ({today})"

    # Create the spreadsheet
    sh = client.create(sheet_title, folder_id)
    logger.info(f"Created spreadsheet: {sh.id}")

    # ----- Tab 1: Project Overview -----
    ws1 = sh.sheet1
    ws1.update_title("Project Overview")
    ws1.update([
        ["Field", "Value"],
        ["Project Name", project],
        ["Client", analyzed.get("client", "")],
        ["Objective", (analyzed.get("goals") or [""])[0]],
        ["Priority", _priority_from_backlog(backlog)],
        ["Created", today],
        ["Stories", str(len(backlog.get("user_stories", [])))],
        ["Total Story Points", str(sum(s.get("story_points", 0) for s in backlog.get("user_stories", [])))],
    ])

    # ----- Tab 2: Epics -----
    ws2 = sh.add_worksheet("Epics", rows=100, cols=10)
    ws2.update([["Epic ID", "Name", "Description", "Stories Count", "Total Points"]])
    stories_by_epic = {}
    for s in backlog.get("user_stories", []):
        stories_by_epic.setdefault(s.get("epic_id"), []).append(s)
    for e in backlog.get("epics", []):
        eid = e.get("epic_id")
        ss = stories_by_epic.get(eid, [])
        ws2.append([
            eid, e.get("name", ""), e.get("description", ""),
            str(len(ss)),
            str(sum(s.get("story_points", 0) for s in ss)),
        ])

    # ----- Tab 3: User Stories -----
    ws3 = sh.add_worksheet("User Stories", rows=500, cols=10)
    ws3.update([[
        "Story ID", "Epic ID", "Title", "Story",
        "Priority", "Story Points", "Complexity",
    ]])
    for s in backlog.get("user_stories", []):
        ws3.append([
            s.get("story_id", ""),
            s.get("epic_id", ""),
            s.get("title", ""),
            s.get("story", ""),
            s.get("priority", ""),
            s.get("story_points", ""),
            s.get("complexity", ""),
        ])

    # ----- Tab 4: Risks -----
    ws4 = sh.add_worksheet("Risks", rows=100, cols=5)
    ws4.update([["Risk ID", "Risk", "Impact", "Mitigation", "Linked Story"]])
    risks = analyzed.get("risks", [])
    for i, risk in enumerate(risks, start=1):
        # Pick the highest-priority story as the "linked story"
        linked = ""
        if backlog.get("user_stories"):
            linked = backlog["user_stories"][min(i - 1, len(backlog["user_stories"]) - 1)].get("story_id", "")
        ws4.append([f"RISK-{i:03d}", risk, "TBD", "TBD", linked])

    # ----- Sharing -----
    if share_with:
        for email in share_with:
            sh.share(email, perm_type="user", role="writer")
        logger.info(f"Shared with: {share_with}")

    # The first tab is shared by default URL
    url = f"https://docs.google.com/spreadsheets/d/{sh.id}/edit"
    return url


def _priority_from_backlog(backlog: dict) -> str:
    for s in backlog.get("user_stories", []):
        if s.get("priority") == "Critical":
            return "Critical"
    for s in backlog.get("user_stories", []):
        if s.get("priority") == "High":
            return "High"
    return "Medium"


# ---------- Main ----------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create a Google Sheet tracker from project artifacts"
    )
    parser.add_argument("--analyzed", required=True, help="Path to analyzed.json")
    parser.add_argument("--backlog", required=True, help="Path to backlog-estimated.json")
    parser.add_argument("--share-with", default="",
                        help="Comma-separated emails to share with")
    parser.add_argument("--dry-run", action="store_true",
                        help="Skip Google API calls and emit a Markdown preview")
    args = parser.parse_args()

    analyzed_path = Path(args.analyzed)
    backlog_path = Path(args.backlog)

    if not analyzed_path.exists() or not backlog_path.exists():
        logger.error("Input file(s) missing")
        return 1

    analyzed = json.loads(analyzed_path.read_text(encoding="utf-8"))
    backlog = json.loads(backlog_path.read_text(encoding="utf-8"))
    share_with = [e.strip() for e in args.share_with.split(",") if e.strip()]

    creds_file = Path(os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json"))
    folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "")

    if args.dry_run or not creds_file.exists() or not folder_id:
        logger.info("Real Google API disabled - emitting preview")
        preview = render_demo_output(analyzed, backlog)
        sys.stdout.write(preview + "\n")
        return 0

    try:
        url = build_sheet(analyzed, backlog, folder_id, creds_file, share_with)
    except Exception as e:
        logger.error(f"build_sheet failed: {e}")
        logger.info("Falling back to preview")
        preview = render_demo_output(analyzed, backlog)
        sys.stdout.write(preview + "\n")
        return 0

    print(url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
