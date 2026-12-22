"""Instagram through Meta's official Instagram API with Instagram Login
(host graph.instagram.com). Publishing is a two-step process:
  1. create a media container from a public image or video URL
  2. publish the container with media_publish
Carousels: one container per slide (is_carousel_item=true), then a CAROUSEL
container listing them. Reels: media_type=REELS with video_url.
Images must be JPEG. Meta allows 100 API-published posts per 24 hours.

Needs two secrets: IG_USER_ID and IG_ACCESS_TOKEN (a long-lived Instagram
user token with instagram_business_basic and instagram_business_content_publish,
plus instagram_business_manage_insights for the analyst). Long-lived tokens
last 60 days; refresh_token() extends them and the scheduled runner calls it
weekly.

NOTE: written from Meta's public documentation; not yet run against a real
account. Test with one post before switching the schedule to live."""
import time

import requests

from .base import Platform, register

HOST = "https://graph.instagram.com"
FB_HOST = "https://graph.facebook.com"
MEDIA_METRICS = ["views", "reach", "likes", "comments", "saved", "shares", "total_interactions"]


class InstagramError(Exception):
    pass


@register
class Instagram(Platform):
    name = "instagram"

    def __init__(self, settings):
        self.s = settings
        self.version = settings.get("platforms.instagram.api_version", "v27.0")
        self.user_id = settings.secret("IG_USER_ID")
        self.token = settings.secret("IG_ACCESS_TOKEN")
        # Tokens from "API setup with Instagram login" start with IG and use
        # graph.instagram.com. Tokens from Meta's newer "Unified login" setup can be
        # Facebook-style tokens (EA...) that use graph.facebook.com instead.
        mode = settings.get("platforms.instagram.api_host", "auto")
        if mode == "facebook" or (mode == "auto" and (self.token or "").startswith("EA")):
            self.host = FB_HOST
        else:
            self.host = HOST
        self.poll_seconds = 20
        self.poll_limit = 15  # about 5 minutes, as Meta recommends

    # ---- helpers ----
    def url(self, path):
        return f"{self.host}/{self.version}/{path.lstrip('/')}"

    def _call(self, method, path, params, calls, dry_run):
        shown = {k: v for k, v in params.items() if k != "access_token"}
        calls.append({"method": method, "url": self.url(path), "params": shown})
        if dry_run:
            return {"id": f"DRYRUN-{len(calls)}", "status_code": "FINISHED"}
        params = dict(params, access_token=self.token)
        r = requests.request(method, self.url(path), data=params if method == "POST" else None,
                             params=params if method == "GET" else None, timeout=60)
        try:
            body = r.json()
        except ValueError:
            body = {"raw": r.text[:500]}
        if r.status_code >= 400 or "error" in body:
            err = body.get("error", body)
            raise InstagramError(f"{method} {path} failed ({r.status_code}): {err.get('message', err)}")
        return body

    def _wait(self, container_id, calls, dry_run):
        for _ in range(self.poll_limit):
            st = self._call("GET", container_id, {"fields": "status_code,status"}, calls, dry_run)
            code = st.get("status_code")
            if code in ("FINISHED", "PUBLISHED"):
                return
            if code in ("ERROR", "EXPIRED"):
                raise InstagramError(f"Container {container_id} {code}: {st.get('status')}")
            time.sleep(self.poll_seconds)
        raise InstagramError(f"Container {container_id} not ready after {self.poll_limit} checks")

    # ---- Platform API ----
    def check_ready(self):
        problems = []
        if not self.user_id:
            problems.append("IG_USER_ID secret is not set")
        if not self.token:
            problems.append("IG_ACCESS_TOKEN secret is not set")
        base = self.s.get("platforms.instagram.media_base_url", "")
        if not base.startswith("https://") or "YOUR-GITHUB-NAME" in base:
            problems.append("platforms.instagram.media_base_url in config.yaml isn't set to your public media address")
        return problems

    def publish(self, post, media_urls, dry_run=True):
        calls = []
        uid = self.user_id or "<IG_USER_ID>"
        caption = post["caption"] + "\n\n" + " ".join(post["hashtags"])
        if post["format"] == "reel":
            c = self._call("POST", f"{uid}/media", {"media_type": "REELS", "video_url": media_urls[0],
                                                     "caption": caption, "share_to_feed": "true",
                                                     **({"cover_url": media_urls[1]} if len(media_urls) > 1 else {})},
                           calls, dry_run)
            self._wait(c["id"], calls, dry_run)
            creation = c["id"]
        elif post["format"] == "carousel":
            children = []
            for u in media_urls:
                ch = self._call("POST", f"{uid}/media", {"image_url": u, "is_carousel_item": "true"}, calls, dry_run)
                children.append(ch["id"])
            for ch in children:
                self._wait(ch, calls, dry_run)
            c = self._call("POST", f"{uid}/media", {"media_type": "CAROUSEL", "children": ",".join(children),
                                                     "caption": caption}, calls, dry_run)
            self._wait(c["id"], calls, dry_run)
            creation = c["id"]
        else:
            c = self._call("POST", f"{uid}/media", {"image_url": media_urls[0], "caption": caption}, calls, dry_run)
            self._wait(c["id"], calls, dry_run)
            creation = c["id"]
        pub = self._call("POST", f"{uid}/media_publish", {"creation_id": creation}, calls, dry_run)
        media_id = pub["id"]
        permalink = None
        if not dry_run:
            info = self._call("GET", media_id, {"fields": "permalink,timestamp"}, calls, dry_run)
            permalink = info.get("permalink")
        return {"media_id": media_id, "permalink": permalink, "calls": calls}

    def insights(self, media_id):
        calls = []
        body = self._call("GET", f"{media_id}/insights", {"metric": ",".join(MEDIA_METRICS)}, calls, False)
        out = {}
        for m in body.get("data", []):
            vals = m.get("values") or [{}]
            out[m["name"]] = m.get("total_value", {}).get("value", vals[0].get("value", 0))
        return out

    def token_kind(self):
        """Describes the token without revealing it."""
        t = self.token or ""
        kind = "Instagram-style (IG...)" if t.startswith("IG") else "Facebook-style (EA...)" if t.startswith("EA") else "unrecognised format"
        return f"{kind}, {len(t)} characters, using {self.host}"

    def whoami(self):
        """Reads the connected account's username (never the token)."""
        return self._call("GET", str(self.user_id), {"fields": "username,media_count"}, [], False)

    def publishing_limit(self):
        return self._call("GET", f"{self.user_id}/content_publishing_limit", {"fields": "quota_usage,config"}, [], False)

    def refresh_token(self):
        """Extends a long-lived token by 60 days. Returns the new token (the runner
        stores it back into the IG_ACCESS_TOKEN secret)."""
        if self.host != HOST:
            return {"expires_in": 0, "note": "Facebook-style tokens are not refreshed this way"}
        r = requests.get(f"{HOST}/refresh_access_token",
                         params={"grant_type": "ig_refresh_token", "access_token": self.token}, timeout=60)
        r.raise_for_status()
        return r.json()
