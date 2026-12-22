"""Weekly contact sheet and summary, for approving a week at a glance."""
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .design import BG, FD, INK, MUTED, RED, GREEN

STATUS_COL = {"ready": (46, 120, 200), "approved": GREEN, "posted": GREEN, "blocked": RED,
              "failed": RED, "missed": RED, "made": MUTED}


def contact_sheet(week, posts, post_dirs, out_path, slots):
    tw, th, pad, top, left = 300, 375, 24, 160, 150
    days = sorted({datetime.fromisoformat(p["when"]).date() for p in posts})
    sheet = Image.new("RGB", (left + 7 * (tw + pad) + pad, top + len(slots) * (th + 80) + 40), BG)
    d = ImageDraw.Draw(sheet)
    f1 = ImageFont.truetype(FD + "InterDisplay-Bold.otf", 44)
    f2 = ImageFont.truetype(FD + "Inter-SemiBold.otf", 24)
    f3 = ImageFont.truetype(FD + "Inter-Regular.otf", 20)
    d.text((pad, 34), f"Week of {week} · {len(posts)} posts", font=f1, fill=INK)
    for k, day in enumerate(days):
        d.text((left + k * (tw + pad) + tw / 2, top - 30), day.strftime("%a %b %d"), font=f2, fill=INK, anchor="mm")
    for r, lab in enumerate(slots):
        d.text((pad, top + r * (th + 80) + th / 2), lab, font=f2, fill=MUTED, anchor="lm")
    for p, pd in zip(posts, post_dirs):
        when = datetime.fromisoformat(p["when"])
        col = days.index(when.date())
        row = slots.index(when.strftime("%H:%M")) if when.strftime("%H:%M") in slots else 0
        x, y = left + col * (tw + pad), top + row * (th + 80)
        first = Path(pd) / (p["files"][0] if p.get("files") else "")
        if first.is_file():
            with Image.open(first) as im:
                sheet.paste(im.convert("RGB").resize((tw, th), Image.LANCZOS), (x, y))
        d.rectangle([x, y, x + tw - 1, y + th - 1], outline=(220, 216, 210), width=2)
        tag = {"carousel": f"carousel · {len(p.get('files', []))}", "reel": f"reel · {p.get('video_seconds', '?')} s"}.get(p["format"], "single")
        d.text((x, y + th + 8), f"{p['n']:02d} · {tag}", font=f3, fill=MUTED)
        st = p.get("status", "made")
        label = st.upper() + (" (SIMULATED)" if (p.get("publish") or {}).get("simulated") else "")
        if p.get("insights"):
            label += f" · score {p['insights']['score']}"
        d.text((x, y + th + 34), label, font=f3, fill=STATUS_COL.get(st, MUTED))
    sheet.save(out_path, quality=88)
    return out_path


def summary_md(week, plan, posts, research=None):
    lines = [f"# Week of {week}: {len(posts)} posts", ""]
    counts = {}
    for p in posts:
        counts[p["status"]] = counts.get(p["status"], 0) + 1
    lines += [f"Planned in **{plan['mode']}** mode. Status: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())), "",
              "Pillar weights used: " + ", ".join(f"{k} {v:.2f}" for k, v in plan["pillar_weights"].items()), "",
              "![contact sheet](contact-sheet.jpg)", ""]
    blocked = [p for p in posts if p["status"] == "blocked"]
    if blocked:
        lines += ["## Blocked by the reviewer", ""]
        for p in blocked:
            lines.append(f"- **{p['n']:02d} {p['title']}**: " + "; ".join(p["review"]["problems"]))
        lines.append("")
    if research and research.get("changes"):
        lines += ["## Proposed fact changes (not applied)", ""]
        for c in research["changes"]:
            lines.append(f"- {c['action']} `{c['id']}`: {c['text']} ({c['reason']})")
        lines.append("")
    lines += ["## Posts", ""]
    for p in posts:
        when = datetime.fromisoformat(p["when"]).strftime("%a %d %b, %H:%M")
        lines += [f"### {p['n']:02d} · {when} · {p['format']} · {p['pillar']}", "",
                  f"**{p['title']}**  ", f"Status: {p['status']} · written by: {p['written_by']} · facts: {', '.join(p['fact_ids'])}", "",
                  "```", p["caption"], "", " ".join(p["hashtags"]), "```", ""]
        if (p.get("review") or {}).get("warnings"):
            lines += ["Reviewer notes: " + "; ".join(p["review"]["warnings"]), ""]
    return "\n".join(lines)
