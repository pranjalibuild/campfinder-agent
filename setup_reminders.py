#!/usr/bin/env python3
"""
One-time setup for automatic registration reminders.

Run this once after cloning the repo. It:
  1. Generates a launchd config file pointing to your project folder
  2. Installs it so macOS runs the reminder script every day at 8am
  3. You never need to touch it again

To uninstall:
  python3 setup_reminders.py --uninstall
"""

import os
import subprocess
import argparse

SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
PLIST_NAME  = 'com.campfinder.reminder.plist'
LAUNCH_DIR  = os.path.expanduser('~/Library/LaunchAgents')
PLIST_DEST  = os.path.join(LAUNCH_DIR, PLIST_NAME)
PYTHON      = '/usr/bin/python3'
REMINDER    = os.path.join(SCRIPT_DIR, 'registration_reminder.py')
LOG_OUT     = os.path.join(SCRIPT_DIR, 'reminder_log.txt')
LOG_ERR     = os.path.join(SCRIPT_DIR, 'reminder_error.txt')

PLIST_TEMPLATE = """\
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.campfinder.reminder</string>

    <key>ProgramArguments</key>
    <array>
        <string>{python}</string>
        <string>{reminder}</string>
    </array>

    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>8</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>

    <key>RunAtLoad</key>
    <false/>

    <key>StandardOutPath</key>
    <string>{log_out}</string>
    <key>StandardErrorPath</key>
    <string>{log_err}</string>

    <key>WorkingDirectory</key>
    <string>{work_dir}</string>
</dict>
</plist>
"""


def install():
    os.makedirs(LAUNCH_DIR, exist_ok=True)

    plist_content = PLIST_TEMPLATE.format(
        python   = PYTHON,
        reminder = REMINDER,
        log_out  = LOG_OUT,
        log_err  = LOG_ERR,
        work_dir = SCRIPT_DIR,
    )

    # Unload first if already installed (ignore errors)
    subprocess.run(['launchctl', 'unload', PLIST_DEST],
                   capture_output=True)

    with open(PLIST_DEST, 'w') as f:
        f.write(plist_content)

    result = subprocess.run(['launchctl', 'load', PLIST_DEST],
                            capture_output=True, text=True)
    if result.returncode != 0:
        print(f"❌  Failed to load: {result.stderr.strip()}")
        raise SystemExit(1)

    print("✅  Reminder schedule installed.")
    print(f"   Runs every day at 8:00 AM from: {SCRIPT_DIR}")
    print(f"   Logs: {LOG_OUT}")
    print()
    print("To test right now, run:")
    print(f"   python3 registration_reminder.py --date YYYY-MM-DD")
    print("   (replace YYYY-MM-DD with a date 2 days before a camp's registration date)")
    print()
    print("To uninstall: python3 setup_reminders.py --uninstall")


def uninstall():
    if not os.path.exists(PLIST_DEST):
        print("ℹ️   Reminder schedule is not installed.")
        return

    subprocess.run(['launchctl', 'unload', PLIST_DEST], capture_output=True)
    os.remove(PLIST_DEST)
    print("✅  Reminder schedule removed.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--uninstall', action='store_true',
                        help='Remove the scheduled reminder')
    args = parser.parse_args()

    if args.uninstall:
        uninstall()
    else:
        install()
