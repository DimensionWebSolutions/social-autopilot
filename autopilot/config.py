"""Loads config.yaml and environment settings. Secrets only ever come from the environment."""
import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(os.environ.get("AUTOPILOT_HOME", Path(__file__).resolve().parent.parent))


@dataclass
class Settings:
    raw: dict
    root: Path
    data_dir: Path
    live_flag: bool = False  # --live on the command line
    now_override: str | None = None  # for simulations: ISO time to treat as "now"
    log: list = field(default_factory=list)

    def get(self, dotted, default=None):
        cur = self.raw
        for part in dotted.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur

    @property
    def tz(self):
        return ZoneInfo(self.get("timezone", "UTC"))

    def path(self, rel):
        return self.root / rel

    # --- secrets: environment only ---
    @staticmethod
    def secret(name):
        v = os.environ.get(name, "").strip()
        return v or None

    @property
    def is_live(self):
        """All three locks must be open to publish for real."""
        return (
            bool(self.get("live_posting", False))
            and (self.secret("AUTOPILOT_LIVE") or "").lower() == "yes"
            and self.live_flag
        )

    def live_lock_report(self):
        return {
            "config live_posting": bool(self.get("live_posting", False)),
            "AUTOPILOT_LIVE secret = yes": (self.secret("AUTOPILOT_LIVE") or "").lower() == "yes",
            "--live flag": self.live_flag,
        }


def load(config_path=None, data_dir=None, live=False, now=None):
    root = ROOT
    cfg_file = Path(config_path) if config_path else root / "config.yaml"
    raw = yaml.safe_load(cfg_file.read_text())
    dd = Path(data_dir) if data_dir else root / "data"
    dd.mkdir(parents=True, exist_ok=True)
    return Settings(raw=raw, root=root, data_dir=dd, live_flag=live, now_override=now)
