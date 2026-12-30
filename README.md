# Oxylabs Web API — MCP Server
[![Web API](https://raw.githubusercontent.com/oxylabs/product-integrations/refs/heads/master/banners/153-web-api-mcp.png)](https://oxylabs.io/products/web-api?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&utm_campaign=banner&groupid=877)

<p align="left">
  <a href="https://oxylabs.io/?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&utm_campaign=banner&groupid=877"><img src="https://img.shields.io/badge/%F0%9F%9A%80_Get_Started-FF6B35?style=for-the-badge" alt="Get started"></a>
  <a href="https://developers.oxylabs.io/products/web-api?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&utm_campaign=banner&groupid=877"><img src="https://img.shields.io/badge/%F0%9F%93%9A_Documentation-4A90E2?style=for-the-badge" alt="Documentation"></a>
  <a href="https://dashboard.oxylabs.io/?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&utm_campaign=banner&groupid=877"><img src="https://img.shields.io/badge/%F0%9F%93%8A_Dashboard-2EA44F?style=for-the-badge" alt="Dashboard"></a>
  <a href="https://discord.gg/Pds3gBmKMH"><img src="https://img.shields.io/badge/%F0%9F%92%AC_Discord-5865F2?style=for-the-badge" alt="Discord"></a>
  <a href="https://www.youtube.com/@oxylabs"><img src="https://img.shields.io/badge/%E2%96%B6%EF%B8%8F_YouTube-FF0000?style=for-the-badge" alt="YouTube"></a>
</p>

[![Listed in Awesome MCP Servers](https://sagargupta.online/awesome-mcp-servers/badge.svg)](https://github.com/Sagargupta16/awesome-mcp-servers)

<!-- mcp-name: io.oxylabs/web-api-mcp -->

This repository is a developer-focused, technical reference covering the official [Model Context Protocol](https://modelcontextprotocol.io) server for the Oxylabs Web API. It gives any MCP-capable agent live web access – search, scrape pages as Markdown or JSON, and call dedicated scrapers – through one MCP connection.

| | Remote MCP | Self-hosted MCP |
|---|---|---|
| **Runs on** | Oxylabs infrastructure | Your machine or infrastructure |
| **Setup** | Add the server URL and your API key to your client | Install the server (Python 3.10+ and `uv`), then configure your client |
| **Updates and maintenance** | Managed by Oxylabs | Managed by you |
| **Best for** | The quickest way to give a compatible agent access to Web API | Full control over the environment, or clients that can't connect to remote servers with a custom header |

The tools and their behavior are the same on both options, and the sections on self-hosting cover everything you need to run the server yourself.

| Tool | What it does |
|---|---|
| `search` | Search the live web, returns ranked organic results (title, outline snippets, URL) |
| `search_companies` | Search companies by name or free-text description, returns company profiles best match first (industry, size, headquarters, funding, revenue, web traffic) |
| `scrape` | Read a URL, or a list of URLs, as **Markdown** by default, including JS-heavy and complex pages. Ask for a screenshot, or pass `json_prompt` / `json_schema` to pull named fields off the page as JSON |
| `list_scrapers` | List the scrape endpoints the API implements, grouped by parser support, or describe one's parameters |
| `run_scraper` | Run a dedicated scrape endpoint with its own parameters, as content or as structured JSON; a list of `url`s or `query`s runs them all |
| `check_requests` | Collect requests the API is running in the background, waiting for them to finish |
| `read_result` | Read a page, or a `search_companies` list, too long for one reply in parts, by its request id |

All seven are annotated `readOnlyHint` — nothing here writes anything, so clients can run
them without prompting.

- [What is the Web API MCP server?](#what-is-the-web-api-mcp-server)
- [Requirements](#requirements)
- [Connect to the Remote MCP server](#connect-to-the-remote-mcp-server)
- [Self-hosting](#self-hosting)
- [Structured data](#structured-data)
- [Large pages](#large-pages)
- [Development](#development)
- [Practical use cases](#practical-use-cases)
- [Why choose Oxylabs?](#why-choose-oxylabs)
- [FAQ](#faq)
- [Learn More](#learn-more)
- [Contact Us](#contact-us)

## What is the Web API MCP server?

The Model Context Protocol is an open standard for connecting AI assistants to external tools. This
server speaks it on behalf of the [Oxylabs Web API](https://developers.oxylabs.io/products/web-api?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877), so any MCP-capable agent gets live web
access — search the web, read pages as Markdown or JSON, and call dedicated scrapers — through one
connection and one API key.

You can use it two ways. **Remote**: point your client at the server Oxylabs hosts, with nothing to
install or update. **Self-hosted**: run it yourself for full control of the environment, or for
clients that cannot send a custom header to a remote server. The tools behave identically either way.

Every tool is annotated `readOnlyHint`, so most clients will run them without stopping to ask for
approval on each call.

## Requirements

- **An Oxylabs Web API key** — in the [Oxylabs dashboard](https://dashboard.oxylabs.io/?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877), create a **Web API** instance, open it, and copy the API key shown at the top of the instance page.
- **For Remote MCP** – an MCP client that supports remote (HTTP) MCP servers with custom headers, such as Claude Code, Codex, or Cursor.
- **For self-hosting** – Python 3.10+ (built on [FastMCP](https://gofastmcp.com), installed with the package) and [`uv`](https://docs.astral.sh/uv/getting-started/installation/).

## Connect to the Remote MCP server

The server is hosted and maintained by Oxylabs. There is nothing to install or update.

```
https://mcp.oxylabs.io/web-api-mcp
```

The server authenticates each request with your Web API key, sent as an `Authorization: Bearer <key>` header. Set the key as an environment variable in the terminal where you run your client:

```bash
export OXYLABS_WEB_API_KEY="your_api_key_here"
```

Claude Code:

```bash
claude mcp add --transport http --scope user oxylabs-web-api \
  https://mcp.oxylabs.io/web-api-mcp \
  --header "Authorization: Bearer ${OXYLABS_WEB_API_KEY}"
```

Codex — the CLI, the IDE extension and the desktop app share one configuration, so set it up once. The plugin from [web-api-skills](https://github.com/oxylabs/web-api-skills) installs this server together with the Oxylabs skills:

```bash
codex plugin marketplace add oxylabs/web-api-skills
codex plugin add oxylabs-web-api@oxylabs-web-api
```

Or add the server alone:

```bash
codex mcp add oxylabs-web-api \
  --url https://mcp.oxylabs.io/web-api-mcp \
  --bearer-token-env-var OXYLABS_WEB_API_KEY
```

The desktop app defers MCP tools until the model asks for them, and some models never do. If you added the server alone, list its tools up front by adding `omit_tools_from` to its entry in `~/.codex/config.toml` (the plugin already sets it):

```toml
[mcp_servers.oxylabs-web-api]
url = "https://mcp.oxylabs.io/web-api-mcp"
bearer_token_env_var = "OXYLABS_WEB_API_KEY"
omit_tools_from = ["deferred"]
```

Codex reads `OXYLABS_WEB_API_KEY` when it starts and sends it as the bearer token. If the variable isn't set, Codex leaves the server out without an error, and the Oxylabs tools are simply missing. On macOS, the desktop app opened from the Dock or Spotlight doesn't see variables exported in your shell profile. Make the key visible to apps with `launchctl setenv OXYLABS_WEB_API_KEY "your_api_key_here"`, then quit Codex fully (⌘Q) and reopen it. The setting lasts until you log out.

Cursor — one click, then make the key visible to Cursor (below):

[![Add to Cursor](https://cursor.com/deeplink/mcp-install-dark.svg)](https://cursor.com/en/install-mcp?name=oxylabs-web-api&config=eyJ1cmwiOiJodHRwczovL21jcC5veHlsYWJzLmlvL3dlYi1hcGktbWNwIiwiaGVhZGVycyI6eyJBdXRob3JpemF0aW9uIjoiQmVhcmVyICR7ZW52Ok9YWUxBQlNfV0VCX0FQSV9LRVl9In19)

Cursor reads `${env:OXYLABS_WEB_API_KEY}` from its own environment. On macOS, Cursor opened from the Dock or Spotlight does not see variables exported in your shell profile, so either start it from a terminal where the key is exported, or replace `${env:OXYLABS_WEB_API_KEY}` with the key itself in **Cursor Settings → Tools & MCP** (or in `~/.cursor/mcp.json`). If Cursor can't see the variable, it sends an empty key: the server still connects and lists its tools, but every call fails with an error saying the Web API key is missing.

Cursor (manual, `~/.cursor/mcp.json`) and other clients supporting custom headers:

```json
{
  "mcpServers": {
    "oxylabs-web-api": {
      "url": "https://mcp.oxylabs.io/web-api-mcp",
      "headers": {
        "Authorization": "Bearer ${env:OXYLABS_WEB_API_KEY}"
      }
    }
  }
}
```

Grok Build — keep the single quotes, so the config file stores `${OXYLABS_WEB_API_KEY}` and Grok reads the key from its environment when it starts:

```bash
grok mcp add oxylabs-web-api --transport http \
  https://mcp.oxylabs.io/web-api-mcp \
  --header 'Authorization: Bearer ${OXYLABS_WEB_API_KEY}'
```

Or add the server to `~/.grok/config.toml` yourself:

```toml
[mcp_servers.oxylabs-web-api]
url = "https://mcp.oxylabs.io/web-api-mcp"
bearer_token_env_var = "OXYLABS_WEB_API_KEY"
```

Check it with `grok mcp list-tools oxylabs-web-api`, or with `/mcps` in a session. The tools are listed even when the key is wrong or missing, because the key is only checked when a tool runs. Grok also loads the servers you've added to Claude Code and Cursor, but it doesn't expand Cursor's `${env:OXYLABS_WEB_API_KEY}`, so a server it imports from `~/.cursor/mcp.json` sends no valid key. Adding the server to Grok under the same name, as above, replaces the imported one.

Dify — the quickest way is the [Oxylabs Web API plugin](https://marketplace.dify.ai/plugin/oxylabs/oxylabs_web_api) from the Dify Marketplace: install it, paste your Web API key, and its Web Search and Scrape Page tools are ready for agents and workflows. To use this server's full tool set instead (Dify Cloud or self-hosted, 1.9.0 and later), add it once per workspace in **Integrations → Tools → MCP → Add MCP Server (HTTP)**:

- **Server URL:** `https://mcp.oxylabs.io/web-api-mcp`
- **Name & Icon:** for example `Oxylabs Web API`
- **Server Identifier:** for example `oxylabs-web-api`. Apps refer to the server by this identifier, so don't change it later.
- **Headers:** add a header named `Authorization` with the value `Bearer your_api_key_here`. Dify stores the value encrypted and shows it masked afterwards.
- **Authentication:** leave as is. The header is enough, and no OAuth sign-in follows.

Click **Add & Authorize**. The tools appear under the server, and you can use them in Agent apps (add them under **Tools**) and in Workflow and Chatflow apps (as Tool nodes, or inside an Agent node). The default timeouts (30 s to connect, 300 s to read) are long enough for pages that need rendering. A wrong or missing key doesn't stop Dify from listing the tools: each call returns a text output saying the key is missing or that authentication failed, while the tool still shows as succeeded, so check the tool's output when results are empty.

IBM watsonx Orchestrate — first store the key in a connection, then import the server as a remote MCP server:

1. **Connection:** in **Connections → Add connection**, give it an ID such as `oxylabs_web_api` and a display name such as `Oxylabs Web API`. Set up both the draft and the live environment the same way: **Authentication type** `Bearer Token`, **Server URL** left empty, **Credential type** `Team credentials` (one key shared by everyone in the instance) or `Member credentials` (each user enters their own), and your Web API key as the bearer token. Paste the key alone, without `Bearer `.
2. **Server:** in **Active inventory → Tools → Add tool → MCP server → Add MCP server → Remote MCP server**, enter a name such as `oxylabs_web_api`, the URL `https://mcp.oxylabs.io/web-api-mcp`, transport **Streamable HTTP**, and the connection from step 1. Connect, and the tools are added to the instance as `oxylabs_web_api:search`, `oxylabs_web_api:scrape`, and so on.
3. **Agent:** open an agent (or create one in **Active inventory → Agents → Create agent → Create from scratch**), and on its **Tools** tab choose **Add tool → Local instance** and select the Oxylabs tools.

Ask the agent in its preview chat to search for something or read a page. In debug mode, **Show Reasoning** under an answer shows which tool ran, with its input and output. Orchestrate doesn't refresh imported tools by itself, so import the server again when its tool list changes.

Amazon Bedrock AgentCore Gateway — add the server as an MCP server target, and every agent that uses the gateway gets the tools as `oxylabs___search`, `oxylabs___scrape`, and so on (the target name plus three underscores). AgentCore keeps your key and sends it to the server on each call:

1. **Key:** in the AgentCore console, **Tools → Outbound Auth → Add Outbound Auth → API key**. Keep **API key only** and paste your Web API key.
2. **Gateway:** **Resources → Gateways → Create Gateway**. In **Configure Inbound Identity**, choose how your agents sign in (**Quick create configurations with Cognito** sets one up for you).
3. **Target:** in **Add targets**, choose **MCP target** and target type **MCP server**, MCP endpoint `https://mcp.oxylabs.io/web-api-mcp`, and under **Outbound Auth configurations** choose **API key** with the key from step 1. Then expand **Additional configurations - optional** and set **Header**, parameter name `Authorization` and prefix `Bearer` — the section is marked optional, but without it the target sends no key.

When the target shows **Ready** on the gateway's **Configuration** tab, the tools are synced; choose **Sync** there when the server's tools change. [oxylabs/web-api-agentcore](https://github.com/oxylabs/web-api-agentcore) has the same setup as AWS CLI scripts, the IAM policies, and a Strands Agents example that calls the tools through the gateway.

Clients that only support OAuth sign-in for remote servers, such as custom connectors in the claude.ai web interface, can't send custom headers and can't connect to the Remote MCP server — use the self-hosted server with those clients instead.

## Self-hosting

Run the server yourself when you want full control over where it runs and how it is configured. You install, host, and update it. The Remote MCP server and a self-hosted server use the same server name (`oxylabs-web-api`) in the examples, so if you switch from one to the other, remove the existing server from your client first.

### Install

```bash
uv tool install git+https://github.com/oxylabs/web-api-mcp
```

That puts `oxylabs-web-api-mcp` on your `PATH` in its own environment. `pipx install git+https://github.com/oxylabs/web-api-mcp` does the same. Installing into a system Python usually fails — most are marked externally managed and refuse. To work on the server itself:

```bash
git clone https://github.com/oxylabs/web-api-mcp.git
cd web-api-mcp
pip install -e .
```

`server.json` is the [MCP registry](https://github.com/modelcontextprotocol/registry) manifest: it lists the PyPI package `oxylabs-web-api-mcp` and the Remote MCP server. A version tag publishes the package to PyPI and then `server.json` to the registry as `io.oxylabs/web-api-mcp`. The publish workflow refuses a release whose `server.json` versions differ from `pyproject.toml`, so bump them together. Keep the `mcp-name:` comment at the top of this README: the registry looks for it in the package description on PyPI, and the HTML comment keeps it off the rendered page.

### Run it locally (stdio)

Point your client at the installed `oxylabs-web-api-mcp` command. Keep your API key in an environment variable or a `.env` file rather than writing it into a client config.

Claude Code:

```bash
claude mcp add oxylabs-web-api \
  --env OXYLABS_WEB_API_KEY='${OXYLABS_WEB_API_KEY}' \
  -- oxylabs-web-api-mcp
```

Claude Desktop — create a `.env` file containing `OXYLABS_WEB_API_KEY=your_api_key_here`, keep it outside any shared or version-controlled folder, and point the server at it:

```json
{
  "mcpServers": {
    "oxylabs-web-api": {
      "command": "oxylabs-web-api-mcp",
      "env": { "OXYLABS_ENV_FILE": "/absolute/path/to/.env" }
    }
  }
}
```

Cursor:

```json
{
  "mcpServers": {
    "oxylabs-web-api": {
      "command": "oxylabs-web-api-mcp",
      "env": { "OXYLABS_WEB_API_KEY": "${env:OXYLABS_WEB_API_KEY}" }
    }
  }
}
```

For other clients that read a JSON config, use the same `command` entry and your client's
own way of passing environment variables.

### Run it as a shared server (HTTP)

The HTTP transport is for running one shared server for a team or for agents that
can't spawn local processes.

```bash
export OXYLABS_WEB_API_KEY=your_api_key_here
export MCP_ALLOWED_HOSTS='mcp.internal.example.com,localhost:*'
oxylabs-web-api-mcp --transport http --host 0.0.0.0 --port 8080
```

The endpoint is then `http://<host>:8080/mcp`.

#### Docker

```bash
export OXYLABS_WEB_API_KEY=your_api_key_here
docker build -t oxylabs-web-api-mcp .
docker run --rm -p 8080:8080 \
  -e OXYLABS_WEB_API_KEY \
  -e MCP_ALLOWED_HOSTS='localhost:*,mcp.internal.example.com' \
  oxylabs-web-api-mcp
```

Passing `-e OXYLABS_WEB_API_KEY` with no value makes Docker take the variable from your shell.

> **`MCP_ALLOWED_HOSTS` is not optional.** The HTTP transport turns on DNS-rebinding
> protection, so a server that doesn't declare its own hostname rejects every request
> with a `Host` header it doesn't recognise (`421 Misdirected Request`). List the
> hostname clients actually connect to. `host:*` matches any port on that host.

#### Sessions

A client on a protocol version before `2026-07-28` opens a session with `initialize`. The session belongs to the caller that opened it: to anyone else it is an unknown session (`404`), whether they call a tool in it, listen on it, cancel in it or end it.

- **The caller is the API key.** Send the same key on every request of a session; to change keys, open a new one. Requests with no key (no `Authorization` header, or one of another scheme, such as a proxy's `Basic`) are served on `OXYLABS_WEB_API_KEY` and share their sessions with each other.
- **The key is not checked here**, only compared, by a digest keyed with a per-process secret. Whether it is valid is the Web API's to say.
- **A repeated `Authorization` header, or a `Bearer` one that is not `Bearer <key>`, is refused** with a `400`, never served on `OXYLABS_WEB_API_KEY` instead.
- **Sessions live in the process that opened them.** Behind a load balancer, route on `Mcp-Session-Id`. If you cannot, FastMCP's `FASTMCP_STATELESS_HTTP=true` turns sessions off; clients before `2026-07-28` then cannot cancel a running call.

### Configuration

These variables apply to a server you run yourself. The Remote MCP server's settings are managed by Oxylabs.

| Variable | Default | Purpose |
|---|---|---|
| `OXYLABS_WEB_API_KEY` | *(required on stdio)* | Web API key, sent as `Authorization: Bearer <key>`. Over HTTP a per-request `Authorization: Bearer` header takes precedence |
| `OXYLABS_BASE_URL` | `https://webapi.oxylabs.io` | Override the API base URL for a trusted proxy. Process environment only |
| `OXYLABS_RETRIES` | `2` | Retries on transient errors |
| `OXYLABS_RATE_LIMIT` | *(off)* | Cap what each API key spends through this server, e.g. `100/1h`, `50/30m`. Each item of a batch counts as one scrape |
| `OXYLABS_MAX_INLINE_TOKENS` | `10000` | Token budget for one reply; content beyond it is offloaded (stdio) or truncated (HTTP); company lists are shrunk and trimmed |
| `OXYLABS_SPILL_DIR` | a per-user directory in the system temp dir | Where offloaded pages, company lists and screenshots are written (stdio only). Must be a directory you own. Process environment only |
| `OXYLABS_SPILL` | `1` | Set to `0` to keep everything inline even on stdio |
| `MCP_TRANSPORT` | `stdio` | `stdio` or `http` |
| `HOST` / `PORT` | `127.0.0.1` / `8080` | HTTP transport bind address |
| `MCP_ALLOWED_HOSTS` | `localhost:*,127.0.0.1:*` | Comma-separated `Host` allowlist (HTTP only) |
| `MCP_ALLOWED_ORIGINS` | *(empty)* | Comma-separated `Origin` allowlist (browser clients) |

For local use, copy `.env.example` to `.env`. At startup, both transports read `.env` from the working directory unless you set `OXYLABS_ENV_FILE` to another path. The file can fill missing or blank values for `OXYLABS_WEB_API_KEY`, `OXYLABS_MAX_INLINE_TOKENS`, `OXYLABS_SPILL`, `OXYLABS_RETRIES` and `OXYLABS_RATE_LIMIT`.

If you use a proxy or a custom spill directory, move `OXYLABS_BASE_URL` and `OXYLABS_SPILL_DIR` to the process environment. The server ignores them in either file and logs a warning that names them. Use only trusted files with launchers such as `docker --env-file`, which set the process environment directly.

The key is read at request time and is never written to disk or logged.

## The skill ships with the server

Connecting the server is the whole install. The agent skill is bundled in the package and served as an MCP resource and a prompt, so a client that never adds the [web-api-skills](https://github.com/oxylabs/web-api-skills) repo still gets the judgment for using these tools well — search to find and scrape to read, when JavaScript rendering earns its cost, what to do with an empty page, how to cite.

| | |
|---|---|
| `oxylabs://skill/web-api` | The skill itself, as Markdown |
| prompt `web_research` | Takes a `question`, hands the agent the task plus the skill |

The skill is edited here, in `src/oxylabs_web_api_mcp/skills/oxylabs-web-api/` (`SKILL.md` and its helper script), next to the tools it describes, so a change to a tool and to the skill go in one PR. web-api-skills publishes a copy of that folder as a plugin: when `main` changes it, the `Sync skill` workflow opens a PR there (`scripts/sync-skill.sh`) that merges itself once its checks pass. Never edit the copy in web-api-skills; the next sync overwrites it.

## Fitting the client's context

Oversized content is measured in **tokens, not characters**: 40 000 characters of English is about 10 000 tokens, but 40 000 characters of Chinese is about 40 000, and Claude Code, Claude Desktop and Cursor all reject a tool result over 25 000. The estimate is script-aware for that reason. The budget is `OXYLABS_MAX_INLINE_TOKENS` (default 10 000), and a client that knows its own limit can override it per request with an `X-MCP-Max-Tokens` header — `0` opts out entirely. The budget covers the whole reply: every page of a result, every format it came in and parsed JSON all count, so a three-page search result fits as surely as a single page.

## Sync first, queued only on a timeout

Every scrape goes to the synchronous endpoint first. If it times out — the API's own timeout, a gateway's 504, or no answer within 200 s — the same request is sent to the corresponding asynchronous endpoint (`/v1/async/...`) and the agent gets a request id to collect; it is not resent to the synchronous endpoint, where it would wait as long again. While a synchronous call runs, the server sends a progress notification every 10 s, so a client that resets its request timeout on progress keeps waiting. `async/...` endpoints passed to `run_scraper` are always queued.

```json
{ "state": "pending", "request_id": "7504857924934611969", "note": "The synchronous call timed out (…), so the same request was queued instead. Collect it with check_requests(['7504857924934611969']) …" }
```

`check_requests` waits for the request to finish (up to 30 s), reporting progress meanwhile, so the agent makes one call instead of polling in a loop it has no way to pace. The API holds the result, so nothing about a request lives in this process: restarts and extra replicas do not lose it.

### Many pages in one call

`scrape` takes a list of URLs, and `run_scraper` a list of `url`s or `query`s, when every other parameter is the same. Up to five run side by side through the synchronous endpoint; more go to the API's batch endpoint in one request, each item counting against `OXYLABS_RATE_LIMIT`. Either way the call waits for what was queued and answers with an item per URL or query: its state and, for as many as fit the token budget, its result. The rest come as summaries showing as much of each page as there was room for, and anything still running comes as a request id for `check_requests`.

### It says when a page needed rendering

The agent shouldn't have to guess whether an empty page is empty or just unrendered, and it shouldn't pay for a render on every page to find out. So a plain `scrape` that comes back with almost no visible text — or with a "please enable JavaScript" notice — is flagged:

```jsonc
{
  "content": "# Loading…",
  "content_thin": {
    "visible_chars": 9,
    "reason": "almost no text",
    "note": "…renders client-side. Retry the same call with run_js=True…"
  }
}
```

HTML is measured on its text, not its markup, so a 3 KB shell of `<meta>` tags still reads as thin. The flag is a hint, not a retry: rendering is slow and billed, and a genuinely short page would pay for it on every fetch. The threshold is 500 visible characters.

## Structured data

Request structured data and the server selects the parser for you:

- **Dedicated parser** — included at no extra cost. Available on selected target endpoints, it returns that endpoint's predefined structure.
- **AI parser** — billed on top of the scrape. Available on most endpoints, it returns exactly the fields your prompt or schema describes.

To keep costs down, the server tries the dedicated parser first and falls back to the AI parser only when the endpoint has no dedicated parser or the dedicated parse fails. Each result states which parser produced it, and the agent can request the AI parser directly when a dedicated result lacks the fields it needs.

## Large pages

Web pages routinely exceed what is sensible to hand an agent in one response, so `scrape` does not return oversized content inline:

- **Running locally (stdio):** the page is written to the spill directory, named by its request id. The agent gets up to the first 2 000 characters (less when several pages share the reply) and pulls the rest through `read_result(request_id, page, offset)` — reading only as far as it needs instead of paying for the whole page up front.
- **Running over HTTP (Remote MCP or a self-hosted HTTP server):** there is no shared filesystem. A queued result is read on in parts with the same `read_result`, straight from the API, which keeps it. A synchronous result is not kept by the API, so a page too long for one reply is cut short with a note stating its full length.

`search_companies` returns profiles, not a page, so it is fitted differently. Over budget, every company is kept and cut only as far as needed: first to its key facts (name, website, LinkedIn, a 200-character description, industry, type, founding year, employees, headquarters city and country, total funding, revenue), then to its name, website and country. Only if even that does not fit are the lowest-ranked dropped, and a first item too long on its own is cut to its start. A `note` in the reply says what was cut and how to get one company in full: search again with its website domain (`oxylabs.io`) as the `query` and `max_results=1`. Running locally, the full list is also written to the spill directory, and `read_result(request_id, page=0)` reads it in parts. Over HTTP nothing is kept, so that search, a narrower `query` or a smaller `max_results` is the way to get the rest.

The threshold is `OXYLABS_MAX_INLINE_TOKENS` (default 10 000). `read_result` reads only the files this server wrote to the spill directory, found by request id — it is deliberately not a general file reader.

Full API documentation: **[Oxylabs Web API docs](https://dashboard.oxylabs.io/?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877)**

### Security notes

- **Keep keys out of config files.** Use environment variables or a `.env` file outside version control, and don't commit client configs that contain a key.
- **Callers can bring their own key over HTTP.** Send `Authorization: Bearer <key>` with each request and the server uses it for that call, so one deployment serves several callers on their own quota. `OXYLABS_WEB_API_KEY` in the server environment is the fallback when no header arrives.
- **A session is its caller's alone.** Over HTTP a session can be used only with the key that opened it; sessions opened with no key are shared. See [Sessions](#sessions).
- **Treat the server's logs as sensitive.** A refused session request is logged with the session id, which is enough to use a session opened with no key.
- **Cap the spend.** `OXYLABS_RATE_LIMIT=100/1h` refuses scrapes past a sliding window, so a runaway agent loop cannot drain the key. Each API key has a window of its own, and each URL or query of a list counts. Off by default. Separately, one call takes at most 50 URLs or queries.
- **If you rely on that fallback, treat the endpoint as privileged.** The server does no authentication of its own — anyone who can reach it spends the key it holds. Put it behind your VPN, an ingress with auth, or a service mesh. Don't expose it to the public internet.
- `scrape` fetches whatever URL it is given. If you expose this server to untrusted prompts, restrict egress at the network layer rather than trusting the caller.
- **The spill directory is private.** By default it is a per-user directory in the system temp dir, readable by you only, and the server refuses a directory someone else owns or a symlink in its place. It deletes its own files there (`<request id>-<page>.<format>.txt` and screenshots) after 6 hours and leaves anything else alone. `read_result` reads only the files this server wrote, found by request id.

## Development

```bash
pip install -e '.[dev]'
ruff check . && ruff format --check .
pytest
./scripts/sync-skill.sh         # copy the skill to ../web-api-skills
./scripts/sync-skill.sh --check # fail if web-api-skills' copy differs
```

The tests are offline: error parsing, input validation, envelope trimming, endpoint-name handling, sync-first scraping with the queued fallback and polling, and the dedicated/AI parser selection. CI runs the same on Python 3.10, 3.12, 3.13 and 3.14, and once more against the lowest dependency versions `pyproject.toml` allows.

## Practical use cases

| Use case | How the server fits |
| --- | --- |
| Giving an agent live web search | `search` returns ranked organic results the agent can choose from |
| Reading a page the agent found | `scrape` returns Markdown by default, including JS-heavy and complex pages |
| Pulling named fields off a page | `scrape` with `json_prompt` or `json_schema` returns typed JSON instead of text |
| Target-specific structured data | `list_scrapers` and `run_scraper` expose the dedicated scrape endpoints |
| Company research inside an agent | `search_companies` returns profiles with industry, size, headquarters, funding, revenue and web traffic |
| Pages too long for one reply | `read_result` streams a stored result back in parts by request id |

## Why choose Oxylabs?

- **One connection, the whole API:** search, scrape, dedicated scrapers and structured extraction behind a single MCP server.
- **Hosted or yours:** use the server Oxylabs runs, or run the identical one in your own environment.
- **Improves web access reliability:** JavaScript rendering and browser parameter configuration included, with proxy rotation handled by the service, not your code.
- **Read-only by design:** every tool is annotated `readOnlyHint`, so an agent cannot use it to write anything.
- **Pay for results, not attempts:** you are charged for successfully delivered results — see [pricing](https://oxylabs.io/products/web-api/scrape/pricing?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877).
- **Support around the clock:** 24/7 support, trusted by 15,000+ clients globally.

To evaluate our products before purchasing, you may request a free trial by submitting an inquiry. Free trials are subject to approval and involve no upfront commitment.

## FAQ

### Remote or self-hosted — which should I pick?

Remote, unless you have a reason not to. It is maintained by Oxylabs and needs no installation.
Self-host when you want control of the environment, or when your client cannot attach a custom
`Authorization` header to a remote server.

### Which clients can connect to the remote server?

Any MCP client that supports remote HTTP servers with custom headers — Claude Code, Codex and Cursor
among them — and platforms that call MCP servers for your agents, such as Amazon Bedrock AgentCore Gateway. Clients that only offer OAuth sign-in for remote servers cannot send the header; use the
self-hosted option there.

### What do I need to self-host it?

Python 3.10 or newer and [`uv`](https://docs.astral.sh/uv/getting-started/installation/). The server
is built on FastMCP, which installs with the package. Full steps are under
[Self-hosting](#self-hosting).

### Why does my API key return 401?

Web API keys are product-specific. A key from another Oxylabs product will not authenticate here —
create a Web API instance in the [dashboard](https://dashboard.oxylabs.io/?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877) and copy the key shown at the top of the
instance page.

### Do the tools change anything on the sites they read?

No. All of them are read-only and annotated as such, which is why most clients run them without
prompting.

## Learn More

For detailed configuration, advanced usage, and code examples in multiple languages, check the official documentation:

- [Oxylabs MCP documentation](https://developers.oxylabs.io/ai-workflows/mcp?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877)
- [Get started with Web API](https://oxylabs.io/products/web-api?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877)
- [Web API documentation](https://developers.oxylabs.io/products/web-api?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877)

## License

MIT

## Contact Us

If you have questions or need support, reach out to us at [support@oxylabs.io](mailto:support@oxylabs.io), or through live chat in the [Oxylabs Dashboard](https://dashboard.oxylabs.io/?utm_source=github&utm_medium=referral&utm_content=web-api-mcp&groupid=877). For enterprise inquiries, contact your dedicated account manager.
