"""One permanent Meta key for every Page: a system-user token from the
Dimension Web Solutions business portfolio, kept in the META_SYSTEM_TOKEN secret.

It never expires. Each Page's own posting key is asked for with it at run time
(GET /{page_id}?fields=access_token), so no per-Page secret is needed. Keys are
never printed or saved."""
import os

import requests

FB = "https://graph.facebook.com"
_page_tokens = {}


def system_token():
    return (os.environ.get("META_SYSTEM_TOKEN") or "").strip() or None


def _get(path, params, version="v27.0", token=None):
    params = dict(params, access_token=token or system_token())
    r = requests.get(f"{FB}/{version}/{path}", params=params, timeout=30)
    body = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in body:
        err = body.get("error", {})
        raise RuntimeError(f"Meta said: {err.get('message', r.status_code)} (code {err.get('code')})")
    return body


def page_token(page_id, version="v27.0"):
    """The Page's own key, fetched with the system-user key."""
    if not system_token():
        return None
    if page_id not in _page_tokens:
        _page_tokens[page_id] = _get(str(page_id), {"fields": "access_token"}, version).get("access_token")
    return _page_tokens[page_id]


def check(version="v27.0"):
    """What the system-user key can reach. Returns names, ids and permissions only."""
    out = {"key_set": bool(system_token())}
    if not out["key_set"]:
        return out
    me = _get("me", {"fields": "id,name"}, version)
    out["system_user"] = me.get("name")
    try:
        perms = _get("me/permissions", {}, version).get("data", [])
        out["permissions"] = sorted(p["permission"] for p in perms if p.get("status") == "granted")
    except RuntimeError as e:
        out["permissions_error"] = str(e)
    try:
        d = _get("debug_token", {"input_token": system_token()}, version).get("data", {})
        out["expires"] = "never" if not d.get("expires_at") else d["expires_at"]
        out["valid"] = d.get("is_valid")
    except RuntimeError as e:
        out["expiry_check_error"] = str(e)
    pages = []
    body = _get("me/accounts", {"fields": "id,name,tasks,instagram_business_account{id,username}", "limit": "50"}, version)
    for p in body.get("data", []):
        ig = p.get("instagram_business_account") or {}
        entry = {"id": p["id"], "name": p.get("name"), "tasks": sorted(p.get("tasks", [])),
                 "instagram": ig.get("username"), "instagram_id": ig.get("id")}
        try:
            ok = bool(page_token(p["id"], version))
            entry["page_key"] = "ok" if ok else "missing"
        except RuntimeError as e:
            entry["page_key"] = str(e)
        pages.append(entry)
    out["pages"] = pages
    return out


def profiles(version="v27.0", limit=12):
    """Read-only look at each Page and its Instagram: profile text and recent
    post captions, so each brand's style can match what it already posts."""
    out = []
    body = _get("me/accounts", {"fields": "id,name,instagram_business_account{id,username}", "limit": "50"}, version)
    for p in body.get("data", []):
        tok = page_token(p["id"], version)
        entry = {"id": p["id"], "name": p.get("name")}
        try:
            info = _get(p["id"], {"fields": "about,description,category,website,fan_count,followers_count,link"}, version, tok)
            entry.update({k: info.get(k) for k in ("about", "description", "category", "website", "fan_count", "followers_count", "link")})
        except RuntimeError as e:
            entry["info_error"] = str(e)
        try:
            posts = _get(f"{p['id']}/posts", {"fields": "message,created_time", "limit": str(limit)}, version, tok).get("data", [])
            entry["recent_posts"] = [{"at": x.get("created_time"), "text": (x.get("message") or "")[:400]} for x in posts]
        except RuntimeError as e:
            entry["posts_error"] = str(e)
        ig = p.get("instagram_business_account")
        if ig:
            try:
                igi = _get(ig["id"], {"fields": "username,name,biography,website,followers_count,media_count"}, version, tok)
                media = _get(f"{ig['id']}/media", {"fields": "caption,media_type,timestamp,like_count,comments_count", "limit": str(limit)}, version, tok).get("data", [])
                entry["instagram"] = {**igi, "recent": [{"at": m.get("timestamp"), "type": m.get("media_type"),
                                                          "likes": m.get("like_count"), "comments": m.get("comments_count"),
                                                          "text": (m.get("caption") or "")[:400]} for m in media]}
            except RuntimeError as e:
                entry["instagram_error"] = str(e)
        out.append(entry)
    return out
