# Changelog

## Unreleased

- Ready-made agent integrations: Claude Code and Antigravity skill, Codex `AGENTS.md`, Cursor rule (`integrations/`), with one-line install commands in the README

## 0.1.0 (2026-12-14)

First public release.

- 23 commands: `login`, `logout`, `me`, `dialogs`, `info`, `resolve`, `open`, `read`, `send`, `edit`, `delete`, `forward`, `wait`, `ask`, `start`, `click`, `join`, `leave`, `download`, `react`, `vote`, `mark-read`, `members`
- `--json` output on every command; exit codes 0 ok, 1 error, 2 not configured / not logged in, 3 flood wait
- Session files stored in `~/.config/tgub` with `0700`/`0600` permissions
- One-line installers for macOS/Linux (`install.sh`) and Windows (`install.ps1`), and a Homebrew formula
- Optional QR login (`pip install 'tgub[qr]'`)
