"""The API key never appears in what the server writes: errors, log lines, parser notes."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import traceback

import httpx
import pytest
from helpers import _api, _done, _headers

from oxylabs_web_api_mcp import client, config, scraping
from oxylabs_web_api_mcp.errors import ApiError
from oxylabs_web_api_mcp.tools import run_scraper

KEY = "dummy-key-0123456789"


def _key(monkeypatch, source: str, key: str = KEY):
    """Make `key` the active one, as the server's own (`env`) or the request's (`header`)."""
    monkeypatch.setenv("OXYLABS_WEB_API_KEY", key if source == "env" else "another-key")
    return _headers({"authorization": f"Bearer {key}"} if source == "header" else {})


def _rendered(exc: BaseException) -> str:
    return "".join(traceback.format_exception(exc))


def _answering(monkeypatch, status: int, **content) -> None:
    class Http:
        async def request(self, method, url, json=None, headers=None):
            return httpx.Response(status, request=httpx.Request(method, url), **content)

    monkeypatch.setattr(client, "_http_client", lambda: Http())
    monkeypatch.setattr(config, "RETRY_BASE_DELAY", 0)


@contextlib.asynccontextmanager
async def _upstream(monkeypatch, reply: bytes = b""):
    """A loopback server for real httpx: answers `reply`, yields the requests it got."""
    requests = []

    async def handle(reader, writer):
        requests.append(await reader.read(65536))
        writer.write(reply)
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    monkeypatch.setattr(config, "BASE_URL", f"http://127.0.0.1:{port}")
    async with server:
        yield requests


@pytest.mark.parametrize(
    ("source", "key"),
    [("env", "dummy-key-0123456789\nmore"), ("header", "dummy-kéy-0123456789")],
    ids=["newline", "non-ASCII"],
)
def test_unsendable_key_is_refused_before_httpx(monkeypatch, caplog, source, key):
    """httpx quotes a newline key, escaped, in its error and its debug log."""

    async def call():
        async with _upstream(monkeypatch) as requests:
            with pytest.raises(ApiError, match="cannot be sent") as error:
                await client._request("GET", "/v1/x")
        return error.value, requests

    caplog.set_level(logging.DEBUG)
    with _key(monkeypatch, source, key):
        raised, requests = asyncio.run(call())
    assert requests == []
    assert "dummy-k" not in _rendered(raised) + caplog.text


@pytest.mark.parametrize("source", ["env", "header"])
@pytest.mark.parametrize("idempotent", [True, False], ids=["retried", "sent once"])
def test_transport_error_names_the_failure_without_quoting_it(monkeypatch, source, idempotent):
    """h11 quotes a response header line it cannot parse, doubling a backslash in it."""
    key = KEY + "\\more"
    reply = f"HTTP/1.1 200 OK\r\nx echo: Bearer {key}\r\n\r\n".encode()
    monkeypatch.setattr(config, "RETRY_BASE_DELAY", 0)

    async def call():
        async with _upstream(monkeypatch, reply):
            await client._request("POST", "/v1/x", {}, idempotent=idempotent)

    with _key(monkeypatch, source, key), pytest.raises(ApiError) as error:
        asyncio.run(call())
    assert "RemoteProtocolError" in str(error.value)
    assert ("may have been queued" in str(error.value)) is not idempotent
    assert KEY not in _rendered(error.value)


@pytest.mark.parametrize("source", ["env", "header"])
def test_error_from_a_reply_that_echoes_the_key_is_redacted(monkeypatch, source):
    _answering(monkeypatch, 400, json={"message": f"bad header: Bearer {KEY}"})
    with _key(monkeypatch, source), pytest.raises(ApiError) as error:
        asyncio.run(client._request("GET", "/v1/x"))
    assert "bad header: Bearer [redacted]" in str(error.value)
    assert KEY not in _rendered(error.value)


def test_short_key_is_redacted(monkeypatch):
    _answering(monkeypatch, 401, json={"message": "no such key: short77"})
    with _key(monkeypatch, "header", "short77"), pytest.raises(client.ApiAuthError) as error:
        asyncio.run(client._request("GET", "/v1/x"))
    assert "short77" not in str(error.value)


def test_detail_is_redacted_before_the_cut(monkeypatch):
    detail = "x" * 490 + KEY  # a cut at 500 keeps the key's first 10 characters
    response = httpx.Response(400, json={"detail": detail})
    with _key(monkeypatch, "header"):
        text = client._detail(response)
    assert KEY[:10] not in text and text.endswith("[redacted]")


def test_raw_reply_is_redacted_before_the_cut(monkeypatch):
    """A queued request answered with text, which the error about it then quotes."""
    _answering(monkeypatch, 202, text="x" * (20001 - len(KEY)) + KEY)  # the cut drops one character
    with _key(monkeypatch, "header"), pytest.raises(ApiError, match="no request_id") as error:
        asyncio.run(scraping._queue("scrape", {"url": "https://example.invalid"}, None))
    assert KEY[:-1] not in str(error.value)


def _parsed(tag: str):
    def answer(payload):
        reply = _done(payload, json={"x": 1})
        reply["results"][0]["metadata"] = {"statuses": {"json_parse": {"code": 0, "tag": tag}}}
        return reply

    return answer


@pytest.mark.parametrize(
    "failed",
    [
        _parsed(f"PARSE_FAILED Bearer {KEY}"),
        client.ApiFaulted("", tag=f"PARSE_FAILED Bearer {KEY}"),
    ],
    ids=["a parser tag", "a fault title"],
)
def test_log_line_about_a_failed_parse_is_redacted(monkeypatch, caplog, failed):
    caplog.set_level(logging.INFO)
    with _key(monkeypatch, "header"), _api(failed, lambda p: _done(p, json={"t": 1})):
        asyncio.run(run_scraper("scrape/amazon/product", {"query": "B0"}, json_prompt="the title"))
    assert "did not succeed (PARSE_FAILED Bearer [redacted])" in caplog.text
    assert KEY not in caplog.text


def test_parser_note_is_redacted(monkeypatch):
    with _key(monkeypatch, "env"), _api(_parsed(f"PARSE_OK Bearer {KEY}")):
        reply = asyncio.run(run_scraper("scrape/amazon/product", {"query": "B0"}))
    assert "reported PARSE_OK Bearer [redacted]" in reply["parser_note"]


def test_redaction_keeps_the_fault_tag(monkeypatch):
    """A key may spell part of the API's own words."""
    fault = {"state": "faulted", "title": "PARSE_FAILED", "params": {}}
    _answering(monkeypatch, 400, json=fault)
    with _key(monkeypatch, "header", "PARSE_FA"), pytest.raises(client.ApiFaulted) as error:
        asyncio.run(client._request("GET", "/v1/x", retry_faulted=False))
    assert error.value.tag == "PARSE_FAILED" and "PARSE_FA" not in str(error.value)


def test_missing_key_does_not_recurse(monkeypatch):
    monkeypatch.delenv("OXYLABS_WEB_API_KEY")
    with _headers({}), pytest.raises(ApiError, match="key is missing"):
        client._api_key()


def test_malformed_header_does_not_recurse():
    with _headers({"authorization": "Bearer two words"}), pytest.raises(ApiError, match="Bearer"):
        client._api_key()
