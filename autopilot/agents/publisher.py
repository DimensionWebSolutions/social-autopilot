"""Publisher agent: posts approved posts when their time comes.

Runs every 30 minutes from the scheduler. For each post that is approved and
due (scheduled time has passed, at most `late_window_hours` ago), it publishes
through the platform plugin. Dry runs log the exact API calls instead.
Live posting needs all three locks open (see config.yaml)."""
from datetime import datetime, timedelta

from ..platforms.instagram import Instagram, InstagramError
from ..store import Store, append_jsonl, now

LATE_WINDOW_HOURS = 6


def media_urls(settings, post):
    base = settings.get("platforms.instagram.media_base_url", "").rstrip("/") + "/"
    rel = f"weeks/{post['week']}/posts/{post['id']}/"
    if post["format"] == "reel":
        return [base + rel + post["video"], base + rel + post["cover"]]
    return [base + rel + f for f in post["files"]]


def run(settings, simulate=False, log=print, only=None):
    """simulate=True (demo only) marks posts as posted with fake ids so the
    analyst can be shown end to end. It never touches the network."""
    store = Store(settings)
    live = settings.is_live and not simulate
    ig = Instagram(settings)
    t_now = now(settings)
    if live:
        problems = ig.check_ready()
        if problems:
            log("  publisher: live posting is on but setup is incomplete: " + "; ".join(problems))
            return []
    done = []
    for pd, post in store.all_posts():
        if post.get("status") != "approved":
            continue
        if only and post["id"] != only:
            continue
        when = datetime.fromisoformat(post["when"])
        if when > t_now and not only:
            continue
        if t_now - when > timedelta(hours=LATE_WINDOW_HOURS) and not simulate and not only:
            post["status"] = "missed"
            store.save_post(pd, post)
            log(f"  publisher: post {post['id']} missed its slot by more than {LATE_WINDOW_HOURS} h; skipped")
            continue
        urls = media_urls(settings, post)
        entry = {"at": t_now.isoformat(), "post": post["id"], "week": post["week"], "live": live,
                 "simulated": simulate, "platform": "instagram"}
        try:
            res = ig.publish(post, urls, dry_run=not live)
        except InstagramError as e:
            entry["error"] = str(e)
            append_jsonl(store.publish_log, entry)
            post["publish"] = {"at": t_now.isoformat(), "error": str(e)}
            post["status"] = "failed"
            store.save_post(pd, post)
            log(f"  publisher: post {post['id']} FAILED: {e}")
            continue
        entry.update(media_id=res["media_id"], calls=res["calls"])
        append_jsonl(store.publish_log, entry)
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
        log("  publisher: nothing due")
    return done
