"""MCP sessions over HTTP: who owns one, who can cancel in it, and which `Authorization` headers
are refused. `sessions.Callers` alone first, then the real server in front of a fake Web API."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from importlib.metadata import version

import httpx
import pytest
from fastmcp import Client
from mcp.server.auth.middleware.bearer_auth import authorization_context
from stack_helpers import PAGE, SERVERS_OWN_KEY, running_stack
from starlette.authentication import SimpleUser, UnauthenticatedUser

from oxylabs_web_api_mcp import sessions

KEY = "oxy_FullStackKey0123456789"
OTHER_KEY = "oxy_AnotherCallersKey9876543210"
# Sent only in headers that are refused or not read: must not come back or be logged.
SECRET = "oxy_NeverToBeEchoed0123456789"

# Refused: sent more than once, or a `Bearer` not followed by one key.
REFUSED = {
    "sent twice": [f"Bearer {KEY}", f"Bearer {KEY}"],
    "two keys": [f"Bearer {SECRET}", f"Bearer {KEY}"],
    "a key next to another scheme": [f"Basic {SECRET}", f"Bearer {KEY}"],
    "no key": ["Bearer"],
    "a key with a space in it": [f"Bearer {SECRET} more"],
    "a tab before the key": [f"Bearer\t{SECRET}"],
}
# Not read, as if absent: a proxy's own header, say.
IGNORED = {
    "another scheme": f"Basic {SECRET}",
    "a scheme and nothing else": "Negotiate",
    "a scheme that begins the same": f"Bearers {SECRET}",
    "no scheme": SECRET,
    "empty": "",
}

# ---- sessions.Callers -----------------------------------------------------------------------


def _through(*authorization: str, user=None) -> tuple[list, list]:
    """The `user` of each request that got through `Callers`, and the response it sent."""
    reached, answered = [], []

    async def app(scope, _receive, _send) -> None:
        reached.append(scope.get("user"))

    async def send(message) -> None:
        answered.append(message)

    scope = {"type": "http", "headers": [(b"Authorization", v.encode()) for v in authorization]}
    if user is not None:
        scope["user"] = user
    asyncio.run(sessions.Callers(app)(scope, None, send))
    return reached, answered


def _caller(*authorization: str) -> dict | None:
    """The caller `Callers` names, as the MCP library compares callers; None if nobody."""
    (user,), answered = _through(*authorization)
    assert answered == []
    return dict(authorization_context(user)) if user is not None else None


def test_a_key_is_the_same_caller_each_time_and_however_its_header_is_written():
    caller = _caller(f"Bearer {KEY}")
    assert caller is not None
    assert caller == _caller(f"Bearer {KEY}")
    assert caller == _caller(f"bEaReR    {KEY}  ")


def test_another_key_is_another_caller():
    assert _caller(f"Bearer {KEY}") != _caller(f"Bearer {OTHER_KEY}")
    assert _caller(f"Bearer {KEY}") != _caller(f"Bearer {KEY}x")


def test_a_request_with_no_header_is_let_through_and_nobody_is_named_as_its_caller():
    assert _caller() is None


@pytest.mark.parametrize("case", list(IGNORED))
def test_a_header_of_another_scheme_is_no_key_and_names_nobody(case):
    assert _caller(IGNORED[case]) is None


@pytest.mark.parametrize("case", list(REFUSED))
def test_a_bearer_header_that_is_not_one_key_is_refused_and_not_repeated(case):
    reached, (start, body) = _through(*REFUSED[case])
    assert reached == [] and start["status"] == 400
    assert KEY.encode() not in body["body"] and SECRET.encode() not in body["body"]
    assert b"Authorization" in body["body"]


def test_the_caller_holds_no_key_and_no_digest_that_could_be_checked_against_one():
    """A trace may carry the caller, and a plain hash could be tested against a guessed key."""
    ((user,), _) = _through(f"Bearer {KEY}")
    held = user.access_token.model_dump_json() + repr(vars(user))
    assert KEY not in held and hashlib.sha256(KEY.encode()).hexdigest() not in held
    assert user.access_token.token == ""


# What a layer in front may have set as the `user`.
IN_FRONT = {
    "an MCP user": lambda: sessions.session_owner(OTHER_KEY),
    "Starlette's unauthenticated user": UnauthenticatedUser,
    "a Starlette user": lambda: SimpleUser("someone"),
}


@pytest.mark.parametrize("kind", list(IN_FRONT))
def test_a_user_set_by_a_layer_in_front_is_never_replaced(kind):
    user = IN_FRONT[kind]()
    for authorization in ([f"Bearer {KEY}"], [], [IGNORED["another scheme"]]):
        (reached,), answered = _through(*authorization, user=user)
        assert reached is user and answered == []


@pytest.mark.parametrize("kind", list(IN_FRONT))
def test_the_header_is_checked_whoever_set_the_user(kind):
    reached, (start, _) = _through(*REFUSED["no key"], user=IN_FRONT[kind]())
    assert reached == [] and start["status"] == 400


def test_what_is_not_an_http_request_is_passed_on_as_it_is():
    """There is no HTTP response to refuse it with."""
    reached = []

    async def app(scope, _receive, _send) -> None:
        reached.append(dict(scope))

    for headers in ([(b"authorization", b"Basic x")], [(b"authorization", b"Bearer a-key")]):
        scope = {"type": "websocket", "headers": headers}
        asyncio.run(sessions.Callers(app)(dict(scope), None, None))
        assert reached.pop() == scope


# ---- the whole stack ------------------------------------------------------------------------


@pytest.fixture(scope="module")
def main(tmp_path_factory):
    with running_stack(tmp_path_factory.mktemp("main")) as stack:
        yield stack


PROTOCOL = "2025-06-18"
needs_protocol_2026 = pytest.mark.skipif(
    int(version("mcp").split(".")[0]) < 2, reason="mcp 1.x does not speak protocol 2026-07-28"
)
Headers = list[tuple[str, str]]


def _headers(key: str | None, session: dict[str, str] | None = None) -> Headers:
    """A request's headers: its session's, and `Authorization: Bearer <key>` unless None."""
    authorization = [("authorization", f"Bearer {key}")] if key is not None else []
    return [("accept", "application/json, text/event-stream"), *(session or {}).items()] + (
        authorization
    )


def _rpc(
    url: str, headers: Headers, method: str, params: dict | None = None, *, rpc_id: int | None = 1
) -> httpx.Response:
    """One JSON-RPC message, on a connection of its own. No `rpc_id`: a notification."""
    body: dict = {"jsonrpc": "2.0", "method": method}
    if rpc_id is not None:
        body["id"] = rpc_id
    if params is not None:
        body["params"] = params
    return httpx.post(url, headers=headers, json=body, timeout=30)


def _answer(response: httpx.Response) -> dict:
    """The JSON-RPC answer in a streamed response."""
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    lines = [line for line in response.text.splitlines() if line.startswith("data:")]
    (answer,) = [m for m in map(json.loads, (line[5:] for line in lines)) if "id" in m]
    return answer


def _initialize() -> dict:
    client = {"name": "Some Client", "version": "1"}
    return {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": client}


def _open(url: str, key: str | None) -> dict[str, str]:
    """`initialize` and its notification: the session's headers."""
    opened = _rpc(url, _headers(key), "initialize", _initialize())
    assert _answer(opened)["result"]["protocolVersion"] == PROTOCOL
    session = {"mcp-session-id": opened.headers["mcp-session-id"], "mcp-protocol-version": PROTOCOL}
    ready = _rpc(url, _headers(key, session), "notifications/initialized", rpc_id=None)
    assert ready.status_code == 202
    return session


def _search(query: str) -> dict:
    return {"name": "search", "arguments": {"query": query}}


SCRAPE = {"name": "scrape", "arguments": {"url": "https://example.com"}}


def _searched(url: str, key: str | None, session: dict[str, str], query: str) -> None:
    """A search in the session, which must work."""
    answer = _answer(_rpc(url, _headers(key, session), "tools/call", _search(query)))
    found = answer["result"]["structuredContent"]["results"][0]["outline"]
    assert found == [f"Web data for {query}"]


# ---- a session belongs to the caller that opened it -----------------------------------------


def test_initialize_opens_a_session_and_its_caller_carries_on_in_it(main):
    session = _open(main.url, KEY)
    listed = _answer(_rpc(main.url, _headers(KEY, session), "tools/list"))
    assert {"search", "scrape"} <= {tool["name"] for tool in listed["result"]["tools"]}

    before = len(main.api.sent)
    _searched(main.url, KEY, session, "mine")
    (sent,) = main.api.sent[before:]
    assert sent.authorization == f"Bearer {KEY}"
    # The client's name comes from `initialize`.
    assert " some-client (python " in sent.client


def test_a_real_client_gets_through_a_session_from_its_start_to_its_end(main, caplog):
    """The client only logs a refused stream or a refused end of session."""

    async def run():
        async with Client(main.url, auth=KEY) as client:
            assert "search" in [tool.name for tool in await client.list_tools()]
            return (await client.call_tool("search", {"query": "a client's"})).data

    with caplog.at_level(logging.WARNING):
        found = asyncio.run(run())
    assert found["results"][0]["outline"] == ["Web data for a client's"]
    assert main.api.sent[-1].authorization == f"Bearer {KEY}"
    assert caplog.records == []


# Every kind of message a session takes.
REQUESTS = [
    ("tools/list", None),
    ("tools/call", _search("not theirs to run")),
    ("resources/list", None),
    ("resources/read", {"uri": "oxylabs://skill/web-api"}),
    ("prompts/list", None),
    ("prompts/get", {"name": "web_research"}),
]
NOTIFICATIONS = [
    ("notifications/cancelled", {"requestId": 1}),
    ("notifications/initialized", None),
]


def _tried(url: str, key: str | None, session: dict[str, str]) -> list[tuple]:
    """(status, body) for every kind of message in `session`, its stream, and ending it."""
    headers = _headers(key, session)
    answers = [_rpc(url, headers, method, params) for method, params in REQUESTS]
    answers += [_rpc(url, headers, method, params, rpc_id=None) for method, params in NOTIFICATIONS]
    answers.append(httpx.get(url, headers=[("accept", "text/event-stream"), *headers[1:]]))
    answers.append(httpx.delete(url, headers=headers))
    return [(answer.status_code, answer.content) for answer in answers]


# (owner, other): an API key, or None for a request that brings none.
CALLERS: dict[str, tuple[str | None, str | None]] = {
    "another key": (KEY, OTHER_KEY),
    "no key, in a key's session": (KEY, None),
    "a key, in the session of a request with none": (None, KEY),
}


@pytest.mark.parametrize("case", list(CALLERS))
def test_to_anyone_else_the_session_does_not_exist(main, case):
    """Another caller is answered as for a session id nobody has, and the owner carries on."""
    owner, other = CALLERS[case]
    session = _open(main.url, owner)
    before = len(main.api.sent)

    refused = _tried(main.url, other, session)
    assert [status for status, _ in refused] == [404] * len(refused)
    nowhere = {**session, "mcp-session-id": "0123456789abcdef0123456789abcdef"}
    assert refused == _tried(main.url, other, nowhere)
    assert len(main.api.sent) == before  # nothing of theirs ran

    _searched(main.url, owner, session, "still the owner's")
    listening = [("accept", "text/event-stream"), *_headers(owner, session)[1:]]
    with httpx.stream("GET", main.url, headers=listening) as stream:
        assert stream.status_code == 200
    assert httpx.delete(main.url, headers=_headers(owner, session)).status_code == 200
    assert _rpc(main.url, _headers(owner, session), "tools/list").status_code == 404  # ended


def test_requests_that_bring_no_key_share_their_sessions_and_the_servers_key(main):
    session = _open(main.url, None)
    before = len(main.api.sent)
    _searched(main.url, None, session, "another request with no key")
    assert [sent.authorization for sent in main.api.sent[before:]] == [f"Bearer {SERVERS_OWN_KEY}"]


def test_a_proxys_own_header_passed_on_changes_nothing_for_the_request(main):
    """A proxy's own `Basic` header, passed on: the request counts as one with no header."""
    forwarded = [("authorization", IGNORED["another scheme"])]
    opened = _rpc(main.url, _headers(None) + forwarded, "initialize", _initialize())
    session = {"mcp-session-id": opened.headers["mcp-session-id"], "mcp-protocol-version": PROTOCOL}
    before = len(main.api.sent)

    searching = _rpc(main.url, _headers(None, session) + forwarded, "tools/call", _search("a"))
    assert "result" in _answer(searching)
    _searched(main.url, None, session, "the same caller, with no header")
    sent = [sent.authorization for sent in main.api.sent[before:]]
    assert sent == [f"Bearer {SERVERS_OWN_KEY}"] * 2
    assert SECRET not in main.log()

    keyed = _headers(None, _open(main.url, KEY)) + forwarded  # and it is no key's caller
    assert _rpc(main.url, keyed, "tools/call", _search("b")).status_code == 404
    assert len(main.api.sent) == before + 2


@pytest.mark.parametrize(
    "owner", [None, KEY], ids=["in a session opened with no key", "in a key's"]
)
def test_a_refused_header_is_never_served_on_the_servers_key_or_anyone_elses(main, owner):
    """It reaches neither the session nor the Web API."""
    session = _open(main.url, owner)
    before = len(main.api.sent)
    for case, values in REFUSED.items():
        headers = _headers(None, session) + [("authorization", value) for value in values]
        for refused in (
            _rpc(main.url, headers, "tools/call", _search("refused")),
            _rpc(main.url, headers[:1] + headers[3:], "initialize", _initialize()),  # outside one
            httpx.delete(main.url, headers=headers),
        ):
            assert refused.status_code == 400, case
            assert KEY not in refused.text and SECRET not in refused.text, case
    assert len(main.api.sent) == before
    assert SECRET not in main.log()
    _searched(main.url, owner, session, "still there for its owner")


def test_a_server_can_be_run_without_sessions_with_fastmcps_own_setting(tmp_path):
    """For replicas that cannot route a session to the one that holds it."""
    with running_stack(tmp_path, FASTMCP_STATELESS_HTTP="true") as sessionless:
        opened = _rpc(sessionless.url, _headers(KEY), "initialize", _initialize())
        assert "result" in _answer(opened) and "mcp-session-id" not in opened.headers
        _searched(sessionless.url, KEY, {}, "alone")


# ---- cancelling a call that is running -----------------------------------------------------


async def _until(condition, seconds: float = 10) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "it did not happen in time"
        await asyncio.sleep(0.02)


def _scraping(url: str, key: str, session: dict[str, str]) -> asyncio.Task:
    """A scrape started in the session, as request 7."""
    call = asyncio.to_thread(_rpc, url, _headers(key, session), "tools/call", SCRAPE, rpc_id=7)
    return asyncio.create_task(call)


async def _cancel(url: str, key: str, session: dict[str, str]) -> int:
    """Cancel request 7 of the session: the status the notification gets."""
    params = {"requestId": 7, "reason": "stopped by the user"}
    call = asyncio.to_thread(
        _rpc, url, _headers(key, session), "notifications/cancelled", params, rpc_id=None
    )
    return (await call).status_code


@pytest.fixture
def slow_scrapes(main):
    """The fake API; a test sets `scrape_seconds`, reset after."""
    main.api.abandoned.clear()
    yield main.api
    main.api.scrape_seconds = 0.0


def test_its_owner_cancels_a_running_scrape_and_nothing_more_is_sent_for_it(main, slow_scrapes):
    """The API's request is dropped and nothing follows it: no retry, no queueing instead."""
    api = slow_scrapes
    api.scrape_seconds = 30
    session = _open(main.url, KEY)
    before = len(api.sent)

    async def scenario():
        running = _scraping(main.url, KEY, session)
        await _until(lambda: len(api.sent) > before)  # the call is running
        noted = await _cancel(main.url, KEY, session)
        answer = _answer(await asyncio.wait_for(running, 10))
        await _until(lambda: api.abandoned)  # the server hung up on the API
        await asyncio.sleep(0.5)  # time for anything sent after the cancel to arrive
        return noted, answer

    noted, answer = asyncio.run(scenario())
    assert noted == 202
    assert "result" not in answer and "cancel" in answer["error"]["message"].lower()
    assert api.paths(before) == ["/v1/scrape"] and api.abandoned == ["/v1/scrape"]
    _searched(main.url, KEY, session, "after the cancel")


def test_nobody_else_can_cancel_it_and_a_cancel_stays_in_its_own_session(main, slow_scrapes):
    """Not in the owner's session (404), and not by the same request id in their own."""
    api = slow_scrapes
    api.scrape_seconds = 2
    session, theirs = _open(main.url, KEY), _open(main.url, OTHER_KEY)
    before = len(api.sent)

    async def scenario():
        owners, others = _scraping(main.url, KEY, session), _scraping(main.url, OTHER_KEY, theirs)
        await _until(lambda: len(api.sent) == before + 2)  # both are running
        intruding = await _cancel(main.url, OTHER_KEY, session)
        elsewhere = await _cancel(main.url, OTHER_KEY, theirs)
        answers = await asyncio.wait_for(asyncio.gather(owners, others), 10)
        return intruding, elsewhere, [_answer(answer) for answer in answers]

    intruding, elsewhere, (owners, others) = asyncio.run(scenario())
    assert intruding == 404  # as for a session that does not exist
    assert elsewhere == 202 and "cancel" in others["error"]["message"].lower()
    assert PAGE in json.dumps(owners["result"])
    assert api.paths(before) == ["/v1/scrape"] * 2 and api.abandoned == ["/v1/scrape"]


def _in_2026(tool: dict) -> tuple[Headers, dict]:
    """Headers and params of a `tools/call` in protocol 2026-07-28: no session, client named."""
    meta = {
        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
        "io.modelcontextprotocol/clientInfo": {"name": "Some Client", "version": "1"},
        "io.modelcontextprotocol/clientCapabilities": {},
    }
    protocol = {
        "mcp-protocol-version": "2026-07-28",
        "mcp-method": "tools/call",
        "mcp-name": tool["name"],
    }
    return _headers(KEY, protocol), {**tool, "_meta": meta}


@needs_protocol_2026
def test_a_2026_request_needs_no_session_and_names_its_client_itself(main):
    headers, params = _in_2026(_search("x"))
    response = _rpc(main.url, headers, "tools/call", params)
    assert response.status_code == 200 and "mcp-session-id" not in response.headers
    assert " some-client (python " in main.api.sent[-1].client
