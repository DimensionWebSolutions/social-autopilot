"""Threads through Meta's Threads API (graph.threads.net).

Needs two secrets, named in the account's `secrets:` map in config.yaml:
  user_id  the Threads user id
  token    a long-lived Threads token (threads_basic, threads_content_publish,
           threads_manage_insights). It lasts 60 days; refresh_token() extends it
           and the Monday job calls it, like the Instagram one.

Posts are made in two steps, like Instagram: create a container (TEXT, IMAGE,
VIDEO or CAROUSEL), wait for it to finish, then threads_publish.
Text is limited to 500 characters. Meta allows 250 API posts per 24 hours."""
from .base import register
from .instagram import Instagram, InstagramError

HOST = "https://graph.threads.net"
TEXT_LIMIT = 500


@register
class Threads(Instagram):
    name = "threads"

    def __init__(self, settings):
        self.s = settings
        self.version = settings.get("platforms.threads.api_version", "v1.0")
        self.user_id = settings.account_secret("user_id")
        self.token = settings.account_secret("token")
        self.host = HOST
        self.poll_seconds = 10
        self.poll_limit = 18

    def check_ready(self):
        problems = []
        sec = self.s.get("secrets") or {}
        if not self.user_id:
            problems.append(f"{sec.get('user_id', 'user_id')} secret is not set")
        if not self.token:
            problems.append(f"{sec.get('token', 'token')} secret is not set")
        return problems

    def _wait(self, container_id, calls, dry_run):
        import time
        for _ in range(self.poll_limit):
            st = self._call("GET", container_id, {"fields": "status,error_message"}, calls, dry_run)
            code = st.get("status") or st.get("status_code")
            if code in ("FINISHED", "PUBLISHED"):
                return
            if code in ("ERROR", "EXPIRED"):
                raise InstagramError(f"Threads container {container_id} {code}: {st.get('error_message')}")
            time.sleep(self.poll_seconds)
        raise InstagramError(f"Threads container {container_id} not ready after {self.poll_limit} checks")

    def publish(self, post, media_urls, dry_run=True):
        calls = []
        uid = self.user_id or "<THREADS_USER_ID>"
        text = post["caption"]
        if len(text) > TEXT_LIMIT:
            raise InstagramError(f"Threads text is {len(text)} characters; the limit is {TEXT_LIMIT}")
        urls = media_urls or []
        if post["format"] == "reel" and urls:
            c = self._call("POST", f"{uid}/threads", {"media_type": "VIDEO", "video_url": urls[0], "text": text}, calls, dry_run)
        elif post["format"] == "carousel" and len(urls) >= 2:
            kids = [self._call("POST", f"{uid}/threads", {"media_type": "IMAGE", "image_url": u, "is_carousel_item": "true"},
                               calls, dry_run)["id"] for u in urls[:20]]
            for k in kids:
                self._wait(k, calls, dry_run)
            c = self._call("POST", f"{uid}/threads", {"media_type": "CAROUSEL", "children": ",".join(kids), "text": text},
                           calls, dry_run)
        elif urls:
            c = self._call("POST", f"{uid}/threads", {"media_type": "IMAGE", "image_url": urls[0], "text": text}, calls, dry_run)
        else:
            c = self._call("POST", f"{uid}/threads", {"media_type": "TEXT", "text": text}, calls, dry_run)
        self._wait(c["id"], calls, dry_run)
        pub = self._call("POST", f"{uid}/threads_publish", {"creation_id": c["id"]}, calls, dry_run, retry=False)
        media_id = pub["id"]
        permalink = None
        if not dry_run:
            try:
                permalink = self._call("GET", media_id, {"fields": "permalink"}, calls, dry_run).get("permalink")
            except InstagramError:
                pass
        return {"media_id": media_id, "permalink": permalink, "calls": calls}

    def recent_media(self, limit=10):
        body = self._call("GET", f"{self.user_id}/threads", {"fields": "id,text,permalink", "limit": str(limit)}, [], False)
        return [{"id": m["id"], "caption": m.get("text", ""), "permalink": m.get("permalink")} for m in body.get("data", [])]

    def find_by_caption(self, caption, limit=10):
        return super().find_by_caption(caption, limit)

    def insights(self, media_id):
        body = self._call("GET", f"{media_id}/insights", {"metric": "views,likes,replies,reposts,quotes,shares"}, [], False)
        out = {}
        for m in body.get("data", []):
            vals = m.get("values") or [{}]
            out[m["name"]] = m.get("total_value", {}).get("value", vals[0].get("value", 0))
        out["comments"] = out.get("replies", 0)
        out["shares"] = out.get("shares", 0) + out.get("reposts", 0)
        out.setdefault("saved", 0)
        out["reach"] = out.get("views", 0)
        return out

    def whoami(self):
        b = self._call("GET", "me", {"fields": "username"}, [], False)
        return {"username": b.get("username"), "media_count": "?"}

    def publishing_limit(self):
        return self._call("GET", f"{self.user_id}/threads_publishing_limit", {"fields": "quota_usage,config"}, [], False)

    def token_info(self):
        return None

    def refresh_token(self):
        import requests
        r = requests.get(f"{HOST}/refresh_access_token",
                         params={"grant_type": "th_refresh_token", "access_token": self.token}, timeout=60)
        r.raise_for_status()
        return r.json()
