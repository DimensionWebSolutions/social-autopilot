from .design import *

M = 72  # margin
CW = W - 2 * M


def hook(c, eyebrow, title, sub=None, chip=None, size=92, top=200, n=None):
    if n:
        c.counter(*n)
    c.eyebrow(M, 92, eyebrow)
    c.accent_bar(M, top - 40)
    h = c.rich(M, top, title, font("display", size), CW, lh=1.08)
    y = top + h + 40
    if sub:
        y += c.rich(M, y, sub, font("regular", 36), CW - 40, lh=1.38, fill=c.muted) + 40
    if chip:
        c.chip(M, y, chip)
    return y


def stat(c, n, eyebrow, big, label, note=None):
    c.counter(*n)
    c.eyebrow(M, 92, eyebrow)
    c.grad_text(M - 8, 300, big, font("display_x", 330))
    y = 700
    y += c.rich(M, y, label, font("display", 62), CW, lh=1.12) + 36
    if note:
        c.rich(M, y, note, font("regular", 30), CW, lh=1.4, fill=c.muted)


def cta(c, n, title, lines, button="Check my app, free", url="launchpad.axonscape.com"):
    if n:
        c.counter(*n)
    c.eyebrow(M, 92, "Your turn")
    c.accent_bar(M, 200)
    h = c.rich(M, 240, title, font("display", 84), CW, lh=1.08)
    y = 240 + h + 50
    for ln in lines:
        c.check(M, y + 6, 28)
        y += c.rich(M + 52, y, ln, font("medium", 34), CW - 52, lh=1.3) + 22
    y += 30
    # fake input + button like the site
    c.rect(M, y, 470, 84, fill=CARD, outline=LINE, r=12)
    c.text(M + 24, y + 42, "github.com/you/your-app", font("regular", 26), fill=(160, 156, 150), anchor="lm")
    c.rect(M + 486, y, CW - 486, 84, fill=INK, r=12)
    c.text(M + 486 + (CW - 486) / 2, y + 42, button, font("semi", 30), fill=BG, anchor="mm")
    c.text(M, y + 124, "Link in bio  ·  " + url, font("mono", 24), fill=c.muted)


def list_item(c, n, eyebrow, num, title, body, code=None, chip=None):
    c.center = False
    c.counter(*n)
    c.eyebrow(M, 92, eyebrow)
    c.grad_text(M - 8, 190, num, font("display_x", 260))
    y = 510
    y += c.rich(M, y, title, font("display", 82), CW, lh=1.08) + 36
    y += c.rich(M, y, body, font("regular", 40), CW - 10, lh=1.42, fill=c.muted) + 44
    if code:
        c.terminal(M, y, CW, code, title="example", size=26, lh=44)
    if chip:
        f = font("semi", 26)
        tw = c.tlen(chip, f)
        yy = H - 215
        c.rect(M, yy, tw + 84, 58, fill=CARD, outline=LINE, r=29)
        c.check(M + 24, yy + 17, 22)
        c.text(M + 60, yy + 29, chip, f, anchor="lm")


def stat_rows(c, n, eyebrow, title, rows, note):
    c.counter(*n)
    c.eyebrow(M, 92, eyebrow)
    c.accent_bar(M, 200)
    y = 240 + c.rich(M, 240, title, font("display", 64), CW, lh=1.1) + 50
    for pct, label in rows:
        c.rect(M, y, CW, 128, fill=CARD, outline=LINE, r=18)
        c.grad_text(M + 32, y + 64, pct, font("display_x", 64), anchor="lm")
        c.rich(M + 230, y + 46, label, font("medium", 32), CW - 270, lh=1.25)
        y += 148
    c.rich(M, y + 10, note, font("regular", 24), CW, lh=1.4, fill=c.muted)


def myth(c, myth_t, fact_t):
    c.eyebrow(M, 92, "Myth vs fact")
    y = 190
    mh = c.rich(0, 0, myth_t, font("display", 58), CW - 80, lh=1.12, dry=True) + 170
    fh = c.rich(0, 0, fact_t, font("display", 52), CW - 90, lh=1.16, dry=True) + 170
    c.rect(M, y, CW, mh, fill=REDBG, r=24)
    c.cross(M + 40, y + 46, 30)
    c.text(M + 92, y + 61, "MYTH", font("mono_b", 26), fill=RED, anchor="lm")
    c.rich(M + 40, y + 118, myth_t, font("display", 58), CW - 80, lh=1.12)
    y += mh + 40
    c.rect(M, y, CW, fh, fill=CARD, outline=LINE, r=24)
    c.grad_rect(M, y, 12, fh, r=6)
    c.check(M + 40, y + 46, 30)
    c.text(M + 92, y + 61, "FACT", font("mono_b", 26), fill=GREEN, anchor="lm")
    c.rich(M + 40, y + 118, fact_t, font("display", 52), CW - 90, lh=1.16)
