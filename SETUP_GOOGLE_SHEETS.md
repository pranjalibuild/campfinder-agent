# Setting Up Google Sheets Access

Follow these steps **once** to connect the uploader to your Google Drive.

---

## Step 1 — Create a Google Cloud Project

1. Go to https://console.cloud.google.com/
2. Click the project dropdown (top left) → **New Project**
3. Name it `CampFinder` (or anything) → **Create**
4. Make sure your new project is selected in the dropdown

---

## Step 2 — Enable the Required APIs

1. In the left menu go to **APIs & Services → Library**
2. Search for **"Google Sheets API"** → click it → **Enable**
3. Search for **"Google Drive API"** → click it → **Enable**
4. Search for **"Gmail API"** → click it → **Enable**
5. Search for **"Google Calendar API"** → click it → **Enable**

---

## Step 3 — Create OAuth 2.0 Credentials

1. Go to **APIs & Services → Credentials**
2. Click **+ Create Credentials → OAuth client ID**
3. If prompted to configure the consent screen:
   - Choose **External** → **Create**
   - Fill in App name: `CampFinder`
   - Fill in your email for support + developer contact
   - Click **Save and Continue** through all steps
   - On the **Test users** step, add your own Google email → **Save**
4. Back on Create OAuth Client ID:
   - Application type: **Desktop app**
   - Name: `CampFinder Desktop`
   - Click **Create**
5. A dialog will show your credentials — click **Download JSON**
6. Rename the downloaded file to **`client_secret.json`**
7. Move it into your project folder (the same folder that contains `config.yaml`)

---

## Step 4 — Run the Uploader

Open Terminal in your project folder and run:

```bash
python3 google_sheets_uploader.py
```

- A browser window will open asking you to sign in to Google
- Sign in with the Google account where you want the Sheet saved
- Click **Allow** when asked for permissions
- The terminal will print the Google Sheets URL when done

Your sheet will be created in **My Drive** using the name set in `config.yaml` under `sheets.spreadsheet_name`.

---

## Notes

- After the first run, a `token.json` file is saved so you won't need to log in again
- Re-running the script will **overwrite** the sheet with fresh data
- The sheet is sorted by **earliest registration date** (TBD rows go to the bottom)
- Do **not** share `client_secret.json` or `token.json` publicly — they contain your credentials
