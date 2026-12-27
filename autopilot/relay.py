"""The relay: a scheduler that keeps itself going, so posting doesn't depend on
GitHub's own cron (which can be late or silent).

Each relay run (relay.yml) first queues the next relay run, then waits up to
30 minutes, re-reading the repository every 5 minutes. When something is due
it prints the step for the workflow to start:

  publish     an approved post's time (or retry time) has come
  make-week   Sunday 6 PM has passed and next week's posts don't exist yet
  learn       Monday 9:30 AM has passed and results haven't been read since
  health      the daily health check hasn't run in 24 hours

Decisions come from the files in data/, not from the clock alone, so a missed
relay run is made up on the next one, and a step can't run twice for the same
week. Usage (from the repository root):

  python -m autopilot.relay tick [--max-wait 1800]   wait, then print the due step
  python -m autopilot.relay plan                     print what's due next, no waiting
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

from . import config
from .store import Store, now, read_json, write_json

MAKE_WEEK_AT = (6, 18, 0)   # Sunday (weekday 6), 18:00 local
LEARN_AT = (0, 9, 30)       # Monday (weekday 0), 09:30 local
HEALTH_EVERY = timedelta(hours=24)
LATE_WINDOW = timedelta(hours=6)
PRIORITY = ["publish", "make-week", "learn", "health"]


def state_file(settings):
    return settings.data_dir / "relay_state.json"


def read_state(settings):
    return read_json(state_file(settings), {}) or {}


def mark(settings, key, when=None):
    """Called by the steps themselves (health, learn) when they finish."""
    st = read_state(settings)
    st[key] = (when or now(settings)).isoformat()
    write_json(state_file(settings), st)


def _last_weekly(t_now, weekday, hh, mm):
    """Most recent weekday hh:mm at or before t_now (same time zone as t_now)."""
    d = t_now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    d -= timedelta(days=(d.weekday() - weekday) % 7)
    if d > t_now:
        d -= timedelta(days=7)
    return d


def stopped():
    return (os.environ.get("AUTOPILOT_STOP") or "").lower() == "yes"


def events(settings, t_now=None):
    """Returns {step: due_time} for the next time each step is due.
    A due_time at or before now means "due now"."""
    t_now = t_now or now(settings)
    out = {}
    accounts = [config.load(data_dir=settings.data_dir, account=n, now=settings.now_override)
                for n in config.account_names(settings.raw)] or [settings]

    # publish: earliest approved post (by slot or retry time), or a post left mid-publish, on any account
    if not stopped():
        best = None
        for _, p in (x for a in accounts for x in Store(a).all_posts()):
            st = p.get("status")
            if st == "publishing":
                due = t_now
            elif st == "approved":
                due = datetime.fromisoformat(p["when"])
                if p.get("retry_after"):
                    due = max(due, datetime.fromisoformat(p["retry_after"]))
            else:
                continue
            best = due if best is None else min(best, due)
        if best is not None:
            out["publish"] = best

    # make-week: after Sunday 18:00, if the following week doesn't exist yet on some account
    last_sun = _last_weekly(t_now, *MAKE_WEEK_AT)
    target = (last_sun.date() + timedelta(days=7)).isoformat()
    def made(a):  # a copy account with nothing to copy that week still has its plan.json
        return Store(a).post_dirs(target) or (Store(a).week_dir(target) / "plan.json").exists()
    if all(made(a) for a in accounts):
        out["make-week"] = last_sun + timedelta(days=7)
    else:
        out["make-week"] = last_sun

    # learn: after Monday 09:30, if results haven't been read since
    st = read_state(settings)
    last_mon = _last_weekly(t_now, *LEARN_AT)
    learned = datetime.fromisoformat(st["last_learn_at"]) if st.get("last_learn_at") else None
    out["learn"] = last_mon + timedelta(days=7) if learned and learned >= last_mon else last_mon

    # health: once a day
    checked = datetime.fromisoformat(st["last_health_at"]) if st.get("last_health_at") else None
    out["health"] = checked + HEALTH_EVERY if checked else t_now
    return out


def due_now(settings, t_now=None):
    t_now = t_now or now(settings)
    ev = events(settings, t_now)
    for step in PRIORITY:
        if step in ev and ev[step] <= t_now:
            return step, ev
    return None, ev


def _sync_repo():
    """Bring the checkout up to date with the latest committed state."""
    try:
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "HEAD"], check=True, timeout=120)
        subprocess.run(["git", "reset", "-q", "--hard", "FETCH_HEAD"], check=True, timeout=60)
    except Exception as e:  # keep going on the old state rather than stop the relay
        print(f"relay: couldn't refresh the repository ({e}); using what's checked out", flush=True)


def _autopilot_busy():
    """True while a Social Autopilot run is running or queued, so the relay
    doesn't start the same step again before the last one has saved its state."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return False
    total = 0
    for status in ("in_progress", "queued"):
        try:
            r = subprocess.run(["gh", "api", f"repos/{repo}/actions/workflows/autopilot.yml/runs?status={status}&per_page=5",
                                "--jq", ".total_count"], capture_output=True, text=True, timeout=60)
            total += int(r.stdout.strip() or 0)
        except Exception:
            pass
    return total > 0


def _last_run_blocked():
    """The newest Social Autopilot run, if it was refused or held by GitHub in the
    last 15 minutes (for example 'action_required'). Starting the step again would
    only be refused again, so the relay waits and raises an alert instead."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return None
    try:
        r = subprocess.run(["gh", "api", f"repos/{repo}/actions/workflows/autopilot.yml/runs?per_page=1",
                            "--jq", ".workflow_runs[0] | [.conclusion // \"\", .created_at] | @tsv"],
                           capture_output=True, text=True, timeout=60)
        concl, created = (r.stdout.strip().split("\t") + [""])[:2]
    except Exception:
        return None
    if concl not in ("action_required", "startup_failure"):
        return None
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(created.replace("Z", "+00:00"))).total_seconds()
    except ValueError:
        return None
    return concl if age < 900 else None


def tick(max_wait=1800, poll=300, sync=True):
    start = time.monotonic()
    while True:
        if sync:
            _sync_repo()
        settings = config.load()
        t_now = now(settings)
        step, ev = due_now(settings, t_now)
        left = max_wait - (time.monotonic() - start)
        if step:
            blocked = _last_run_blocked()
            if blocked:
                print(f"relay: GitHub held the last Social Autopilot run ({blocked}); not starting it again", flush=True)
                time.sleep(max(left, 0))
                raise SystemExit(f"GitHub is holding Social Autopilot runs ({blocked}); see the Actions tab")
            if _autopilot_busy():
                if left <= 60:
                    print("relay: a run is still going; the next relay run will pick this up", flush=True)
                    return None
                time.sleep(60)
                continue
            print(f"relay: {step} is due (since {ev[step]:%a %d %b %H:%M %Z})", flush=True)
            return step
        nxt = min(ev.values())
        print(f"relay: nothing due; next is {min(ev, key=ev.get)} at {nxt:%a %d %b %H:%M %Z}", flush=True)
        if left <= 0:
            return None
        wait = min((nxt - t_now).total_seconds(), poll, left)
        time.sleep(max(wait, 5))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="autopilot.relay")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--max-wait", type=int, default=1800)
    t.add_argument("--no-sync", action="store_true")
    sub.add_parser("plan")
    args = ap.parse_args(argv)
    if args.cmd == "plan":
        settings = config.load()
        step, ev = due_now(settings)
        print(json.dumps({"due_now": step, "next": {k: v.isoformat() for k, v in sorted(ev.items(), key=lambda kv: kv[1])},
                          "stop_switch": stopped()}, indent=2))
        return
    step = tick(args.max_wait, sync=not args.no_sync)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"step={step or ''}\n")


if __name__ == "__main__":
    sys.exit(main())
