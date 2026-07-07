# Google API Credentials Setup (one-time)

This skill calls the Google Sheets API and the Google Drive API using a
**service account**. A service account is a non-human Google identity that
belongs to your project, not to a personal Gmail account. Setting one up
takes about 5 minutes and is a one-time operation per project.

## Step 1 - Create a Google Cloud project

1. Go to https://console.cloud.google.com/
2. Click the project dropdown at the top and click **New Project**.
3. Name it (e.g. `project-initiation-assistant`) and click **Create**.

## Step 2 - Enable the APIs

In the new project:

1. Go to **APIs & Services** > **Library**.
2. Search for **Google Sheets API** and click **Enable**.
3. Search for **Google Drive API** and click **Enable**.

## Step 3 - Create a service account

1. Go to **APIs & Services** > **Credentials**.
2. Click **Create Credentials** > **Service account**.
3. Name it (e.g. `sheets-bot`) and click **Create and Continue**.
4. Skip the optional "Grant access" step - the helper uses Application
   Default Credentials, no role required.
5. Click **Done**.

## Step 4 - Download the JSON key

1. In the **Credentials** page, click the service account you just created.
2. Go to the **Keys** tab.
3. Click **Add Key** > **Create new key** > **JSON** > **Create**.
4. The JSON file downloads. Save it as `credentials.json` inside this
   skill's folder (or anywhere - just point `GOOGLE_CREDENTIALS_FILE` at it).

## Step 5 - Share the target Drive folder

The service account has its own Google identity (an email like
`sheets-bot@your-project.iam.gserviceaccount.com`). It can only access
folders that have been explicitly shared with it.

1. In Google Drive, create (or open) the folder where trackers should live.
2. Right-click the folder > **Share** > paste the service account email.
3. Grant **Editor** permission.

## Step 6 - Set the folder ID in the environment

The folder ID is the long string in the Drive URL between `/folders/` and
`?usp=sharing`. Set:

```
GOOGLE_DRIVE_FOLDER_ID=1aBcDeFgHiJkLmNoPqRsTuVwXyZ
```

## Verify

From this skill's folder:

```bash
export GOOGLE_CREDENTIALS_FILE=/absolute/path/to/credentials.json
export GOOGLE_DRIVE_FOLDER_ID=your-folder-id
python sheets_api.py --help
```

If the helper prints its help text, the auth setup is complete.

## Troubleshooting

- **`gspread.exceptions.APIError: PERMISSION_DENIED`** - The service account
  has not been added to the target Drive folder. Re-check Step 5.
- **`google.auth.exceptions.DefaultCredentialsError`** - The path in
  `GOOGLE_CREDENTIALS_FILE` is wrong or the JSON is malformed. Re-download
  the key (Step 4).
- **`HttpError 404: API not enabled`** - Re-check Step 2.
