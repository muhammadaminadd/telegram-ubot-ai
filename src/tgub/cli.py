"""tgub command line: every subcommand acts on your own Telegram account via Telethon."""

import argparse
import asyncio
import getpass
import os
import re
import sys
import time
from pathlib import Path

from telethon import TelegramClient, errors, functions, types
from telethon.utils import get_display_name, get_peer_id

from tgub import __version__
from tgub.links import parse_link
from tgub.output import render

EXIT_ERROR, EXIT_AUTH, EXIT_FLOOD = 1, 2, 3


class TgubError(Exception):
    """A request that cannot be carried out (bad input, nothing found)."""


class ConfigError(Exception):
    pass


# ---------- configuration ----------

def config_dir():
    """Where sessions and the optional global .env live."""
    if os.environ.get("TGUB_HOME"):
        return Path(os.environ["TGUB_HOME"]).expanduser()
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "tgub"


def load_env(paths):
    """Read KEY=VALUE lines into os.environ; real environment variables win."""
    for path in paths:
        if not path.is_file():
            continue
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def make_client():
    load_env([Path.cwd() / ".env", config_dir() / ".env"])
    api_id, api_hash = os.environ.get("TG_API_ID"), os.environ.get("TG_API_HASH")
    if not api_id or not api_hash:
        raise ConfigError("TG_API_ID and TG_API_HASH are not set. Get them at https://my.telegram.org "
                          f"and put them in the environment, ./.env or {config_dir() / '.env'}")
    if not api_id.strip().isdigit():
        raise ConfigError("TG_API_ID must be a number")
    session_dir = Path(os.environ.get("TG_SESSION_DIR") or config_dir()).expanduser()
    session_dir.mkdir(parents=True, exist_ok=True, mode=0o700)  # session files are full account access
    session = session_dir / os.environ.get("TG_SESSION", "user")
    client = TelegramClient(str(session), int(api_id), api_hash)
    session_file = session.with_name(session.name + ".session")
    if session_file.exists():
        session_file.chmod(0o600)
    return client


# ---------- resolving targets ----------

async def resolve(client, target):
    """Entity from 'me', @username, numeric id or a t.me / tg:// link."""
    t = str(target).strip()
    if t in ("me", "self"):
        return await client.get_me()
    link = parse_link(t)
    if link:
        if link.get("invite"):
            info = await client(functions.messages.CheckChatInviteRequest(link["invite"]))
            chat = getattr(info, "chat", None)
            if chat is None:
                raise TgubError("You are not a member of this chat yet. Run: tgub join <link>")
            return chat
        if link.get("channel_id"):
            return await client.get_entity(types.PeerChannel(link["channel_id"]))
        if not link.get("username"):
            raise TgubError(f"Cannot resolve link: {t}")
        return await client.get_entity(link["username"])
    if re.fullmatch(r"-?\d+", t):
        return await client.get_entity(int(t))
    return await client.get_entity(t)


# ---------- Telethon objects -> plain dicts ----------

def entity_json(e):
    kind = "user"
    if isinstance(e, types.User):
        kind = "bot" if e.bot else "user"
    elif isinstance(e, types.Chat):
        kind = "group"
    elif isinstance(e, types.Channel):
        kind = "channel" if e.broadcast else "supergroup"
    return {
        "id": get_peer_id(e),
        "type": kind,
        "title": get_display_name(e),
        "username": getattr(e, "username", None),
        "members": getattr(e, "participants_count", None),
        "left": getattr(e, "left", None),
    }


def media_json(m):
    if not m.media:
        return None
    if m.photo:
        return {"type": "photo"}
    if m.document:
        kind = "document"
        for k in ("sticker", "voice", "video_note", "video", "gif", "audio"):
            if getattr(m, k, None):
                kind = k
                break
        return {"type": kind, "name": m.file.name, "mime": m.file.mime_type, "size": m.file.size}
    if m.poll:
        p = m.poll.poll
        return {
            "type": "poll",
            "question": getattr(p.question, "text", p.question),
            "answers": [getattr(a.text, "text", a.text) for a in p.answers],
        }
    if m.web_preview:
        return {"type": "webpage", "url": m.web_preview.url, "title": m.web_preview.title}
    return {"type": type(m.media).__name__}


def buttons_json(m):
    if not m.buttons:
        return None
    rows = []
    for i, row in enumerate(m.buttons):
        for j, b in enumerate(row):
            item = {"row": i, "col": j, "text": b.text}
            if b.url:
                item["url"] = b.url
            # Class names, not isinstance: newer Telethon layers renamed/split these types.
            kind = type(b.button).__name__
            if kind.startswith("KeyboardButtonCallback"):
                item["kind"] = "callback"
            elif "WebView" in kind:
                item["kind"], item["url"] = "webapp", getattr(b.button, "url", None)
            elif kind.startswith("KeyboardButtonUrl"):
                item["kind"] = "url"
            else:
                item["kind"] = kind
            rows.append(item)
    return rows


def msg_json(m):
    if m is None:
        return None
    d = {
        "id": m.id,
        "date": m.date.isoformat() if m.date else None,
        "out": m.out,
        "sender_id": m.sender_id,
        "sender": get_display_name(m.sender) if m.sender else None,
        "text": m.message or "",
    }
    if m.reply_to_msg_id:
        d["reply_to"] = m.reply_to_msg_id
    if m.forward:
        d["forwarded"] = True
    if m.views is not None:
        d["views"] = m.views
    if m.replies and m.replies.replies:
        d["comments"] = m.replies.replies
    if m.action:
        d["action"] = type(m.action).__name__
    media = media_json(m)
    if media:
        d["media"] = media
    btns = buttons_json(m)
    if btns:
        d["buttons"] = btns
    return d


# ---------- login ----------

def code_destination(sent):
    t = sent.type
    if isinstance(t, types.auth.SentCodeTypeApp):
        return "the Telegram app (not SMS): check the 'Telegram' service chat on another device"
    if isinstance(t, (types.auth.SentCodeTypeSms, types.auth.SentCodeTypeFragmentSms)):
        return "SMS"
    if isinstance(t, types.auth.SentCodeTypeCall):
        return "a phone call"
    if isinstance(t, types.auth.SentCodeTypeEmailCode):
        return f"email {t.email_pattern}"
    return type(t).__name__


async def login_qr(client):
    try:
        import qrcode
    except ImportError:
        raise TgubError("QR login needs the 'qrcode' package: pip install 'tgub[qr]'") from None
    qr = await client.qr_login()
    while True:
        code = qrcode.QRCode(border=1)
        code.add_data(qr.url)
        code.print_ascii(invert=True, out=sys.stderr)
        print("On your phone: Settings -> Devices -> Link Desktop Device, then scan this code.",
              file=sys.stderr)
        try:
            await qr.wait(timeout=60)
            return
        except asyncio.TimeoutError:
            await qr.recreate()
            print("QR code expired, here is a new one:", file=sys.stderr)
        except errors.SessionPasswordNeededError:
            await client.sign_in(password=getpass.getpass("2FA password: "))
            return


async def login_code(client):
    phone = input("Phone number in international format (+...): ").strip()
    sent = await client.send_code_request(phone)
    while True:
        print(f"Code sent via {code_destination(sent)}", file=sys.stderr)
        code = input("Code (empty Enter = resend another way): ").strip()
        if not code:
            try:
                sent = await client(functions.auth.ResendCodeRequest(phone, sent.phone_code_hash))
            except errors.RPCError as ex:
                print(f"Could not resend ({ex}). Try: tgub login --qr", file=sys.stderr)
            continue
        try:
            await client.sign_in(phone, code, phone_code_hash=sent.phone_code_hash)
            return
        except errors.SessionPasswordNeededError:
            await client.sign_in(password=getpass.getpass("2FA password: "))
            return
        except (errors.PhoneCodeInvalidError, errors.PhoneCodeExpiredError) as ex:
            print(f"Wrong or expired code ({type(ex).__name__}).", file=sys.stderr)


async def cmd_login(client, a):
    if not await client.is_user_authorized():
        await (login_qr(client) if a.qr else login_code(client))
    return {"logged_in": entity_json(await client.get_me())}


# ---------- commands (each returns data to print) ----------

async def cmd_logout(client, a):
    return {"logged_out": await client.log_out()}


async def cmd_me(client, a):
    return entity_json(await client.get_me())


async def cmd_dialogs(client, a):
    rows = []
    async for d in client.iter_dialogs(limit=a.limit):
        if a.query and a.query.lower() not in d.name.lower():
            continue
        e = entity_json(d.entity)
        e["unread"] = d.unread_count
        e["last"] = (d.message.message or "")[:80] if d.message else None
        rows.append(e)
    return rows


async def cmd_info(client, a):
    e = await resolve(client, a.target)
    d = entity_json(e)
    try:
        if isinstance(e, types.Channel):
            full = (await client(functions.channels.GetFullChannelRequest(e))).full_chat
            d.update(about=full.about, members=full.participants_count, linked_chat_id=full.linked_chat_id)
        elif isinstance(e, types.Chat):
            full = (await client(functions.messages.GetFullChatRequest(e.id))).full_chat
            d.update(about=full.about)
        else:
            full = (await client(functions.users.GetFullUserRequest(e))).full_user
            d.update(about=full.about)
    except errors.FloodWaitError:
        raise
    except errors.RPCError as ex:
        d["full_error"] = str(ex)
    return d


async def cmd_open(client, a):
    link = parse_link(a.url)
    if not link:
        raise TgubError("Not a Telegram link")
    res = {"link": {k: v for k, v in link.items() if v is not None}}
    if link.get("invite"):
        info = await client(functions.messages.CheckChatInviteRequest(link["invite"]))
        if getattr(info, "chat", None):
            res["joined"], res["chat"] = True, entity_json(info.chat)
        else:
            res["joined"] = False
            res["chat"] = {
                "title": info.title,
                "about": info.about,
                "members": info.participants_count,
                "request_needed": info.request_needed,
            }
        return res
    e = await resolve(client, a.url)
    res["chat"] = entity_json(e)
    if link.get("msg_id"):
        res["message"] = msg_json(await client.get_messages(e, ids=link["msg_id"]))
        if link.get("comment_id"):
            async for c in client.iter_messages(e, reply_to=link["msg_id"], limit=200):
                if c.id == link["comment_id"]:
                    res["comment"] = msg_json(c)
                    break
    elif not a.no_history:
        res["recent"] = [msg_json(m) for m in reversed(await client.get_messages(e, limit=a.limit))]
    return res


async def cmd_read(client, a):
    e = await resolve(client, a.target)
    if a.ids:
        return [msg_json(m) for m in await client.get_messages(e, ids=a.ids)]
    kw = {"limit": a.limit}
    if a.search:
        kw["search"] = a.search
    if a.min_id:
        kw["min_id"] = a.min_id
    if a.max_id:
        kw["max_id"] = a.max_id
    if a.reply_to:
        kw["reply_to"] = a.reply_to
    if a.from_user:
        kw["from_user"] = await resolve(client, a.from_user)
    return [msg_json(m) for m in reversed(await client.get_messages(e, **kw))]


async def cmd_send(client, a):
    if not a.text and not a.file:
        raise TgubError("Nothing to send: give a text and/or --file")
    e = await resolve(client, a.target)
    kw = {}
    if a.reply_to:
        kw["reply_to"] = a.reply_to
    if a.comment_to:
        kw["comment_to"] = a.comment_to
    if a.silent:
        kw["silent"] = True
    if a.file:
        m = await client.send_file(e, a.file, caption=a.text or "", force_document=a.as_document, **kw)
    else:
        m = await client.send_message(e, a.text, link_preview=not a.no_preview, **kw)
    return msg_json(m)


async def cmd_edit(client, a):
    e = await resolve(client, a.target)
    return msg_json(await client.edit_message(e, a.msg_id, a.text))


async def cmd_delete(client, a):
    e = await resolve(client, a.target)
    await client.delete_messages(e, a.msg_ids)
    return {"deleted": a.msg_ids}


async def cmd_forward(client, a):
    src, dst = await resolve(client, a.source), await resolve(client, a.to)
    return [msg_json(m) for m in await client.forward_messages(dst, a.msg_ids, src)]


async def wait_new(client, e, after_id, timeout, incoming_only=True):
    """Poll for messages newer than after_id, oldest first."""
    async def fetch():
        msgs = await client.get_messages(e, min_id=after_id, limit=20)
        return [m for m in msgs if not (incoming_only and m.out)]

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if await fetch():
            await asyncio.sleep(1.5)  # bots often send several messages in a row
            return list(reversed(await fetch()))
        await asyncio.sleep(1)
    return []


async def last_id(client, e):
    msgs = await client.get_messages(e, limit=1)
    return msgs[0].id if msgs else 0


async def cmd_wait(client, a):
    e = await resolve(client, a.target)
    after = a.after if a.after is not None else await last_id(client, e)
    return [msg_json(m) for m in await wait_new(client, e, after, a.timeout, not a.any)]


async def cmd_ask(client, a):
    e = await resolve(client, a.target)
    sent = await client.send_message(e, a.text)
    return {"sent": msg_json(sent),
            "replies": [msg_json(m) for m in await wait_new(client, e, sent.id, a.timeout)]}


async def cmd_start(client, a):
    link = parse_link(a.bot) or {}
    param = a.param or link.get("start")
    bot = await resolve(client, a.bot)
    before = await last_id(client, bot)
    if param:
        await client(functions.messages.StartBotRequest(bot=bot, peer=bot, start_param=param))
    else:
        await client.send_message(bot, "/start")
    return {"bot": entity_json(bot), "param": param,
            "replies": [msg_json(m) for m in await wait_new(client, bot, before, a.timeout)]}


async def cmd_click(client, a):
    e = await resolve(client, a.target)
    m = await client.get_messages(e, ids=a.msg_id)
    if m is None or not m.buttons:
        raise TgubError("Message not found or it has no buttons")
    btn = None
    for i, row in enumerate(m.buttons):
        for j, b in enumerate(row):
            if (a.text is not None and a.text.lower() in b.text.lower()) or \
               (a.text is None and i == a.row and j == a.col):
                btn = b
                break
        if btn:
            break
    if btn is None:
        raise TgubError("No such button")
    res = {"button": btn.text}
    if btn.url:
        res["url"] = btn.url
        res["note"] = "URL button: open the link separately"
        return res
    before = await last_id(client, e)
    try:
        ans = await btn.click()
    except errors.BotResponseTimeoutError:
        ans = None
        res["note"] = "the bot did not answer the callback (the press may still have worked)"
    if isinstance(ans, types.messages.BotCallbackAnswer):
        res["answer"] = {"message": ans.message, "alert": ans.alert, "url": ans.url}
    elif isinstance(ans, types.Message) or hasattr(ans, "message"):
        res["sent"] = msg_json(ans) if hasattr(ans, "sender_id") else str(ans)
    await asyncio.sleep(a.settle)
    res["message_now"] = msg_json(await client.get_messages(e, ids=a.msg_id))
    new = [x for x in await client.get_messages(e, min_id=before, limit=10) if not x.out]
    if new:
        res["new_messages"] = [msg_json(x) for x in reversed(new)]
    return res


async def cmd_join(client, a):
    link = parse_link(a.target) or {}
    if link.get("invite"):
        try:
            upd = await client(functions.messages.ImportChatInviteRequest(link["invite"]))
            return {"joined": True, "chat": entity_json(upd.chats[0])}
        except errors.UserAlreadyParticipantError:
            return {"joined": True, "already": True}
        except errors.InviteRequestSentError:
            return {"joined": False, "request_sent": True}
    e = await resolve(client, a.target)
    await client(functions.channels.JoinChannelRequest(e))
    return {"joined": True, "chat": entity_json(e)}


async def cmd_leave(client, a):
    e = await resolve(client, a.target)
    await client.delete_dialog(e)
    return {"left": entity_json(e)}


async def cmd_download(client, a):
    e = await resolve(client, a.target)
    m = await client.get_messages(e, ids=a.msg_id)
    if m is None or not m.media:
        raise TgubError("Message not found or it has no media")
    dest = Path(a.out).expanduser() if a.out else Path.cwd() / "downloads"
    if not a.out:
        dest.mkdir(exist_ok=True)
    path = await m.download_media(file=str(dest) + (os.sep if dest.is_dir() else ""))
    return {"path": path}


async def cmd_react(client, a):
    e = await resolve(client, a.target)
    reaction = [types.ReactionEmoji(emoticon=a.emoji)] if a.emoji else []
    await client(functions.messages.SendReactionRequest(peer=e, msg_id=a.msg_id, reaction=reaction))
    return {"reacted": a.emoji or None, "msg_id": a.msg_id}


async def cmd_vote(client, a):
    e = await resolve(client, a.target)
    m = await client.get_messages(e, ids=a.msg_id)
    if m is None or not m.poll:
        raise TgubError("This message has no poll")
    answers = m.poll.poll.answers
    if any(i < 0 or i >= len(answers) for i in a.options):
        raise TgubError(f"Option index out of range: the poll has {len(answers)} options (0-based)")
    await client(functions.messages.SendVoteRequest(
        peer=e, msg_id=a.msg_id, options=[answers[i].option for i in a.options]))
    return {"voted": [getattr(answers[i].text, "text", answers[i].text) for i in a.options]}


async def cmd_mark_read(client, a):
    e = await resolve(client, a.target)
    await client.send_read_acknowledge(e)
    return {"read": entity_json(e)}


async def cmd_members(client, a):
    e = await resolve(client, a.target)
    return [entity_json(u) for u in await client.get_participants(e, limit=a.limit, search=a.search or "")]


async def cmd_resolve(client, a):
    return {"link": parse_link(a.target), "entity": entity_json(await resolve(client, a.target))}


# ---------- argument parsing ----------

TARGET_HELP = "t.me / tg:// link, @username, numeric chat id, or 'me'"


def build_parser():
    p = argparse.ArgumentParser(
        prog="tgub",
        description="Telegram userbot CLI: act inside your own Telegram account from the shell.",
        epilog="Exit codes: 0 ok, 1 error, 2 not logged in / not configured, 3 flood wait.",
    )
    p.add_argument("--version", action="version", version=f"tgub {__version__}")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    # --json is also accepted after the subcommand; SUPPRESS keeps the top-level value otherwise
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="print machine-readable JSON")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="COMMAND")

    def add(name, fn, help_, target=False):
        sp = sub.add_parser(name, help=help_, description=help_, parents=[common])
        sp.set_defaults(fn=fn)
        if target:
            sp.add_argument("target", help=TARGET_HELP)
        return sp

    sp = add("login", cmd_login, "log in to your account (interactive)")
    sp.add_argument("--qr", action="store_true", help="log in by scanning a QR code instead of a code")
    add("logout", cmd_logout, "end the session and delete the session file")
    add("me", cmd_me, "show the logged-in account")

    sp = add("dialogs", cmd_dialogs, "list your chats with unread counts")
    sp.add_argument("--limit", type=int, default=30)
    sp.add_argument("--query", help="filter by chat name")

    add("info", cmd_info, "full chat/user info incl. description and linked chat", target=True)
    add("resolve", cmd_resolve, "turn a link/username into an entity", target=True)

    sp = add("open", cmd_open, "open a t.me link: chat info plus the linked message or recent ones")
    sp.add_argument("url")
    sp.add_argument("--limit", type=int, default=5, help="recent messages to show when the link has no message id")
    sp.add_argument("--no-history", action="store_true", help="do not fetch recent messages")

    sp = add("read", cmd_read, "read messages, oldest first", target=True)
    sp.add_argument("--limit", type=int, default=20)
    sp.add_argument("--ids", type=int, nargs="+", help="fetch these message ids only")
    sp.add_argument("--search", help="search text")
    sp.add_argument("--min-id", type=int, help="only messages newer than this id")
    sp.add_argument("--max-id", type=int, help="only messages older than this id (paging back)")
    sp.add_argument("--reply-to", type=int, help="comments of a channel post / messages of a forum topic")
    sp.add_argument("--from-user", help="only messages from this user")

    sp = add("send", cmd_send, "send a message or a file", target=True)
    sp.add_argument("text", nargs="?", default="")
    sp.add_argument("--reply-to", type=int, help="reply to this message id")
    sp.add_argument("--comment-to", type=int, help="comment on this channel post id")
    sp.add_argument("--file", help="path of a file to send (text becomes the caption)")
    sp.add_argument("--as-document", action="store_true", help="send media as a plain file")
    sp.add_argument("--no-preview", action="store_true", help="disable link preview")
    sp.add_argument("--silent", action="store_true", help="send without notification")

    sp = add("edit", cmd_edit, "edit one of your messages", target=True)
    sp.add_argument("msg_id", type=int)
    sp.add_argument("text")

    sp = add("delete", cmd_delete, "delete messages", target=True)
    sp.add_argument("msg_ids", type=int, nargs="+")

    sp = add("forward", cmd_forward, "forward messages from one chat to another")
    sp.add_argument("source", help=TARGET_HELP)
    sp.add_argument("to", help=TARGET_HELP)
    sp.add_argument("msg_ids", type=int, nargs="+")

    sp = add("wait", cmd_wait, "wait for new incoming messages", target=True)
    sp.add_argument("--after", type=int, help="messages after this id (default: the current last one)")
    sp.add_argument("--timeout", type=int, default=30, help="seconds")
    sp.add_argument("--any", action="store_true", help="include your own messages")

    sp = add("ask", cmd_ask, "send a message and wait for the reply (talking to bots)", target=True)
    sp.add_argument("text")
    sp.add_argument("--timeout", type=int, default=20, help="seconds")

    sp = add("start", cmd_start, "/start a bot; a ?start= parameter in the link is used")
    sp.add_argument("bot", help="bot link or @username")
    sp.add_argument("param", nargs="?", help="start parameter")
    sp.add_argument("--timeout", type=int, default=20, help="seconds")

    sp = add("click", cmd_click, "press an inline button", target=True)
    sp.add_argument("msg_id", type=int)
    sp.add_argument("--text", help="button label (substring, case-insensitive)")
    sp.add_argument("--row", type=int, default=0)
    sp.add_argument("--col", type=int, default=0)
    sp.add_argument("--settle", type=float, default=2.0, help="seconds to wait after the press")

    add("join", cmd_join, "join a channel/group by link, invite or username", target=True)
    add("leave", cmd_leave, "leave a chat", target=True)

    sp = add("download", cmd_download, "download a message's media (default dir: ./downloads)", target=True)
    sp.add_argument("msg_id", type=int)
    sp.add_argument("--out", help="file or directory to save to")

    sp = add("react", cmd_react, "set a reaction (no emoji removes it)", target=True)
    sp.add_argument("msg_id", type=int)
    sp.add_argument("emoji", nargs="?")

    sp = add("vote", cmd_vote, "vote in a poll (option indexes start at 0)", target=True)
    sp.add_argument("msg_id", type=int)
    sp.add_argument("options", type=int, nargs="+")

    add("mark-read", cmd_mark_read, "mark a chat as read", target=True)

    sp = add("members", cmd_members, "list chat members", target=True)
    sp.add_argument("--limit", type=int, default=50)
    sp.add_argument("--search")
    return p


# ---------- entry point ----------

def fail(args, code, message, exit_code, **extra):
    if args.json:
        print(render({"error": code, "message": message, **extra}, True))
    else:
        print(f"error ({code}): {message}", file=sys.stderr)
    return exit_code


async def run(args):
    try:
        client = make_client()
    except ConfigError as ex:
        return fail(args, "not_configured", str(ex), EXIT_AUTH)
    try:
        await client.connect()
        if args.cmd != "login" and not await client.is_user_authorized():
            return fail(args, "not_logged_in", "Run: tgub login", EXIT_AUTH)
        print(render(await args.fn(client, args), args.json))
        return 0
    except errors.FloodWaitError as ex:
        # Telethon already sleeps through short waits (<= 60s); longer ones are reported, not retried.
        return fail(args, "flood_wait", f"Telegram asks to wait {ex.seconds}s before retrying",
                    EXIT_FLOOD, seconds=ex.seconds)
    except TgubError as ex:
        return fail(args, "invalid_request", str(ex), EXIT_ERROR)
    except (errors.RPCError, ValueError, OSError) as ex:
        return fail(args, type(ex).__name__, str(ex), EXIT_ERROR)
    finally:
        await client.disconnect()


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        sys.exit(asyncio.run(run(args)))
    except KeyboardInterrupt:
        sys.exit(130)
