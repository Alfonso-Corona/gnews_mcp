"""Tests for the MCP tool layer."""

import asyncio
from typing import Any

import pytest
from mcp import Client
from mcp.types import CallToolResult

from gnews_server import server
from gnews_server.client import GNewsAPIError, MissingAPIKeyError
from gnews_server.models import Article, NewsResult


def sample_result() -> NewsResult:
    return NewsResult(
        total_articles=1,
        returned=1,
        articles=[
            Article(
                id="article-1",
                title="Example",
                url="https://example.com/article",
                published_at="2026-12-13T09:30:00Z",
                source={"name": "Example News"},
            )
        ],
    )


class FakeClient:
    def __init__(self, result: NewsResult | None = None) -> None:
        self.result = result or sample_result()
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def search(self, **kwargs: Any) -> NewsResult:
        self.calls.append(("search", kwargs))
        return self.result

    async def top_headlines(self, **kwargs: Any) -> NewsResult:
        self.calls.append(("top_headlines", kwargs))
        return self.result


class FailingClient:
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def search(self, **kwargs: Any) -> NewsResult:
        raise self.error

    async def top_headlines(self, **kwargs: Any) -> NewsResult:
        raise self.error


def call_tool(name: str, arguments: dict[str, Any]) -> CallToolResult:
    async def run() -> CallToolResult:
        async with Client(server.mcp) as client:
            return await client.call_tool(name, arguments)

    result = asyncio.run(run())
    assert isinstance(result, CallToolResult)
    return result


def test_tools_are_registered_with_reference_schemas() -> None:
    tools = asyncio.run(server.mcp.list_tools())
    by_name = {tool.name: tool for tool in tools}

    assert set(by_name) == {"search_news", "top_headlines"}
    assert by_name["search_news"].output_schema is not None
    assert by_name["search_news"].input_schema["properties"]["lang"]["anyOf"][0]["enum"]
    assert "pl" in by_name["top_headlines"].input_schema["properties"]["lang"]["anyOf"][0]["enum"]
    assert "pl" not in by_name["search_news"].input_schema["properties"]["lang"]["anyOf"][0]["enum"]


def test_search_tool_passes_arguments_and_returns_structured_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeClient()
    monkeypatch.setattr(server, "client", fake)

    result = call_tool("search_news", {"q": "AI", "lang": "en", "max_articles": 5})

    assert not result.is_error
    assert result.structured_content is not None
    assert result.structured_content["total_articles"] == 1
    assert result.structured_content["articles"][0]["published_at"] == "2026-12-13T09:30:00Z"
    assert fake.calls[0][1]["q"] == "AI"
    assert fake.calls[0][1]["lang"] == "en"
    assert fake.calls[0][1]["max_articles"] == 5


def test_top_headlines_defaults_to_general(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeClient()
    monkeypatch.setattr(server, "client", fake)

    result = call_tool("top_headlines", {})

    assert not result.is_error
    assert fake.calls[0][0] == "top_headlines"
    assert fake.calls[0][1]["category"] == "general"


def test_invalid_enum_is_rejected_before_the_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeClient()
    monkeypatch.setattr(server, "client", fake)

    result = call_tool("search_news", {"q": "AI", "lang": "xx"})

    assert result.is_error
    assert fake.calls == []


def test_missing_api_key_becomes_a_tool_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        server,
        "client",
        FailingClient(MissingAPIKeyError("GNEWS_API_KEY is not set.")),
    )

    result = call_tool("search_news", {"q": "AI"})

    assert result.is_error
    assert result.content[0].text is not None
    assert "GNEWS_API_KEY" in result.content[0].text


def test_api_errors_include_actionable_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        server,
        "client",
        FailingClient(GNewsAPIError(429, ["Too many requests."])),
    )

    result = call_tool("search_news", {"q": "AI"})

    assert result.is_error
    text = result.content[0].text
    assert text is not None
    assert "HTTP 429" in text
    assert "wait" in text.lower()


def test_query_length_is_validated() -> None:
    result = call_tool("search_news", {"q": "x" * 201})

    assert result.is_error
