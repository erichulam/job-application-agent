#!/usr/bin/env python3
"""Session state tracker for job application automation.

Tracks operational state across Claude Code conversation boundaries.
A new conversation reads session_state.json to know exactly where
the last session left off.

Usage:
    python3 session_tracker.py status                          # Read current state (JSON)
    python3 session_tracker.py start <platform>                # Start session, reset daily if new day
    python3 session_tracker.py applied "Company" "Title" "id"  # Record application
    python3 session_tracker.py searched "keyword" "work_type"  # Record keyword searched
    python3 session_tracker.py error "message"                 # Record error
    python3 session_tracker.py clear_error                     # Clear last error
    python3 session_tracker.py rate_limited                    # Record rate limit hit
    python3 session_tracker.py clear_rate_limit                # Clear rate limit
    python3 session_tracker.py summary                         # One-line human summary
"""

import json
import sys
import fcntl
from pathlib import Path
from datetime import datetime, timedelta

BASE_DIR = Path(__file__).parent
STATE_FILE = BASE_DIR / "session_state.json"
LOG_FILE = BASE_DIR / "applications_log.json"

DEFAULT_STATE = {
    "last_session_date": None,
    "apps_today": 0,
    "total_apps": 0,
    "last_applied_job": None,
    "rate_limited": False,
    "rate_limited_since": None,
    "linkedin_js_enabled": True,
    "last_error": None,
    "keywords_searched_today": [],
    "companies_applied_today": [],
    "platform": None,
    "session_started_at": None,
}


def read_state():
    if not STATE_FILE.exists():
        return dict(DEFAULT_STATE)
    try:
        with open(STATE_FILE, "r") as f:
            fcntl.flock(f, fcntl.LOCK_SH)
            state = json.load(f)
            fcntl.flock(f, fcntl.LOCK_UN)
        # Merge with defaults for any missing keys
        for k, v in DEFAULT_STATE.items():
            if k not in state:
                state[k] = v
        return state
    except (json.JSONDecodeError, IOError):
        return dict(DEFAULT_STATE)


def write_state(state):
    with open(STATE_FILE, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        json.dump(state, f, indent=2)
        fcntl.flock(f, fcntl.LOCK_UN)


def get_total_from_log():
    if not LOG_FILE.exists():
        return 0
    try:
        with open(LOG_FILE) as f:
            return len(json.load(f))
    except (json.JSONDecodeError, IOError):
        return 0


def get_apps_this_week():
    """Count applications from the last 7 days."""
    if not LOG_FILE.exists():
        return 0
    try:
        with open(LOG_FILE) as f:
            log = json.load(f)
    except (json.JSONDecodeError, IOError):
        return 0
    cutoff = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    count = 0
    for entry in log:
        date = entry.get("date", entry.get("completed_at", ""))
        if date and date[:10] >= cutoff:
            count += 1
    return count


def reset_daily_if_needed(state):
    today = datetime.now().strftime("%Y-%m-%d")
    if state.get("last_session_date") != today:
        state["apps_today"] = 0
        state["keywords_searched_today"] = []
        state["companies_applied_today"] = []
        state["last_error"] = None
        state["rate_limited"] = False
        state["rate_limited_since"] = None
    state["last_session_date"] = today
    return state


def cmd_status():
    state = read_state()
    state["total_apps"] = get_total_from_log()
    state["apps_this_week"] = get_apps_this_week()
    print(json.dumps(state, indent=2))


def cmd_start(platform):
    state = read_state()
    state = reset_daily_if_needed(state)
    state["platform"] = platform
    state["session_started_at"] = datetime.now().isoformat()
    state["total_apps"] = get_total_from_log()
    write_state(state)
    print(json.dumps({"ok": True, "platform": platform, "apps_today": state["apps_today"]}))


def cmd_applied(company, title, job_id=""):
    state = read_state()
    state = reset_daily_if_needed(state)
    state["apps_today"] += 1
    state["total_apps"] = get_total_from_log()
    state["last_applied_job"] = {
        "company": company,
        "title": title,
        "job_id": job_id,
        "timestamp": datetime.now().isoformat(),
    }
    if company not in state["companies_applied_today"]:
        state["companies_applied_today"].append(company)
    write_state(state)
    print(json.dumps({"ok": True, "apps_today": state["apps_today"], "total": state["total_apps"]}))


def cmd_searched(keyword, work_type="remote"):
    state = read_state()
    state = reset_daily_if_needed(state)
    search_key = f"{keyword}/{work_type}"
    if search_key not in state["keywords_searched_today"]:
        state["keywords_searched_today"].append(search_key)
    write_state(state)
    print(json.dumps({"ok": True, "searches_today": len(state["keywords_searched_today"])}))


def cmd_error(message):
    state = read_state()
    state["last_error"] = {"message": message, "timestamp": datetime.now().isoformat()}
    write_state(state)
    print(json.dumps({"ok": True, "error": message}))


def cmd_clear_error():
    state = read_state()
    state["last_error"] = None
    write_state(state)
    print(json.dumps({"ok": True}))


def cmd_rate_limited():
    state = read_state()
    state["rate_limited"] = True
    state["rate_limited_since"] = datetime.now().isoformat()
    write_state(state)
    print(json.dumps({"ok": True, "rate_limited": True}))


def cmd_clear_rate_limit():
    state = read_state()
    state["rate_limited"] = False
    state["rate_limited_since"] = None
    write_state(state)
    print(json.dumps({"ok": True}))


def cmd_summary():
    state = read_state()
    total = get_total_from_log()
    weekly = get_apps_this_week()
    today = state.get("apps_today", 0)
    searches = len(state.get("keywords_searched_today", []))
    last = state.get("last_applied_job")
    last_str = f"Last: {last['company']} {last['title']}" if last else "No apps yet"
    error_str = f" ERROR: {state['last_error']['message']}" if state.get("last_error") else ""
    rate_str = " RATE LIMITED" if state.get("rate_limited") else ""
    print(f"{today} apps today ({weekly} this week, {total} total). {searches} keywords searched. {last_str}.{error_str}{rate_str}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: session_tracker.py <command> [args...]", file=sys.stderr)
        print("Commands: status, start, applied, searched, error, clear_error, rate_limited, clear_rate_limit, summary", file=sys.stderr)
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "status":
        cmd_status()
    elif cmd == "start":
        cmd_start(sys.argv[2] if len(sys.argv) > 2 else "linkedin")
    elif cmd == "applied":
        if len(sys.argv) < 4:
            print('Usage: session_tracker.py applied "Company" "Title" ["job_id"]', file=sys.stderr)
            sys.exit(1)
        cmd_applied(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "")
    elif cmd == "searched":
        if len(sys.argv) < 3:
            print('Usage: session_tracker.py searched "keyword" ["work_type"]', file=sys.stderr)
            sys.exit(1)
        cmd_searched(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "remote")
    elif cmd == "error":
        cmd_error(sys.argv[2] if len(sys.argv) > 2 else "unknown error")
    elif cmd == "clear_error":
        cmd_clear_error()
    elif cmd == "rate_limited":
        cmd_rate_limited()
    elif cmd == "clear_rate_limit":
        cmd_clear_rate_limit()
    elif cmd == "summary":
        cmd_summary()
    else:
        print(f"Unknown command: {cmd}", file=sys.stderr)
        sys.exit(1)
