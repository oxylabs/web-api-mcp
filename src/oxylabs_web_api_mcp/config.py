"""Settings, read once at import from the environment and a project `.env`."""

from __future__ import annotations

import logging
import os
import re
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _package_version
from pathlib import Path

# A project file must not choose where credentials are sent or results are written.
_ENV_FILE_SETTINGS = frozenset(
    {
        "OXYLABS_WEB_API_KEY",
        "OXYLABS_MAX_INLINE_TOKENS",
        "OXYLABS_SPILL",
        "OXYLABS_RETRIES",
        "OXYLABS_RATE_LIMIT",
    }
)
# A file could set these once, so one found there is reported.
_ENV_ONLY_SETTINGS = ("OXYLABS_BASE_URL", "OXYLABS_SPILL_DIR")
_DEFAULT_BASE_URL = "https://webapi.oxylabs.io"


def _load_env_file() -> None:
    """Fill missing or blank settings from the selected file or the working directory's `.env`."""
    path = Path(os.environ.get("OXYLABS_ENV_FILE", ".env"))
    try:
        text = path.read_text()
    except OSError:
        return
    ignored = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, value = line.removeprefix("export ").partition("=")
        name = name.strip()
        # An empty value counts as unset: an MCP config that interpolates ${OXYLABS_WEB_API_KEY}
        # passes an empty string when the variable is missing, and that must not shadow the file.
        if not sep or os.environ.get(name, "").strip():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if name in _ENV_FILE_SETTINGS:
            os.environ[name] = value
        elif name == "OXYLABS_BASE_URL" and value.rstrip("/") == _DEFAULT_BASE_URL:
            pass  # `.env.example` used to set the default, which changes nothing.
        elif name in _ENV_ONLY_SETTINGS and value:
            ignored.append(name)
    if ignored:
        logging.getLogger("oxylabs_web_api_mcp").warning(
            "Ignoring %s in %s: a file cannot set where the key is sent or results are written. "
            "Use the process environment.",
            ", ".join(dict.fromkeys(ignored)),
            path,
        )


def _parse_rate_limit(spec: str) -> tuple[int, float] | None:
    """Parse `OXYLABS_RATE_LIMIT`, e.g. "100/1h" — a count and a window in seconds."""
    spec = spec.strip()
    if not spec:
        return None
    match = re.fullmatch(r"(\d+)/(\d+)([smh])", spec)
    if not match:
        raise ValueError(f"OXYLABS_RATE_LIMIT must look like '100/1h' or '50/30m', got {spec!r}")
    count, size, unit = int(match[1]), int(match[2]), match[3]
    return count, size * {"s": 1, "m": 60, "h": 3600}[unit]


_load_env_file()

# A blank value counts as unset here too: the file no longer fills it.
BASE_URL = (os.environ.get("OXYLABS_BASE_URL", "").strip() or _DEFAULT_BASE_URL).rstrip("/")
# A synchronous scrape can take minutes to answer; making the connection should not.
HTTP_TIMEOUT = 200
CONNECT_TIMEOUT = 15
POLL_SECONDS = 5
# How often a long call tells the client it is still working, so a client that resets its
# request timeout on progress keeps waiting.
HEARTBEAT_SECONDS = 10

# Token budget, not chars: major clients reject a tool result over 25k tokens.
MAX_INLINE_TOKENS = int(os.environ.get("OXYLABS_MAX_INLINE_TOKENS", "10000"))
READ_CHUNK_CHARS = 40000
PREVIEW_CHARS = 2000
# Room a reply keeps for what is added after its content is fitted: the parser's label and
# note, and the empty-page hint.
REPLY_RESERVE_TOKENS = 300

RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
QUEUE_RETRY_STATUS = frozenset({429, 503})
TIMEOUT_TITLES = frozenset({"REQUEST_FAILED_SCRAPE_TIMEOUT"})
PERMANENT_FAULTS = frozenset(
    {
        "REQUEST_FAILED_BROWSER_INSTRUCTIONS",
        "REQUEST_FAILED_RESPONSE_TOO_BIG",
        "PARSE_NOT_SUPPORTED",
        "PARSE_FAILED_PRODUCT_NOT_FOUND",
        "PARSE_FAILED_INVALID_PARSING_INSTRUCTIONS",
        "PARSE_FAILED_PRESET_NOT_FOUND",
    }
)
PERMANENT_FAULT_PREFIXES = ("DOWNLOAD_FAILED_",)
RETRIES = int(os.environ.get("OXYLABS_RETRIES", "2"))
RETRY_BASE_DELAY = 1.0
# A rate limit takes longer to clear than a hiccup: its backoff starts this many times
# higher. A `Retry-After` up to the cap is waited out; a longer one is reported instead.
RATE_LIMIT_BACKOFF_FACTOR = 2
MAX_RETRY_AFTER_SECONDS = 30

BATCH_LIMIT = 50
BATCH_INPUT_PARAMS = ("url", "query")
MAX_PARALLEL_SYNC_SCRAPES = 5
MAX_WAIT_FOR_QUEUED_SECONDS = 30
CHECK_REQUESTS_LIMIT = 50
CHECK_REQUESTS_PULL_LIMIT = 10

MAX_SCREENSHOTS_PER_REPLY = 5
# Model APIs refuse bigger images (8000 px a side; 5 MB of base64 on Amazon Bedrock), so a
# screenshot over either limit is not sent as an image.
MAX_SCREENSHOT_SIDE_PX = 8000
MAX_SCREENSHOT_BYTES = 3_750_000

RATE_LIMIT = _parse_rate_limit(os.environ.get("OXYLABS_RATE_LIMIT", ""))

THIN_CONTENT_CHARS = 500
JS_REQUIRED_RE = re.compile(
    r"(enable|turn on|requires?|needs?)\s+(?:\w+\s+){0,3}javascript|javascript\s+is\s+"
    r"(?:required|disabled|turned off)|<noscript",
    re.IGNORECASE,
)
SPILL_TTL_SECONDS = 6 * 3600

# Spilling to disk only helps when the agent shares the filesystem (stdio); main() flips it.
SPILL_ENABLED = False

OUTPUT_PARAM = "output"
JSON_PARAM = "json"

# `GET /v1/scrapers?group_by=json_output_support` sorts every endpoint path into one of these.
JSON_NOT_SUPPORTED = "json_not_supported"
JSON_SUPPORTED = "json_supported"  # dedicated parser, and the AI parser with a prompt or schema
JSON_GROUPS_TTL_SECONDS = 3600
# Bounds on what is cached per API key, so a shared server does not grow with every key.
MAX_CACHED_KEYS = 256
MAX_CACHED_SCHEMAS = 2048

# Endpoint names come from `GET /v1/scrapers` as slash-separated source paths
# (`scrape/amazon/search`). Each segment is validated on its own, so a caller
# cannot walk the path with `..`, a scheme, or a query string.
ENDPOINT_SEGMENT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")

try:
    VERSION = _package_version("oxylabs-web-api-mcp")
except PackageNotFoundError:  # running from a checkout that was never installed
    VERSION = "0.0.0+local"
