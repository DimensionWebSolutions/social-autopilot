"""Word-for-word quotations from public-domain books.

An account can list books in `brand.quote_sources` (Project Gutenberg plain-text
files). The research step downloads them into data/.../sources/. The creator is
given a sample of passages to choose from, and the reviewer blocks any quote
slide whose text isn't found word for word in a downloaded source, so a quote
can't be misremembered or made up."""
import random
import re
import unicodedata
from pathlib import Path

import requests

from .store import read_json, write_json

START = re.compile(r"\*\*\* ?START OF (THE|THIS) PROJECT GUTENBERG.*?\*\*\*", re.I | re.S)
END = re.compile(r"\*\*\* ?END OF (THE|THIS) PROJECT GUTENBERG", re.I)


def source_dir(settings):
    return settings.data_dir / "sources"


def norm(text):
    """Compare text loosely on layout only: quotes, dashes, spaces, case of nothing."""
    t = unicodedata.normalize("NFKC", text)
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    t = t.replace("\u2014", "-").replace("\u2013", "-").replace("_", "")
    t = re.sub(r"\[[A-Z0-9]{1,3}\]", "", t)  # footnote marks like [A] or [12]
    t = re.sub(r"\[\[|\]\]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def header_field(raw, name):
    m = re.search(rf"^{name}:\s*(.+)$", raw[:6000], re.M)
    return m.group(1).strip() if m else None


def fetch(settings, log=print):
    """Downloads each configured book once (kept in data/.../sources/)."""
    out = source_dir(settings)
    meta = read_json(out / "index.json", {}) or {}
    for src in settings.get("brand.quote_sources", []) or []:
        path = out / f"{src['id']}.txt"
        if path.exists() and src["id"] in meta:
            continue
        try:
            r = requests.get(src["url"], timeout=60, headers={"User-Agent": "social-autopilot/0.2"})
            r.raise_for_status()
        except requests.RequestException as e:
            log(f"  quotes: couldn't download {src['id']} ({type(e).__name__})")
            continue
        raw = r.content.decode("utf-8", "replace")
        if src.get("expect") and src["expect"].lower() not in raw[:6000].lower():
            log(f"  quotes: {src['id']} doesn't look like the expected book; skipped")
            continue
        title, translator = header_field(raw, "Title"), header_field(raw, "Translator")
        m1, m2 = START.search(raw), END.search(raw)
        body = raw[m1.end() if m1 else 0: m2.start() if m2 else len(raw)]
        out.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
        cite = src.get("cite") or (f"{title}, tr. {translator}" if translator else title or src["id"])
        meta[src["id"]] = {"author": src["author"], "cite": cite, "url": src["url"]}
        log(f"  quotes: downloaded {src['id']} ({len(body) // 1000} KB): {cite}")
    write_json(out / "index.json", meta)
    return meta


# Words that usually mean a passage leans on the one before it.
WEAK_STARTS = {"and", "but", "or", "nor", "for", "so", "yet", "is", "are", "was", "were", "then", "thus",
               "therefore", "hence", "this", "these", "that", "those", "he", "she", "it", "they", "him",
               "his", "her", "its", "their", "such", "which", "who", "whom", "also", "again", "here", "there"}


def passages(text, lo=50, hi=230):
    """Complete sentences (one or two in a row) from a book, sized for a slide."""
    out = []
    for para in re.split(r"\n\s*\n", text):
        p = re.sub(r"\s+", " ", para).strip()
        p = re.sub(r"\[[A-Z0-9]{1,3}\]", "", p)      # footnote marks
        p = re.sub(r"^\d{1,3}\.\s+", "", p)          # verse numbers like "1. "
        if len(p) < lo or re.search(r"\d|\[|\]|CHAPTER|BOOK [IVX]|Footnote|http", p) or p.isupper():
            continue
        sents = [s.strip() for s in re.split(r"(?<=[.!])\s+(?=[A-Z\"'])", p) if s.strip()]
        for i in range(len(sents)):
            # a passage must start where a sentence starts, so it reads on its own
            if i and not re.search(r"[.!]['\"]?$", sents[i - 1]):
                continue
            for j in (1, 2):
                chunk = " ".join(sents[i:i + j])
                words = [w.strip("\"',;:").lower() for w in chunk.split()[:4]]
                speaker = re.match(r"^[A-Z][a-z]+\.\s", chunk)       # "Krishna. ..." speaker labels
                if (lo <= len(chunk) <= hi and chunk[0].isupper() and chunk[-1] in ".!"
                        and words and words[0] not in WEAK_STARTS and not speaker
                        and not {"therefore", "then", "thus"} & set(words[:3]) and "--" not in chunk[:3]):
                    out.append(chunk)
    return list(dict.fromkeys(out))


def bank(settings, k=24, seed=0):
    """A random sample of passages from every downloaded book."""
    d = source_dir(settings)
    meta = read_json(d / "index.json", {}) or {}
    rng = random.Random(seed)
    per = max(1, k // max(1, len(meta)))
    out = []
    srcs = settings.get("brand.quote_sources", []) or []
    spans = {x["id"]: (x.get("start_at"), x.get("end_before")) for x in srcs}
    cites = {x["id"]: x.get("cite") for x in srcs}
    for sid, m in meta.items():
        p = d / f"{sid}.txt"
        if not p.exists():
            continue
        text = p.read_text()
        start, end = spans.get(sid, (None, None))
        if start and start in text:
            text = text[text.index(start):]      # skip the editor's introduction
        if end and end in text:
            text = text[:text.index(end)]        # and the notes or index at the back
        ps = passages(text)
        cite = cites.get(sid) or m["cite"]
        for q in rng.sample(ps, min(per, len(ps))):
            out.append({"source": sid, "quote": q, "author": m["author"], "cite": cite})
    rng.shuffle(out)
    return out[:k]


def verify(settings, quote, author=None):
    """True if the quote appears word for word in a downloaded book (by that author, if given)."""
    d = source_dir(settings)
    meta = read_json(d / "index.json", {}) or {}
    q = norm(quote).strip('"\' ')
    if len(q) < 12:
        return False
    for sid, m in meta.items():
        if author and author.strip().lower() not in m["author"].lower():
            continue
        p = d / f"{sid}.txt"
        if p.exists() and q in norm(p.read_text()):
            return True
    return False
