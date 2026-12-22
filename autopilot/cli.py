"""Command line for Social Autopilot. Every command is a dry run unless live
posting is fully switched on (see config.yaml).

  python -m autopilot week               research + plan + make + review next week
  python -m autopilot approve --week D   approve a reviewed week (manual approval mode)
  python -m autopilot publish [--live]   post whatever is approved and due
  python -m autopilot learn              read results and update the planner's weights
  python -m autopilot status             where everything stands
  python -m autopilot demo               full end-to-end dry run with simulated results
  python -m autopilot check-setup        list what's missing before live posting
"""
import argparse
import shutil
import sys
from datetime import date, timedelta

from . import config
from .agents import analyst, creator, planner, publisher, research, reviewer
from .platforms.instagram import Instagram
from .render.sheet import contact_sheet, summary_md
from .store import Store, now, read_json, write_json


def log(msg):
    print(msg, flush=True)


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
    log(f"== Week of {week} ==")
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


def cmd_publish(settings, args):
    locks = settings.live_lock_report()
    log("Live locks: " + ", ".join(f"{k}: {'open' if v else 'closed'}" for k, v in locks.items()))
    log("Mode: LIVE" if settings.is_live else "Mode: dry run (nothing is sent to Instagram)")
    publisher.run(settings, simulate=args.simulate, log=log)


def cmd_publish_now(settings, args):
    """Posts one approved post right away, ahead of its slot (it won't post again later)."""
    log("Mode: LIVE" if settings.is_live else "Mode: dry run (nothing is sent to Instagram)")
    done = publisher.run(settings, log=log, only=args.post)
    if not done:
        log(f"Nothing posted: {args.post} isn't an approved post that's waiting.")
        sys.exit(1)


def cmd_learn(settings, args):
    analyst.run(settings, simulate=args.simulate, log=log)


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
    problems = Instagram(settings).check_ready()
    if not settings.secret("ANTHROPIC_API_KEY"):
        problems.append("ANTHROPIC_API_KEY not set: agents will reuse the offline content bank instead of writing new posts")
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
    ig = Instagram(settings)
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


def main(argv=None):
    ap = argparse.ArgumentParser(prog="autopilot", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="path to config.yaml")
    ap.add_argument("--data", help="data folder (default: data/)")
    ap.add_argument("--live", action="store_true", help="allow live posting (also needs config + AUTOPILOT_LIVE=yes)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("week"); w.add_argument("--week"); w.add_argument("--skip-research", action="store_true")
    a = sub.add_parser("approve"); a.add_argument("--week", required=True); a.add_argument("--by", default="owner")
    p = sub.add_parser("publish"); p.add_argument("--simulate", action="store_true", help=argparse.SUPPRESS)
    l = sub.add_parser("learn"); l.add_argument("--simulate", action="store_true", help=argparse.SUPPRESS)
    sub.add_parser("status")
    sub.add_parser("check-setup")
    d = sub.add_parser("demo"); d.add_argument("--skip-research", action="store_true")
    sub.add_parser("research")
    sub.add_parser("refresh-token")
    sub.add_parser("verify-instagram")
    pn = sub.add_parser("publish-now"); pn.add_argument("--post", required=True)
    rr = sub.add_parser("rerender"); rr.add_argument("--week", required=True)
    r = sub.add_parser("redo"); r.add_argument("--week", required=True); r.add_argument("--posts", required=True); r.add_argument("--note")
    args = ap.parse_args(argv)
    if args.cmd == "demo" and not args.data:
        args.data = "demo/data"
    settings = config.load(args.config, (config.ROOT / args.data) if args.data else None, live=args.live)
    {"week": cmd_week, "approve": cmd_approve, "publish": cmd_publish, "learn": cmd_learn,
     "status": cmd_status, "check-setup": cmd_check_setup, "demo": cmd_demo,
     "refresh-token": cmd_refresh_token, "verify-instagram": cmd_verify_instagram, "redo": cmd_redo, "publish-now": cmd_publish_now, "rerender": cmd_rerender, "research": lambda s, a: research.run(s, log=log)}[args.cmd](settings, args)


if __name__ == "__main__":
    main()
