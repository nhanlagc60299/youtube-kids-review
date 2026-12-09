"""YouTube Data API v3 – read-only public data (videos, channels, uploads)."""
import datetime as dt
import json
import re
import urllib.parse
import urllib.request

from . import config

API = "https://www.googleapis.com/youtube/v3/"
_key = None


def get(endpoint, **params):
    global _key
    _key = _key or config.api_key()
    url = API + endpoint + "?" + urllib.parse.urlencode({**params, "key": _key})
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def videos(ids):
    """Full video resources for up to any number of ids (batched by 50)."""
    out = []
    for i in range(0, len(ids), 50):
        out += get("videos", part="snippet,contentDetails,status", id=",".join(ids[i:i + 50]))["items"]
    return out


def seconds(iso):
    """PT1H2M3S -> 3723"""
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def uploads(channel_id, since=None):
    """A channel's uploads, newest first; stops at `since`. -> [(video_id, title, published)]"""
    out, token = [], None
    while True:
        params = dict(part="snippet,contentDetails", playlistId="UU" + channel_id[2:], maxResults=50)
        if token:
            params["pageToken"] = token
        r = get("playlistItems", **params)
        for it in r["items"]:
            pub = dt.datetime.fromisoformat(it["contentDetails"]["videoPublishedAt"].replace("Z", "+00:00"))
            if since and pub < since:
                return out
            out.append((it["contentDetails"]["videoId"], it["snippet"]["title"], pub))
        token = r.get("nextPageToken")
        if not token:
            return out


def channel_info(channel_id, uploads_last_7_days):
    """-> (flags, age_days, total_videos). Flags mark bulk uploaders (often AI-generated video farms)."""
    it = get("channels", part="snippet,statistics", id=channel_id)["items"][0]
    created = dt.datetime.fromisoformat(it["snippet"]["publishedAt"].replace("Z", "+00:00"))
    age = max((dt.datetime.now(dt.timezone.utc) - created).days, 1)
    total = int(it["statistics"].get("videoCount", 0))
    return volume_flags(uploads_last_7_days, age, total), age, total


def volume_flags(n7, age, total):
    # ponytail: crude thresholds (2 videos/day); tune if real studios get flagged
    out = []
    if n7 >= 14:
        out.append(f"bulk_upload:{n7}_in_7_days")
    if age < 365 and total / age >= 1:
        out.append(f"new_channel_daily:{total}_in_{age}_days")
    return out


def resolve(handle):
    """@handle -> {id, title, subscribers} or None."""
    items = get("channels", part="snippet,statistics", forHandle=handle).get("items", [])
    if not items:
        return None
    c = items[0]
    return {"id": c["id"], "title": c["snippet"]["title"], "subscribers": c["statistics"].get("subscriberCount")}
