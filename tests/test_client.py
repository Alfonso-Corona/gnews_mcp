"""Tests for the GNews API client."""

import asyncio
from typing import Any

import httpx2
import pytest

from gnews_server.client import (
    GNewsAPIError,
    GNewsClient,
    GNewsConnectionError,
    GNewsError,
    MissingAPIKeyError,
)

API_KEY = "0123456789abcdef0123456789abcdef"
PAYLOAD: dict[str, Any] = {
    "totalArticles": 54904,
    "articles": [
        {
            "id": "article-1",
            "title": "M5 chip leak reveals big gains",
            "description": "A summary.",
            "content": "Article content.",
            "url": "https://example.com/m5",
            "image": "https://example.com/m5.jpg",
            "publishedAt": "2026-12-13T09:30:00Z",
            "lang": "en",
            "source": {
                "id": "source-1",
                "name": "Example News",
                "url": "https://example.com",
                "country": "us",
            },
        }
    ],
}


def make_client(handler: Any, api_key: str | None = API_KEY) -> GNewsClient:
    return GNewsClient(
        api_key=api_key,
        base_url="https://example.test/api/v4",
        transport=httpx2.MockTransport(handler),
    )


def test_search_sends_endpoint_and_parameters() -> None:
    captured: dict[str, httpx2.Request] = {}

    async def handler(request: httpx2.Request) -> httpx2.Response:
        captured["request"] = request
        return httpx2.Response(200, json=PAYLOAD)

    result = asyncio.run(
        make_client(handler).search(
            q="AI AND robots",
            lang="en",
            country="us",
            max_articles=3,
            search_in=["title", "content"],
            nullable=["image"],
            from_date="2026-12-01T00:00:00Z",
            to_date="2026-12-13T00:00:00Z",
            sortby="relevance",
            page=2,
            truncate="content",
        )
    )

    request = captured["request"]
    params = request.url.params
    assert request.url.path == "/api/v4/search"
    assert request.headers["x-api-key"] == API_KEY
    assert params["q"] == "AI AND robots"
    assert params["lang"] == "en"
    assert params["country"] == "us"
    assert params["max"] == "3"
    assert params["in"] == "title,content"
    assert params["nullable"] == "image"
    assert params["from"] == "2026-12-01T00:00:00Z"
    assert params["to"] == "2026-12-13T00:00:00Z"
    assert params["sortby"] == "relevance"
    assert params["page"] == "2"
    assert params["truncate"] == "content"

    assert result.total_articles == 54904
    assert result.returned == 1
    assert result.articles[0].published_at == "2026-12-13T09:30:00Z"
    assert result.articles[0].source is not None
    assert result.articles[0].source.name == "Example News"


def test_top_headlines_omits_empty_parameters() -> None:
    captured: dict[str, httpx2.Request] = {}

    async def handler(request: httpx2.Request) -> httpx2.Response:
        captured["request"] = request
        return httpx2.Response(200, json=PAYLOAD)

    asyncio.run(make_client(handler).top_headlines(category="business", country="gb"))

    request = captured["request"]
    assert request.url.path == "/api/v4/top-headlines"
    assert request.url.params["category"] == "business"
    assert request.url.params["country"] == "gb"
    assert "q" not in request.url.params
    assert "nullable" not in request.url.params
    assert "in" not in request.url.params


def test_free_plan_notices_are_collected() -> None:
    payload = {
        **PAYLOAD,
        "information": {"realTimeArticles": {"message": "Articles arrive 12 hours late."}},
        "articlesRemovedFromResponse": {
            "historicalArticles": {"message": "3 articles were removed."}
        },
    }

    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=payload)

    result = asyncio.run(make_client(handler).search(q="AI"))

    assert result.notices == [
        "Articles arrive 12 hours late.",
        "3 articles were removed.",
    ]


def test_api_error_includes_status_and_messages() -> None:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(401, json={"errors": ["The API key is invalid."]})

    with pytest.raises(GNewsAPIError) as error:
        asyncio.run(make_client(handler).search(q="AI"))

    assert error.value.status_code == 401
    assert error.value.messages == ["The API key is invalid."]
    assert "HTTP 401" in str(error.value)


def test_parameter_api_error_is_flattened() -> None:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(400, json={"errors": {"q": "Syntax error."}})

    with pytest.raises(GNewsAPIError) as error:
        asyncio.run(make_client(handler).search(q="("))

    assert error.value.messages == ["q: Syntax error."]


def test_non_json_error_uses_response_text() -> None:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(503, text="Service unavailable")

    with pytest.raises(GNewsAPIError) as error:
        asyncio.run(make_client(handler).search(q="AI"))

    assert error.value.messages == ["Service unavailable"]


def test_connection_error_is_wrapped() -> None:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("boom", request=request)

    with pytest.raises(GNewsConnectionError):
        asyncio.run(make_client(handler).search(q="AI"))


def test_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GNEWS_API_KEY", raising=False)

    async def handler(request: httpx2.Request) -> httpx2.Response:  # pragma: no cover
        raise AssertionError("the request must not be sent")

    with pytest.raises(MissingAPIKeyError) as error:
        asyncio.run(make_client(handler, api_key=None).search(q="AI"))

    assert "GNEWS_API_KEY" in str(error.value)


def test_malformed_article_is_wrapped() -> None:
    async def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"articles": [{"title": "No id or URL"}]})

    with pytest.raises(GNewsError, match="unexpected shape"):
        asyncio.run(make_client(handler).search(q="AI"))
