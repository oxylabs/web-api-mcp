"""The entry point: what it asks of FastMCP."""

from __future__ import annotations

import inspect
import sys

from oxylabs_web_api_mcp import config, server, sessions
from oxylabs_web_api_mcp.app import mcp


def _main(monkeypatch, *argv: str) -> tuple[str, dict]:
    """What `main()` asks FastMCP to run, started with these arguments."""
    calls = []
    monkeypatch.setattr(mcp, "run", lambda transport, **kwargs: calls.append((transport, kwargs)))
    monkeypatch.setattr(sys, "argv", ["oxylabs-web-api-mcp", *argv])
    monkeypatch.setattr(config, "SPILL_ENABLED", False)
    server.main()
    (call,) = calls
    return call


def test_the_http_transport_starts_with_the_installed_fastmcp(monkeypatch):
    """Every option main() passes must exist in the installed FastMCP: one it lacks crashes
    the server at startup, which no tool test would notice."""
    transport, kwargs = _main(monkeypatch, "--transport", "http")
    assert transport == "http" and kwargs["host_origin_protection"] is True
    inspect.signature(mcp.run_http_async).bind(**kwargs)  # a TypeError names any unknown option


def test_over_http_callers_are_named_and_sessions_are_left_on(monkeypatch):
    """A cancel reaches a running call through its session, and progress is streamed."""
    _, kwargs = _main(monkeypatch, "--transport", "http")
    assert [middleware.cls for middleware in kwargs["middleware"]] == [sessions.Callers]
    assert "stateless_http" not in kwargs and "json_response" not in kwargs


def test_stdio_is_run_as_before(monkeypatch):
    assert _main(monkeypatch) == ("stdio", {"show_banner": False})
