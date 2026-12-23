"""Facebook Pages through Meta's Graph API (graph.facebook.com), using the same
Meta app as Instagram.

Needs two secrets, named in the account's `secrets:` map in config.yaml:
  page_id  the Page's numeric id
  token    a Page access token with pages_manage_posts and pages_read_engagement
           (best: from a system user in your business portfolio, which never expires)

Single image: POST /{page}/photos with the image URL and the text.
Carousel: each image is uploaded unpublished, then one /{page}/feed post lists them.
Reel / video: POST /{page}/videos with the video URL.
Facebook can also hold a post and publish it later itself (scheduled_publish_time);
the autopilot posts at the slot time like the other platforms."""
import json

from .base import register
from .instagram import FB_HOST, Instagram, InstagramError


@register
class Facebook(Instagram):
    name = "facebook"

    def __init__(self, settings):
        self.s = settings
        self.version = settings.get("platforms.facebook.api_version") or settings.get("platforms.instagram.api_version", "v27.0")
        self.user_id = settings.account_secret("page_id") or (str(settings.get("page_id")) if settings.get("page_id") else None)
        self.token = settings.account_secret("token")
        if not self.token and self.user_id:
            from .. import meta  # one permanent system-user key covers every Page
            try:
                self.token = meta.page_token(self.user_id, self.version)
            except RuntimeError:
                self.token = None
        self.host = FB_HOST
        self.poll_seconds = 10
        self.poll_limit = 15

    def check_ready(self):
        problems = []
        sec = self.s.get("secrets") or {}
        if not self.user_id:
            problems.append("page_id isn't set for this account")
        if not self.token:
            problems.append(f"no Page key: set META_SYSTEM_TOKEN (with this Page assigned to the system user) or {sec.get('token', 'a token secret')}")
        from .instagram import media_base
        if not media_base(self.s).startswith("https://"):
            problems.append("media_base_url isn't set to your public media address")
        return problems

    def publish(self, post, media_urls, dry_run=True):
        calls = []
        page = self.user_id or "<PAGE_ID>"
        text = post["caption"] + ("\n\n" + " ".join(post["hashtags"]) if post.get("hashtags") else "")
        if post["format"] == "reel":
            res = self._call("POST", f"{page}/videos", {"file_url": media_urls[0], "description": text}, calls, dry_run, retry=False)
            post_id = res.get("id")
        elif post["format"] == "carousel":
            ids = []
            for u in media_urls:
                ph = self._call("POST", f"{page}/photos", {"url": u, "published": "false"}, calls, dry_run)
                ids.append(ph["id"])
            res = self._call("POST", f"{page}/feed", {"message": text,
                                                      "attached_media": json.dumps([{"media_fbid": i} for i in ids])},
                             calls, dry_run, retry=False)
            post_id = res.get("id")
        else:
            res = self._call("POST", f"{page}/photos", {"url": media_urls[0], "message": text}, calls, dry_run, retry=False)
            post_id = res.get("post_id") or res.get("id")
        permalink = None
        if not dry_run and post_id:
            try:
                permalink = self._call("GET", post_id, {"fields": "permalink_url"}, calls, dry_run).get("permalink_url")
            except InstagramError:
                pass
        return {"media_id": post_id, "permalink": permalink, "calls": calls}

    def recent_media(self, limit=10):
        body = self._call("GET", f"{self.user_id}/posts", {"fields": "id,message,permalink_url", "limit": str(limit)}, [], False)
        return [{"id": m["id"], "caption": m.get("message", ""), "permalink": m.get("permalink_url")} for m in body.get("data", [])]

    def insights(self, media_id):
        b = self._call("GET", media_id, {"fields": "reactions.summary(true),comments.summary(true),shares"}, [], False)
        return {"likes": b.get("reactions", {}).get("summary", {}).get("total_count", 0),
                "comments": b.get("comments", {}).get("summary", {}).get("total_count", 0),
                "shares": b.get("shares", {}).get("count", 0), "saved": 0, "reach": 0}

    def whoami(self):
        b = self._call("GET", str(self.user_id), {"fields": "name,followers_count"}, [], False)
        return {"username": b.get("name"), "media_count": b.get("followers_count", "?")}

    def publishing_limit(self):
        return {}

    def token_info(self):
        return None

    def refresh_token(self):
        return {"expires_in": 0, "note": "Page tokens from a system user don't expire"}
