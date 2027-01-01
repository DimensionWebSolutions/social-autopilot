"""Creator agent: writes each planned post (caption, hashtags, slide text) and
designs it (JPEG slides in the brand style, Reels as 9:16 video).

With an AI key, Claude writes fresh copy from the approved facts, using the
content bank as style examples. Without one, it uses the content bank as is."""
import json
import os
from pathlib import Path

import requests
import yaml

from ..facts import Facts
from ..llm import LLM, LLMUnavailable
from ..render.reel import make_reel
from ..render.templates import SLIDE_SCHEMA, render_slide
from ..store import Store, append_jsonl, now, read_json, write_json

CORE_TAGS = ["#vibecoding", "#aicoding", "#buildinpublic", "#indiehacker", "#solofounder",
             "#sideproject", "#webdev", "#appdevelopment"]

POST_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "caption": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "fact_ids": {"type": "array", "items": {"type": "string"}},
        "slides": {"type": "array", "items": SLIDE_SCHEMA},
        "voiceover": {"type": "string"},
    },
    "required": ["title", "caption", "hashtags", "fact_ids", "slides", "voiceover"],
    "additionalProperties": False,
}

SLIDE_COUNT = {"single": "exactly 1 slide", "carousel": "4 to 7 slides, first a hook, last a cta",
               "reel": "4 or 5 slides shown 3 seconds each, first a hook, last a cta"}


def library(settings):
    return {p["id"]: p for p in yaml.safe_load(settings.path(settings.get("brand.library_file")).read_text())["posts"]}


def merge_tags(extra, limit, core=None):
    core = CORE_TAGS if core is None else core
    out = list(dict.fromkeys([t if t.startswith("#") else "#" + t for t in extra] + list(core)))
    return out[:limit]


PLATFORM_LABEL = {"instagram": "Instagram", "facebook": "Facebook Page", "threads": "Threads"}


def quote_rules(settings, item):
    """Extra prompt text for accounts that post word-for-word quotes."""
    if not settings.get("brand.quote_sources"):
        return ""
    from .. import quotes
    b = quotes.bank(settings, k=20, seed=f"{item.get('when')}-{item.get('n')}")
    if not b:
        return "\nNo quote sources are downloaded, so don't use the quote template.\n"
    return ("\n- quote: quote, author, cite. The quote must be copied EXACTLY, word for word, from this list "
            "(you may use one whole passage; don't shorten, join or reword it). Use the author and cite given. "
            "Pick a passage that makes sense on its own, without the lines around it, and fits this post's theme "
            "(the mind, inner calm, what we control, letting go, steady action, kindness). Skip passages about "
            "rulers, government, war or battle, or that need context to understand.\n"
            "Quote bank:\n" + json.dumps(b, ensure_ascii=False) + "\n")


def write_ai(settings, llm, facts, item, examples, fix_notes=None):
    ex = [{k: e[k] for k in ("title", "caption", "hashtags", "slides")} for e in examples]
    platform = PLATFORM_LABEL.get(settings.platform, "social")
    prompt = f"""Write this {platform} post.

Brief: {json.dumps({k: item.get(k) for k in ('format', 'pillar', 'title', 'angle', 'fact_ids')})}
Format rules: {item['format']} post, {SLIDE_COUNT[item['format']]}. Images are 1080x1350.
Slide templates you can use (field "t"):
- hook: eyebrow, title, optional sub, optional items [["check"|"x", text]] (max 3), optional chip.
  Use "check" for anything good or reassuring (even when worded "No markup"), "x" only for a problem.
- stat: eyebrow, big (a figure like "22%"), label, optional note
- myth: myth, fact
- tip: eyebrow, num ("01".."09" or ""), title, body
- rows: eyebrow, title, rows [[figure, label]] (max 4, figure at most 12 characters), optional note
- cta: title, lines (max 3)
{quote_rules(settings, item)}Wrap 1-3 key words of each title or label in [[double brackets]] to draw them in the brand gradient.
Keep slide titles under 60 characters and bodies under 110.

Voice: {settings.get('brand.voice')}
Caption: 400-900 characters, short paragraphs, end with "{facts.brand.get('cta')}".
Hashtags: {settings.get('brand.hashtag_rule', '6-8 topic hashtags (the core set is added automatically).')}
voiceover: for reels, 25-40 words read over the slides; for other formats, "".

Use ONLY these approved facts, and list the ids you used in fact_ids. Don't add any other number,
price, percentage or claim about the product:
{facts.as_prompt()}

Style examples (match the tone, don't copy):
{json.dumps(ex, ensure_ascii=False)[:6000]}
"""
    if fix_notes:
        prompt += "\nThe reviewer rejected the previous draft. Fix these problems:\n- " + "\n- ".join(fix_notes)
    role = settings.get("brand.writer_role", "You write and lay out Instagram posts for a small SaaS brand.")
    return llm.json(role, prompt, POST_SCHEMA)


def voiceover_mp3(settings, text, out_path, log):
    key = settings.secret("ELEVENLABS_API_KEY")
    voice = settings.get("voice.elevenlabs_voice_id")
    if not (key and voice and text):
        return None
    try:
        r = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
            headers={"xi-api-key": key, "accept": "audio/mpeg"},
            json={"text": text, "model_id": settings.get("voice.elevenlabs_model", "eleven_multilingual_v2")},
            timeout=120,
        )
        r.raise_for_status()
        Path(out_path).write_bytes(r.content)
        return out_path
    except requests.RequestException as e:
        log(f"  creator: voiceover failed ({e}); making the Reel without voice")
        return None


def design(settings, post, post_dir, log):
    from ..render.design import set_theme
    set_theme(settings.get("brand.theme", "launchpad"))
    slides = post["slides"]
    imgs, files, fit = [], [], True
    for i, s in enumerate(slides, 1):
        img, ok = render_slide(s, i, len(slides), video=post["format"] == "reel")
        fit = fit and ok
        name = f"slide-{i}.jpg"
        img.convert("RGB").save(post_dir / name, "JPEG", quality=92, optimize=True)  # Instagram takes JPEG only
        imgs.append(img)
        files.append(name)
    post["files"] = files
    post["fit_ok"] = fit
    if post["format"] == "reel":
        vo = voiceover_mp3(settings, post.get("voiceover", ""), post_dir / "voice.mp3", log)
        video, cover, secs = make_reel(imgs, post_dir / "reel.mp4", voice_mp3=vo,
                                          bgm_style=settings.get("render.bgm_style", "pulse"), bgm_seed=post["id"])
        post["video"] = video.name
        post["cover"] = cover.name
        post["video_seconds"] = round(secs, 1)
        post["voiceover_used"] = bool(vo)
    return post


def make_one(settings, store, facts, item, llm, lib, week, log, fix_notes=None):
    post_id = f"{item['n']:02d}-{item['topic']}"[:60]
    post_dir = store.week_dir(week) / "posts" / post_id
    post_dir.mkdir(parents=True, exist_ok=True)
    limit = int(settings.get("brand.max_hashtags") or settings.get("platforms.instagram.max_hashtags", 18))
    core = settings.get("brand.core_tags", CORE_TAGS)
    content, mode = None, "library"
    if llm.available and item.get("source") == "ai" or (llm.available and fix_notes):
        examples = [p for p in lib.values() if p["format"] == item["format"]][:2]
        try:
            content = write_ai(settings, llm, facts, item, examples, fix_notes)
            mode = "ai"
        except LLMUnavailable as e:
            log(f"  creator: AI writing failed for post {item['n']} ({e}); using the content bank")
    if content is None:
        src = lib.get(item["topic"]) or next((p for p in lib.values() if p["format"] == item["format"]), None)
        if src is None:  # no AI and nothing in the content bank for this format: keep the last draft, reviewer blocks it
            raise LLMUnavailable(f"AI writing is unavailable and the content bank has no {item['format']} post")
        content = {"title": src["title"], "caption": src["caption"], "hashtags": src["hashtags"],
                   "fact_ids": src["facts"], "slides": src["slides"], "voiceover": src.get("voiceover", "")}
    post = {
        "id": post_id, "week": week, "n": item["n"], "when": item["when"], "format": item["format"],
        "pillar": item["pillar"], "topic": item["topic"], "title": content["title"],
        "caption": content["caption"].strip(), "hashtags": merge_tags(content["hashtags"], limit, core),
        "fact_ids": content["fact_ids"], "slides": content["slides"], "voiceover": content.get("voiceover", ""),
        "written_by": mode, "made_at": now(settings).isoformat(), "status": "made",
        "review": None, "approval": None, "publish": None, "insights": None,
    }
    design(settings, post, post_dir, log)
    store.save_post(post_dir, post)
    return post_dir, post


def run(settings, week, log=print):
    store = Store(settings)
    plan = read_json(store.week_dir(week) / "plan.json")
    if not plan:
        raise SystemExit(f"No plan for week {week}. Run the planner first.")
    facts = Facts(settings.path(settings.get("brand.facts_file")))
    llm = LLM(settings)
    lib = library(settings)
    hist = read_json(store.history_file, []) or []
    made = []
    for item in plan["items"]:
        try:
            pd, post = make_one(settings, store, facts, item, llm, lib, week, log)
        except LLMUnavailable as e:
            log(f"  creator: post {item['n']:02d} not made ({e})")
            continue
        made.append(post)
        hist.append({"week": week, "post": post["id"], "topic": post["topic"], "pillar": post["pillar"],
                     "format": post["format"]})
        log(f"  creator: post {item['n']:02d} {post['format']:8s} {post['title'][:60]}")
    # one history entry per post id
    seen, dedup = set(), []
    for h in hist:
        if (h["week"], h["post"]) not in seen:
            seen.add((h["week"], h["post"]))
            dedup.append(h)
    write_json(store.history_file, dedup)
    return made
