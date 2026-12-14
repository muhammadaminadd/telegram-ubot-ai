"""The agent files are thin wrappers around one text: catch drift between them."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "integrations"
CANONICAL = ROOT / "codex" / "AGENTS.md"
WRAPPED = [ROOT / "skills" / "tgub" / "SKILL.md", ROOT / "cursor" / "tgub.mdc"]


def split(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path} needs YAML frontmatter"
    front, body = text[4:].split("\n---\n", 1)
    return front, body.lstrip("\n")


def test_bodies_match_canonical():
    canonical = CANONICAL.read_text(encoding="utf-8")
    for path in WRAPPED:
        assert split(path)[1] == canonical, f"{path.name} drifted from {CANONICAL.name}"


def test_frontmatter():
    skill, _ = split(ROOT / "skills" / "tgub" / "SKILL.md")
    assert "name: tgub" in skill.splitlines() and "description: " in skill
    rule, _ = split(ROOT / "cursor" / "tgub.mdc")
    assert "description: " in rule and "alwaysApply: false" in rule
