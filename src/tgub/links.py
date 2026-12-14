"""Parsing of t.me / telegram.me / tg:// links. Pure functions, no network."""

import re
from urllib.parse import parse_qs, urlparse

_HTTP_LINK = re.compile(r"^(https?://)?(www\.)?(t|telegram)\.(me|dog)/", re.IGNORECASE)


def _int(q, key):
    v = q.get(key) or ""
    return int(v) if v.isdigit() else None


def parse_link(link):
    """Split a Telegram link into its parts.

    Returns a dict with some of: invite, username, channel_id, msg_id, thread_id,
    comment_id, start, startapp, app. Returns None if `link` is not a Telegram link.
    """
    s = str(link).strip()
    if s.lower().startswith("tg://"):
        u = urlparse(s)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.netloc == "join":
            return {"invite": q.get("invite")}
        if u.netloc == "privatepost":
            channel = _int(q, "channel")
            if channel is None:
                return None
            return {"channel_id": channel, "msg_id": _int(q, "post")}
        if u.netloc == "resolve":
            return {
                "username": q.get("domain"),
                "msg_id": _int(q, "post"),
                "thread_id": _int(q, "thread"),
                "comment_id": _int(q, "comment"),
                "start": q.get("start"),
                "startapp": q.get("startapp"),
                "app": q.get("appname"),
            }
        return None

    if not _HTTP_LINK.match(s):
        return None
    if not s.lower().startswith("http"):
        s = "https://" + s
    u = urlparse(s)
    q = {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}
    parts = [p for p in u.path.split("/") if p]
    if parts and parts[0] == "s":  # t.me/s/<channel> is the web preview
        parts = parts[1:]
    if not parts:
        return None

    if parts[0].startswith("+"):
        return {"invite": parts[0][1:]}
    if parts[0] == "joinchat" and len(parts) > 1:
        return {"invite": parts[1]}

    res = {
        "start": q.get("start"),
        "startapp": q.get("startapp"),
        "comment_id": _int(q, "comment"),
        "thread_id": _int(q, "thread"),
        "msg_id": None,
    }
    if parts[0] == "c" and len(parts) > 1 and parts[1].isdigit():
        res["channel_id"] = int(parts[1])
        rest = parts[2:]
    else:
        res["username"] = parts[0]
        rest = parts[1:]

    nums = [int(p) for p in rest if p.isdigit()]
    if len(nums) == 1:
        res["msg_id"] = nums[0]
    elif len(nums) >= 2:  # /<topic>/<msg>
        res["thread_id"], res["msg_id"] = nums[0], nums[1]
    elif rest:  # t.me/<bot>/<app>
        res["app"] = rest[0]
    return res
