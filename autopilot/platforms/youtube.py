"""YouTube Shorts through the YouTube Data API v3.

Each YouTube account in config.yaml names its secrets in `secrets:`:
  refresh_token  an OAuth refresh token for the channel (scopes youtube.upload and
                 youtube.readonly), made once by the channel owner
The Google OAuth client is shared by every channel: YT_CLIENT_ID and YT_CLIENT_SECRET.

Keep the Google OAuth app "In production" (not "Testing"): in Testing, refresh
tokens stop working after 7 days.

Only Reels become Shorts (vertical video under 3 minutes). The video is fetched
from the public media site and sent with a resumable upload. Uploading costs 1,600
of the default 10,000 daily quota units, so about 6 uploads a day per Google
project. A post can be uploaded private first (youtube.privacy: private) to test.
YouTube's own "altered or synthetic content" label is set from youtube.synthetic_media."""
import time

import requests

from .base import Platform, register
from .instagram import InstagramError

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"


class YouTubeError(InstagramError):
    """Raised for YouTube failures. A subclass of InstagramError, so the publisher's
    retry and alert handling treat every platform the same way."""


@register
class YouTube(Platform):
    name = "youtube"

    def __init__(self, settings):
        self.s = settings
        self.client_id = settings.secret("YT_CLIENT_ID")
        self.client_secret = settings.secret("YT_CLIENT_SECRET")
        self.refresh = settings.account_secret("refresh_token")
        self._access = None
        self.user_id = settings.get("youtube.channel_id")

    # ---- auth ----
    def _token(self):
        if self._access:
            return self._access
        r = requests.post(TOKEN_URL, data={"client_id": self.client_id, "client_secret": self.client_secret,
                                           "refresh_token": self.refresh, "grant_type": "refresh_token"}, timeout=30)
        body = r.json() if r.content else {}
        if r.status_code >= 400:
            hint = " (the Google app may be in Testing mode, where keys stop after 7 days)" if body.get("error") == "invalid_grant" else ""
            raise YouTubeError(f"Google sign-in key refused: {body.get('error_description') or body.get('error')}{hint}")
        self._access = body["access_token"]
        return self._access

    def _get(self, path, params):
        r = requests.get(f"{API}/{path}", params=params, headers={"Authorization": f"Bearer {self._token()}"}, timeout=30)
        body = r.json() if r.content else {}
        if r.status_code >= 400:
            raise YouTubeError(f"YouTube said: {body.get('error', {}).get('message', r.status_code)}")
        return body

    def check_ready(self):
        problems = []
        if not self.client_id or not self.client_secret:
            problems.append("YT_CLIENT_ID and YT_CLIENT_SECRET secrets are not set")
        sec = self.s.get("secrets") or {}
        if not self.refresh:
            problems.append(f"{sec.get('refresh_token', 'refresh_token')} secret is not set")
        return problems

    # ---- posting ----
    def metadata(self, post):
        title = (post.get("yt_title") or post["title"]).strip()
        if "#shorts" not in title.lower() and len(title) <= 90:
            title += " #Shorts"
        desc = post["caption"] + ("\n\n" + " ".join(post["hashtags"]) if post.get("hashtags") else "")
        tags = [h.lstrip("#") for h in post.get("hashtags", [])][:15]
        return {
            "snippet": {"title": title[:100], "description": desc[:4900], "tags": tags,
                        "categoryId": str(self.s.get("youtube.category_id", 28)),
                        "defaultLanguage": self.s.get("youtube.language", "en")},
            "status": {"privacyStatus": self.s.get("youtube.privacy", "public"),
                       "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": bool(self.s.get("youtube.synthetic_media", True))},
        }

    def publish(self, post, media_urls, dry_run=True):
        calls = []
        if post["format"] != "reel" or not media_urls:
            raise YouTubeError("Only Reels can go to YouTube as Shorts")
        meta = self.metadata(post)
        calls.append({"method": "POST", "url": UPLOAD + "?uploadType=resumable&part=snippet,status",
                      "body": meta, "video": media_urls[0]})
        if dry_run:
            return {"media_id": "dry-run", "permalink": None, "calls": calls}
        self.check_channel()
        self.live_fact_check(post)
        video = requests.get(media_urls[0], timeout=120)
        if video.status_code != 200:
            raise YouTubeError(f"Couldn't fetch the video from the media site ({video.status_code})")
        data = video.content
        start = requests.post(UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"}, json=meta,
                              headers={"Authorization": f"Bearer {self._token()}",
                                       "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))},
                              timeout=60)
        if start.status_code >= 400:
            err = start.json().get("error", {}) if start.content else {}
            raise YouTubeError(f"YouTube refused the upload: {err.get('message', start.status_code)}")
        where = start.headers["Location"]
        last = None
        for wait in (0, 10, 30):  # the upload itself is retried on network errors only
            time.sleep(wait)
            try:
                up = requests.put(where, data=data, headers={"Content-Type": "video/mp4"}, timeout=600)
            except requests.RequestException as e:
                last = str(e)
                continue
            if up.status_code in (200, 201):
                vid = up.json()["id"]
                return {"media_id": vid, "permalink": f"https://youtube.com/shorts/{vid}", "calls": calls}
            if up.status_code < 500:
                raise YouTubeError(f"YouTube refused the video: {up.text[:300]}")
            last = f"HTTP {up.status_code}"
        raise YouTubeError(f"Upload failed after retries: {last}")

    def live_fact_check(self, post):
        """The owner's rule: no Short without checking the actual facts. Before each upload,
        reads the brand's public pages today and has Claude list any claim in the Short that
        they don't support. Any unsupported claim, unreadable page or missing AI key stops it."""
        if not self.s.get("youtube.live_fact_check", True):
            return
        from ..agents.research import page_text
        from ..agents.reviewer import slide_text
        from ..llm import LLM, LLMUnavailable
        if self.s.get("youtube.fact_check", "ai") == "rules":
            # No AI: claims must come from approved, fresh facts, and their figures and commands
            # must still be on the live pages. Anything else, or any error, holds the Short.
            from ..facts import Facts
            from ..rulecheck import check_short
            try:
                r = check_short(self.s, post, Facts(self.s.path(self.s.get("brand.facts_file"))), page_text)
            except Exception as e:
                raise YouTubeError(f"Couldn't check the Short's facts ({e}); not uploading")
            post["live_fact_check"] = {"mode": "rules", "problems": r["problems"], "notes": r["notes"]}
            if not r["ok"]:
                raise YouTubeError("Facts not confirmed on the live site, so no Short: " + "; ".join(r["problems"][:5]))
            return
        urls = self.s.get("youtube.fact_sources") or self.s.get("research.sources") or []
        if not urls:
            raise YouTubeError("No public pages listed to check the Short's facts against")
        pages = []
        for u in urls:
            try:
                pages.append(f"--- {u} ---\n{page_text(u)}")
            except Exception as e:  # any page we can't read means we can't check
                raise YouTubeError(f"Couldn't read {u} to check the Short's facts ({e}); not uploading")
        llm = LLM(self.s)
        if not llm.available:
            raise YouTubeError("No AI key to check the Short's facts against the live site; not uploading")
        text = (f"Title: {post.get('yt_title') or post['title']}\n\nDescription:\n{post['caption']}\n\n"
                f"Text in the video:\n{slide_text(post.get('slides') or [], skip_quotes=True)}\n\n"
                f"Voiceover script (may be unused):\n{post.get('voiceover', '')}")
        schema = {"type": "object", "properties": {"unsupported_claims": {"type": "array", "items": {"type": "string"}}},
                  "required": ["unsupported_claims"], "additionalProperties": False}
        try:
            out = llm.json("You fact-check a YouTube Short for a software brand against the brand's own public web pages, "
                           "as they read today. Be strict: a product claim, feature, command, number, price or promise "
                           "counts as supported only if these pages state it. Ignore style, opinions and calls to action.",
                           "Public pages, read today:\n" + "\n\n".join(pages) + "\n\nShort:\n" + text +
                           "\n\nList every claim in the Short that the pages don't support. Empty list if all are supported.",
                           schema, max_tokens=4000)
        except (LLMUnavailable, Exception) as e:
            raise YouTubeError(f"Couldn't check the Short's facts ({e}); not uploading")
        bad = out.get("unsupported_claims") or []
        post["live_fact_check"] = {"pages": urls, "unsupported": bad}
        if bad:
            raise YouTubeError("Facts not confirmed on the live site, so no Short: " + "; ".join(bad[:5]))

    # ---- reading ----
    def check_channel(self):
        """Refuses to go on when the key belongs to another channel than the one in config."""
        if not self.user_id:
            return
        me = self.whoami()
        if me.get("id") != self.user_id:
            raise YouTubeError(f"The key is for the channel '{me.get('username')}' ({me.get('id')}), "
                               f"not the expected channel {self.user_id}. Make the key again and pick the right channel.")

    def whoami(self):
        ch = self._get("channels", {"part": "snippet,statistics", "mine": "true"}).get("items", [{}])[0]
        return {"username": ch.get("snippet", {}).get("title"), "media_count": ch.get("statistics", {}).get("videoCount", "?"),
                "id": ch.get("id")}

    def recent_media(self, limit=10):
        ch = self._get("channels", {"part": "contentDetails", "mine": "true"}).get("items", [{}])[0]
        uploads = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
        if not uploads:
            return []
        items = self._get("playlistItems", {"part": "snippet", "playlistId": uploads, "maxResults": str(limit)}).get("items", [])
        return [{"id": i["snippet"]["resourceId"]["videoId"], "caption": i["snippet"].get("description", ""),
                 "permalink": f"https://youtube.com/shorts/{i['snippet']['resourceId']['videoId']}"} for i in items]

    def find_by_caption(self, caption, limit=10):
        head = (caption or "").strip()[:80]
        for m in self.recent_media(limit):
            if head and m["caption"].strip().startswith(head):
                return m
        return None

    def insights(self, media_id):
        it = self._get("videos", {"part": "statistics", "id": media_id}).get("items", [{}])[0].get("statistics", {})
        return {"views": int(it.get("viewCount", 0)), "likes": int(it.get("likeCount", 0)),
                "comments": int(it.get("commentCount", 0)), "saved": 0, "shares": 0, "reach": int(it.get("viewCount", 0))}

    def publishing_limit(self):
        return {}

    def token_info(self):
        return None

    def refresh_token(self):
        return {"expires_in": 0, "note": "Google refresh tokens last until revoked (app must be In production)"}
