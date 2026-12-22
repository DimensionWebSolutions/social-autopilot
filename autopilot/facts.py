"""The approved facts every post must be built from."""
from datetime import date

from pathlib import Path

import yaml


class Facts:
    def __init__(self, path):
        self.path = path
        d = yaml.safe_load(Path(path).read_text())
        self.brand = d.get("brand", {})
        self.items = {f["id"]: f for f in d.get("facts", [])}

    def get(self, fid):
        return self.items.get(fid)

    def text_for(self, ids):
        return " ".join(self.items[i]["text"] for i in ids if i in self.items)

    def all_text(self):
        return " ".join(f["text"] for f in self.items.values())

    def age_days(self, fid, today=None):
        f = self.items.get(fid)
        if not f:
            return None
        checked = f["checked"]
        if isinstance(checked, str):
            checked = date.fromisoformat(checked)
        return ((today or date.today()) - checked).days

    def as_prompt(self):
        lines = [f"- [{f['id']}] {f['text']} (source: {f['source']}, checked {f['checked']})"
                 for f in self.items.values()]
        return "\n".join(lines)
