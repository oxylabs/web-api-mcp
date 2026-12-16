"""The real server process in front of a fake Web API that keeps what it is sent."""

from __future__ import annotations

import asyncio
import contextlib
import os
import pathlib
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

SRC = pathlib.Path(__file__).resolve().parent.parent / "src"
SERVERS_OWN_KEY = "the-servers-own-key-0123456789"
PAGE = "# A page that takes a while to scrape"


@dataclass
class Sent:
    """One request the fake API was sent."""

    path: str
    authorization: str | None
    client: str | None  # its `x-oxylabs-sdk`


class Api:
    """A fake Web API: a search echoes its query, a scrape takes `scrape_seconds`, the rest is a
    404. `abandoned` has the path of each request whose caller hung up."""

    def __init__(self) -> None:
        self.sent: list[Sent] = []
        self.abandoned: list[str] = []
        self.scrape_seconds = 0.0

    async def answer(self, request: Request) -> Response:
        path, headers = request.url.path, request.headers
        self.sent.append(Sent(path, headers.get("authorization"), headers.get("x-oxylabs-sdk")))
        if path == "/v1/search":
            query = (await request.json())["query"]
            results = [{"title": "Oxylabs", "url": "https://oxylabs.io"}]
            results[0]["outline"] = [f"Web data for {query}"]
        elif path == "/v1/scrape":
            deadline = time.monotonic() + self.scrape_seconds
            while time.monotonic() < deadline:
                if await request.is_disconnected():
                    self.abandoned.append(path)
                    return Response(status_code=499)
                await asyncio.sleep(0.02)
            results = [{"markdown": PAGE}]
        else:
            return JSONResponse({"detail": "Not found."}, status_code=404)
        return JSONResponse({"results": results, "metadata": {"request_id": "7500000000000000001"}})

    def paths(self, start: int = 0) -> list[str]:
        return [sent.path for sent in self.sent[start:]]


@dataclass
class Stack:
    url: str  # the server's MCP endpoint
    api: Api
    log_path: pathlib.Path

    def log(self) -> str:
        return self.log_path.read_text(errors="replace")


def _socket() -> socket.socket:
    """A socket on a free loopback port."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    return sock


@contextlib.contextmanager
def _serving(api: Api) -> Iterator[str]:
    """Run the fake API under uvicorn, in a thread, and yield its URL."""
    sock = _socket()
    app = Starlette(routes=[Route("/{path:path}", api.answer, methods=["GET", "POST"])])
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            if not thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("the fake API did not start")
            time.sleep(0.02)
        yield f"http://127.0.0.1:{sock.getsockname()[1]}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()


@contextlib.contextmanager
def running_stack(tmp_path: pathlib.Path, **settings: str) -> Iterator[Stack]:
    """The fake API and, pointed at it, the real server on HTTP. `settings`: more environment."""
    api = Api()
    with _serving(api) as api_url:
        with _socket() as free:
            port = free.getsockname()[1]
        environment = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith(("MCP_", "OXYLABS_", "FASTMCP_"))
        }
        environment.update(
            PYTHONPATH=str(SRC),
            MCP_TRANSPORT="http",
            PORT=str(port),
            MCP_ALLOWED_HOSTS="127.0.0.1:*",
            OXYLABS_BASE_URL=api_url,
            OXYLABS_RETRIES="0",
            OXYLABS_WEB_API_KEY=SERVERS_OWN_KEY,
            FASTMCP_LOG_LEVEL="DEBUG",
            **settings,
        )
        stack = Stack(f"http://127.0.0.1:{port}/mcp", api, tmp_path / "server.log")
        with stack.log_path.open("wb") as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "oxylabs_web_api_mcp.server"],
                env=environment,
                cwd=tmp_path,  # no `.env` here to read
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        try:
            deadline = time.monotonic() + 20
            while True:
                try:
                    httpx.get(stack.url, timeout=1)  # any answer: it is listening
                    break
                except httpx.HTTPError:
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError(f"the server did not start:\n{stack.log()}") from None
                    time.sleep(0.1)
            yield stack
        finally:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
