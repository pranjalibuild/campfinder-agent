#!/usr/bin/env python3
"""
Uploads the camps CSV to Google Sheets.
Sorts by Registration_Open_Date (earliest first).
Requires client_secret.json from Google Cloud Console (see SETUP_GOOGLE_SHEETS.md).
Reads all settings from config.yaml.
"""

import csv
import os
import json
import yaml
from datetime import datetime

import gspread
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive',
]

SCRIPT_DIR       = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE       = os.path.join(SCRIPT_DIR, 'token.json')
CREDENTIALS_FILE = os.path.join(SCRIPT_DIR, 'client_secret.json')

with open(os.path.join(SCRIPT_DIR, 'config.yaml'), 'r') as _f:
    _cfg = yaml.safe_load(_f)

CSV_FILE   = os.path.join(SCRIPT_DIR, _cfg['files']['camps_csv'])
SHEET_NAME = _cfg['sheets']['spreadsheet_name']


def authenticate():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                print(f"\n❌  ERROR: '{CREDENTIALS_FILE}' not found.")
                print("    Please follow the steps in SETUP_GOOGLE_SHEETS.md to download your credentials.")
                raise SystemExit(1)
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, 'w') as token:
            token.write(creds.to_json())
        print("✅  Authentication successful. Token saved.")
    return creds


def sort_key(row):
    """Sort rows by Registration_Open_Date; 'TBD' rows go to the bottom."""
    date_str = row[0]
    if date_str in ('', 'TBD', 'Registration_Open_Date'):
        return datetime(9999, 12, 31)
    try:
        return datetime.strptime(date_str, '%Y-%m-%d')
    except ValueError:
        return datetime(9999, 12, 31)


def load_csv(filepath):
    with open(filepath, newline='', encoding='utf-8') as f:
        reader = csv.reader(f)
        rows = list(reader)
    if len(rows) < 2:
        raise ValueError("CSV is empty or has no data rows.")
    header = rows[0]
    data = rows[1:]
    data.sort(key=sort_key)
    return header, data


def format_sheet(worksheet, num_rows, num_cols):
    """Apply header formatting, freeze row, and auto-resize."""
    # Bold + colored header row
    header_range = f'A1:{chr(64 + num_cols)}1'
    worksheet.format(header_range, {
        'backgroundColor': {'red': 0.13, 'green': 0.37, 'blue': 0.69},
        'textFormat': {
            'bold': True,
            'foregroundColor': {'red': 1.0, 'green': 1.0, 'blue': 1.0},
            'fontSize': 11,
        },
        'horizontalAlignment': 'CENTER',
    })

    # Alternate row shading
    for i in range(2, num_rows + 2):
        row_range = f'A{i}:{chr(64 + num_cols)}{i}'
        if i % 2 == 0:
            worksheet.format(row_range, {
                'backgroundColor': {'red': 0.93, 'green': 0.96, 'blue': 1.0},
            })

    # Freeze header row
    worksheet.freeze(rows=1)

    # Highlight "TBD" registration rows in light yellow
    all_values = worksheet.get_all_values()
    for idx, row in enumerate(all_values[1:], start=2):
        if row[0].strip().upper() == 'TBD':
            tbd_range = f'A{idx}:{chr(64 + num_cols)}{idx}'
            worksheet.format(tbd_range, {
                'backgroundColor': {'red': 1.0, 'green': 0.98, 'blue': 0.8},
            })


def upload_to_sheets(creds):
    gc = gspread.authorize(creds)

    # Open existing or create new
    try:
        sh = gc.open(SHEET_NAME)
        print(f"📄  Opened existing sheet: '{SHEET_NAME}'")
        worksheet = sh.get_worksheet(0)
        worksheet.clear()
    except gspread.SpreadsheetNotFound:
        sh = gc.create(SHEET_NAME)
        print(f"📄  Created new sheet: '{SHEET_NAME}'")
        worksheet = sh.get_worksheet(0)
        worksheet.update_title('Camps')

    header, data = load_csv(CSV_FILE)
    all_rows = [header] + data

    # Batch update for speed
    worksheet.update(all_rows, value_input_option='USER_ENTERED')
    print(f"✅  Uploaded {len(data)} camps to Google Sheets.")

    # Apply formatting
    format_sheet(worksheet, len(data), len(header))
    print("🎨  Formatting applied.")

    # Set column widths via sheet properties (best effort)
    print(f"\n🔗  Spreadsheet URL: {sh.url}")
    print(f"    Open in browser: {sh.url}")
    return sh.url


def main():
    season = _cfg['search']['season']
    year   = _cfg['search']['year']
    child  = _cfg['child']['name']
    print("=" * 60)
    print(f"  {season} Camps {year} — Google Sheets Uploader")
    print(f"  Child: {child}")
    print("=" * 60)

    if not os.path.exists(CSV_FILE):
        print(f"\n❌  '{CSV_FILE}' not found.")
        print("    Check that files.camps_csv in config.yaml points to the right file.")
        raise SystemExit(1)

    print("\n🔐  Authenticating with Google...")
    creds = authenticate()

    print("\n📊  Uploading data to Google Sheets...")
    url = upload_to_sheets(creds)

    print("\n✅  Done! Your Google Sheet is ready.")
    print(f"    {url}")


if __name__ == '__main__':
    main()
