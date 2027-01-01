"""Slide templates. A slide is a small dict (from the library or the AI writer),
for example {"t": "stat", "eyebrow": "...", "big": "22%", "label": "..."}.
render_slide() turns it into a 1080x1350 image in the Launchpad brand style,
shrinking text until it fits, and reports whether it fit."""
from .design import (BG, CARD, DARK, GREEN, INK, LINE, RED, REDBG, H, W, Canvas, font)
from .slides import M, CW

BOTTOM = H - 150  # content must end above the footer rule


def _tuple_colors(lines):
    out = []
    for ln in lines or []:
        if isinstance(ln, str):
            out.append(ln)
            continue
        segs = []
        for seg, col in ln:
            segs.append((seg, tuple(col) if isinstance(col, list) else col))
        out.append(segs)
    return out


def _fit(c, text, kind, sizes, maxw, max_h, lh=1.08):
    """Largest size from `sizes` whose wrapped height fits max_h."""
    for s in sizes:
        h = c.rich(0, 0, text, font(kind, s), maxw, lh=lh, dry=True)
        if h <= max_h:
            return s, h, True
    s = sizes[-1]
    return s, c.rich(0, 0, text, font(kind, s), maxw, lh=lh, dry=True), False


def _counter(c, n):
    if n:
        c.counter(*n)


def t_hook(c, s, n):
    _counter(c, n)
    c.eyebrow(M, 92, s.get("eyebrow", ""))
    top = 220
    c.accent_bar(M, top - 40)
    items = s.get("items") or []
    budget = 430 if items else (520 if s.get("sub") else 640)
    size, h, ok = _fit(c, s["title"], "display", [104, 96, 88, 80, 72, 64], CW, budget)
    c.rich(M, top, s["title"], font("display", size), CW, lh=1.08)
    y = top + h + 40
    if s.get("sub"):
        y += c.rich(M, y, s["sub"], font("regular", 36), CW - 40, lh=1.38, fill=c.muted) + 40
    for mark, text in items:
        c.rect(M, y, CW, 96, fill=CARD, outline=LINE, r=16)
        (c.check if mark == "check" else c.cross)(M + 32, y + 36, 24)
        isz, _, _ = _fit(c, text, "medium", [32, 28, 26, 24], CW - 120, 40, lh=1.2)
        c.text(M + 80, y + 48, text, font("medium", isz), anchor="lm")
        y += 112
    if s.get("chip"):
        c.chip(M, y + 26, s["chip"])
        y += 84
    return ok and y <= BOTTOM


def t_stat(c, s, n):
    _counter(c, n)
    c.eyebrow(M, 92, s.get("eyebrow", ""))
    big = s["big"]
    bsize = 330 if len(big) <= 4 else 240
    c.grad_text(M - 8, 300, big, font("display_x", bsize))
    y = 700
    size, h, ok = _fit(c, s["label"], "display", [62, 56, 50, 44], CW, 260, lh=1.12)
    y += c.rich(M, y, s["label"], font("display", size), CW, lh=1.12) + 36
    if s.get("note"):
        y += c.rich(M, y, s["note"], font("regular", 30), CW, lh=1.4, fill=c.muted)
    return ok and y <= BOTTOM


def t_myth(c, s, n):
    _counter(c, n)
    c.eyebrow(M, 92, "Myth vs fact")
    y = 190
    ms, mh0, ok1 = _fit(c, s["myth"], "display", [58, 52, 46, 40], CW - 80, 300, lh=1.12)
    fs, fh0, ok2 = _fit(c, s["fact"], "display", [52, 46, 40, 36], CW - 90, 360, lh=1.16)
    mh, fh = mh0 + 170, fh0 + 170
    c.rect(M, y, CW, mh, fill=REDBG, r=24)
    c.cross(M + 40, y + 46, 30)
    c.text(M + 92, y + 61, "MYTH", font("mono_b", 26), fill=RED, anchor="lm")
    c.rich(M + 40, y + 118, s["myth"], font("display", ms), CW - 80, lh=1.12)
    y += mh + 40
    c.rect(M, y, CW, fh, fill=CARD, outline=LINE, r=24)
    c.grad_rect(M, y, 12, fh, r=6)
    c.check(M + 40, y + 46, 30)
    c.text(M + 92, y + 61, "FACT", font("mono_b", 26), fill=GREEN, anchor="lm")
    c.rich(M + 40, y + 118, s["fact"], font("display", fs), CW - 90, lh=1.16)
    return ok1 and ok2 and y + fh <= BOTTOM


def t_tip(c, s, n):
    _counter(c, n)
    c.eyebrow(M, 92, s.get("eyebrow", ""))
    if s.get("num"):
        c.grad_text(M - 8, 190, s["num"], font("display_x", 260))
        y = 510
    else:
        c.accent_bar(M, 180)
        y = 220
    code = _tuple_colors(s.get("code"))
    code_h = (72 + 46 + len(code) * 44 + 44) if code else 0
    budget = BOTTOM - y - code_h - 60
    tsize, th, ok1 = _fit(c, s["title"], "display", [82, 74, 66, 58, 50], CW, min(300, budget * 0.5))
    y += c.rich(M, y, s["title"], font("display", tsize), CW, lh=1.08) + 36
    bsize, bh, ok2 = _fit(c, s.get("body", ""), "regular", [40, 36, 32, 28], CW - 10, BOTTOM - y - code_h - 20, lh=1.42)
    y += c.rich(M, y, s.get("body", ""), font("regular", bsize), CW - 10, lh=1.42, fill=c.muted) + 44
    if code:
        # shrink terminal font for long commands
        longest = max(sum(len(seg) for seg, _ in (ln if not isinstance(ln, str) else [(ln, None)])) for ln in code)
        size = 26 if longest <= 38 else 22 if longest <= 46 else 19
        y += c.terminal(M, y, CW, code, title="terminal", size=size, lh=44)
    return ok1 and ok2 and y <= BOTTOM


def t_rows(c, s, n):
    _counter(c, n)
    c.eyebrow(M, 92, s.get("eyebrow", ""))
    c.accent_bar(M, 200)
    y = 240 + c.rich(M, 240, s["title"], font("display", 64), CW, lh=1.1) + 50
    rows = s["rows"]
    # size the left column so the widest figure fits, shrinking it if needed
    bsize = 64
    while bsize > 34 and max(c.tlen(b, font("display_x", bsize)) for b, _ in rows) > 300:
        bsize -= 4
    col = max(190, max(c.tlen(b, font("display_x", bsize)) for b, _ in rows)) + 60
    ok = True
    for big, label in rows:
        lsize, lh_, fits = _fit(c, label, "medium", [32, 28, 26, 24], CW - col - 60, 80, lh=1.25)
        ok = ok and fits
        c.rect(M, y, CW, 128, fill=CARD, outline=LINE, r=18)
        c.grad_text(M + 32, y + 64, big, font("display_x", bsize), anchor="lm")
        c.rich(M + 32 + col, y + 64 - lh_ / 2, label, font("medium", lsize), CW - col - 60, lh=1.25)
        y += 148
    if s.get("note"):
        y += c.rich(M, y + 10, s["note"], font("regular", 24), CW, lh=1.4, fill=c.muted)
    return ok and y <= BOTTOM


def t_cta(c, s, n):
    _counter(c, n)
    c.eyebrow(M, 92, "Your turn")
    c.accent_bar(M, 200)
    size, h, ok = _fit(c, s["title"], "display", [84, 76, 68, 60], CW, 300)
    c.rich(M, 240, s["title"], font("display", size), CW, lh=1.08)
    y = 240 + h + 50
    for ln in s.get("lines", []):
        c.check(M, y + 6, 28)
        y += c.rich(M + 52, y, ln, font("medium", 34), CW - 52, lh=1.3) + 22
    y += 30
    from . import design
    if design.THEME.get("cta_box", True):
        c.rect(M, y, 470, 84, fill=CARD, outline=LINE, r=12)
        c.text(M + 24, y + 42, "github.com/you/your-app", font("regular", 26), fill=(160, 156, 150), anchor="lm")
        c.rect(M + 486, y, CW - 486, 84, fill=INK, r=12)
        c.text(M + 486 + (CW - 486) / 2, y + 42, s.get("button", "Check my app, free"), font("semi", 30), fill=BG, anchor="mm")
        y += 124
    else:
        y += 10
    c.text(M, y, design.THEME["cta_line"], font("mono", 24), fill=c.muted)
    return ok and y + 26 <= BOTTOM + 40


def t_quote(c, s, n):
    """A quotation, copied word for word from a public-domain source.
    Fields: quote, author, cite (e.g. "Meditations, tr. George Long")."""
    _counter(c, n)
    c.eyebrow(M, 92, s.get("eyebrow", ""))
    c.grad_text(M - 6, 150, "\u201c", font("display", 220))
    size, h, ok = _fit(c, s["quote"], "display", [72, 64, 58, 52, 46, 42, 38], CW, 640, lh=1.22)
    top = 330
    c.rich(M, top, s["quote"], font("display", size), CW, lh=1.22)
    y = top + h + 50
    c.accent_bar(M, y)
    y += 40
    c.text(M, y, s.get("author", ""), font("semi", 34), anchor="la")
    if s.get("cite"):
        y += 52
        y += c.rich(M, y, s["cite"], font("regular", 26), CW, lh=1.3, fill=c.muted)
    return ok and y + 60 <= BOTTOM


TEMPLATES = {"hook": t_hook, "stat": t_stat, "myth": t_myth, "tip": t_tip, "rows": t_rows, "cta": t_cta,
             "quote": t_quote}


import re as _re
_EMOJI = _re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]")


def _no_emoji(x):
    if isinstance(x, str):
        return _re.sub(r"\s{2,}", " ", _EMOJI.sub("", x)).strip()
    if isinstance(x, list):
        return [_no_emoji(v) for v in x]
    if isinstance(x, dict):
        return {k: _no_emoji(v) for k, v in x.items()}
    return x


def render_slide(spec, index=1, total=1, video=False):
    """Returns (PIL image, fit_ok). video=True leaves out carousel labels (1/3, swipe) for Reels and Shorts."""
    kind = spec.get("t")
    if kind not in TEMPLATES:
        raise ValueError(f"Unknown slide template: {kind!r}")
    spec = _no_emoji(spec)  # the slide fonts have no emoji, which would show as empty boxes
    c = Canvas(spec.get("theme", "light"))
    n = (index, total) if total > 1 and not video else None
    ok = TEMPLATES[kind](c, spec, n)
    if total > 1 and index == 1 and not video:
        c.footer(spec.get("footer", "Swipe →"))
    else:
        c.footer(spec.get("footer"))
    import tempfile, os
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        img = c.save(tmp.name)
    os.unlink(tmp.name)
    return img, bool(ok)


SLIDE_SCHEMA = {
    "type": "object",
    "properties": {
        "t": {"type": "string", "enum": list(TEMPLATES)},
        "eyebrow": {"type": "string"},
        "title": {"type": "string"},
        "sub": {"type": "string"},
        "items": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
        "chip": {"type": "string"},
        "big": {"type": "string"},
        "label": {"type": "string"},
        "note": {"type": "string"},
        "myth": {"type": "string"},
        "fact": {"type": "string"},
        "num": {"type": "string"},
        "body": {"type": "string"},
        "rows": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
        "lines": {"type": "array", "items": {"type": "string"}},
        "footer": {"type": "string"},
        "quote": {"type": "string"},
        "author": {"type": "string"},
        "cite": {"type": "string"},
    },
    "required": ["t"],
    "additionalProperties": False,
}
