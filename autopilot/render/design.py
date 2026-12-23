"""Brand design systems (Launchpad by Axonscape, Ancient Mind Co), rendered with Pillow.
set_theme(name) switches colours, display font, logo and footer for an account."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math, re

W, H = 1080, 1350
SS = 2  # supersample factor

BG = (250, 249, 247)
INK = (31, 30, 28)
MUTED = (107, 104, 98)
LINE = (229, 225, 218)
CARD = (255, 255, 255)
DARK = (31, 30, 28)
DARK2 = (44, 42, 39)
CYAN = (46, 226, 224)
VIOLET = (99, 91, 255)
RED = (214, 69, 65)
AMBER = (214, 140, 30)
GREEN = (30, 150, 90)
REDBG = (253, 236, 234)
GREENBG = (230, 245, 236)

import os
FD = os.path.join(os.path.dirname(__file__), "fonts") + "/"
FM = FD
_cache = {}

THEMES = {
    "launchpad": {"brand": "launchpad", "by": "by Axonscape", "cta": "Free launch check · link in bio",
                  "cta_line": "Link in bio  ·  launchpad.axonscape.com", "logo": "a-mark", "fonts": {}},
    "ancientmind": {
        "brand": "Ancient Mind Co", "by": "", "cta": "8-minute practices · link in bio",
        "cta_line": "Link in bio  ·  ancientmindco.gumroad.com", "logo": "moon", "cta_box": False,
        "colors": {"BG": (16, 20, 32), "INK": (241, 233, 214), "MUTED": (164, 156, 138), "LINE": (52, 58, 78),
                   "CARD": (26, 31, 47), "DARK": (10, 12, 20), "DARK2": (34, 40, 58), "CYAN": (231, 190, 110),
                   "VIOLET": (201, 120, 64), "GREEN": (150, 190, 140), "RED": (214, 110, 90),
                   "REDBG": (60, 36, 36), "GREENBG": (30, 52, 44)},
        "fonts": {"display": "serif_b", "display_x": "serif_b"},
    },
}
def _brand_theme(brand, cta, cta_line, initial, colors):
    return {"brand": brand, "by": "", "cta": cta, "cta_line": cta_line, "logo": "badge", "initial": initial,
            "cta_box": False, "colors": colors, "fonts": {}}


THEMES.update({
    "popcorn": _brand_theme("Popcorn Gaming", "GTA 6 news · Hindi + English", "YouTube  ·  @popcorngaminghindi", "P",
                            {"BG": (18, 12, 30), "INK": (255, 246, 230), "MUTED": (176, 160, 190), "LINE": (60, 44, 84),
                             "CARD": (30, 22, 48), "DARK": (10, 6, 18), "DARK2": (40, 28, 62), "CYAN": (255, 196, 40),
                             "VIOLET": (236, 72, 153), "GREEN": (120, 220, 140), "RED": (255, 92, 92),
                             "REDBG": (66, 24, 40), "GREENBG": (24, 56, 40)}),
    "genz": _brand_theme("Genz Motivation", "Daily motivation", "Follow  ·  @genzmotivation_official", "G",
                         {"BG": (12, 12, 12), "INK": (250, 250, 245), "MUTED": (160, 160, 152), "LINE": (48, 48, 48),
                          "CARD": (24, 24, 24), "DARK": (6, 6, 6), "DARK2": (34, 34, 34), "CYAN": (198, 255, 60),
                          "VIOLET": (60, 220, 200), "GREEN": (160, 230, 120), "RED": (255, 100, 90),
                          "REDBG": (60, 26, 24), "GREENBG": (28, 52, 30)}),
    "dws": _brand_theme("Dimension Web Solutions", "Web tips for small businesses", "Follow for weekly web tips", "D",
                        {"BG": (244, 247, 252), "INK": (14, 24, 44), "MUTED": (92, 104, 128), "LINE": (214, 222, 236),
                         "CARD": (255, 255, 255), "DARK": (14, 24, 44), "DARK2": (30, 44, 74), "CYAN": (37, 99, 235),
                         "VIOLET": (14, 165, 233), "GREEN": (22, 163, 74), "RED": (220, 38, 38),
                         "REDBG": (254, 226, 226), "GREENBG": (220, 252, 231)}),
    "dme": _brand_theme("Dimension Marketing Experts", "Marketing skills, one tip at a time", "Follow for marketing tips", "M",
                        {"BG": (250, 246, 240), "INK": (30, 26, 22), "MUTED": (110, 100, 90), "LINE": (228, 218, 204),
                         "CARD": (255, 255, 255), "DARK": (30, 26, 22), "DARK2": (60, 50, 40), "CYAN": (234, 88, 12),
                         "VIOLET": (219, 39, 119), "GREEN": (22, 163, 74), "RED": (220, 38, 38),
                         "REDBG": (254, 226, 226), "GREENBG": (220, 252, 231)}),
})
THEME = THEMES["launchpad"]
_DEFAULT_COLORS = None


def set_theme(name):
    """Switches the whole design system (both this module and the slide templates)."""
    global THEME, _DEFAULT_COLORS
    import sys
    mod = sys.modules[__name__]
    names = ["BG", "INK", "MUTED", "LINE", "CARD", "DARK", "DARK2", "CYAN", "VIOLET", "RED", "AMBER", "GREEN", "REDBG", "GREENBG"]
    if _DEFAULT_COLORS is None:
        _DEFAULT_COLORS = {n: getattr(mod, n) for n in names}
    THEME = THEMES.get(name or "launchpad", THEMES["launchpad"])
    colors = dict(_DEFAULT_COLORS, **THEME.get("colors", {}))
    tmpl = sys.modules.get(__package__ + ".templates")
    for n, v in colors.items():
        setattr(mod, n, v)
        if tmpl is not None and hasattr(tmpl, n):
            setattr(tmpl, n, v)
    gradient.__defaults__ = (colors["CYAN"], colors["VIOLET"], 35)
    _cache.clear()
    _grad_cache.clear()


def font(kind, size):
    size = int(size * SS)
    key = (kind, size)
    if key not in _cache:
        path = {
            "display": FD + "InterDisplay-Bold.otf",
            "display_x": FD + "InterDisplay-ExtraBold.otf",
            "bold": FD + "Inter-Bold.otf",
            "semi": FD + "Inter-SemiBold.otf",
            "medium": FD + "Inter-Medium.otf",
            "regular": FD + "Inter-Regular.otf",
            "mono": FM + "DejaVuSansMono.ttf",
            "mono_b": FM + "DejaVuSansMono-Bold.ttf",
            "serif": FD + "Caladea-Regular.ttf",
            "serif_b": FD + "Caladea-Bold.ttf",
            "serif_i": FD + "Caladea-Italic.ttf",
        }[THEME.get("fonts", {}).get(kind, kind)]
        _cache[key] = ImageFont.truetype(path, size)
    return _cache[key]


def gradient(w, h, c1=CYAN, c2=VIOLET, angle=35):
    g = Image.new("RGB", (w, h))
    px = g.load()
    a = math.radians(angle)
    dx, dy = math.cos(a), math.sin(a)
    span = abs(w * dx) + abs(h * dy)
    # build row-wise for speed
    for y in range(h):
        for x in range(w):
            t = (x * dx + y * dy) / span
            t = max(0, min(1, t))
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    return g


_grad_cache = {}

THEMES = {
    "launchpad": {"brand": "launchpad", "by": "by Axonscape", "cta": "Free launch check · link in bio",
                  "cta_line": "Link in bio  ·  launchpad.axonscape.com", "logo": "a-mark", "fonts": {}},
    "ancientmind": {
        "brand": "Ancient Mind Co", "by": "", "cta": "8-minute practices · link in bio",
        "cta_line": "Link in bio  ·  ancientmindco.gumroad.com", "logo": "moon", "cta_box": False,
        "colors": {"BG": (16, 20, 32), "INK": (241, 233, 214), "MUTED": (164, 156, 138), "LINE": (52, 58, 78),
                   "CARD": (26, 31, 47), "DARK": (10, 12, 20), "DARK2": (34, 40, 58), "CYAN": (231, 190, 110),
                   "VIOLET": (201, 120, 64), "GREEN": (150, 190, 140), "RED": (214, 110, 90),
                   "REDBG": (60, 36, 36), "GREENBG": (30, 52, 44)},
        "fonts": {"display": "serif_b", "display_x": "serif_b"},
    },
}
def _brand_theme(brand, cta, cta_line, initial, colors):
    return {"brand": brand, "by": "", "cta": cta, "cta_line": cta_line, "logo": "badge", "initial": initial,
            "cta_box": False, "colors": colors, "fonts": {}}


THEMES.update({
    "popcorn": _brand_theme("Popcorn Gaming", "GTA 6 news · Hindi + English", "YouTube  ·  @popcorngaminghindi", "P",
                            {"BG": (18, 12, 30), "INK": (255, 246, 230), "MUTED": (176, 160, 190), "LINE": (60, 44, 84),
                             "CARD": (30, 22, 48), "DARK": (10, 6, 18), "DARK2": (40, 28, 62), "CYAN": (255, 196, 40),
                             "VIOLET": (236, 72, 153), "GREEN": (120, 220, 140), "RED": (255, 92, 92),
                             "REDBG": (66, 24, 40), "GREENBG": (24, 56, 40)}),
    "genz": _brand_theme("Genz Motivation", "Daily motivation", "Follow  ·  @genzmotivation_official", "G",
                         {"BG": (12, 12, 12), "INK": (250, 250, 245), "MUTED": (160, 160, 152), "LINE": (48, 48, 48),
                          "CARD": (24, 24, 24), "DARK": (6, 6, 6), "DARK2": (34, 34, 34), "CYAN": (198, 255, 60),
                          "VIOLET": (60, 220, 200), "GREEN": (160, 230, 120), "RED": (255, 100, 90),
                          "REDBG": (60, 26, 24), "GREENBG": (28, 52, 30)}),
    "dws": _brand_theme("Dimension Web Solutions", "Web tips for small businesses", "Follow for weekly web tips", "D",
                        {"BG": (244, 247, 252), "INK": (14, 24, 44), "MUTED": (92, 104, 128), "LINE": (214, 222, 236),
                         "CARD": (255, 255, 255), "DARK": (14, 24, 44), "DARK2": (30, 44, 74), "CYAN": (37, 99, 235),
                         "VIOLET": (14, 165, 233), "GREEN": (22, 163, 74), "RED": (220, 38, 38),
                         "REDBG": (254, 226, 226), "GREENBG": (220, 252, 231)}),
    "dme": _brand_theme("Dimension Marketing Experts", "Marketing skills, one tip at a time", "Follow for marketing tips", "M",
                        {"BG": (250, 246, 240), "INK": (30, 26, 22), "MUTED": (110, 100, 90), "LINE": (228, 218, 204),
                         "CARD": (255, 255, 255), "DARK": (30, 26, 22), "DARK2": (60, 50, 40), "CYAN": (234, 88, 12),
                         "VIOLET": (219, 39, 119), "GREEN": (22, 163, 74), "RED": (220, 38, 38),
                         "REDBG": (254, 226, 226), "GREENBG": (220, 252, 231)}),
})
THEME = THEMES["launchpad"]
_DEFAULT_COLORS = None


def set_theme(name):
    """Switches the whole design system (both this module and the slide templates)."""
    global THEME, _DEFAULT_COLORS
    import sys
    mod = sys.modules[__name__]
    names = ["BG", "INK", "MUTED", "LINE", "CARD", "DARK", "DARK2", "CYAN", "VIOLET", "RED", "AMBER", "GREEN", "REDBG", "GREENBG"]
    if _DEFAULT_COLORS is None:
        _DEFAULT_COLORS = {n: getattr(mod, n) for n in names}
    THEME = THEMES.get(name or "launchpad", THEMES["launchpad"])
    colors = dict(_DEFAULT_COLORS, **THEME.get("colors", {}))
    tmpl = sys.modules.get(__package__ + ".templates")
    for n, v in colors.items():
        setattr(mod, n, v)
        if tmpl is not None and hasattr(tmpl, n):
            setattr(tmpl, n, v)
    gradient.__defaults__ = (colors["CYAN"], colors["VIOLET"], 35)
    _cache.clear()
    _grad_cache.clear()


def grad_tile(w, h):
    key = (w, h)
    if key not in _grad_cache:
        small = gradient(max(2, w // 8), max(2, h // 8))
        _grad_cache[key] = small.resize((w, h), Image.BILINEAR)
    return _grad_cache[key]


class Canvas:
    def __init__(self, theme="light"):
        self.theme = theme
        bg = BG if theme == "light" else DARK
        self.img = Image.new("RGB", (W * SS, H * SS), bg)
        self.d = ImageDraw.Draw(self.img)
        self.ink = INK if theme == "light" else (245, 243, 238)
        self.muted = MUTED if theme == "light" else (170, 166, 158)
        self.line = LINE if theme == "light" else (66, 63, 58)

    # --- primitives (coords in 1080-space) ---
    def s(self, v):
        return int(round(v * SS))

    def rect(self, x, y, w, h, fill=None, outline=None, r=0, width=2):
        self.d.rounded_rectangle(
            [self.s(x), self.s(y), self.s(x + w), self.s(y + h)],
            radius=self.s(r), fill=fill, outline=outline, width=self.s(width) if outline else 0)

    def grad_rect(self, x, y, w, h, r=0):
        g = grad_tile(self.s(w), self.s(h))
        m = Image.new("L", g.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, g.size[0] - 1, g.size[1] - 1], radius=self.s(r), fill=255)
        self.img.paste(g, (self.s(x), self.s(y)), m)

    def circle(self, cx, cy, r, fill):
        self.d.ellipse([self.s(cx - r), self.s(cy - r), self.s(cx + r), self.s(cy + r)], fill=fill)

    def text(self, x, y, s, f, fill=None, anchor="la"):
        self.d.text((self.s(x), self.s(y)), s, font=f, fill=fill or self.ink, anchor=anchor)

    def tlen(self, s, f):
        return f.getlength(s) / SS

    def grad_text(self, x, y, s, f, anchor="la"):
        bbox = self.d.textbbox((self.s(x), self.s(y)), s, font=f, anchor=anchor)
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if bw <= 0 or bh <= 0:
            return
        m = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(m).text((self.s(x) - bbox[0], self.s(y) - bbox[1]), s, font=f, fill=255, anchor=anchor)
        g = grad_tile(bw, bh)
        self.img.paste(g, (bbox[0], bbox[1]), m)

    # --- rich text with [[accent]] markup, wrapped ---
    def rich(self, x, y, markup, f, maxw, lh=1.12, fill=None, accent="grad", align="left", dry=False):
        tokens = []
        for part in re.split(r"(\[\[.*?\]\])", markup):
            if not part:
                continue
            acc = part.startswith("[[")
            part = part[2:-2] if acc else part
            for w in re.split(r"(\s+)", part):
                if w == "":
                    continue
                tokens.append((w, acc))
        lines, cur, curw = [], [], 0.0
        for w, acc in tokens:
            if w == "\n":
                pass
            if w.strip() == "":
                if "\n" in w:
                    lines.append(cur); cur, curw = [], 0.0
                    continue
                if cur:
                    cur.append((" ", acc)); curw += self.tlen(" ", f)
                continue
            ww = self.tlen(w, f)
            if curw + ww > maxw and cur:
                while cur and cur[-1][0] == " ":
                    curw -= self.tlen(" ", f); cur.pop()
                lines.append(cur); cur, curw = [], 0.0
            cur.append((w, acc)); curw += ww
        if cur:
            lines.append(cur)
        size = f.size / SS
        step = size * lh
        if not dry:
            for i, ln in enumerate(lines):
                while ln and ln[-1][0] == " ":
                    ln.pop()
                lw = sum(self.tlen(t, f) for t, _ in ln)
                cx = x if align == "left" else x + (maxw - lw) / 2
                # merge runs
                runs = []
                for t, acc in ln:
                    if runs and runs[-1][1] == acc:
                        runs[-1][0] += t
                    else:
                        runs.append([t, acc])
                for t, acc in runs:
                    if acc and accent == "grad":
                        self.grad_text(cx, y + i * step, t, f)
                    elif acc:
                        self.text(cx, y + i * step, t, f, fill=accent)
                    else:
                        self.text(cx, y + i * step, t, f, fill=fill)
                    cx += self.tlen(t, f)
        return len(lines) * step

    # --- brand pieces ---
    def logo(self, x, y, h=34):
        # A-mark: top dot, two legs, arch crossbar; drawn in a mask then filled with gradient
        w = h * 0.86
        S = self.s
        m = Image.new("L", (S(w + 8), S(h + 8)), 0)
        md = ImageDraw.Draw(m)
        o = 4
        top = (S(o + w / 2), S(o + h * 0.12))
        bl = (S(o + w * 0.12), S(o + h * 0.88))
        br = (S(o + w * 0.88), S(o + h * 0.88))
        lw = max(2, S(h * 0.085))
        md.line([top, bl], fill=255, width=lw)
        md.line([top, br], fill=255, width=lw)
        md.arc([S(o + w * 0.2), S(o + h * 0.5), S(o + w * 0.8), S(o + h * 1.05)], 190, 350, fill=255, width=lw)
        g = grad_tile(m.size[0], m.size[1]).rotate(0)
        gv = Image.new("RGB", m.size)
        # vertical gradient cyan (top) -> violet (bottom)
        for yy in range(m.size[1]):
            t = yy / m.size[1]
            c = tuple(int(CYAN[i] + (VIOLET[i] - CYAN[i]) * t) for i in range(3))
            ImageDraw.Draw(gv).line([(0, yy), (m.size[0], yy)], fill=c)
        self.img.paste(gv, (S(x - o), S(y - o)), m)
        r = h * 0.12
        self.circle(x + w / 2, y + h * 0.12, r, CYAN)
        self.circle(x + w * 0.12, y + h * 0.88, r, VIOLET)
        self.circle(x + w * 0.88, y + h * 0.88, r, VIOLET)
        return w

    def badge(self, x, y, h=34):
        """A rounded square in the brand colour with the brand's initial."""
        self.rect(x, y, h, h, fill=CYAN, r=int(h * 0.24))
        self.text(x + h / 2, y + h / 2 + 1, THEME.get("initial", "•"), font("bold", int(h * 0.6)), fill=BG, anchor="mm")
        return h

    def moon(self, x, y, h=34):
        """Ancient Mind Co mark: a crescent moon over a small flame dot."""
        r = h * 0.42
        cx, cy = x + r, y + h * 0.45
        self.circle(cx, cy, r, CYAN)
        self.circle(cx + r * 0.45, cy - r * 0.25, r * 0.86, BG)
        self.circle(cx + r * 0.25, y + h * 0.95, h * 0.07, VIOLET)
        return r * 2

    def footer(self, cta=None):
        cta = cta or THEME["cta"]
        y = H - 92
        self.d.line([(self.s(72), self.s(y - 28)), (self.s(W - 72), self.s(y - 28))], fill=self.line, width=self.s(2))
        lw = {"moon": self.moon, "badge": self.badge}.get(THEME.get("logo"), self.logo)(72, y - 4, 34)
        bf = font("serif_b", 30) if THEME.get("logo") == "moon" else font("semi", 30)
        self.text(72 + lw + 14, y + 13, THEME["brand"], bf, anchor="lm")
        if THEME.get("by"):
            self.text(72 + lw + 14 + self.tlen(THEME["brand"], bf) + 10, y + 15, THEME["by"],
                      font("regular", 20), fill=self.muted, anchor="lm")
        self.text(W - 72, y + 13, cta, font("medium", 22), fill=self.muted, anchor="rm")

    def eyebrow(self, x, y, s, fill=None):
        f = font("mono_b", 22)
        self.text(x, y, s.upper(), f, fill=fill or self.muted)

    def chip(self, x, y, s, dark=True, f=None):
        f = f or font("semi", 26)
        tw = self.tlen(s, f)
        h = 58
        if dark:
            self.rect(x, y, tw + 48, h, fill=self.ink, r=12)
            self.text(x + 24, y + h / 2, s, f, fill=BG if self.theme == "light" else DARK, anchor="lm")
        else:
            self.rect(x, y, tw + 48, h, fill=CARD if self.theme == "light" else DARK2, outline=self.line, r=12)
            self.text(x + 24, y + h / 2, s, f, anchor="lm")
        return tw + 48

    def counter(self, i, n):
        f = font("mono", 22)
        self.text(W - 72, 84, f"{i}/{n}", f, fill=self.muted, anchor="ra")
        if i < n:
            self.text(W - 72, 116, "swipe →", font("medium", 22), fill=self.muted, anchor="ra")

    def accent_bar(self, x, y, w=72, h=8):
        self.grad_rect(x, y, w, h, r=4)

    def terminal(self, x, y, w, lines, title="~/your-app", lh=40, size=24, pad=36):
        h = pad * 2 + 46 + len(lines) * lh
        self.rect(x, y, w, h, fill=DARK, r=22)
        for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            self.circle(x + 34 + i * 26, y + 30, 8, c)
        self.text(x + w / 2, y + 30, title, font("mono", 20), fill=(150, 146, 138), anchor="mm")
        cy = y + 60 + pad / 2
        for ln in lines:
            if isinstance(ln, str):
                ln = [(ln, (235, 232, 225))]
            cx = x + pad
            for seg, col in ln:
                fb = font("mono_b" if col in ("b",) else "mono", size)
                if col == "b":
                    col = (245, 243, 238)
                if col == "grad":
                    self.grad_text(cx, cy, seg, font("mono_b", size))
                else:
                    self.text(cx, cy, seg, fb, fill=col)
                cx += self.tlen(seg, fb)
            cy += lh
        return h

    def check(self, x, y, size=26, color=GREEN):
        S = self.s
        self.d.line([(S(x), S(y + size * 0.55)), (S(x + size * 0.38), S(y + size * 0.9)), (S(x + size), S(y + size * 0.12))],
                    fill=color, width=S(size * 0.16), joint="curve")

    def cross(self, x, y, size=24, color=RED):
        S = self.s
        w = S(size * 0.16)
        self.d.line([(S(x), S(y)), (S(x + size), S(y + size))], fill=color, width=w)
        self.d.line([(S(x + size), S(y)), (S(x), S(y + size))], fill=color, width=w)

    def save(self, path, center=True):
        if center and getattr(self, "center", True):
            from PIL import ImageChops
            y0, y1 = self.s(150), self.s(H - 125)
            band = self.img.crop((0, y0, self.img.width, y1))
            bg = Image.new("RGB", band.size, BG if self.theme == "light" else DARK)
            df = ImageChops.difference(band, bg)
            r, g, b = df.split()
            mx = ImageChops.lighter(ImageChops.lighter(r, g), b)
            bb = mx.point(lambda v: 255 if v > 3 else 0).getbbox()
            if bb:
                content = band.crop((0, bb[1], band.width, bb[3]))
                ch = bb[3] - bb[1]
                ny = (band.height - ch) // 2
                ny = int(ny * 0.85)  # sit slightly above centre
                band2 = bg.copy()
                band2.paste(content, (0, ny))
                self.img.paste(band2, (0, y0))
        out = self.img.resize((W, H), Image.LANCZOS)
        out.save(path, "PNG", optimize=True)
        return out
