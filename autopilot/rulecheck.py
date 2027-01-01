"""Fact check for Shorts that needs no AI (test build; not used by uploads yet).

A Short passes only if all of these hold, and is held otherwise:
  1. Every fact it cites exists in the facts file and was checked within facts_max_age_days.
  2. Every figure in it (prices, percentages, times, counts) appears in the facts it cites.
  3. Every command in it (npx ..., launchpad ...) appears in the facts it cites.
  4. It contains none of the brand's known-wrong claims (rule_check.blocked_claims in config).
  5. Each cited fact's source page can be read today, and the figures and commands the Short
     takes from that fact still appear on that page.
Any error, including a page that can't be read, holds the Short (fails closed).

What it can't do: judge meaning. A new claim in plain words, with no figure, command or
known-wrong phrase in it, passes. Those are caught when the week is reviewed and approved.
"""
import re
from datetime import date, datetime

from .agents.reviewer import figures, norm, slide_text

CMD_RE = re.compile(r"\bnpx\s+@?[\w./-]+(?:\s+[a-z][\w-]*)?|(?<![\w.@/-])launchpad\s+(?:db\s+)?[a-z][a-z-]+")
URL_RE = re.compile(r"(?:https?://)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)(/[\w./-]*)?", re.I)


def short_text(post):
    return "\n".join([post.get("yt_title") or post.get("title", ""), post.get("caption", ""),
                      slide_text(post.get("slides") or [], skip_quotes=True), post.get("voiceover", "")])


def commands(text):
    return sorted({re.sub(r"\s+", " ", m.strip()) for m in CMD_RE.findall(text)})


def source_urls(source, brand_host):
    """'launchpad.axonscape.com/changelog (25 Oct 2026) and /pricing' -> two https URLs."""
    if not source or "general knowledge" in source:
        return []
    urls, host = [], None
    for m in re.finditer(r"(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})(/[\w./-]*)?|(?<![\w.])(/[a-z][\w./-]*)", source, re.I):
        if m.group(1):
            host = m.group(1).lower()
            urls.append(f"https://{host}{(m.group(2) or '').rstrip('.')}")
        elif m.group(3) and (host or brand_host):
            urls.append(f"https://{host or brand_host}{m.group(3).rstrip('.')}")
    return list(dict.fromkeys(urls))


def check_short(settings, post, facts, fetch, today=None):
    problems, notes = [], []
    today = today or date.today()
    max_age = int(settings.get("brand.facts_max_age_days", 30))
    by_id = facts.items
    brand_host = (getattr(facts, "brand", {}) or {}).get("url", "").split("/")[0]
    text = short_text(post)
    # The brand's own address (in every call to action) isn't a claim.
    claim_text = text.replace(brand_host, " ") if brand_host else text
    cited = post.get("fact_ids") or []
    figs = list(dict.fromkeys(figures(norm(claim_text))))
    cmds = commands(claim_text)

    if (figs or cmds) and not cited:
        problems.append("It has figures or commands but cites no approved fact")
    used = []
    for fid in cited:
        f = by_id.get(fid)
        if not f:
            problems.append(f"Cites a fact that isn't in the facts file: {fid}")
            continue
        try:
            checked = f.get("checked")
            checked = checked if isinstance(checked, date) else datetime.strptime(str(checked), "%Y-%m-%d").date()
            if (today - checked).days > max_age:
                problems.append(f"Fact {fid} was last checked {checked} (older than {max_age} days)")
        except Exception:
            problems.append(f"Fact {fid} has no valid checked date")
        used.append(f)
    facts_text = norm(" ".join(f["text"] for f in used))
    for fig in figs:
        if not re.search(r"(?<![\d.])" + re.escape(norm(fig)) + r"(?!\d)", facts_text):
            problems.append(f"Figure {fig} isn't in the facts it cites")
    for c in cmds:
        if c not in re.sub(r"\s+", " ", " ".join(f["text"] for f in used)):
            problems.append(f"Command '{c}' isn't in the facts it cites")
    for pat in settings.get("youtube.rule_check.blocked_claims") or []:
        m = re.search(pat, text, re.I)
        if m:
            problems.append(f"Known-wrong claim: '{m.group(0)}'")

    # Live: each cited fact's page must load, and still carry the figures and commands taken from it.
    cache = {}
    for f in used:
        urls = source_urls(f.get("source", ""), brand_host)
        if not urls:
            notes.append(f"{f['id']}: no page to read (general knowledge)")
            continue
        pages = []
        for u in urls:
            if u not in cache:
                try:
                    cache[u] = norm(fetch(u) or "")
                    if len(cache[u]) < 200:
                        raise ValueError("page came back nearly empty")
                except Exception as e:
                    cache[u] = None
                    problems.append(f"Couldn't read {u} ({str(e)[:80]}), so it can't be checked")
            if cache[u]:
                pages.append(cache[u])
        if not pages:
            continue
        live = " ".join(pages)
        ftext = norm(f["text"])
        for fig in figs:
            if re.search(r"(?<![\d.])" + re.escape(norm(fig)) + r"(?!\d)", ftext) and \
               not re.search(r"(?<![\d.])" + re.escape(norm(fig)) + r"(?!\d)", live):
                problems.append(f"{fig} (fact {f['id']}) is no longer on {', '.join(urls)}")
        for c in cmds:
            if c in f["text"] and c not in live:
                problems.append(f"'{c}' (fact {f['id']}) is no longer on {', '.join(urls)}")
        notes.append(f"{f['id']}: read {', '.join(urls)}")
    return {"ok": not problems, "problems": list(dict.fromkeys(problems)), "notes": notes,
            "figures": figs, "commands": cmds}
