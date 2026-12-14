"""Async client for the GNews API (v4)."""

from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Any

import httpx2
from pydantic import ValidationError

from .constants import (
    HeadlineCategory,
    NullableField,
    SearchCountry,
    SearchInField,
    SearchLanguage,
    SortBy,
    TopHeadlinesCountry,
    TopHeadlinesLanguage,
    Truncate,
)
from .models import Article, NewsResult

BASE_URL = "https://gnews.io/api/v4"
API_KEY_ENV_VAR = "GNEWS_API_KEY"
DEFAULT_TIMEOUT = 15.0
USER_AGENT = "gnews-mcp-server/0.1.0"

MISSING_API_KEY_MESSAGE = (
    f"{API_KEY_ENV_VAR} is not set. Create an API key at https://gnews.io/dashboard "
    f"and set it in the MCP server's environment as {API_KEY_ENV_VAR}."
)


class GNewsError(Exception):
    """Base class for failures raised by this client."""


class MissingAPIKeyError(GNewsError):
    """No GNews API key was configured."""


class GNewsAPIError(GNewsError):
    """GNews answered with a non-200 status and an error payload."""

    def __init__(self, status_code: int, messages: list[str]) -> None:
        self.status_code = status_code
        self.messages = messages
        detail = "; ".join(messages) if messages else "no error details provided"
        super().__init__(f"GNews API returned HTTP {status_code}: {detail}")


class GNewsConnectionError(GNewsError):
    """The request could not be completed or the response could not be read."""


class GNewsClient:
    """Minimal async client for the Search and Top Headlines endpoints."""

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str = BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._transport = transport

    @property
    def api_key(self) -> str | None:
        """The explicit key, falling back to the environment at call time."""
        return self._api_key or os.environ.get(API_KEY_ENV_VAR, "").strip() or None

    async def search(
        self,
        *,
        q: str,
        lang: SearchLanguage | None = None,
        country: SearchCountry | None = None,
        max_articles: int = 10,
        search_in: list[SearchInField] | None = None,
        nullable: list[NullableField] | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        sortby: SortBy | None = None,
        page: int = 1,
        truncate: Truncate | None = None,
    ) -> NewsResult:
        """Call ``GET /api/v4/search``."""
        return await self._get(
            "search",
            {
                "q": q,
                "lang": lang,
                "country": country,
                "max": max_articles,
                "in": _csv(search_in),
                "nullable": _csv(nullable),
                "from": from_date,
                "to": to_date,
                "sortby": sortby,
                "page": page,
                "truncate": truncate,
            },
        )

    async def top_headlines(
        self,
        *,
        category: HeadlineCategory = "general",
        lang: TopHeadlinesLanguage | None = None,
        country: TopHeadlinesCountry | None = None,
        max_articles: int = 10,
        q: str | None = None,
        nullable: list[NullableField] | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        page: int = 1,
        truncate: Truncate | None = None,
    ) -> NewsResult:
        """Call ``GET /api/v4/top-headlines``."""
        return await self._get(
            "top-headlines",
            {
                "category": category,
                "lang": lang,
                "country": country,
                "max": max_articles,
                "q": q,
                "nullable": _csv(nullable),
                "from": from_date,
                "to": to_date,
                "page": page,
                "truncate": truncate,
            },
        )

    async def _get(self, endpoint: str, params: dict[str, Any]) -> NewsResult:
        api_key = self.api_key
        if api_key is None:
            raise MissingAPIKeyError(MISSING_API_KEY_MESSAGE)

        headers = {
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
            "X-Api-Key": api_key,
        }
        query = {key: value for key, value in params.items() if value not in (None, "")}

        async with httpx2.AsyncClient(
            base_url=self._base_url,
            timeout=self._timeout,
            transport=self._transport,
            headers=headers,
        ) as http:
            try:
                response = await http.get(f"/{endpoint}", params=query)
            except httpx2.TimeoutException as exc:
                raise GNewsConnectionError(
                    f"GNews API request timed out after {self._timeout:g} seconds. Try again."
                ) from exc
            except httpx2.RequestError as exc:
                raise GNewsConnectionError(
                    "Could not reach the GNews API. Check the server's network connection."
                ) from exc

        if response.status_code != 200:
            raise GNewsAPIError(response.status_code, _error_messages(response))

        try:
            payload = response.json()
        except ValueError as exc:
            raise GNewsConnectionError(
                "GNews API returned a response that is not valid JSON."
            ) from exc

        return _parse_news(payload)


def _csv(values: Sequence[str] | None) -> str | None:
    """Turn a list into the comma-separated form GNews expects."""
    if not values:
        return None
    return ",".join(values)


def _error_messages(response: httpx2.Response) -> list[str]:
    """Extract GNews ``errors`` from a non-200 response."""
    try:
        payload = response.json()
    except ValueError:
        text = response.text.strip()
        return [text or response.reason_phrase]

    if not isinstance(payload, dict):
        return [response.reason_phrase]

    errors = payload.get("errors")
    if isinstance(errors, dict):
        return [f"{key}: {value}" for key, value in errors.items()]
    if isinstance(errors, list):
        return [str(error) for error in errors]
    if isinstance(errors, str):
        return [errors]
    return [response.reason_phrase]


def _notices(payload: dict[str, Any]) -> list[str]:
    """Collect the Free-plan notices GNews attaches to a response."""
    notices: list[str] = []
    for section_name in ("information", "articlesRemovedFromResponse"):
        section = payload.get(section_name)
        if not isinstance(section, dict):
            continue
        for notice in section.values():
            if isinstance(notice, dict):
                message = notice.get("message")
                if isinstance(message, str) and message:
                    notices.append(message)
    return notices


def _article_from_payload(item: Any) -> Article:
    """Map GNews' camelCase article payload onto the model's field names."""
    if not isinstance(item, dict):
        raise GNewsError("GNews API returned an article that is not an object.")
    data = dict(item)
    if "publishedAt" in data:
        data["published_at"] = data.pop("publishedAt")
    return Article.model_validate(data)


def _parse_news(payload: Any) -> NewsResult:
    if not isinstance(payload, dict):
        raise GNewsError("GNews API returned an unexpected response shape.")

    raw_articles = payload.get("articles", [])
    if not isinstance(raw_articles, list):
        raise GNewsError("GNews API returned an unexpected 'articles' field.")

    try:
        articles = [_article_from_payload(item) for item in raw_articles]
    except ValidationError as exc:
        raise GNewsError("GNews API returned an article with an unexpected shape.") from exc

    total = payload.get("totalArticles")
    if not isinstance(total, int):
        total = len(articles)

    return NewsResult(
        total_articles=total,
        returned=len(articles),
        articles=articles,
        notices=_notices(payload),
    )
