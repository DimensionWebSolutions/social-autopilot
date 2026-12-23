"""Planner agent: decides next week's 14 posts (when, which format, which topic).

Inputs: config (slots, format mix, pillar weights), learnings.json from the
analyst, post history (to avoid repeats), the facts file and the content bank.
With an AI key it plans fresh angles with Claude; without one it picks from the
content bank, weighted by what has performed best."""
import random
import re
from datetime import date, datetime, time, timedelta

from ..facts import Facts
from ..llm import LLM, LLMUnavailable
from ..store import Store, now, read_json, write_json

import yaml


def next_week_start(settings, today=None):
    today = today or now(settings).date()
    # weeks start on Sunday (weekday 6)
    days = (6 - today.weekday()) % 7 or 7
    return today + timedelta(days=days)


def slot_times(settings, start: date):
    out = []
    # schedule.days (optional): which weekdays get posts, e.g. [Mon, Wed, Fri]
    days = [x[:3].lower() for x in (settings.get("schedule.days") or [])]
    for d in range(7):
        day = start + timedelta(days=d)
        if days and day.strftime("%a").lower() not in days:
            continue
        for s in settings.get("schedule.slots", ["10:00", "20:30"]):
            hh, mm = map(int, s.split(":"))
            out.append(datetime.combine(day, time(hh, mm), tzinfo=settings.tz))
    return out


def spread_formats(counts, n_slots):
    """Spread formats evenly across the week, e.g. carousels on alternate days."""
    seq = [None] * n_slots
    order = sorted(counts.items(), key=lambda kv: kv[1])  # rarest first get the best spread
    for fmt, k in order:
        if fmt == "single":
            continue
        if k <= 0:
            continue
        step = n_slots / k
        offset = 1 if fmt == "reel" else 0
        for i in range(k):
            pos = int(round(i * step + offset)) % n_slots
            while seq[pos] is not None:
                pos = (pos + 1) % n_slots
            seq[pos] = fmt
    return [f or "single" for f in seq]


def current_weights(settings, store):
    base = dict(settings.get("schedule.pillars", {}))
    learned = (read_json(store.learnings_file, {}) or {}).get("pillar_weights")
    w = learned or base
    total = sum(w.values()) or 1
    return {k: v / total for k, v in w.items()}


def recent_topics(store, before: date, weeks: int):
    hist = read_json(store.history_file, []) or []
    cutoff = before - timedelta(weeks=weeks)
    return {h["topic"] for h in hist if date.fromisoformat(h["week"]) >= cutoff}


def plan_offline(settings, store, start, slots, formats, weights, seed):
    lib = yaml.safe_load(settings.path(settings.get("brand.library_file")).read_text())["posts"]
    used = recent_topics(store, start, int(settings.get("schedule.repeat_after_weeks", 3)))
    rng = random.Random(seed)
    learned = read_json(store.learnings_file, {}) or {}
    topic_bonus = {t["topic"]: t["score_vs_avg"] for t in learned.get("top_posts", [])}
    chosen, items = set(), []
    for i, (when, fmt) in enumerate(zip(slots, formats), 1):
        cands = [p for p in lib if p["format"] == fmt and p["id"] not in chosen]
        fresh = [p for p in cands if p["id"] not in used]
        repeat = not fresh
        pool = fresh or cands
        if not pool:  # format exhausted: fall back to any unused single
            pool = [p for p in lib if p["format"] == "single" and p["id"] not in chosen] or lib
            fmt = pool[0]["format"]
        scores = [weights.get(p["pillar"], 0.05) * (1 + 0.25 * topic_bonus.get(p["id"], 0)) for p in pool]
        pick = rng.choices(pool, weights=scores, k=1)[0]
        chosen.add(pick["id"])
        items.append({
            "n": i, "when": when.isoformat(), "format": pick["format"], "pillar": pick["pillar"],
            "topic": pick["id"], "title": pick["title"], "fact_ids": pick["facts"],
            "source": "library", "repeat": repeat,
            "why": f"{pick['pillar']} pillar (weight {weights.get(pick['pillar'], 0):.2f})"
                   + ("; repeated because the bank ran out of fresh topics" if repeat else ""),
        })
    return items


PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer"},
                    "pillar": {"type": "string"},
                    "topic": {"type": "string", "description": "short-kebab-case id"},
                    "title": {"type": "string"},
                    "angle": {"type": "string"},
                    "fact_ids": {"type": "array", "items": {"type": "string"}},
                    "why": {"type": "string"},
                },
                "required": ["n", "pillar", "topic", "title", "angle", "fact_ids", "why"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def plan_ai(settings, store, llm, start, slots, formats, weights):
    facts = Facts(settings.path(settings.get("brand.facts_file")))
    used = sorted(recent_topics(store, start, int(settings.get("schedule.repeat_after_weeks", 3))))
    learned = read_json(store.learnings_file, {}) or {}
    slot_lines = "\n".join(f"{i}. {w.strftime('%a %d %b %H:%M')} · {f}" for i, (w, f) in enumerate(zip(slots, formats), 1))
    platform = {"facebook": "Facebook Page", "threads": "Threads"}.get(settings.platform, "Instagram")
    prompt = f"""Plan next week's {platform} posts for {facts.brand.get('name')} ({facts.brand.get('handle')}).

Slots and formats (fixed, one post each):
{slot_lines}

Pillar weights to aim for (share of posts): {weights}
What performed best recently (from the analyst): {learned.get('notes', 'no data yet')}
Topics used in recent weeks (don't repeat): {used}

Approved facts (use only these; cite their ids):
{facts.as_prompt()}

Return one item per slot, numbered 1-{len(slots)}. Mix pillars to match the weights, vary hooks,
and spread similar topics apart. Use only fact ids from the list."""
    if settings.get("brand.planner_notes"):
        prompt += "\n\nAccount notes: " + settings.get("brand.planner_notes")
    role = settings.get("brand.planner_role", "You are the content planner for a small SaaS brand's Instagram account.")
    out = llm.json(role, prompt, PLAN_SCHEMA)
    items = []
    for it, when, fmt in zip(out["items"], slots, formats):
        ids = [f for f in it["fact_ids"] if facts.get(f)]
        items.append({"n": it["n"], "when": when.isoformat(), "format": fmt, "pillar": it["pillar"],
                      "topic": re.sub(r"[^a-z0-9-]", "", it["topic"].lower())[:40] or f"post-{it['n']}",
                      "title": it["title"], "angle": it["angle"], "fact_ids": ids, "source": "ai", "why": it["why"]})
    if len(items) != len(slots):
        raise LLMUnavailable("Plan had the wrong number of items")
    return items


def run(settings, week=None, log=print):
    store = Store(settings)
    start = date.fromisoformat(week) if week else next_week_start(settings)
    wk = start.isoformat()
    slots = slot_times(settings, start)
    formats = spread_formats(dict(settings.get("schedule.formats", {"single": 14})), len(slots))
    weights = current_weights(settings, store)
    llm = LLM(settings)
    mode = "offline"
    items = None
    if llm.available:
        try:
            items = plan_ai(settings, store, llm, start, slots, formats, weights)
            mode = "ai"
        except LLMUnavailable as e:
            log(f"  planner: AI planning failed ({e}); using the content bank")
    if items is None:
        items = plan_offline(settings, store, start, slots, formats, weights, seed=wk)
    plan = {"week": wk, "made_at": now(settings).isoformat(), "mode": mode,
            "pillar_weights": weights, "items": items}
    write_json(store.week_dir(wk) / "plan.json", plan)
    log(f"  planner: {len(items)} posts planned for the week of {wk} ({mode} mode)")
    return plan
