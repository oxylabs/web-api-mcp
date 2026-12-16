"""Names the caller of each HTTP request that brings an API key, so the MCP library holds a
session to that key (404 for anyone else). Not authentication: a `user` set in front stays."""

from __future__ import annotations

import hmac
import secrets

from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser
from mcp.server.auth.provider import AccessToken
from starlette.responses import PlainTextResponse

from .credentials import MalformedAuthorization, bearer_credential

# Per process, as the sessions are.
_DIGEST_KEY = secrets.token_bytes(32)

_REFUSAL = (
    "The Authorization header must be sent once, and a Bearer one as `Bearer <key>` with no "
    "spaces in the key.\n"
)


def session_owner(key: str) -> AuthenticatedUser:
    """The caller that sent `key`: a keyed digest, never the key. The key is not checked."""
    subject = hmac.new(_DIGEST_KEY, key.encode(), "sha256").hexdigest()
    identity = AccessToken(
        token="", client_id="", scopes=[], subject=subject, claims={"iss": "api-key"}
    )
    return AuthenticatedUser(identity)


class Callers:
    """ASGI middleware: sets the caller of a request that brings a key as its `user`."""

    def __init__(self, app) -> None:
        self._app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            values = [
                value.decode("latin-1")
                for name, value in scope.get("headers", [])
                if name.lower() == b"authorization"
            ]
            try:
                key = bearer_credential(values)
            except MalformedAuthorization:
                await PlainTextResponse(_REFUSAL, status_code=400)(scope, receive, send)
                return
            if key is not None and "user" not in scope:
                scope["user"] = session_owner(key)
        await self._app(scope, receive, send)
