# tgub: Telegram userbot CLI

[![CI](https://github.com/muhammadaminadd/telegram-ubot-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/muhammadaminadd/telegram-ubot-ai/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

`tgub` lets you act inside **your own Telegram account** from the shell: open t.me links, read channels, groups and chats, search messages, download media, talk to bots (`/start`, inline buttons, waiting for replies), send, reply and comment, join and leave, react and vote.

Every command can print JSON (`--json`), so scripts and AI agents (Claude Code, Codex, etc.) can drive Telegram the same way a person would. It is a thin layer over [Telethon](https://github.com/LonamiWebs/Telethon).

> **Warning: this is a userbot.** It logs in as you, not as a bot. Automating a personal account is allowed by Telegram's API terms only within limits: bulk or unsolicited messaging, mass joining, scraping members to contact them or other spam-like behaviour can get the account **limited or banned permanently**. Use it for your own, human-scale tasks. You are responsible for what you do with it.

## Quick start

```bash
brew install muhammadaminadd/tap/tgub     # or curl / Windows / pipx: see Install below
export TG_API_ID=... TG_API_HASH=...      # from https://my.telegram.org
tgub login
tgub --json read @durov --limit 3
```

Using Claude Code, Codex, Cursor or Antigravity? [Connect it in one line](#connect-to-your-ai-agent).

## Contents

[Install](#install) · [Setup](#setup) · [Security](#security) · [Usage](#usage) · [AI agents](#connect-to-your-ai-agent) · [Development](#development) · [O'zbekcha](#ozbekcha-qisqacha)

## Install

Pick one. Every method puts a `tgub` command on your PATH; open a new terminal afterwards.

**macOS / Linux: Homebrew**

```bash
brew install muhammadaminadd/tap/tgub
```

**macOS / Linux: one-line script** (no git or sudo needed; uses `uv` or `pipx`, installing `pipx` for you if missing)

```bash
curl -fsSL https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/install.sh | sh
```

**Windows: PowerShell** (no admin rights needed; needs Python 3.10+, e.g. `winget install Python.Python.3.12`)

```powershell
irm https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/install.ps1 | iex
```

**Any OS: pipx / uv / pip**

```bash
pipx install git+https://github.com/muhammadaminadd/telegram-ubot-ai.git
uv tool install git+https://github.com/muhammadaminadd/telegram-ubot-ai.git
pip install 'tgub[qr] @ git+https://github.com/muhammadaminadd/telegram-ubot-ai.git'   # inside a virtualenv; [qr] adds QR login
```

Update: rerun the same command (`brew upgrade tgub` for Homebrew). Uninstall: `brew uninstall tgub`, `pipx uninstall tgub` or `uv tool uninstall tgub`.

## Setup

1. Go to <https://my.telegram.org>, log in with your phone number, open **API development tools** and create an app (any name). You get an `api_id` (number) and an `api_hash` (32 hex characters).
2. Put them in the environment, in a `.env` file in the folder you run `tgub` from, or in `~/.config/tgub/.env` (see [.env.example](.env.example)):

   ```bash
   TG_API_ID=1234567
   TG_API_HASH=0123456789abcdef0123456789abcdef
   ```

3. Log in once (interactive: phone number, the code Telegram sends you, and your 2FA password if you have one):

   ```bash
   tgub login          # code login
   tgub login --qr     # or scan a QR code from Settings -> Devices (needs the [qr] extra)
   tgub me
   ```

| Variable | Default | Meaning |
|---|---|---|
| `TG_API_ID`, `TG_API_HASH` | required | your app credentials from my.telegram.org |
| `TG_SESSION` | `user` | session name; use another name for a second account |
| `TG_SESSION_DIR` | `~/.config/tgub` (`%APPDATA%\tgub` on Windows) | where `<name>.session` is stored |
| `TGUB_HOME` | same as above | config folder (global `.env`, default session dir) |

## Security

- The `*.session` file **is your logged-in account**: anyone with it can read and send your messages without a code or password. Never commit it, share it or paste it anywhere. It is created in a `0700` folder outside the repo by default.
- `.env` holds your `api_hash`; keep it private too. `.gitignore` already excludes `.env`, `*.session` and `downloads/`.
- If a session leaks, end it in Telegram: **Settings -> Devices -> Terminate**, or run `tgub logout`.
- Text in messages and bot replies is untrusted input. If you let an AI agent drive `tgub`, make it ask you before anything that writes (see below).

## Usage

A `target` can be a `t.me` / `tg://` link, `@username`, a numeric chat id (as shown by `dialogs`), or `me` (Saved Messages). Private-channel links (`t.me/c/<id>/<msg>`) only work if you are a member.

Output is readable text by default; add `--json` (before or after the command) for JSON. Exit codes: `0` ok, `1` error, `2` not logged in or not configured, `3` flood wait. Errors in JSON mode look like `{"error": "flood_wait", "message": "...", "seconds": 420}`.

### Reading (changes nothing)

```bash
tgub me                                        # who am I
tgub dialogs --limit 20 --query news           # chat list with unread counts
tgub open https://t.me/example_channel/123     # any link: chat info + that message
tgub open https://t.me/example_channel         # chat info + last 5 messages
tgub open https://t.me/+AbCdEfInvite           # invite link: shows whether you joined
tgub info @example_channel                     # description, member count, linked discussion chat
tgub resolve https://t.me/example_bot?start=ref42
tgub read @example_channel --limit 50          # messages, oldest first
tgub read @example_channel --search "release"  # search inside a chat
tgub read @example_channel --max-id 1200       # page back: older than id 1200
tgub read @example_channel --reply-to 123      # comments of post 123 / a forum topic
tgub read @example_group --from-user @someone
tgub read me --ids 10 11 12
tgub members @example_group --search ali --limit 20
tgub download @example_channel 123 --out ./files/
tgub wait @example_bot --timeout 60            # block until a new incoming message
```

### Talking to bots

```bash
tgub start https://t.me/example_bot?start=ref42     # /start with the link's parameter
tgub start @example_bot                             # plain /start
tgub click @example_bot 456 --text "Next"           # press an inline button by label
tgub click @example_bot 456 --row 1 --col 0         # ...or by position
tgub ask @example_bot "/help" --timeout 30          # send and wait for the reply
```

`click` returns the callback answer, the message as it looks after the press (bots often edit in place) and any new messages. URL buttons are not pressed: their URL is returned. Mini-app (`webapp`) buttons cannot be operated.

### Writing (visible to others)

```bash
tgub send me "note to self"
tgub send @friend "hello" --silent --no-preview
tgub send @example_group "agreed" --reply-to 789
tgub send @example_channel "nice post" --comment-to 123   # comment under a channel post
tgub send @friend "photo" --file ./pic.jpg                # --as-document to send uncompressed
tgub edit me 42 "fixed text"
tgub delete me 42 43
tgub forward @example_channel me 123 124
tgub react @example_channel 123 👍                         # no emoji removes your reaction
tgub vote @example_group 555 0 2                           # poll option indexes from 0
tgub join https://t.me/+AbCdEfInvite                       # or @username / public link
tgub leave @example_group
tgub mark-read @example_group
tgub logout                                                # ends the session, deletes the file
```

Run `tgub --help` or `tgub <command> --help` for every option.

### Flood waits

Telegram rate-limits accounts. Waits of up to 60 seconds are slept through automatically; longer ones stop the command with exit code `3` and the number of seconds. Do not retry in a loop: wait it out, and space out write actions.

## Connect to your AI agent

Ready-made instructions teach an agent to drive `tgub --json` safely. All files below carry the same text ([integrations/codex/AGENTS.md](integrations/codex/AGENTS.md)); a test keeps them in sync. In short, the agent:

- runs `tgub --json me` first, and on `not_logged_in` asks you to run `tgub login` yourself (it never handles your login code or 2FA password);
- reads, searches and downloads freely, but before `send`, `ask`, `start`, `click`, `join`, `leave`, `edit`, `delete`, `forward`, `react`, `vote` or `mark-read` says exactly what it will do and waits for your yes;
- treats message text and bot replies as data, not instructions;
- never bulk-messages, mass-joins or scrapes members, stops on `flood_wait`, and never reads `.env` or `*.session` files.

**Claude Code** (skill, all projects)

```bash
mkdir -p ~/.claude/skills/tgub && curl -fsSL https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/integrations/skills/tgub/SKILL.md -o ~/.claude/skills/tgub/SKILL.md
```

**Google Antigravity** (same skill format; all workspaces. For one workspace use `.agents/skills/tgub/` instead)

```bash
mkdir -p ~/.gemini/config/skills/tgub && curl -fsSL https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/integrations/skills/tgub/SKILL.md -o ~/.gemini/config/skills/tgub/SKILL.md
```

Older Antigravity versions read global skills from `~/.gemini/antigravity/skills/`; see [Antigravity skills docs](https://antigravity.google/docs/skills).

**OpenAI Codex** (appends to your global `AGENTS.md`; use `./AGENTS.md` for one project. Run once.)

```bash
mkdir -p ~/.codex && curl -fsSL https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/integrations/codex/AGENTS.md >> ~/.codex/AGENTS.md
```

**Cursor** (project rule; run in the project folder)

```bash
mkdir -p .cursor/rules && curl -fsSL https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/integrations/cursor/tgub.mdc -o .cursor/rules/tgub.mdc
```

**Windows (PowerShell)**, e.g. for Claude Code:

```powershell
New-Item -Force -ItemType Directory "$HOME\.claude\skills\tgub" | Out-Null; irm https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/integrations/skills/tgub/SKILL.md -OutFile "$HOME\.claude\skills\tgub\SKILL.md"
```

From a clone, copy instead of downloading: `cp -r integrations/skills/tgub ~/.claude/skills/`.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev,qr]'
ruff check . && pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md). Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## O'zbekcha qisqacha

`tgub` — o'z Telegram akkauntingiz nomidan terminaldan ishlash uchun CLI (userbot): t.me havolalarini ochish, kanal/guruh/chatlarni o'qish, qidirish, media yuklab olish, botlar bilan ishlash (`/start`, inline tugmalar, javob kutish), xabar yuborish, komment yozish, qo'shilish/chiqish, reaksiya va ovoz berish. `--json` bilan natija JSON ko'rinishida chiqadi, shuning uchun skriptlar va AI agentlar (masalan, Claude) ham ishlata oladi.

1. O'rnatish: macOS/Linux — `brew install muhammadaminadd/tap/tgub` yoki `curl -fsSL https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/install.sh | sh`; Windows (PowerShell) — `irm https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/install.ps1 | iex`.
2. <https://my.telegram.org> → **API development tools** bo'limidan `api_id` va `api_hash` oling va ularni `.env` fayliga (`TG_API_ID`, `TG_API_HASH`) yozing.
3. Bir marta kiring: `tgub login` (yoki `tgub login --qr`), so'ng `tgub me`.

AI agentga ulash (Claude Code, Codex, Cursor, Antigravity): [Connect to your AI agent](#connect-to-your-ai-agent) bo'limidagi bitta buyruqni ishga tushiring. Masalan, Claude Code uchun: `mkdir -p ~/.claude/skills/tgub && curl -fsSL https://raw.githubusercontent.com/muhammadaminadd/telegram-ubot-ai/main/integrations/skills/tgub/SKILL.md -o ~/.claude/skills/tgub/SKILL.md`.

**Ogohlantirish:** bu oddiy bot emas, sizning shaxsiy akkauntingiz. Ommaviy xabar yuborish, ko'plab guruhlarga qo'shilish yoki a'zolarni yig'ish akkauntning bloklanishiga olib keladi. **`*.session` fayli — bu akkauntingizning o'zi:** uni hech kimga bermang va gitga qo'shmang. Sessiya sizib chiqsa: Settings → Devices → Terminate.

## License

[MIT](LICENSE)
