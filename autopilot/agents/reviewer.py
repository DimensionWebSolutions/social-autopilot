"""Reviewer agent: the gate every post must pass before it can be approved.

Rule checks (always on):
- every figure in the caption and on the slides ($, ₹, %, and numbers of 10 or
  more) must appear in the approved facts file
- every fact the post cites exists and was checked within facts_max_age_days
- no blocked phrases (old prices, unreleased features, etc.)
- caption at most 2,200 characters, at most 30 hashtags (Instagram's limits)
- no links except allowed domains, nothing that looks like a key or password
- images are JPEG, 1080x1350, carousels have 2 to 20 slides, text fit on every slide
- Reels exist and run 3 to 90 seconds

AI check (when a key is set): Claude reads the post against the facts and
flags any claim the facts don't support. A blocked post is rewritten once by
the creator; if it still fails, it stays blocked and is listed for you."""
import re
from datetime import date
from pathlib import Path

from PIL import Image

from ..facts import Facts
from ..llm import LLM, LLMUnavailable
from ..store import Store, now, read_json

NUM_RE = re.compile(r"(?:[$₹]\s?\d[\d,]*(?:\.\d+)?)|(?:\d[\d,]*(?:\.\d+)?\s?%)|(?:\b\d{2,}[\d,]*(?:\.\d+)?\b)|(?:\b\d\.\d+\b)")
SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|EAA[A-Za-z0-9]{20,}|IGQ[A-Za-z0-9_-]{20,})")
URL_RE = re.compile(r"(?:https?://)?(?:[a-z0-9-]+\.)+(?:com|io|app|dev|net|org|co|ai)(?:/\S*)?", re.I)
YEAR_RE = re.compile(r"^20[2-3]\d$")


def norm(x):
    """Drop thousands separators and spaces inside a figure ("₹ 2,499" -> "₹2499", "22 %" -> "22%")."""
    x = re.sub(r"(?<=\d),(?=\d{3})", "", x)
    x = re.sub(r"([$₹])\s+", r"\1", x)
    return re.sub(r"(\d)\s+%", r"\1%", x)


def figures(text):
    out = []
    for m in NUM_RE.findall(text):
        v = m.strip()
        if YEAR_RE.match(v) or re.fullmatch(r"0\d", v):  # years and list markers like 01
            continue
        out.append(v)
    return out


def slide_text(slides, skip_quotes=False):
    parts = []
    for s in slides:
        for k, v in s.items():
            if k in ("t", "theme", "num") or (skip_quotes and k in ("quote", "cite")):
                continue
            if isinstance(v, str):
                parts.append(v)
            elif isinstance(v, list):
                for row in v:
                    if isinstance(row, (list, tuple)):
                        parts.extend(str(c) for c in row if isinstance(c, str))
                    elif isinstance(row, str):
                        parts.append(row)
    return re.sub(r"\[\[|\]\]", "", " ".join(parts))


AI_SCHEMA = {
    "type": "object",
    "properties": {
        "unsupported_claims": {"type": "array", "items": {"type": "string"}},
        "tone_problems": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["unsupported_claims", "tone_problems"],
    "additionalProperties": False,
}


def check(settings, facts, post, post_dir, llm=None, today=None):
    problems, warnings = [], []
    today = today or now(settings).date()
    allowed_text = norm(facts.all_text() + " " + facts.brand.get("url", ""))
    body = post["caption"] + " " + slide_text(post["slides"], skip_quotes=True) + " " + post.get("voiceover", "")

    # Quotes must be word for word from a downloaded public-domain book.
    from .. import quotes
    for sl in post["slides"]:
        if sl.get("t") == "quote":
            if not quotes.verify(settings, sl.get("quote", ""), sl.get("author")):
                problems.append(f"Quote isn't word for word in a source book by {sl.get('author') or 'that author'}: "
                                f"'{sl.get('quote', '')[:60]}'")
    for q in re.findall(r"[\u201c\"]([^\u201d\"]{25,})[\u201d\"]", post["caption"]):
        if settings.get("brand.quote_sources") and not quotes.verify(settings, q):
            problems.append(f"Quoted text in the caption isn't word for word in a source book: '{q[:60]}'")

    for fig in dict.fromkeys(figures(norm(body))):  # "Rs 5,999" is one figure, not 5 and 999
        if not re.search(r"(?<![\d.])" + re.escape(norm(fig)) + r"(?!\d)", allowed_text):
            problems.append(f"Figure '{fig}' isn't in the approved facts")
    max_age = int(settings.get("brand.facts_max_age_days", 30))
    for fid in post.get("fact_ids", []):
        if not facts.get(fid):
            problems.append(f"Cites unknown fact '{fid}'")
        elif facts.age_days(fid, today) > max_age:
            problems.append(f"Fact '{fid}' was last checked {facts.age_days(fid, today)} days ago; refresh facts first")
    if not post.get("fact_ids"):
        warnings.append("Cites no facts")
    low = body.lower()
    for ph in settings.get("brand.blocked_phrases", []) or []:
        if ph.lower() in low:
            problems.append(f"Uses blocked phrase '{ph}'")
    if len(post["caption"]) + 2 + len(" ".join(post["hashtags"])) > 2200:
        problems.append("Caption plus hashtags is over 2,200 characters")
    if len(post["hashtags"]) > 30:
        problems.append("More than 30 hashtags")
    allowed = [d.lower() for d in settings.get("brand.allowed_domains", [])]
    for u in URL_RE.findall(post["caption"]):
        if not any(d in u.lower() for d in allowed) and not u.lower().endswith((".tsx", ".env", ".html")):
            problems.append(f"Link to '{u}' isn't on the allowed list")
    if SECRET_RE.search(body):
        problems.append("Contains something that looks like a key or token")

    files = post.get("files", [])
    if post["format"] == "carousel" and not (2 <= len(files) <= 20):
        problems.append(f"Carousel has {len(files)} slides; Instagram needs 2 to 20")
    if post["format"] == "single" and len(files) != 1:
        problems.append("Single post should have exactly one image")
    for f in files:
        p = Path(post_dir) / f
        if not p.exists():
            problems.append(f"Missing image {f}")
            continue
        with Image.open(p) as im:
            if im.format != "JPEG":
                problems.append(f"{f} isn't a JPEG")
            if im.size != (1080, 1350):
                problems.append(f"{f} is {im.size}, expected 1080x1350")
    if not post.get("fit_ok", True):
        problems.append("Text didn't fit on at least one slide")
    if post["format"] == "reel":
        if not post.get("video") or not (Path(post_dir) / post["video"]).exists():
            problems.append("Reel video is missing")
        elif not (3 <= post.get("video_seconds", 0) <= 90):
            problems.append(f"Reel is {post.get('video_seconds')} s; keep it between 3 and 90")

    ai = None
    if llm is not None and llm.available and not problems:
        try:
            ai = llm.json(
                settings.get("brand.checker_role", "You fact-check social posts for a SaaS brand. Be strict about claims, relaxed about style."),
                f"Approved facts:\n{facts.as_prompt()}\n\nPost caption:\n{post['caption']}\n\nSlide text:\n"
                f"{slide_text(post['slides'], skip_quotes=True)}\n\n(Quotations on quote slides are checked word for word "
                "against the source books separately; don't flag them.)\n\nList every product claim, number or promise that the facts "
                "don't support, and any tone problem (hype, fear-mongering, insulting a tool or its users).",
                AI_SCHEMA, max_tokens=4000)
            problems += [f"AI fact check: {c}" for c in ai["unsupported_claims"]]
            warnings += [f"AI tone note: {c}" for c in ai["tone_problems"]]
        except LLMUnavailable as e:
            warnings.append(f"AI fact check skipped ({e})")
    return problems, warnings, ai is not None


def run(settings, week, log=print):
    from . import creator  # rewrite once on failure

    store = Store(settings)
    facts = Facts(settings.path(settings.get("brand.facts_file")))
    llm = LLM(settings)
    plan = read_json(store.week_dir(week) / "plan.json") or {"items": []}
    by_n = {it["n"]: it for it in plan["items"]}
    auto = settings.get("approval", "manual") == "auto"
    passed = blocked = 0
    for pd in store.post_dirs(week):
        post = store.load_post(pd)
        if post["status"] not in ("made", "blocked"):
            continue
        problems, warnings, ai_used = check(settings, facts, post, pd, llm)
        if problems and llm.available and by_n.get(post["n"]):
            log(f"  reviewer: post {post['n']:02d} blocked, asking the creator for one rewrite")
            try:
                pd, post = creator.make_one(settings, store, facts, by_n[post["n"]], llm, creator.library(settings),
                                            week, log, fix_notes=problems)
                problems, warnings, ai_used = check(settings, facts, post, pd, llm)
            except LLMUnavailable as e:
                log(f"  reviewer: rewrite of post {post['n']:02d} not possible ({e})")
        post["review"] = {"at": now(settings).isoformat(), "passed": not problems, "problems": problems,
                          "warnings": warnings, "ai_fact_check": ai_used}
        if problems:
            post["status"] = "blocked"
            blocked += 1
            log(f"  reviewer: post {post['n']:02d} BLOCKED: " + "; ".join(problems))
        else:
            post["status"] = "approved" if auto else "ready"
            if auto:
                post["approval"] = {"by": "reviewer (auto)", "at": now(settings).isoformat()}
            passed += 1
        store.save_post(pd, post)
    log(f"  reviewer: {passed} passed, {blocked} blocked")
    return passed, blocked
