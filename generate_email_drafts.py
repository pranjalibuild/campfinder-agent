#!/usr/bin/env python3
"""
Generates personalised email draft .txt files for every camp in the CSV.
Reads child/search details from config.yaml so anyone can use this tool
for their own city and child.

Output: one .txt file per camp in email_drafts/
Run: python3 generate_email_drafts.py
"""

import os
import csv
import re
import yaml
from datetime import date


SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, 'config.yaml')


def load_config():
    with open(CONFIG_FILE, 'r') as f:
        return yaml.safe_load(f)


def child_age_at_camp(dob_iso: str, year: int) -> int:
    """Returns age the child will be during the camp year."""
    dob = date.fromisoformat(dob_iso)
    return year - dob.year


def safe_filename(index: int, camp_name: str) -> str:
    """Creates a safe numbered filename from the camp name."""
    slug = re.sub(r'[^a-z0-9]+', '_', camp_name.lower()).strip('_')
    slug = slug[:50]
    return f"{index:02d}_{slug}.txt"


def format_to_line(contact_email: str, website: str) -> str:
    """Returns the TO: line — email if available, otherwise contact form URL."""
    if contact_email and contact_email.strip() not in ('', 'Not listed'):
        return contact_email.strip()
    # Extract a contact form URL from the website
    return f"Use contact form at {website.strip()}"



def build_draft(camp: dict, cfg: dict) -> str:
    child    = cfg['child']
    search   = cfg['search']
    year     = search['year']
    season   = search['season']         # "Summer" or "Spring"
    months   = search['camp_months']
    name     = child['name']
    dob_disp = child['dob_display']
    dob_iso  = child['dob_iso']
    school   = child['next_school_year']
    age      = child_age_at_camp(dob_iso, year)

    camp_name     = camp['Camp_Name'].strip()
    activity      = camp['Type_of_Activity'].strip()
    age_range     = camp['Age_Range'].strip()
    contact_email = camp.get('Contact_Email', '').strip()
    contact_phone = camp.get('Contact_Phone', '').strip()
    website       = camp.get('Website_URL', '').strip()
    cost          = camp.get('Cost_Per_Week', '').strip()
    notes         = camp.get('Notes', '').strip()

    to_line      = format_to_line(contact_email, website)
    phone_line   = f"PHONE: {contact_phone}" if contact_phone and contact_phone not in ('Not listed', '') else ''

    # Decide subject line
    subject = (
        f"Enquiry — {season} Camp {year} — Space for Age-{age} Child "
        f"({name}, Turning {age} {year})"
    )

    # Decide if age eligibility is uncertain (Notes mention a higher min age)
    age_uncertain = (
        age_range and str(age) not in age_range and
        any(f"age {a}" in notes.lower() or f"ages {a}" in age_range.lower()
            for a in range(age + 1, age + 4))
    ) or (notes and 'min age' in notes.lower() and str(age) not in notes)

    # Opening paragraph
    if age_uncertain:
        opening = (
            f"I am writing to enquire about your {season} Camp {year} for my child, "
            f"{name}, who will be turning {age} years old on {dob_disp}.\n\n"
            f"I noticed that your camp is listed for {age_range}, and I wanted to "
            f"reach out directly to ask whether you would consider a child who turns "
            f"{age} in {year}, or whether you offer any {season.lower()} programming "
            f"suited to this age group."
        )
    else:
        opening = (
            f"I am writing to enquire about your {season} Camp {year} for my child, "
            f"{name}, who will be {age} years old in {year} (born {dob_disp}).\n\n"
            f"We are very interested in your {activity.lower()} program and believe "
            f"it would be a wonderful experience before {name} begins {school} in "
            f"September {year}."
        )

    # Cost question
    if not cost or cost in ('TBD', 'Ask in email', 'Ask in email (TBD)', 'Not listed'):
        cost_q = f"2. What is the cost per week for the {season} {year} camp?\n"
    else:
        cost_q = f"2. We saw the cost listed as {cost} — is that still current for {year}?\n"

    questions = (
        f"1. Does the {season} {year} camp accept children who are {age} years old?\n"
        f"{cost_q}"
        f"3. Which weeks in {months} {year} are available?\n"
        f"4. What are the daily camp hours?\n"
        f"5. Is before/after care available?\n"
        f"6. How do we register for {season} {year}?"
    )

    child_block = (
        f"{name}'s details:\n"
        f"- Full name: {name}\n"
        f"- Date of birth: {dob_disp}\n"
        f"- Age at time of camp: {age} years old (turning {age} on {dob_disp})"
    )

    lines = [
        f"TO: {to_line}",
    ]
    if phone_line:
        lines.append(phone_line)
    lines += [
        f"SUBJECT: {subject}",
        "",
        f"Dear {camp_name} Team,",
        "",
        opening,
        "",
        "I have the following questions:",
        "",
        questions,
        "",
        child_block,
        "",
        "Thank you for your time. We look forward to hearing from you.",
        "",
        "Warm regards,",
        "[Your Name]",
        "[Your Phone Number]",
        "[Your Email Address]",
        "",
    ]

    return '\n'.join(lines)


def main():
    cfg = load_config()
    csv_path    = os.path.join(SCRIPT_DIR, cfg['files']['camps_csv'])
    drafts_dir  = os.path.join(SCRIPT_DIR, cfg['files']['email_drafts_dir'])

    os.makedirs(drafts_dir, exist_ok=True)

    with open(csv_path, newline='', encoding='utf-8') as f:
        camps = list(csv.DictReader(f))

    print(f"Generating email drafts for {len(camps)} camps...")
    print(f"Child: {cfg['child']['name']} | DOB: {cfg['child']['dob_display']}\n")

    for i, camp in enumerate(camps, start=1):
        filename = safe_filename(i, camp['Camp_Name'])
        filepath = os.path.join(drafts_dir, filename)
        draft    = build_draft(camp, cfg)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(draft)

        to_line = format_to_line(camp.get('Contact_Email', ''), camp.get('Website_URL', ''))
        print(f"  ✅  {filename}")
        print(f"      To: {to_line}")

    print(f"\nDone — {len(camps)} drafts saved to {drafts_dir}/")
    print("Next step: run python3 gmail_draft_creator.py to push them to Gmail.")


if __name__ == '__main__':
    main()
