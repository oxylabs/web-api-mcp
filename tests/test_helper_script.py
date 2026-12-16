"""The skill's fallback CLI (skills/oxylabs-web-api/scripts/web_api.py), with urlopen stubbed."""

from __future__ import annotations

import http.client
import importlib.util
import io
import json
import sys
import urllib.error

import pytest

from oxylabs_web_api_mcp import skill

SCRIPT = skill.SKILL_PATH.parent / "scripts" / "web_api.py"
_spec = importlib.util.spec_from_file_location("web_api", SCRIPT)
web_api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(web_api)


class _Response:
    def __init__(self, body: bytes | Exception):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self) -> bytes:
        if isinstance(self.body, Exception):
            raise self.body
        return self.body


def _http_error(code: int, body: str) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://x", code, "err", {}, io.BytesIO(body.encode()))


@pytest.fixture
def api(monkeypatch):
    """Answers each request with the next item: a body, an exception from the body read, or
    an exception from urlopen() itself. Records the payloads sent."""
    answers: list = []
    sent: list = []

    def urlopen(req, timeout):
        sent.append((req.full_url, json.loads(req.data) if req.data else None))
        answer = answers.pop(0)
        if isinstance(answer, urllib.error.URLError):
            raise answer
        if isinstance(answer, (dict, list)):
            answer = json.dumps(answer).encode()
        return _Response(answer)

    monkeypatch.setattr(web_api.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(web_api.time, "sleep", lambda _: None)
    return answers, sent


def _run(monkeypatch, capsys, *argv: str) -> tuple[int, str, str]:
    monkeypatch.setattr(sys, "argv", ["web_api.py", *argv])
    try:
        web_api.main()
        code = 0
    except SystemExit as exc:
        code = exc.code
    out, err = capsys.readouterr()
    return code, out, err


def test_the_skill_never_has_the_agent_ask_for_the_key_in_chat():
    text = skill.SKILL_PATH.read_text(encoding="utf-8")
    assert "ask the user for the key" not in text
    assert "ask the user for OXYLABS_WEB_API_KEY" not in text
    assert "Never ask the user to paste the key into the chat" in text


def test_a_missing_key_points_to_settings_not_the_chat(monkeypatch, capsys):
    monkeypatch.delenv("OXYLABS_WEB_API_KEY")
    code, _, err = _run(monkeypatch, capsys, "search", "q")
    assert code == 2
    assert "plugin settings" in err and "never ask for the key in chat" in err, err


@pytest.mark.parametrize(
    "failure",
    [
        ConnectionResetError("reset"),
        TimeoutError("timed out"),
        http.client.IncompleteRead(b"par"),
    ],
)
def test_a_body_read_failure_is_retried(api, monkeypatch, capsys, failure):
    answers, _ = api
    answers += [failure, {"results": []}]
    code, out, _ = _run(monkeypatch, capsys, "search", "q")
    assert code == 0 and json.loads(out) == {"results": []}


def test_a_body_read_failure_that_persists_exits_cleanly(api, monkeypatch, capsys):
    answers, _ = api
    answers += [ConnectionResetError("reset")] * web_api.MAX_ATTEMPTS
    code, _, err = _run(monkeypatch, capsys, "search", "q")
    assert code == 1 and "Could not reach" in err and "Traceback" not in err


def test_a_body_that_is_not_json_exits_cleanly(api, monkeypatch, capsys):
    answers, _ = api
    answers.append(b"<html>oops</html>")
    code, _, err = _run(monkeypatch, capsys, "scrape", "https://example.com")
    assert code == 1 and "not JSON" in err


@pytest.mark.parametrize("n", ["0", "-1"])
def test_scrape_top_below_one_is_bad_usage(api, monkeypatch, capsys, n):
    _, sent = api
    code, _, _ = _run(monkeypatch, capsys, "search", "q", "--scrape-top", n)
    assert code == 2 and sent == []


def test_scrape_top_sends_the_location_uppercased(api, monkeypatch, capsys):
    answers, sent = api
    answers += [{"results": [{"url": "https://a.de"}]}, {"results": []}]
    code, _, _ = _run(monkeypatch, capsys, "search", "q", "--location", "de", "--scrape-top", "1")
    assert code == 0
    assert [payload["location"] for _, payload in sent] == ["DE", "DE"]


def test_scrape_top_keeps_going_past_one_failed_url(api, monkeypatch, capsys):
    answers, _ = api
    answers += [
        {"results": [{"url": "https://a"}, {"url": "https://b"}]},
        b"",  # not JSON: a per-URL failure
        {"results": []},
    ]
    code, out, _ = _run(monkeypatch, capsys, "search", "q", "--scrape-top", "2")
    scraped = json.loads(out)["scraped"]
    assert code == 0 and scraped[0]["error"] and "page" in scraped[1]


@pytest.mark.parametrize(
    "error",
    [_http_error(401, "Unauthorized"), _http_error(429, '{"title": "QUOTA_EXCEEDED"}')],
)
def test_scrape_top_stops_on_a_rejected_key_or_spent_quota(api, monkeypatch, capsys, error):
    answers, sent = api
    answers += [{"results": [{"url": "https://a"}, {"url": "https://b"}]}, error]
    code, _, _ = _run(monkeypatch, capsys, "search", "q", "--scrape-top", "2")
    assert code == 1
    assert len(sent) == 2, "no scrape after the first fatal failure"


def test_scrape_uppercases_the_location(api, monkeypatch, capsys):
    answers, sent = api
    answers.append({"results": []})
    code, _, _ = _run(monkeypatch, capsys, "scrape", "https://example.de", "--location", "de")
    assert code == 0 and sent[0][1]["location"] == "DE"


@pytest.mark.parametrize("location", ["Germany", "d1", "ÄÖ"])
def test_scrape_rejects_a_location_that_is_not_a_country_code(api, monkeypatch, capsys, location):
    _, sent = api
    code, _, _ = _run(monkeypatch, capsys, "scrape", "https://example.de", "--location", location)
    assert code == 2 and sent == []
