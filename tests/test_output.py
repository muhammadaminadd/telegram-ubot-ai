import json

from tgub.output import render, to_text

MSG = {
    "id": 5, "date": "2026-01-02T03:04:05+00:00", "out": True, "sender_id": 1, "sender": "Ann",
    "text": "hi", "reply_to": 4,
    "media": {"type": "poll", "question": "Q?", "answers": ["a", "b"]},
    "buttons": [{"row": 0, "col": 1, "text": "Go", "kind": "url", "url": "https://example.com"}],
}


def test_json_keeps_unicode():
    assert json.loads(render({"text": "salom 👋"}, True)) == {"text": "salom 👋"}
    assert "👋" in render({"text": "👋"}, True)


def test_message_text():
    assert to_text(MSG).splitlines() == [
        "#5 2026-01-02 03:04 Ann (me) -> #4: hi",
        "  [poll] Q?",
        "    0. a",
        "    1. b",
        "  [button 0,1 url] Go https://example.com",
    ]


def test_dict_nested_and_none_skipped():
    out = to_text({"chat": {"title": "X", "username": None}, "joined": True, "recent": []})
    assert out.splitlines() == ["chat:", "  title: X", "joined: yes", "recent:", "  (none)"]


def test_list_of_records_is_one_line_each():
    out = to_text([{"id": 1, "title": "A", "left": None}, {"id": 2, "title": "B"}])
    assert out.splitlines() == ["id=1  title=A", "id=2  title=B"]
