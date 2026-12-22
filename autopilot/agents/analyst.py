"""Analyst agent: reads each post's results and teaches the planner.

Weekly, for posts published at least 48 hours ago, it fetches reach, likes,
comments, saves, shares and views from Instagram. It scores each post
(saves and shares count most, since they signal real value), compares pillars
and formats, and nudges the planner's pillar weights toward what works, within
the limits in config.yaml. Results go to data/learnings.json.

In demo mode it uses made-up numbers, clearly marked simulated, so you can see
the loop work before any real post exists."""
import random
from datetime import datetime, timedelta
from statistics import mean

from ..platforms.base import get_platform
from ..platforms.instagram import InstagramError
from ..store import Store, now, read_json, write_json

MIN_AGE_HOURS = 48


def score(m):
    reach = max(m.get("reach", 0), 1)
    return round((m.get("likes", 0) + 2 * m.get("comments", 0) + 3 * m.get("saved", 0) + 3 * m.get("shares", 0))
                 / reach * 100, 2)


def simulated_metrics(post):
    rng = random.Random(post["id"])
    base = {"proof": 1.25, "education": 1.15, "product": 0.85, "relatable": 1.0}.get(post["pillar"], 1)
    fmt = {"carousel": 1.3, "reel": 1.5, "single": 1.0}.get(post["format"], 1)
    reach = int(rng.uniform(180, 420) * (fmt if post["format"] == "reel" else 1))
    rate = base * fmt * rng.uniform(0.8, 1.2)
    likes = int(reach * 0.045 * rate)
    return {"reach": reach, "views": int(reach * rng.uniform(1.2, 1.6)), "likes": likes,
            "comments": int(likes * 0.08 * rate), "saved": int(reach * 0.012 * rate * (1.6 if post["format"] == "carousel" else 1)),
            "shares": int(reach * 0.006 * rate), "simulated": True}


def run(settings, simulate=False, log=print):
    store = Store(settings)
    ig = get_platform(settings)
    t_now = now(settings)
    fresh = 0
    for pd, post in store.all_posts():
        if post.get("status") != "posted" or not post.get("publish"):
            continue
        posted_at = datetime.fromisoformat(post["publish"]["at"])
        if not simulate and t_now - posted_at < timedelta(hours=MIN_AGE_HOURS):
            continue
        if post.get("insights") and not simulate and post["insights"].get("final"):
            continue
        try:
            if simulate or post["publish"].get("simulated"):
                m = simulated_metrics(post)
            else:
                m = ig.insights(post["publish"]["media_id"])
                m["final"] = t_now - posted_at > timedelta(days=7)
        except InstagramError as e:
            log(f"  analyst: couldn't read results for {post['id']}: {e}")
            continue
        m["score"] = score(m)
        m["read_at"] = t_now.isoformat()
        post["insights"] = m
        store.save_post(pd, post)
        fresh += 1

    rows = [p for _, p in store.all_posts() if p.get("insights")]
    if not rows:
        log("  analyst: no results to learn from yet")
        return None
    avg = mean(p["insights"]["score"] for p in rows) or 1
    by = lambda key: {k: round(mean(p["insights"]["score"] for p in rows if p[key] == k), 2)
                      for k in sorted({p[key] for p in rows})}
    by_pillar, by_format = by("pillar"), by("format")

    base = dict(settings.get("schedule.pillars", {}))
    prev = (read_json(store.learnings_file, {}) or {}).get("pillar_weights") or base
    lo, hi = float(settings.get("schedule.pillar_weight_min", 0.05)), float(settings.get("schedule.pillar_weight_max", 0.6))
    new = {}
    for k, w in prev.items():
        ratio = by_pillar.get(k, avg) / avg
        new[k] = min(hi, max(lo, w * (1 + 0.5 * (ratio - 1))))  # move halfway toward the evidence
    total = sum(new.values())
    new = {k: round(v / total, 3) for k, v in new.items()}

    top = sorted(rows, key=lambda p: p["insights"]["score"], reverse=True)
    best_fmt = max(by_format, key=by_format.get)
    best_pil = max(by_pillar, key=by_pillar.get)
    learnings = {
        "updated_at": t_now.isoformat(),
        "simulated": any(p["insights"].get("simulated") for p in rows),
        "posts_measured": len(rows),
        "average_score": round(avg, 2),
        "score_formula": "(likes + 2 x comments + 3 x saves + 3 x shares) / reach x 100",
        "by_pillar": by_pillar,
        "by_format": by_format,
        "pillar_weights_before": {k: round(v, 3) for k, v in prev.items()},
        "pillar_weights": new,
        "top_posts": [{"post": p["id"], "topic": p["topic"], "score": p["insights"]["score"],
                       "score_vs_avg": round(p["insights"]["score"] / avg - 1, 2)} for p in top[:5]],
        "notes": f"Best pillar: {best_pil}. Best format: {best_fmt}. "
                 f"Top post: {top[0]['title']} ({top[0]['insights']['score']}). "
                 f"Weakest: {top[-1]['title']} ({top[-1]['insights']['score']}).",
    }
    write_json(store.learnings_file, learnings)
    log(f"  analyst: measured {len(rows)} posts ({fresh} new). {learnings['notes']}")
    log(f"  analyst: pillar weights now {new}")
    return learnings
