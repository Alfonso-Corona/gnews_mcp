# GNews MCP Server

An [MCP](https://modelcontextprotocol.io) server that exposes the
[GNews API](https://gnews.io) as tools, so an LLM host can search news articles
and fetch current top headlines.

Built with the MCP Python SDK's high-level server API. In SDK v2 that API is
called `MCPServer` (formerly `FastMCP`); this project uses the same
decorator-based interface.

## Tools

| Tool | GNews endpoint | Use it for |
| --- | --- | --- |
| `search_news` | [`GET /api/v4/search`](https://docs.gnews.io/endpoints/search-endpoint) | Keyword or phrase searches, optionally filtered by language, country, date range, and sort order. |
| `top_headlines` | [`GET /api/v4/top-headlines`](https://docs.gnews.io/endpoints/top-headlines-endpoint) | Browsing current headlines by category, language, or country, optionally narrowed by a query. |

Both tools accept the endpoint's full set of filters:

- `search_news`: `q` (required), `lang`, `country`, `max_articles`, `search_in`, `nullable`, `from_date`, `to_date`, `sortby`, `page`, `truncate`.
- `top_headlines`: `category` (default `general`), `lang`, `country`, `max_articles`, `q`, `nullable`, `from_date`, `to_date`, `page`, `truncate`.

Parameter names that differ from the API are mapped explicitly: `max_articles`
→ `max`, `search_in` → `in`, `from_date` → `from`, `to_date` → `to`. Language
and country arguments are enums generated from the values each endpoint
supports, so invalid codes are rejected before a request is sent.

## Requirements

- Python 3.14+
- A [GNews API key](https://gnews.io/dashboard)

## Setup

```bash
uv sync
cp .env.example .env
# Edit .env and set GNEWS_API_KEY to your key from https://gnews.io/dashboard
```

The server loads `.env` automatically from the working directory or the project
root through `python-dotenv`. Variables already present in the environment take
precedence, so an MCP host's `env` configuration or a shell export always wins.

The key is read from the environment at request time. It is sent in the
`X-Api-Key` header, so it never appears in request URLs.

## Running the server

Over stdio (the default transport used by MCP hosts):

```bash
uv run gnews-server
# or
uv run python -m gnews_server
```

With the MCP Inspector:

```bash
uv run --with "mcp[cli]" mcp dev src/gnews_server/server.py
```

Non-interactive Inspector check:

```bash
npx -y @modelcontextprotocol/inspector@latest --cli \
  --cwd "$PWD" --method tools/list --strict uv run gnews-server
```

Over Streamable HTTP:

```bash
uv run python -c "from gnews_server.server import mcp; mcp.run('streamable-http')"
```

## Configuring an MCP host

A project-local OpenCode config (`opencode.jsonc`) is included. It launches the
server over stdio with `uv run gnews-server`; confirm it with:

```bash
opencode mcp list
```

Example Claude Desktop configuration (use an absolute path):

```json
{
  "mcpServers": {
    "gnews": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/gnews-server",
        "run",
        "gnews-server"
      ],
      "env": {
        "GNEWS_API_KEY": "your-32-character-key"
      }
    }
  }
}
```

## Response shape

Both tools return the same normalized structure, with typed structured content
and a JSON text version for the model:

```json
{
  "total_articles": 54904,
  "returned": 10,
  "articles": [
    {
      "id": "b961dade95c55b7f949ccd8e0234a356",
      "title": "M5 chip leak reveals Apple has big gains coming in key area",
      "description": "Apple's forthcoming M5 chip has seemingly leaked...",
      "content": "Today, Apple's as-yet-unannounced M5 iPad Pro...",
      "url": "https://example.com/article",
      "image": "https://example.com/image.jpg",
      "published_at": "2026-12-13T09:30:00Z",
      "lang": "en",
      "source": {
        "id": "92f73865e835e33ed68c11447777c939",
        "name": "Example News",
        "url": "https://example.com",
        "country": "us"
      }
    }
  ],
  "notices": []
}
```

`total_articles` counts every match and can exceed `returned`; use `page` to
fetch more. `notices` carries GNews' Free-plan messages, for example when
articles are delayed or historical articles are omitted.

## Error handling

GNews failures become MCP tool errors with the API's message plus an
actionable hint:

- Missing `GNEWS_API_KEY`: explains where to get a key and how to set it.
- `400`/`401`/`403`: query syntax, invalid key, unverified email, or exhausted quota.
- `429`: rate-limit message, suggesting a retry after a pause.
- `500`/`503`: temporary upstream failure, suggesting a retry.
- Timeouts and network failures: reported without leaking internals.

Free-plan behavior comes from GNews: at most 10 articles per request, a
12-hour publication delay, 30 days of history, and truncated article content.

## Development

```bash
uv run pytest -q
```

The client tests use `httpx2.MockTransport`, so they never call the live API.
The server tests connect to the real `MCPServer` instance through the SDK's
in-memory client and exercise tool schemas, argument validation, structured
output, and error mapping.

Project layout:

```
src/gnews_server/
  client.py      # Async GNews client, error types, response parsing
  constants.py   # Supported languages, countries, categories, and Literal types
  models.py      # Pydantic response models
  server.py      # MCPServer instance and the two tools
  __init__.py    # Console entry point (main)
  __main__.py    # python -m gnews_server
tests/
```
