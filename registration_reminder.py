#!/usr/bin/env python3
"""
Checks the camps CSV for camps whose registration opens
in exactly 48 hours or 24 hours, then sends a reminder email
to the address configured in config.yaml via Gmail API.

Also creates a non-blocking Google Calendar event on the 48h reminder
so the registration window is visible in your calendar.

Run automatically via launchd every day at 8am.
Pass --date YYYY-MM-DD to simulate a different date (for testing).

Tracks sent reminders in reminders_sent.json to avoid duplicates.
"""

import os
import csv
import json
import base64
import argparse
import yaml
from datetime import date, datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# ── Config ──────────────────────────────────────────────────────────────────
SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/gmail.compose',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/calendar',
]

SCRIPT_DIR       = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE       = os.path.join(SCRIPT_DIR, 'token.json')
CREDENTIALS_FILE = os.path.join(SCRIPT_DIR, 'client_secret.json')
SENT_LOG         = os.path.join(SCRIPT_DIR, 'reminders_sent.json')

def load_config():
    with open(os.path.join(SCRIPT_DIR, 'config.yaml'), 'r') as f:
        return yaml.safe_load(f)

cfg           = load_config()
CSV_FILE      = os.path.join(SCRIPT_DIR, cfg['files']['camps_csv'])
REMINDER_TO   = cfg['reminders']['to_email']
CHILD_NAME    = cfg['child']['name']
CHILD_DOB     = cfg['child']['dob_display']
REG_OPEN_TIME = cfg['reminders'].get('registration_open_time', '08:00')
TIMEZONE      = cfg['reminders'].get('timezone', 'America/Toronto')
# ────────────────────────────────────────────────────────────────────────────


def authenticate():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        if not creds:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, 'w') as f:
            f.write(creds.to_json())
    return creds


def load_sent_log():
    if os.path.exists(SENT_LOG):
        with open(SENT_LOG, 'r') as f:
            return json.load(f)
    return {}


def save_sent_log(log):
    with open(SENT_LOG, 'w') as f:
        json.dump(log, f, indent=2)


def build_email_body(camp, hours_until):
    timing = "48 hours" if hours_until == 48 else "24 hours"
    reg_date = camp['Registration_Open_Date']

    lines = [
        f"Registration for the following summer camp opens in {timing}!",
        "",
        "=" * 55,
        f"  {camp['Camp_Name']}",
        "=" * 55,
        "",
        f"  City:              {camp['City']}",
        f"  Activity:          {camp['Type_of_Activity']}",
        f"  Age Range:         {camp['Age_Range']}",
        f"  Cost Per Week:     {camp['Cost_Per_Week']}",
        f"  Registration Date: {reg_date}",
        f"  Status:            {camp['Registration_Status']}",
        "",
        f"  Website:   {camp['Website_URL']}",
    ]

    if camp['Contact_Email'] and camp['Contact_Email'] not in ('Not listed', ''):
        lines.append(f"  Email:     {camp['Contact_Email']}")
    if camp['Contact_Phone'] and camp['Contact_Phone'] not in ('Not listed', ''):
        lines.append(f"  Phone:     {camp['Contact_Phone']}")

    if camp['Notes']:
        lines += ["", f"  Notes: {camp['Notes']}"]

    lines += [
        "",
        "-" * 55,
        "This reminder was sent automatically by your CampFinder Agent.",
        f"Child: {CHILD_NAME} | DOB: {CHILD_DOB}",
    ]

    return '\n'.join(lines)


def send_email(service, subject, body):
    message = MIMEMultipart()
    message['to']      = REMINDER_TO
    message['from']    = REMINDER_TO
    message['subject'] = subject

    message.attach(MIMEText(body, 'plain'))

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
    service.users().messages().send(
        userId='me',
        body={'raw': raw}
    ).execute()


def create_calendar_event(cal_service, camp, reg_date_str):
    """Create a non-blocking 30-min calendar event centred on registration open time."""
    hour, minute = map(int, REG_OPEN_TIME.split(':'))
    reg_dt   = datetime.strptime(reg_date_str, '%Y-%m-%d').replace(hour=hour, minute=minute)
    start_dt = reg_dt - timedelta(minutes=15)
    end_dt   = reg_dt + timedelta(minutes=15)

    fmt = '%Y-%m-%dT%H:%M:%S'
    event = {
        'summary': f"Register: {camp['Camp_Name']}",
        'description': (
            f"Registration opens at {REG_OPEN_TIME}\n"
            f"Website: {camp['Website_URL']}\n"
            f"City: {camp['City']}\n"
            f"Activity: {camp['Type_of_Activity']}\n"
            f"Age range: {camp['Age_Range']}\n"
            f"Cost: {camp['Cost_Per_Week']}"
        ),
        'start': {'dateTime': start_dt.strftime(fmt), 'timeZone': TIMEZONE},
        'end':   {'dateTime': end_dt.strftime(fmt),   'timeZone': TIMEZONE},
        'transparency': 'transparent',   # non-blocking — shows as free
    }

    cal_service.events().insert(calendarId='primary', body=event).execute()


def main():
    parser = argparse.ArgumentParser(description='Camp registration reminder emailer')
    parser.add_argument(
        '--date',
        help='Simulate today as YYYY-MM-DD (for testing)',
        default=None
    )
    args = parser.parse_args()

    if args.date:
        today = date.fromisoformat(args.date)
        print(f"[TEST MODE] Simulating today as {today}")
    else:
        today = date.today()

    print(f"Running registration_reminder.py for date: {today}")

    # Dates we care about: camps opening tomorrow (24h) or in 2 days (48h)
    target_dates = {
        48: today + timedelta(days=2),
        24: today + timedelta(days=1),
    }

    # Load CSV
    with open(CSV_FILE, newline='', encoding='utf-8') as f:
        camps = list(csv.DictReader(f))

    # Load sent log
    sent_log = load_sent_log()

    # Find camps needing reminders
    to_remind = []  # list of (camp, hours_until)
    for camp in camps:
        reg_date_str = camp['Registration_Open_Date'].strip()
        if not reg_date_str or reg_date_str.upper() == 'TBD':
            continue
        try:
            reg_date = date.fromisoformat(reg_date_str)
        except ValueError:
            continue

        for hours, target in target_dates.items():
            if reg_date == target:
                log_key = f"{camp['Camp_Name']}|{reg_date_str}|{hours}h"
                if log_key not in sent_log:
                    to_remind.append((camp, hours, log_key))

    if not to_remind:
        print("No reminders to send today.")
        return

    print(f"Found {len(to_remind)} reminder(s) to send.")

    # Authenticate
    creds       = authenticate()
    gmail_svc   = build('gmail',    'v1', credentials=creds)
    cal_svc     = build('calendar', 'v3', credentials=creds)

    sent_count = 0
    for camp, hours, log_key in to_remind:
        timing  = "48 Hours" if hours == 48 else "24 Hours"
        subject = f"[Camp Reminder] {timing} Until Registration Opens — {camp['Camp_Name']}"
        body    = build_email_body(camp, hours)

        try:
            send_email(gmail_svc, subject, body)
            sent_log[log_key] = str(today)
            print(f"  ✅  Sent {hours}h reminder for: {camp['Camp_Name']}")
            sent_count += 1
        except Exception as e:
            print(f"  ❌  Failed for {camp['Camp_Name']}: {e}")
            continue

        # Create calendar event once — on the 48h reminder
        if hours == 48:
            cal_key = f"{camp['Camp_Name']}|{camp['Registration_Open_Date'].strip()}|cal"
            if cal_key not in sent_log:
                try:
                    create_calendar_event(cal_svc, camp, camp['Registration_Open_Date'].strip())
                    sent_log[cal_key] = str(today)
                    print(f"  📅  Calendar event created for: {camp['Camp_Name']}")
                except Exception as e:
                    print(f"  ⚠️   Calendar event failed for {camp['Camp_Name']}: {e}")

    save_sent_log(sent_log)
    print(f"\nDone. {sent_count} reminder(s) sent.")


if __name__ == '__main__':
    main()
