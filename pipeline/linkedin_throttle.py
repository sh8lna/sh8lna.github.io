#!/usr/bin/env python3
"""Persistent, fail-closed throttle for LinkedIn in the Shoghlna ingest pass."""
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

STATE_PATH_DEFAULT = "/workspace/sh8lna-linkedin-throttle.json"
CAIRO = ZoneInfo("Africa/Cairo")
UTC = dt.timezone.utc


def state_path():
    return Path(os.environ.get("SH8LNA_LINKEDIN_THROTTLE_STATE", STATE_PATH_DEFAULT))


def now_utc():
    return dt.datetime.now(UTC)


def parse_utc(value):
    if not value:
        return None
    value = str(value)
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include a timezone")
    return parsed.astimezone(UTC)


def fmt_utc(value):
    return value.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_state():
    path = state_path()
    with path.open("r", encoding="utf-8") as f:
        state = json.load(f)
    if not isinstance(state, dict):
        raise ValueError("state is not a JSON object")
    if not isinstance(state.get("daily_hour_cairo"), int) or not 0 <= state["daily_hour_cairo"] <= 23:
        raise ValueError("daily_hour_cairo is missing or invalid")
    if not state.get("pause_until_utc"):
        raise ValueError("pause_until_utc is missing")
    parse_utc(state["pause_until_utc"])
    if state.get("last_attempt_at_utc"):
        parse_utc(state["last_attempt_at_utc"])
    if state.get("last_429_at_utc"):
        parse_utc(state["last_429_at_utc"])
    if not isinstance(state.get("disabled"), bool):
        raise ValueError("disabled flag is missing or invalid")
    return state


def save_state(state):
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, path)
        # Treat a state write as successful only after the exact state can be
        # read back. The caller records an attempt before any LinkedIn request.
        with path.open("r", encoding="utf-8") as f:
            persisted = json.load(f)
        if persisted != state:
            raise OSError("throttle state read-back did not match")
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def eligibility(state, now):
    if state["disabled"]:
        return False, "LinkedIn permanently disabled after a 429 at daily cadence"
    pause_until = parse_utc(state["pause_until_utc"])
    if now < pause_until:
        return False, "LinkedIn paused through " + state["pause_until_utc"]
    local = now.astimezone(CAIRO)
    if local.hour != state["daily_hour_cairo"]:
        return False, "LinkedIn runs only in the daily %02d:00 Cairo pass" % state["daily_hour_cairo"]
    last = parse_utc(state.get("last_attempt_at_utc"))
    if last and now - last < dt.timedelta(hours=24):
        return False, "LinkedIn skipped because the prior attempt was less than 24 hours ago"
    return True, "LinkedIn is eligible in today's daily slot"


def mark_attempt():
    state = load_state()
    now = now_utc()
    allowed, reason = eligibility(state, now)
    if not allowed:
        print(reason)
        return 1
    state["last_attempt_at_utc"] = fmt_utc(now)
    state["last_attempt_local_date"] = now.astimezone(CAIRO).date().isoformat()
    save_state(state)
    print("LinkedIn attempt recorded for " + state["last_attempt_at_utc"])
    return 0


def mark_rate_limited():
    state = load_state()
    now = now_utc()
    state["last_429_at_utc"] = fmt_utc(now)
    state["last_429_local_date"] = now.astimezone(CAIRO).date().isoformat()
    pause_until = parse_utc(state["pause_until_utc"])
    if now >= pause_until:
        state["disabled"] = True
        state["disabled_reason"] = "HTTP 429 after the post-pause daily attempt"
        print("LinkedIn disabled after a 429 at daily cadence")
    else:
        print("LinkedIn 429 recorded during the current pause")
    save_state(state)


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("eligible", "mark-attempt", "mark-429", "status"))
    args = parser.parse_args(argv)
    try:
        state = load_state()
        if args.command == "eligible":
            allowed, reason = eligibility(state, now_utc())
            print(reason)
            return 0 if allowed else 1
        if args.command == "mark-attempt":
            return mark_attempt()
        if args.command == "mark-429":
            mark_rate_limited()
            return 0
        print(json.dumps(state, ensure_ascii=False, sort_keys=True))
        return 0
    except Exception as exc:
        print("LinkedIn throttle state unavailable; failing closed:", type(exc).__name__)
        return 2


if __name__ == "__main__":
    sys.exit(main())
