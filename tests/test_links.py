import pytest

from tgub.links import parse_link


@pytest.mark.parametrize(
    "link, expected",
    [
        ("https://t.me/example", {"username": "example", "msg_id": None}),
        ("t.me/example/42", {"username": "example", "msg_id": 42}),
        ("https://telegram.me/s/example/7", {"username": "example", "msg_id": 7}),
        ("https://t.me/example/5/99", {"username": "example", "thread_id": 5, "msg_id": 99}),
        ("https://t.me/c/123456/78", {"channel_id": 123456, "msg_id": 78}),
        ("https://t.me/example/42?comment=7", {"username": "example", "msg_id": 42, "comment_id": 7}),
        ("https://t.me/example_bot?start=ref42", {"username": "example_bot", "start": "ref42"}),
        ("https://t.me/example_bot/app?startapp=x", {"username": "example_bot", "app": "app", "startapp": "x"}),
        ("HTTPS://T.ME/example", {"username": "example"}),
    ],
)
def test_http_links(link, expected):
    res = parse_link(link)
    for k, v in expected.items():
        assert res[k] == v, k


@pytest.mark.parametrize("link", ["https://t.me/+AbC_d-1", "https://t.me/joinchat/AbC_d-1", "tg://join?invite=AbC_d-1"])
def test_invite_links(link):
    assert parse_link(link) == {"invite": "AbC_d-1"}


def test_tg_scheme():
    assert parse_link("tg://resolve?domain=example&post=3&start=go") == {
        "username": "example", "msg_id": 3, "thread_id": None, "comment_id": None,
        "start": "go", "startapp": None, "app": None,
    }
    assert parse_link("tg://privatepost?channel=123&post=4") == {"channel_id": 123, "msg_id": 4}


@pytest.mark.parametrize(
    "link", ["@example", "example", "12345", "https://example.com/t.me/x", "https://t.me/", "tg://privatepost?channel=x"]
)
def test_not_links(link):
    assert parse_link(link) is None
