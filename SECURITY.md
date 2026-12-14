# Security policy

## Reporting a vulnerability

Please do not open a public issue for security problems. Use GitHub's private
[vulnerability reporting](https://github.com/muhammadaminadd/telegram-ubot-ai/security/advisories/new)
instead. You should get an answer within a week.

## What counts

- `tgub` writing a session file, `api_hash` or login code somewhere readable by others
- a command doing something other than what its `--help` says (for example, writing when it should only read)
- a dependency issue that affects `tgub` users

## Keeping your account safe

- The `*.session` file **is** your logged-in account. Never commit, share or upload it.
- If you think it leaked: Telegram → Settings → Devices → Terminate the session, or run `tgub logout`.
- Do not paste `tgub` output that contains private chats into public issues.
