"""Rendering of command results: JSON for tools/agents, plain text for humans."""

import json


def to_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


def _is_message(d):
    return isinstance(d, dict) and {"id", "date", "text"} <= d.keys()


def _scalar(v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    return str(v)


def message_line(m):
    who = m.get("sender") or m.get("sender_id") or "?"
    if m.get("out"):
        who = f"{who} (me)"
    date = (m.get("date") or "")[:16].replace("T", " ")
    head = f"#{m['id']} {date} {who}"
    if m.get("reply_to"):
        head += f" -> #{m['reply_to']}"
    lines = [f"{head}: {m['text']}".rstrip()]
    if m.get("media"):
        media = m["media"]
        extra = media.get("name") or media.get("question") or media.get("url") or ""
        lines.append(f"  [{media['type']}] {extra}".rstrip())
        for i, answer in enumerate(media.get("answers") or []):
            lines.append(f"    {i}. {answer}")
    for b in m.get("buttons") or []:
        suffix = f" {b['url']}" if b.get("url") else ""
        lines.append(f"  [button {b['row']},{b['col']} {b['kind']}] {b['text']}{suffix}")
    return "\n".join(lines)


def to_text(data, indent=0):
    pad = "  " * indent
    if _is_message(data):
        return "\n".join(pad + line for line in message_line(data).splitlines())
    if isinstance(data, dict):
        lines = []
        for k, v in data.items():
            if v is None:
                continue
            if isinstance(v, (dict, list)):
                lines.append(f"{pad}{k}:")
                lines.append(to_text(v, indent + 1))
            else:
                lines.append(f"{pad}{k}: {_scalar(v)}")
        return "\n".join(lines)
    if isinstance(data, list):
        if not data:
            return pad + "(none)"
        rows = []
        for item in data:
            if isinstance(item, dict) and not _is_message(item):
                # one compact line per non-message record (chats, users, ...)
                rows.append(pad + "  ".join(f"{k}={_scalar(v)}" for k, v in item.items() if v is not None))
            else:
                rows.append(to_text(item, indent))
        return "\n".join(rows)
    return pad + ("" if data is None else _scalar(data))


def render(data, as_json):
    return to_json(data) if as_json else to_text(data)
