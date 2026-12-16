"""The API key a request brings in its `Authorization` header, read in one place."""

from __future__ import annotations

import re
from collections.abc import Sequence

_BEARER = re.compile(r"bearer(?=\s|$)", re.IGNORECASE)
_WHITESPACE = re.compile(r"\s")


class MalformedAuthorization(ValueError):
    """The header is sent more than once, or is a Bearer one that is not `Bearer <key>`."""


def bearer_credential(authorization: Sequence[str]) -> str | None:
    """The Bearer key in the `Authorization` header values, or None."""
    if not authorization:
        return None
    if len(authorization) > 1:
        raise MalformedAuthorization("more than one Authorization header")

    scheme = _BEARER.match(authorization[0])
    if not scheme:
        return None  # another scheme, such as a proxy's own: not ours to read
    rest = authorization[0][scheme.end() :]
    key = rest.strip()
    if not rest.startswith(" ") or not key or _WHITESPACE.search(key):
        raise MalformedAuthorization("not a Bearer key")
    return key
