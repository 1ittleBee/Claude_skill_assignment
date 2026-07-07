---
name: google-sheet-tracker
description: Creates a Google Sheet in the configured Google Drive folder with four tabs - Project Overview, Epics, User Stories, Risks - populates them with the project artifacts produced by upstream skills, shares the sheet with the project team, and returns a shareable link. Use when the backlog-estimator has produced an enriched backlog JSON and the team needs a live tracking spreadsheet they can open in their browser.
allowedTools: Read, Write, Bash
---

# Google Sheet Tracker

Materializes the project artifacts into a Google Sheet that the team can open, edit, and collaborate on. The helper wraps `gspread` + Google Drive API; one-time authentication lives in `credentials_setup.md` (progressive disclosure - load it only when auth fails).

## Step-by-step

1. **Read the artifacts** the orchestrator collected: `analyzed.json`, `prd.md`, `backlog-estimated.json`.
2. **Read `credentials_setup.md`** if `credentials.json` is missing or the helper reports an auth error. The doc walks through creating a Google Cloud project, enabling the Sheets + Drive APIs, and downloading a service account key.
3. **Install dependencies** by running `pip install -r requirements.txt` from this skill's folder.
4. **Run the helper** with `python sheets_api.py --analyzed <path> --backlog <path> --share-with <email1>,<email2>`. The helper creates the spreadsheet, adds the four tabs, populates them, shares it, and prints the shareable URL.
5. **Capture the URL** from the helper's stdout and return it to the orchestrator as the final deliverable.

## Sheet Structure

| Tab | Columns |
|---|---|
| Project Overview | Field, Value |
| Epics | Epic ID, Name, Description, Stories Count, Total Points |
| User Stories | Story ID, Epic ID, Title, Story, Priority, Story Points, Complexity |
| Risks | Risk ID, Risk, Impact, Mitigation, Linked Story |

## Concrete Example

```
pip install -r requirements.txt
python sheets_api.py \
  --analyzed artifacts/fashionhub/analyzed.json \
  --backlog artifacts/fashionhub/backlog-estimated.json \
  --share-with dev-team@fashionhub.com,pm@fashionhub.com
```

## Notes

- The helper reads `GOOGLE_CREDENTIALS_FILE` (defaults to `credentials.json` in the working directory) and `GOOGLE_DRIVE_FOLDER_ID` from the environment.
- If `--share-with` is omitted, the helper creates the sheet in the configured Drive folder but does not share. The orchestrator can choose to share later.
- If the helper exits non-zero, surface the error. Do not invent a fake URL.
