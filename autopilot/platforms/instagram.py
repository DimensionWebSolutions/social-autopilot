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


PlatformError = InstagramError


def media_base(settings):
    """Public address of the media site (GitHub Pages), ending in a slash."""
    b = settings.get("media_base_url") or settings.get("platforms.instagram.media_base_url", "")
    return b.rstrip("/") + "/" if b else ""


@register
class Instagram(Platform):
    name = "instagram"

    def __init__(self, settings):
        self.s = settings
        self.version = settings.get("platforms.instagram.api_version", "v27.0")
        default = settings.is_default_account
        self.user_id = settings.account_secret("user_id") or (settings.secret("IG_USER_ID") if default else None)
        self.token = settings.account_secret("token") or (settings.secret("IG_ACCESS_TOKEN") if default else None)
        if not self.user_id and settings.get("ig_user_id"):
            # Instagram accounts connected to a Page in the business portfolio post
            # with the one permanent system-user key (META_SYSTEM_TOKEN).
            from .. import meta
            self.user_id = str(settings.get("ig_user_id"))
            self.token = self.token or meta.system_token()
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

    # Meta error codes that mean "try again shortly" (throttling, temporary outage).
    TRANSIENT_CODES = {1, 2, 4, 17, 32, 341, 613, 9007}
    RETRY_WAITS = (5, 20, 60)

    def _call(self, method, path, params, calls, dry_run, retry=True):
        """One API call. Temporary failures (network errors, Meta outages, rate
        limits) are retried up to 3 times with growing waits when retry=True.
        media_publish passes retry=False, because repeating it blindly could post
        twice; publish() checks the container instead."""
        shown = {k: v for k, v in params.items() if k != "access_token"}
        calls.append({"method": method, "url": self.url(path), "params": shown})
        if dry_run:
            return {"id": f"DRYRUN-{len(calls)}", "status_code": "FINISHED"}
        params = dict(params, access_token=self.token)
        waits = list(self.RETRY_WAITS) if retry else []
        while True:
            try:
                r = requests.request(method, self.url(path), data=params if method == "POST" else None,
                                     params=params if method == "GET" else None, timeout=60)
            except requests.RequestException as e:
                if waits:
                    time.sleep(waits.pop(0))
                    continue
                raise InstagramError(f"{method} {path} failed (network): {type(e).__name__}")
            try:
                body = r.json()
            except ValueError:
                body = {"raw": r.text[:500]}
            if r.status_code >= 400 or "error" in body:
                err = body.get("error", body) if isinstance(body, dict) else {}
                transient = r.status_code >= 500 or err.get("is_transient") or err.get("code") in self.TRANSIENT_CODES
                if transient and waits:
                    time.sleep(waits.pop(0))
                    continue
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
        base = media_base(self.s)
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
        try:
            pub = self._call("POST", f"{uid}/media_publish", {"creation_id": creation}, calls, dry_run, retry=False)
            media_id = pub["id"]
        except InstagramError:
            # The publish call may have worked even though the answer was lost.
            # If the container says PUBLISHED, find the new post instead of posting again.
            time.sleep(10)
            st = self._call("GET", creation, {"fields": "status_code"}, calls, dry_run)
            if st.get("status_code") != "PUBLISHED":
                pub = self._call("POST", f"{uid}/media_publish", {"creation_id": creation}, calls, dry_run, retry=False)
                media_id = pub["id"]
            else:
                found = self.find_by_caption(caption)
                if not found:
                    raise InstagramError("Publish answer lost; container shows PUBLISHED but the post wasn't found yet")
                media_id = found["id"]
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

    def recent_media(self, limit=10):
        body = self._call("GET", f"{self.user_id}/media",
                          {"fields": "id,caption,permalink,timestamp", "limit": str(limit)}, [], False)
        return body.get("data", [])

    def find_by_caption(self, caption, limit=10):
        """Finds a recent post on the account whose caption starts like this one.
        Used to tell whether a post already went out before posting it again."""
        head = (caption or "").strip()[:80]
        for m in self.recent_media(limit):
            if head and (m.get("caption") or "").strip().startswith(head):
                return m
        return None

    def token_info(self):
        """Expiry of a Facebook-style token, from Meta's debug_token endpoint.
        Returns {"valid": bool, "expires_at": epoch or 0 (never), "data_access_expires_at": epoch}
        or None for Instagram-style tokens, which have no such endpoint."""
        if self.host != FB_HOST:
            return None
        body = self._call("GET", "debug_token", {"input_token": self.token}, [], False)
        d = body.get("data", {})
        return {"valid": bool(d.get("is_valid")), "expires_at": int(d.get("expires_at") or 0),
                "data_access_expires_at": int(d.get("data_access_expires_at") or 0)}
