# Contributing

Issues and pull requests are welcome.

## Setup

```bash
git clone https://github.com/muhammadaminadd/telegram-ubot-ai.git
cd telegram-ubot-ai
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev,qr]'
ruff check . && pytest
```

## Guidelines

- Keep it small: one command = one thin layer over a Telethon call.
- Every command must support `--json` and return the documented exit codes.
- Put pure logic (link parsing, formatting) in its own module and add a test for it in `tests/`.
- Never commit `.env`, `*.session` files or real chat data, including in tests and issue logs.
- Features that help spam (bulk messaging, mass joining, member scraping for outreach) will not be merged.
- Add a line to `CHANGELOG.md` under **Unreleased**.
