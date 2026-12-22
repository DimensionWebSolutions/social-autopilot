"""Plain-file state: weeks, the post queue, history and learnings, all as JSON in data/.
Files are committed back to the repo by the scheduled runner, so state survives between runs."""
import json
from datetime import datetime
from pathlib import Path


def read_json(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text())


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n")


def append_jsonl(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(obj, ensure_ascii=False, default=str) + "\n")


def now(settings):
    if settings.now_override:
        dt = datetime.fromisoformat(settings.now_override)
        return dt if dt.tzinfo else dt.replace(tzinfo=settings.tz)
    return datetime.now(settings.tz)


class Store:
    """Layout:
    data/weeks/<week>/plan.json           planner output
    data/weeks/<week>/posts/<id>/post.json one post: copy, slides, files, status
    data/weeks/<week>/posts/<id>/*.jpg|mp4 rendered media
    data/weeks/<week>/approval.json       who approved the week, and when
    data/history.json                     every post made, for repeat-avoidance
    data/learnings.json                   analyst output, read by the planner
    data/publish_log.jsonl                every publish attempt (dry or live)
    data/facts_snapshot/                  research agent's raw page reads
    """

    def __init__(self, settings):
        self.s = settings
        self.root = settings.data_dir

    def week_dir(self, week):
        return self.root / "weeks" / week

    def post_dirs(self, week):
        d = self.week_dir(week) / "posts"
        return sorted(p for p in d.iterdir() if p.is_dir()) if d.exists() else []

    def load_post(self, post_dir):
        return read_json(Path(post_dir) / "post.json")

    def save_post(self, post_dir, post):
        write_json(Path(post_dir) / "post.json", post)

    def all_posts(self):
        out = []
        wroot = self.root / "weeks"
        if not wroot.exists():
            return out
        for w in sorted(wroot.iterdir()):
            for pd in self.post_dirs(w.name):
                out.append((pd, self.load_post(pd)))
        return out

    @property
    def history_file(self):
        return self.root / "history.json"

    @property
    def learnings_file(self):
        return self.root / "learnings.json"

    @property
    def publish_log(self):
        return self.root / "publish_log.jsonl"
