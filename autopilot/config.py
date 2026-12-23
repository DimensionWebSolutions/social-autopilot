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
    account: str = "axonscape"  # which account these settings are for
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
        if not v and os.environ.get("ALL_SECRETS"):
            import json
            try:
                v = str(json.loads(os.environ["ALL_SECRETS"]).get(name) or "").strip()
            except ValueError:
                v = ""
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


    @property
    def platform(self):
        return self.get("platform", "instagram")

    @property
    def is_default_account(self):
        return self.account == DEFAULT_ACCOUNT

    def media_prefix(self):
        """Where this account's files sit on the public media site."""
        return "" if self.is_default_account else f"accounts/{self.account}/"

    def account_secret(self, key):
        """A secret named in this account's `secrets:` map (e.g. token -> THREADS_ACCESS_TOKEN)."""
        name = (self.get("secrets") or {}).get(key)
        return self.secret(name) if name else None


DEFAULT_ACCOUNT = "axonscape"


def deep_merge(base, over, depth=0):
    """Merges an account's overrides into the settings one section deep: a section
    like `schedule` keeps the keys the account doesn't set, but a value inside it
    (such as schedule.formats or schedule.pillars) is replaced whole, so an
    account never inherits another account's formats or pillars."""
    out = dict(base)
    for k, v in (over or {}).items():
        if depth == 0 and isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v, depth + 1)
        else:
            out[k] = v
    return out


def account_names(raw, enabled_only=True):
    accts = raw.get("accounts") or {DEFAULT_ACCOUNT: {"enabled": True}}
    names = [n for n, a in accts.items() if not enabled_only or (a or {}).get("enabled", False)]
    # derived accounts (e.g. Threads copies of Instagram posts) come after their source
    return sorted(names, key=lambda n: 1 if (accts.get(n) or {}).get("derive_from") else 0)


def load(config_path=None, data_dir=None, live=False, now=None, account=None):
    """Settings for one account. The default account (axonscape) uses the top-level
    settings and data/. Any other account deep-merges its `overrides` over the
    top-level settings and keeps its files in data/accounts/<name>/."""
    root = ROOT
    cfg_file = Path(config_path) if config_path else root / "config.yaml"
    raw = yaml.safe_load(cfg_file.read_text())
    name = account or DEFAULT_ACCOUNT
    accts = raw.get("accounts") or {}
    if name != DEFAULT_ACCOUNT and name not in accts:
        raise SystemExit(f"Unknown account '{name}'. Accounts in config.yaml: {', '.join(accts) or DEFAULT_ACCOUNT}")
    acct = accts.get(name) or {}
    merged = deep_merge(raw, acct.get("overrides") or {})
    for k, v in acct.items():
        if k != "overrides":
            merged[k] = v
    base = Path(data_dir) if data_dir else root / "data"
    dd = base if name == DEFAULT_ACCOUNT else base / "accounts" / name
    dd.mkdir(parents=True, exist_ok=True)
    return Settings(raw=merged, root=root, data_dir=dd, live_flag=live, now_override=now, account=name)
