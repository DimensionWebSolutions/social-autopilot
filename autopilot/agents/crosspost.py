"""Crosspost agent: makes an account's week from another account's week.

Used for Threads and for Facebook Pages that share an Instagram account's posts.
For Threads: each Axonscape Instagram post becomes a Threads post with the
same images (or Reel), a shorter text (Threads allows 500 characters) and the
real link in place of "link in bio", since links work on Threads.

The account's config entry says where to copy from and how far to shift times:

  axonscape-threads:
    platform: threads
    derive_from: axonscape
    slot_offset_minutes: 90

Derived posts get their own light review here (length, blocked phrases, links,
anything that looks like a key) and then wait for approval like any other post."""
import re
from datetime import datetime, timedelta

from .. import config
from ..facts import Facts
from ..store import Store, now, write_json
from .reviewer import SECRET_RE, URL_RE

LIMIT = 500


def threads_text(caption, url, limit=LIMIT):
    """Shortens an Instagram caption for Threads: hashtags dropped, 'link in bio'
    swapped for the real link, cut at a paragraph or sentence end."""
    text = re.sub(r"(?im)^\s*#\S+(\s+#\S+)*\s*$", "", caption).strip()
    if url:
        text = re.sub(r"(?i)link in (our )?bio", url, text)
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paras:
        return ""
    last = paras[-1] if url and url in paras[-1] else ""
    body = paras[:-1] if last else paras
    out = []
    budget = limit - (len(last) + 2 if last else 0)
    for p in body:
        cand = "\n\n".join(out + [p])
        if len(cand) <= budget:
            out.append(p)
        else:
            if not out:  # first paragraph alone is too long: cut at a sentence end
                sents = re.split(r"(?<=[.!?])\s+", p)
                keep = ""
                for s in sents:
                    if len((keep + " " + s).strip()) > budget:
                        break
                    keep = (keep + " " + s).strip()
                out.append(keep or p[: budget - 1].rstrip() + "…")
            break
    if last:
        out.append(last)
    return "\n\n".join(out)[:limit]


def review(settings, post, facts):
    problems = []
    body = post["caption"]
    if not body:
        problems.append("Empty text")
    if settings.platform == "threads" and len(body) > LIMIT:
        problems.append(f"Text is {len(body)} characters; Threads allows {LIMIT}")
    low = body.lower()
    for ph in settings.get("brand.blocked_phrases", []) or []:
        if ph.lower() in low:
            problems.append(f"Uses blocked phrase '{ph}'")
    allowed = [d.lower() for d in settings.get("brand.allowed_domains", [])]
    for u in URL_RE.findall(body):
        if not any(d in u.lower() for d in allowed):
            problems.append(f"Link to '{u}' isn't on the allowed list")
    if SECRET_RE.search(body):
        problems.append("Contains something that looks like a key or token")
    return problems


def run(settings, week, log=print):
    src_name = settings.get("derive_from")
    src = config.load(account=src_name, data_dir=settings.data_dir.parent.parent)
    src_store, store = Store(src), Store(settings)
    facts = Facts(src.path(src.get("brand.facts_file")))
    url = facts.brand.get("url", "")
    offset = timedelta(minutes=int(settings.get("slot_offset_minutes", 0)))
    made = 0
    for spd in src_store.post_dirs(week):
        sp = src_store.load_post(spd)
        if sp.get("status") not in ("ready", "approved", "posted"):
            continue
        if sp.get("no_crosspost"):
            continue  # kept to its own account (for example, claims not confirmed for a Short)
        if settings.platform == "youtube" and sp.get("format") != "reel":
            continue  # only Reels become YouTube Shorts
        pd = store.week_dir(week) / "posts" / sp["id"]
        if (pd / "post.json").exists():
            continue  # already made; keep its status (it may be approved or posted)
        when = datetime.fromisoformat(sp["when"]) + offset
        files = sp.get("files", [])
        post = {
            "id": sp["id"], "week": week, "n": sp["n"], "when": when.isoformat(), "format": sp["format"],
            "pillar": sp.get("pillar"), "topic": sp.get("topic"), "title": sp["title"],
            "caption": threads_text(sp["caption"], url) if settings.platform == "threads"
                       else sp["caption"].replace("link in bio", url or "link in bio"),
            "hashtags": [] if settings.platform == "threads" else sp.get("hashtags", [])[: int(settings.get("max_hashtags", 3))],
            "fact_ids": sp.get("fact_ids", []), "slides": sp.get("slides", []) if settings.platform == "youtube" else [],
            "voiceover": sp.get("voiceover", ""), "files": files[:20],
            "video": sp.get("video"), "cover": sp.get("cover"),
            "media_rel": f"{src.media_prefix()}weeks/{week}/posts/{sp['id']}/",
            "derived_from": {"account": src_name, "post": sp["id"]},
            "written_by": "crosspost", "made_at": now(settings).isoformat(),
            "review": None, "approval": None, "publish": None, "insights": None,
        }
        problems = review(settings, post, facts)
        post["review"] = {"at": now(settings).isoformat(), "passed": not problems, "problems": problems, "warnings": []}
        auto = settings.get("approval", "manual") == "auto"
        follows = settings.get("approval") == "follow" and sp.get("status") in ("approved", "posted")
        post["status"] = "blocked" if problems else ("approved" if (auto or follows) else "ready")
        if follows and not problems:
            post["approval"] = {"by": f"follows {src_name} approval", "at": now(settings).isoformat()}
        pd.mkdir(parents=True, exist_ok=True)
        write_json(pd / "post.json", post)
        made += 1
        log(f"  crosspost: {post['id']} -> {settings.account} at {when:%a %H:%M} ({len(post['caption'])} chars)"
            + (" BLOCKED: " + "; ".join(problems) if problems else ""))
    write_json(store.week_dir(week) / "plan.json", {"week": week, "mode": f"crosspost from {src_name}",
                                                    "made_at": now(settings).isoformat(), "items": []})
    log(f"  crosspost: {made} posts made for {settings.account}, week of {week}")
    return made
