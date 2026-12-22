"""Publisher agent: posts approved posts when their time comes.

Started by the relay (relay.yml) at each post's time, with GitHub's own
schedule as a backup. For each post that is approved and due (its time has
passed, at most `LATE_WINDOW_HOURS` ago), it publishes through the platform
plugin. Dry runs log the exact API calls instead.
Live posting needs all three locks open (see config.yaml).

Safety:
- Kill switch: if AUTOPILOT_STOP=yes (an open "stop" issue by the owner), nothing posts.
- No double posts: a post is marked "publishing" before the API call. If a run
  dies mid-post, the next run checks Instagram for it before trying again.
- Retries: a failed post is tried again 10 minutes later, up to MAX_ATTEMPTS,
  as long as it is still inside its late window. Then it is marked failed.
- Every failure and missed slot is listed in `problems`, which the runner
  turns into an alert issue."""
import os
from datetime import datetime, timedelta

from ..platforms.base import get_platform
from ..platforms.instagram import InstagramError, media_base
from ..store import Store, append_jsonl, now

LATE_WINDOW_HOURS = 6
MAX_ATTEMPTS = 3
RETRY_MINUTES = 10


def media_urls(settings, post):
    base = media_base(settings)
    # Derived posts (e.g. Threads copies of Instagram posts) reuse the source's files.
    rel = post.get("media_rel") or f"{settings.media_prefix()}weeks/{post['week']}/posts/{post['id']}/"
    if post.get("text_only"):
        return []
    if post["format"] == "reel":
        return [base + rel + post["video"], base + rel + post["cover"]]
    return [base + rel + f for f in post["files"]]


def stopped():
    return (os.environ.get("AUTOPILOT_STOP") or "").lower() == "yes"


def effective_time(post):
    """When the post may next be tried: its slot, or its retry time if later."""
    when = datetime.fromisoformat(post["when"])
    ra = post.get("retry_after")
    if ra:
        when = max(when, datetime.fromisoformat(ra))
    return when


def caption_of(post):
    return post["caption"] + ("\n\n" + " ".join(post["hashtags"]) if post.get("hashtags") else "")


def run(settings, simulate=False, log=print, only=None, problems=None):
    """simulate=True (demo only) marks posts as posted with fake ids so the
    analyst can be shown end to end. It never touches the network.
    problems: optional list; failures and missed slots are appended to it."""
    problems = problems if problems is not None else []
    store = Store(settings)
    live = settings.is_live and not simulate
    ig = get_platform(settings)
    t_now = now(settings)
    if stopped() and not simulate:
        log("  publisher: STOP switch is on (an open 'stop' issue). Nothing is posted.")
        return []
    if live:
        setup = ig.check_ready()
        if setup:
            msg = "live posting is on but setup is incomplete: " + "; ".join(setup)
            log("  publisher: " + msg)
            problems.append(msg)
            return []
    done = []
    for pd, post in store.all_posts():
        status = post.get("status")
        if only and post["id"] != only:
            continue

        # A run that died mid-post: check Instagram before trying again.
        if status == "publishing":
            found = None
            if live:
                try:
                    found = ig.find_by_caption(caption_of(post))
                except InstagramError as e:
                    problems.append(f"post {post['id']}: couldn't check whether it already went out ({e})")
                    continue
            if found:
                post["status"] = "posted"
                post["publish"] = {"at": t_now.isoformat(), "media_id": found["id"],
                                   "permalink": found.get("permalink"), "recovered": True}
                store.save_post(pd, post)
                log(f"  publisher: {post['id']} had already gone out ({found.get('permalink')}); marked posted")
                continue
            post["status"] = status = "approved"
            store.save_post(pd, post)

        if status != "approved":
            continue
        when = datetime.fromisoformat(post["when"])
        if effective_time(post) > t_now and not only:
            continue
        if t_now - when > timedelta(hours=LATE_WINDOW_HOURS) and not simulate and not only:
            post["status"] = "missed"
            store.save_post(pd, post)
            msg = f"post {post['id']} missed its {when:%a %d %b %H:%M} slot by more than {LATE_WINDOW_HOURS} hours and was skipped"
            log("  publisher: " + msg)
            problems.append(msg)
            continue
        urls = media_urls(settings, post)
        entry = {"at": t_now.isoformat(), "post": post["id"], "week": post["week"], "live": live,
                 "simulated": simulate, "platform": settings.platform, "account": settings.account}
        if live:
            post["status"] = "publishing"
            post["attempts"] = int(post.get("attempts", 0)) + 1
            store.save_post(pd, post)
        try:
            res = ig.publish(post, urls, dry_run=not live)
        except InstagramError as e:
            entry["error"] = str(e)
            append_jsonl(store.publish_log, entry)
            post["publish"] = {"at": t_now.isoformat(), "error": str(e)}
            attempts = int(post.get("attempts", 1))
            retry_at = t_now + timedelta(minutes=RETRY_MINUTES)
            if attempts < MAX_ATTEMPTS and retry_at - when <= timedelta(hours=LATE_WINDOW_HOURS):
                post["status"] = "approved"
                post["retry_after"] = retry_at.isoformat()
                log(f"  publisher: post {post['id']} failed (try {attempts} of {MAX_ATTEMPTS}): {e}. Trying again at {retry_at:%H:%M}")
                if attempts >= 2:
                    problems.append(f"post {post['id']} failed twice, last error: {e}. One more try at {retry_at:%H:%M}")
            else:
                post["status"] = "failed"
                problems.append(f"post {post['id']} FAILED after {attempts} tries: {e}")
                log(f"  publisher: post {post['id']} FAILED: {e}")
            store.save_post(pd, post)
            continue
        entry.update(media_id=res["media_id"], calls=res["calls"])
        append_jsonl(store.publish_log, entry)
        post.pop("retry_after", None)
        if live:
            post["status"] = "posted"
            post["publish"] = {"at": t_now.isoformat(), "media_id": res["media_id"], "permalink": res["permalink"]}
            log(f"  publisher: posted {post['id']} ({res['permalink']})")
        elif simulate:
            post["status"] = "posted"
            post["publish"] = {"at": when.isoformat(), "media_id": f"SIM-{post['id']}", "simulated": True}
            log(f"  publisher: [simulated] posted {post['id']}")
        else:
            log(f"  publisher: [dry run] would post {post['id']} with {len(res['calls'])} API calls")
        store.save_post(pd, post)
        done.append(post["id"])
    if not done:
        log("  publisher: nothing posted this run")
    return done
