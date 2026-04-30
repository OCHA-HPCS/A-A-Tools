"""Register (or remove) a Windows Task Scheduler job for the daily IDA pipeline.

Usage:
    python scripts/schedule_daily.py                          # Register at 06:00 UTC
    python scripts/schedule_daily.py --time 08:00             # Register at 08:00 local
    python scripts/schedule_daily.py --sharepoint "C:/path"   # With SharePoint output
    python scripts/schedule_daily.py --remove                 # Unregister the task

Requires: Administrator privileges (or at least permission to create tasks).
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

TASK_NAME = "A-A-Tools-IDA-Daily"
BASE_DIR = Path(__file__).resolve().parent.parent
BAT_PATH = BASE_DIR / "scripts" / "run_daily_ida.bat"
LOG_DIR = BASE_DIR / "logs"


def register_task(run_time="06:00", sharepoint_dir=None):
    """Create a daily Windows Scheduled Task."""
    LOG_DIR.mkdir(exist_ok=True)

    # If user specified a SharePoint dir, patch the bat file
    if sharepoint_dir:
        bat_text = BAT_PATH.read_text(encoding="utf-8")
        bat_text = bat_text.replace(
            'set "SHAREPOINT_DIR="',
            f'set "SHAREPOINT_DIR={sharepoint_dir}"'
        )
        BAT_PATH.write_text(bat_text, encoding="utf-8")
        print(f"  Updated bat file with SharePoint dir: {sharepoint_dir}")

    # schtasks command
    cmd = [
        "schtasks", "/Create",
        "/TN", TASK_NAME,
        "/TR", f'"{BAT_PATH}"',
        "/SC", "DAILY",
        "/ST", run_time,
        "/F",  # force overwrite if exists
        "/RL", "HIGHEST",
    ]
    print(f"  Registering task '{TASK_NAME}' to run daily at {run_time}...")
    print(f"  Command: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print(f"  Task registered successfully.")
        print(f"  Log file: {LOG_DIR / 'kobo_pipeline.log'}")
    else:
        print(f"  Error: {result.stderr.strip()}")
        print("  Try running as Administrator, or create the task manually:")
        print(f"    Task Scheduler > Create Basic Task")
        print(f"    Name: {TASK_NAME}")
        print(f"    Trigger: Daily at {run_time}")
        print(f"    Action: Start a program > {BAT_PATH}")
        sys.exit(1)


def remove_task():
    """Remove the scheduled task."""
    cmd = ["schtasks", "/Delete", "/TN", TASK_NAME, "/F"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        print(f"  Task '{TASK_NAME}' removed.")
    else:
        print(f"  Error: {result.stderr.strip()}")


def main():
    parser = argparse.ArgumentParser(description="Register daily IDA pipeline task")
    parser.add_argument("--time", default="06:00",
                        help="Local time to run (HH:MM), default 06:00")
    parser.add_argument("--sharepoint", type=str, default=None,
                        help="SharePoint sync folder path")
    parser.add_argument("--remove", action="store_true",
                        help="Remove the scheduled task")
    args = parser.parse_args()

    if args.remove:
        remove_task()
    else:
        register_task(args.time, args.sharepoint)


if __name__ == "__main__":
    main()
