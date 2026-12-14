# Implementation steps — GNews MCP server

Brief, ordered record of how this server was built. Intended for an AI agent
picking up or reproducing the work.

## 1. Read the source material

- Fetched GNews docs for:
  - `GET https://gnews.io/api/v4/search`
  - `GET https://gnews.io/api/v4/top-headlines`
  - JSON response shape, error-handling status codes, authentication.
- Fetched MCP Python SDK docs (v2): tools, structured output, error handling,
  migration guide.
- Inspected the local repo and installed SDK before writing code.

## 2. Detect the SDK version constraint

- `pyproject.toml` already depended on `mcp>=2.3.0`.
- In MCP Python SDK v2, `FastMCP` was renamed to `MCPServer`
  (`from mcp.server import MCPServer`). `mcp.server.fastmcp` raises
  `ModuleNotFoundError`.
- Decision: use `MCPServer`, the v2 successor to FastMCP, with the same
  decorator-based high-level interface. Do not downgrade to `mcp<2`.
- v2 also replaces `httpx` with `httpx2`. Use `httpx2` for API calls.

## 3. Design the tool surface

Two tools, one per GNews endpoint:

- `search_news` → required `q`; optional `lang`, `country`, `max_articles`,
  `search_in`, `nullable`, `from_date`, `to_date`, `sortby`, `page`, `truncate`.
- `top_headlines` → optional `category` (default `general`), `lang`, `country`,
  `max_articles`, `q`, `nullable`, `from_date`, `to_date`, `page`, `truncate`.

Decisions:

- Rename API parameters that are Python-unsafe or ambiguous:
  - `max` → `max_articles`
  - `in` → `search_in`
  - `from` → `from_date`
  - `to` → `to_date`
- Generate `Literal` enums for script languages/countries separately per
  endpoint, because Search and Top Headlines support different sets.
- Use `Field(ge=..., le=..., max_length=...)` for argument validation.
- Add `ToolAnnotations(read_only_hint=True, open_world_hint=True)`.

## 4. Create the package files

Created under `src/gnews_server/`:

- `constants.py`
  - Supported language, country, and category tuples copied from the docs.
  - `Literal` aliases built with `Literal[*TUPLE]`, reused in tool signatures.
- `models.py`
  - `Source`, `Article`, `NewsResult` Pydantic models for structured output.
- `client.py`
  - `GNewsClient` with `search()` and `top_headlines()`.
  - Uses `httpx2.AsyncClient`, 15 s timeout, `X-Api-Key` header.
  - API key from explicit argument or `GNEWS_API_KEY`, resolved at request time.
  - Custom errors: `GNewsError`, `MissingAPIKeyError`, `GNewsAPIError`,
    `GNewsConnectionError`.
  - Parses GNews error payloads (`errors` as list or dict).
  - Converts lists to comma-separated values for `in` and `nullable`.
  - Collects Free-plan notices from `information` and
    `articlesRemovedFromResponse`.
- `server.py`
  - `MCPServer(name="gnews", ...)` plus server instructions.
  - Both tools are `async def`, catch `GNewsError`, and raise `ToolError`.
  - Status-specific hints for 400, 401, 403, 404, 429, 500, 503.
  - Returns `NewsResult` for typed structured output and JSON text content.
- `__init__.py`
  - Defines `main()` lazily importing `mcp` and calling `mcp.run()` (stdio).
- `__main__.py`
  - Enables `python -m gnews_server`.

## 5. Add dependencies

- `httpx2>=2.18` as a direct dependency (it is imported directly).
- `pytest>=8` as a dev dependency.
- Updated `pyproject.toml` description.

## 6. Write tests

- `tests/test_client.py`
  - Uses `httpx2.MockTransport`; no live API calls.
  - Verifies endpoint paths, query parameters, header auth, response mapping,
    notices, error parsing, missing key, connection errors, malformed payloads.
- `tests/test_server.py`
  - Connects to the real `MCPServer` via the SDK's in-memory `Client`.
  - Verifies tool registration, schemas, argument validation, structured output,
    defaults, and tool-error mapping.
  - Important: call tools through `Client`, not `MCPServer.call_tool()` directly,
    because the direct method raises `ToolError` instead of returning
    `is_error=True`.

## 7. Fix issues found during verification

- **Output schema mismatch:** using `Field(validation_alias="publishedAt")`
  made the generated output schema require `publishedAt` while the SDK dumped
  `published_at`. Fix: remove the alias and map `publishedAt` →
  `published_at` manually before validation.
- **`mcp run` / `mcp dev` import failure:** loading
  `src/gnews_server/server.py` as a standalone file broke relative imports.
  Fix: use absolute `gnews_server.*` imports in `server.py`.
- **Duplicate server construction:** avoid importing `.server` eagerly from
  `__init__.py`; make `main()` import it lazily.

## 8. Documentation

- Wrote `README.md` with:
  - Tool list and parameter mapping.
  - Setup, API key, run commands (stdio, Inspector, Streamable HTTP).
  - Claude Desktop configuration example.
  - Response shape, error behavior, Free-plan limits.
  - Development and test instructions.

## 10. Add `.env` support

- Added `python-dotenv>=1.1` as a dependency.
- Load `.env` in `src/gnews_server/__init__.py`, so any package import (console
  script, `python -m`, `mcp run server.py`, tests) picks it up.
- Search order: `.env` in the current working directory, then each parent
  directory of the package (which finds the project root in an editable
  install). This works even when an MCP host launches the server from another
  directory.
- Use `load_dotenv(..., override=False)`: existing environment variables are
  never overridden.
- Created `.env` with the only required variable, `GNEWS_API_KEY`, left blank
  until a real key is supplied.
- Created `.env.example` as the committed template.
- Added `.env` to `.gitignore` so keys are never committed.
- Updated `README.md` setup to copy `.env.example` to `.env`.

Verify `.env` loading without a real key:

```bash
printf 'GNEWS_API_KEY=dotenv-test\n' > .env
uv run python -c "from gnews_server.client import GNewsClient; print(GNewsClient().api_key)"
# -> dotenv-test
VENV_PY="$PWD/.venv/bin/python"
(cd /tmp && "$VENV_PY" -c \
  "from gnews_server.client import GNewsClient; print(GNewsClient().api_key)")
# -> dotenv-test (works from another cwd)
GNEWS_API_KEY=from-shell uv run python -c \
  "from gnews_server.client import GNewsClient; print(GNewsClient().api_key)"
# -> from-shell (environment wins)
```

Restore `.env` to an empty `GNEWS_API_KEY=` afterward.

## 11. Verify

Commands run:

```bash
uv run pytest -q          # 16 passed
uv build                  # source + wheel built
uv run gnews-server < /dev/null
uv run python -m gnews_server < /dev/null
uv run --with "mcp[cli]" mcp run src/gnews_server/server.py < /dev/null
```

Also ran an end-to-end stdio client test that:

- Listed both tools.
- Called `search_news` without a key.
- Confirmed the call returned `is_error=True` with an actionable
  `GNEWS_API_KEY` message.

No live GNews request was made because no API key was available; HTTP behavior
is covered by mocked-transport tests.

## 12. Add OpenCode project config

- Created `opencode.jsonc` in the project root.
- OpenCode V2 config shape: MCP servers live under `mcp.servers`, not directly
  under `mcp`.
- Local stdio server entry:

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "gnews": {
        "type": "local",
        "command": ["uv", "run", "gnews-server"],
        "cwd": "."
      }
    }
  }
}
```

- `cwd: "."` runs the server from the project root, where `uv` finds
  `pyproject.toml`.
- No `environment` entry: the server loads `GNEWS_API_KEY` from `.env` or the
  inherited environment. Do not map it to `{env:GNEWS_API_KEY}` when the
  variable may be unset, because an empty value could mask the `.env` value.
- V2 uses `disabled: true` to keep a server configured without connecting it;
  there is no `enabled` field.
- OpenCode reloads config live; no restart is needed.

Verified:

```bash
opencode mcp list
# ✓ gnews       connected
```

Under Code Mode, OpenCode exposes the tools as
`tools.gnews.search_news` and `tools.gnews.top_headlines`.

## 13. Test with MCP Inspector

Used the Inspector CLI (same package as the web UI), with the server started
over stdio from the project root:

```bash
npx -y @modelcontextprotocol/inspector@latest --cli \
  --cwd "$PWD" \
  --method tools/list --strict uv run gnews-server

npx -y @modelcontextprotocol/inspector@latest --cli \
  --cwd "$PWD" \
  --method tools/call --tool-name search_news \
  --tool-arg q=AI --tool-arg lang=en --tool-arg max_articles=2 \
  --format json uv run gnews-server
```

Inspector results:

- `tools/list`: both tools returned with complete input and output schemas and
  `readOnlyHint` / `openWorldHint` annotations.
- `--strict`: exited 0, so no tool-schema portability problems.
- `search_news` (`q=AI`, `lang=en`, `max_articles=2`): `isError=false`,
  `total_articles=507610`, two English articles, Free-plan delay notice.
- `top_headlines` (`category=technology`, `lang=en`, `max_articles=2`):
  `isError=false`, `total_articles=4790388`, two articles, same notice.
- Invalid input (`lang=xx`): rejected by the schema before the API call,
  returned `isError=true`, Inspector exited 5 with `tool_is_error`.
- `resources/list` and `prompts/list`: empty arrays, as expected.
- Live GNews requests returned HTTP 200, confirming the `.env` key is loaded by
  the Inspector-launched stdio process.

The Inspector web UI can be started with the same package (no `--cli`), or with
`uv run --with "mcp[cli]" mcp dev src/gnews_server/server.py`.
