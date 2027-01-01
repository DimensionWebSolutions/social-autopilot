"""Command line for Social Autopilot. Every command is a dry run unless live
posting is fully switched on (see config.yaml).

  python -m autopilot week               research + plan + make + review next week
  python -m autopilot approve --week D   approve a reviewed week (manual approval mode)
  python -m autopilot publish [--live]   post whatever is approved and due
  python -m autopilot learn              read results and update the planner's weights
  python -m autopilot status             where everything stands
  python -m autopilot demo               full end-to-end dry run with simulated results
  python -m autopilot check-setup        list what's missing before live posting
  python -m autopilot health             daily check: token, expiry, media links, approvals, relay
"""
import argparse
import os
import shutil
import sys
from datetime import date, timedelta

from . import config
from .agents import analyst, creator, planner, publisher, research, reviewer
from . import relay
from .platforms.base import get_platform
from .platforms.instagram import Instagram, InstagramError
from .render.sheet import contact_sheet, summary_md
from .store import Store, now, read_json, write_json


def log(msg):
    print(msg, flush=True)


def write_alert(title, problems):
    """Saves problems where the workflow's alert step picks them up (a GitHub issue)."""
    path = os.environ.get("ALERT_FILE")
    if not path or not problems:
        return
    with open(path, "a") as f:
        f.write(f"**{title}**\n\n" + "\n".join(f"- {p}" for p in problems) + "\n\n")


def finish_week(settings, week, research_out=None):
    store = Store(settings)
    plan = read_json(store.week_dir(week) / "plan.json")
    dirs = store.post_dirs(week)
    posts = [store.load_post(d) for d in dirs]
    order = sorted(range(len(posts)), key=lambda i: posts[i]["n"])
    posts, dirs = [posts[i] for i in order], [dirs[i] for i in order]
    wd = store.week_dir(week)
    contact_sheet(week, posts, dirs, wd / "contact-sheet.jpg", settings.get("schedule.slots"))
    (wd / "summary.md").write_text(summary_md(week, plan, posts, research_out))
    log(f"  summary: {wd / 'summary.md'}")


def cmd_week(settings, args):
    week = args.week or planner.next_week_start(settings).isoformat()
    if getattr(args, "if_missing", False) and (Store(settings).post_dirs(week)
                                                or (settings.get("derive_from") and (Store(settings).week_dir(week) / "plan.json").exists())):
        log(f"[{settings.account}] The week of {week} already exists; not making it again. Use redo-posts to change posts.")
        return week
    log(f"== [{settings.account}] Week of {week} ==")
    if settings.get("derive_from"):
        from .agents import crosspost
        crosspost.run(settings, week, log=log)
        return week
    res = None
    if not args.skip_research:
        log("Research agent")
        res = research.run(settings, log=log)
    log("Planner agent")
    planner.run(settings, week, log=log)
    log("Creator agent")
    creator.run(settings, week, log=log)
    log("Reviewer agent")
    reviewer.run(settings, week, log=log)
    finish_week(settings, week, res)
    return week


def cmd_approve(settings, args):
    store = Store(settings)
    week = args.week
    n = 0
    for pd in store.post_dirs(week):
        post = store.load_post(pd)
        if post["status"] == "ready":
            post["status"] = "approved"
            post["approval"] = {"by": args.by, "at": now(settings).isoformat()}
            store.save_post(pd, post)
            n += 1
    write_json(store.week_dir(week) / "approval.json", {"week": week, "by": args.by, "at": now(settings).isoformat(), "posts": n})
    finish_week(settings, week)
    log(f"Approved {n} posts for the week of {week} (by {args.by}). Blocked posts stay blocked.")
    approve_followers(settings, week, args.by)


def approve_followers(settings, week, by):
    """Accounts that copy this one with approval: follow (YouTube Shorts) take the same approval:
    their copies are made if missing, and copies of approved posts are approved too."""
    from .agents import crosspost
    for name in config.account_names(settings.raw):
        acct = config.load(data_dir=settings.data_dir, account=name, now=settings.now_override)
        if acct.get("derive_from") != settings.account or acct.get("approval") != "follow":
            continue
        crosspost.run(acct, week, log=log)
        src, dst = Store(settings), Store(acct)
        approved = {src.load_post(pd)["id"]
                    for pd in src.post_dirs(week) if src.load_post(pd)["status"] in ("approved", "posted")}
        m = 0
        for pd in dst.post_dirs(week):
            post = dst.load_post(pd)
            if post["status"] == "ready" and post["id"] in approved:
                post["status"] = "approved"
                post["approval"] = {"by": f"{by} (follows {settings.account})", "at": now(settings).isoformat()}
                dst.save_post(pd, post)
                m += 1
        log(f"  {name}: {m} copies approved with the week of {week}")


def cmd_publish(settings, args):
    locks = settings.live_lock_report()
    log(f"[{settings.account} · {settings.platform}] live locks: " + ", ".join(f"{k}: {'open' if v else 'closed'}" for k, v in locks.items()))
    log("Mode: LIVE" if settings.is_live else "Mode: dry run (nothing is sent)")
    problems = []
    publisher.run(settings, simulate=args.simulate, log=log, problems=problems)
    if problems:
        write_alert(f"Publishing problems ({settings.account})", problems)
        return 1
    return 0


def cmd_publish_now(settings, args):
    """Posts one approved post right away, ahead of its slot (it won't post again later)."""
    log("Mode: LIVE" if settings.is_live else "Mode: dry run (nothing is sent to Instagram)")
    done = publisher.run(settings, log=log, only=args.post)
    if not done:
        log(f"Nothing posted: {args.post} isn't an approved post that's waiting.")
        sys.exit(1)


def cmd_learn(settings, args):
    analyst.run(settings, simulate=args.simulate, log=log)
    if not args.simulate:
        relay.mark(settings, "last_learn_at")


def cmd_health(settings, args):
    """Daily health check. Anything listed under problems opens an alert issue."""
    import requests
    from datetime import datetime, timedelta, timezone
    from .agents.publisher import media_urls, stopped
    problems, notes = [], []
    t_now = now(settings)
    if stopped():
        notes.append("STOP switch is on: nothing will post until the 'stop' issue is closed")
    locks = settings.live_lock_report()
    closed = [k for k, v in locks.items() if not v]
    if closed:
        problems.append("Live posting is off (closed: " + ", ".join(closed) + ")")
    ig = get_platform(settings)
    log(f"== [{settings.account} · {settings.platform}] ==")
    setup = ig.check_ready()
    problems += setup
    if not setup:
        try:
            me = ig.whoami()
            notes.append(f"Instagram key works for @{me.get('username')} ({me.get('media_count')} posts)")
        except InstagramError as e:
            problems.append(f"Instagram key doesn't work: {e}")
        try:
            info = ig.token_info()
            if info is None:
                notes.append("Key expiry: not readable for this kind of key")
            else:
                if not info["valid"]:
                    problems.append("Meta says the Instagram key is no longer valid")
                for key, label in (("expires_at", "Key"), ("data_access_expires_at", "Data access")):
                    ts = info[key]
                    if not ts:
                        if key == "expires_at":
                            notes.append("Key never expires")
                        continue
                    when = datetime.fromtimestamp(ts, timezone.utc).astimezone(settings.tz)
                    days = (when - t_now).days
                    line = f"{label} expires {when:%a %d %b %Y %H:%M} ({days} days)"
                    (problems if days < 10 else notes).append(line + (": renew it soon" if days < 10 else ""))
        except InstagramError:
            info = None
        if info is None:
            # Meta only shows this key's expiry to the app's owner, so fall back to the
            # date the key was added (config.yaml) and assume Meta's usual 60 days.
            added = settings.get("token_added") or (settings.get("platforms.instagram.token_added") if settings.is_default_account else None)
            if added:
                from datetime import date
                exp = date.fromisoformat(str(added)) + timedelta(days=60)
                days = (exp - t_now.date()).days
                line = f"Key added {added}; if it's a 60-day key it expires about {exp:%a %d %b %Y} ({days} days)"
                (problems if days < 10 else notes).append(line + (": replace it soon" if days < 10 else ""))
            else:
                notes.append("Key expiry unknown: set token_added for this account in config.yaml")
        try:
            lim = ig.publishing_limit().get("data", [{}])
            if lim:
                notes.append(f"Posts published through the API in the last 24 h: {lim[0].get('quota_usage', '?')} of 100")
        except InstagramError:
            pass
    store = Store(settings)
    soon = t_now + timedelta(hours=48)
    checked = 0
    for _, p in store.all_posts():
        when = datetime.fromisoformat(p["when"])
        if p.get("status") == "approved" and t_now - timedelta(hours=6) <= when <= soon:
            for u in media_urls(settings, p):
                try:
                    code = requests.head(u, timeout=30, allow_redirects=True).status_code
                except requests.RequestException as e:
                    code = type(e).__name__
                checked += 1
                if code != 200:
                    problems.append(f"Image or video for {p['id']} isn't online ({code}): {u}")
        if p.get("status") == "ready" and t_now <= when <= t_now + timedelta(hours=36):
            problems.append(f"{p['id']} is due {when:%a %d %b %H:%M} but the week of {p['week']} isn't approved yet")
    notes.append(f"Media links checked for the next 48 hours: {checked}")
    upcoming = sorted(datetime.fromisoformat(p["when"]) for _, p in store.all_posts()
                      if p.get("status") == "approved" and datetime.fromisoformat(p["when"]) >= t_now)
    notes.append(f"Next post: {upcoming[0]:%a %d %b %H:%M}" if upcoming else "No approved posts waiting")
    last_relay = os.environ.get("RELAY_LAST_RUN_AT")
    if last_relay:
        age = datetime.now(timezone.utc) - datetime.fromisoformat(last_relay.replace("Z", "+00:00"))
        if age > timedelta(minutes=90):
            problems.append(f"The relay scheduler last ran {int(age.total_seconds() // 60)} minutes ago; restarting it")
        else:
            notes.append(f"Relay scheduler last started {int(age.total_seconds() // 60)} minutes ago")
    if settings.is_default_account:
        relay.mark(settings, "last_health_at")
    log("Health check " + t_now.strftime("%a %d %b %Y %H:%M %Z"))
    for n in notes:
        log("  ok: " + n)
    for p in problems:
        log("  PROBLEM: " + p)
    if problems:
        write_alert(f"Daily health check found problems ({settings.account})", problems)
        return 1
    return 0


def cmd_status(settings, args):
    store = Store(settings)
    rows = store.all_posts()
    if not rows:
        log("No posts yet. Run: python -m autopilot week")
        return
    for _, p in rows:
        extra = ""
        if p.get("insights"):
            extra = f" score {p['insights']['score']}" + (" (simulated)" if p["insights"].get("simulated") else "")
        log(f"{p['week']}  {p['when'][5:16]}  {p['status']:9s} {p['format']:8s} {p['title'][:55]}{extra}")


def cmd_check_setup(settings, args):
    problems = get_platform(settings).check_ready()
    if not settings.secret("ANTHROPIC_API_KEY"):
        log("ANTHROPIC_API_KEY not set: new weeks come from the content bank or are written in chat; Shorts use the no-AI fact check")
    if settings.get("voice.elevenlabs_voice_id") and not settings.secret("ELEVENLABS_API_KEY"):
        problems.append("ELEVENLABS_API_KEY not set: Reels will have no voiceover")
    for k, v in settings.live_lock_report().items():
        if not v:
            problems.append(f"Live lock closed: {k}")
    log("Ready for live posting." if not problems else "Not ready yet:\n- " + "\n- ".join(problems))


def cmd_redo(settings, args):
    """Rewrites chosen posts (e.g. after a fact changed) and reviews them again."""
    from .facts import Facts
    from .llm import LLM
    store = Store(settings)
    plan = read_json(store.week_dir(args.week) / "plan.json")
    by_n = {it["n"]: it for it in plan["items"]}
    facts = Facts(settings.path(settings.get("brand.facts_file")))
    llm, lib = LLM(settings), creator.library(settings)
    notes = [args.note] if args.note else ["Rewrite using only the current approved facts."]
    for n in [int(x) for x in args.posts.split(",") if x.strip()]:
        for pd in store.post_dirs(args.week):
            if store.load_post(pd)["n"] == n:
                shutil.rmtree(pd)
        creator.make_one(settings, store, facts, by_n[n], llm, lib, args.week, log, fix_notes=notes)
        log(f"  redo: rewrote post {n:02d}")
    reviewer.run(settings, args.week, log=log)
    finish_week(settings, args.week)


def cmd_rerender(settings, args):
    """Redraws a week's images from the saved copy (after a design fix). Copy is unchanged."""
    store = Store(settings)
    for pd in store.post_dirs(args.week):
        post = store.load_post(pd)
        if post["status"] in ("posted", "approved"):
            continue
        creator.design(settings, post, pd, log)
        post["status"] = "made"
        store.save_post(pd, post)
    reviewer.run(settings, args.week, log=log)
    finish_week(settings, args.week)


def cmd_verify_instagram(settings, args):
    """Checks the Instagram secrets work, without posting anything."""
    ig = get_platform(settings)
    missing = [p for p in ig.check_ready() if "secret" in p]
    if missing:
        log("Can't check yet: " + "; ".join(missing))
        sys.exit(1)
    log("Token: " + ig.token_kind())
    me = ig.whoami()
    log(f"Instagram token works for @{me.get('username')} ({me.get('media_count')} posts).")
    lim = ig.publishing_limit()
    log(f"Publishing limit check: {lim.get('data', lim)}")


def cmd_refresh_token(settings, args):
    """Extends the long-lived Instagram token. The new token is written only to the
    runner's temporary folder (never printed or committed) for the next step to save."""
    import os
    if not settings.is_live:
        log("Live posting is off; token refresh skipped.")
        return
    res = Instagram(settings).refresh_token()
    tmp = os.environ.get("RUNNER_TEMP")
    if tmp and res.get("access_token"):
        path = os.path.join(tmp, "ig_token")
        with open(path, "w") as f:
            f.write(res["access_token"])
        os.chmod(path, 0o600)
    days = int(res.get("expires_in", 0)) // 86400
    log(f"Instagram token extended; valid for about {days} more days.")


def cmd_demo(settings, args):
    """Full loop in a throwaway data folder: plan, make, review, approve,
    simulated posting, simulated results, then the next week's plan shifts."""
    out = settings.data_dir
    if out.exists() and any(out.iterdir()):
        if out.parts[-2:] != ("demo", "data"):
            raise SystemExit(f"Refusing to clear {out}; the demo only clears demo/data")
        shutil.rmtree(out)
        out.mkdir(parents=True)
    start = planner.next_week_start(settings)
    week = start.isoformat()
    args.week, args.skip_research = week, args.skip_research
    cmd_week(settings, args)
    log("\n== You approve the week ==")
    args.by = "demo (stands in for you)"
    cmd_approve(settings, args)
    log("\n== The week runs: publisher wakes every 30 minutes ==")
    settings.now_override = (start + timedelta(days=7)).isoformat() + "T00:00:00"
    publisher.run(settings, simulate=True, log=log)
    log("\n== Analyst reads results (SIMULATED numbers) ==")
    analyst.run(settings, simulate=True, log=log)
    log("\n== Planner uses what it learned for the following week ==")
    nxt = (start + timedelta(days=7)).isoformat()
    plan2 = planner.run(settings, nxt, log=log)
    for it in plan2["items"]:
        log(f"  {it['n']:02d} {it['when'][5:16]} {it['format']:8s} {it['pillar']:10s} {it['title'][:50]}")
    finish_week(settings, week)
    log(f"\nDemo finished. Look in {out}/weeks/{week}/ (summary.md, contact-sheet.jpg, posts/).")


def cmd_fact_check(settings, args):
    """Runs the live fact check on a week's approved Shorts without uploading anything."""
    yt, store, held = get_platform(settings), Store(settings), 0
    for pd in store.post_dirs(args.week):
        post = store.load_post(pd)
        if post.get("status") != "approved":
            continue
        try:
            yt.live_fact_check(post)
            log(f"PASS {post['id']}: " + "; ".join((post.get("live_fact_check") or {}).get("notes", [])))
        except Exception as e:
            held += 1
            log(f"HOLD {post['id']}: {e}")
    return 1 if held else 0


def cmd_verify_youtube(settings, args):
    """Checks a YouTube account's key and shows its channel. Uploads nothing."""
    yt = get_platform(settings)
    problems = yt.check_ready()
    if problems:
        log("Not ready: " + "; ".join(problems))
        return 1
    me = yt.whoami()
    log(f"Key works for the YouTube channel '{me['username']}' ({me['media_count']} videos, id {me.get('id')})")
    if yt.user_id and me.get("id") != yt.user_id:
        log(f"Wrong channel: this account expects {yt.user_id}. Make the key again and pick the right channel.")
        return 1
    return 0


def cmd_meta_check(settings, args):
    """Checks the permanent Meta key and lists the Pages it can post to. Posts nothing."""
    import json
    from . import meta
    res = meta.check(settings.get("platforms.facebook.api_version") or settings.get("platforms.instagram.api_version", "v27.0"))
    log(json.dumps(res, indent=2))
    (settings.data_dir / "meta_check.json").write_text(json.dumps(res, indent=2) + "\n")
    if res.get("key_set"):
        try:
            prof = meta.profiles(settings.get("platforms.facebook.api_version") or settings.get("platforms.instagram.api_version", "v27.0"))
            (settings.data_dir / "meta_profiles.json").write_text(json.dumps(prof, indent=2, ensure_ascii=False) + "\n")
            log(f"Saved profiles for {len(prof)} Pages")
        except RuntimeError as e:
            log(f"Couldn't read profiles: {e}")
    return 0 if res.get("key_set") and res.get("pages") else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="autopilot", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="path to config.yaml")
    ap.add_argument("--data", help="data folder (default: data/)")
    ap.add_argument("--live", action="store_true", help="allow live posting (also needs config + AUTOPILOT_LIVE=yes)")
    ap.add_argument("--account", help="one account from config.yaml (default: every enabled account for week, publish, learn, health and status; axonscape for the rest)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("week"); w.add_argument("--week"); w.add_argument("--skip-research", action="store_true")
    w.add_argument("--if-missing", action="store_true", help="skip if the week already exists (used by the schedulers)")
    a = sub.add_parser("approve"); a.add_argument("--week", required=True); a.add_argument("--by", default="owner")
    p = sub.add_parser("publish"); p.add_argument("--simulate", action="store_true", help=argparse.SUPPRESS)
    l = sub.add_parser("learn"); l.add_argument("--simulate", action="store_true", help=argparse.SUPPRESS)
    sub.add_parser("status")
    sub.add_parser("check-setup")
    sub.add_parser("health")
    d = sub.add_parser("demo"); d.add_argument("--skip-research", action="store_true")
    sub.add_parser("research")
    sub.add_parser("refresh-token")
    sub.add_parser("verify-instagram")
    sub.add_parser("meta-check")
    sub.add_parser("verify-youtube")
    fc = sub.add_parser("fact-check"); fc.add_argument("--week", required=True)
    pn = sub.add_parser("publish-now"); pn.add_argument("--post", required=True)
    rr = sub.add_parser("rerender"); rr.add_argument("--week", required=True)
    r = sub.add_parser("redo"); r.add_argument("--week", required=True); r.add_argument("--posts", required=True); r.add_argument("--note")
    args = ap.parse_args(argv)
    if args.cmd == "demo" and not args.data:
        args.data = "demo/data"
    settings = config.load(args.config, (config.ROOT / args.data) if args.data else None, live=args.live)
    cmds = {"week": cmd_week, "approve": cmd_approve, "publish": cmd_publish, "learn": cmd_learn,
            "status": cmd_status, "check-setup": cmd_check_setup, "demo": cmd_demo,
            "refresh-token": cmd_refresh_token, "verify-instagram": cmd_verify_instagram, "redo": cmd_redo,
            "publish-now": cmd_publish_now, "rerender": cmd_rerender, "health": cmd_health, "meta-check": cmd_meta_check, "verify-youtube": cmd_verify_youtube, "fact-check": cmd_fact_check,
            "research": lambda s, a: research.run(s, log=log)}
    # These run for every enabled account unless --account names one.
    per_account = {"week", "publish", "learn", "health", "status"}
    if args.cmd in per_account and not args.account and args.cmd != "demo":
        names = config.account_names(settings.raw)
    else:
        names = [args.account or config.DEFAULT_ACCOUNT]
    failed = 0
    for name in names:
        s = config.load(args.config, (config.ROOT / args.data) if args.data else None, live=args.live, account=name)
        if args.cmd == "week" and s.get("derive_from") and s.get("derive_from") not in names and not args.account:
            log(f"[{name}] skipped: its source account isn't enabled")
            continue
        try:
            rc = cmds[args.cmd](s, args)
        except SystemExit as e:  # one account's failure shouldn't stop the others
            rc = e.code if isinstance(e.code, int) else 1
            if len(names) == 1:
                raise
        failed += 1 if isinstance(rc, int) and rc else 0
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
