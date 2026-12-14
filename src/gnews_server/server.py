"""MCP server exposing the GNews API through two tools."""

from typing import Annotated

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from gnews_server.client import GNewsAPIError, GNewsClient, GNewsError
from gnews_server.constants import (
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
from gnews_server.models import NewsResult

INSTRUCTIONS = """\
GNews provides news articles from publishers around the world.

Use `search_news` for keyword or phrase searches and `top_headlines` to browse
current headlines by category, language, or country. Both tools return article
titles, descriptions, URLs, publication times, and sources.

Cite the article URL when you use its content. The Free plan returns at most 10
articles per request, delivers articles with a 12-hour delay, and covers only
the last 30 days; a `notices` field in the result reports when GNews omits data.
"""

mcp = MCPServer(
    name="gnews",
    title="GNews",
    version="0.1.0",
    description="Search news articles and get current top headlines from GNews.",
    instructions=INSTRUCTIONS,
    website_url="https://gnews.io",
)

client = GNewsClient()

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=True)

_STATUS_HINTS = {
    400: "Check the query syntax and the API key.",
    401: "The API key is not valid; replace GNEWS_API_KEY with a current key.",
    403: "The account email may be unverified, or the daily request quota may be exhausted.",
    404: "The requested GNews endpoint does not exist.",
    429: "GNews limits requests per second; wait a moment and retry.",
    500: "GNews had an internal error; retry shortly.",
    503: "GNews is temporarily unavailable; retry shortly.",
}


@mcp.tool(title="Search news articles", annotations=READ_ONLY)
async def search_news(
    q: Annotated[
        str,
        Field(
            min_length=1,
            max_length=200,
            description=(
                "What to search for. Supports exact phrases in quotes, parentheses, "
                "and the AND, OR, and NOT operators."
            ),
        ),
    ],
    lang: Annotated[
        SearchLanguage | None,
        Field(description="Only return articles written in this language."),
    ] = None,
    country: Annotated[
        SearchCountry | None,
        Field(description="Only return articles from sources based in this country."),
    ] = None,
    max_articles: Annotated[
        int,
        Field(
            ge=1,
            le=100,
            description="Articles per page, 1-100. The Free plan is limited to 10.",
        ),
    ] = 10,
    search_in: Annotated[
        list[SearchInField] | None,
        Field(description="Article fields to search in. Defaults to title and description."),
    ] = None,
    nullable: Annotated[
        list[NullableField] | None,
        Field(
            description=(
                "Fields allowed to be null. By default, GNews drops articles "
                "missing a description, content, or image."
            )
        ),
    ] = None,
    from_date: Annotated[
        str | None,
        Field(
            description="Earliest publication time, ISO 8601 with a time zone.",
            examples=["2026-12-01T00:00:00Z"],
        ),
    ] = None,
    to_date: Annotated[
        str | None,
        Field(
            description="Latest publication time, ISO 8601 with a time zone.",
            examples=["2026-12-13T00:00:00Z"],
        ),
    ] = None,
    sortby: Annotated[
        SortBy | None,
        Field(description="Order results by publication time or relevance."),
    ] = None,
    page: Annotated[
        int,
        Field(ge=1, description="Page number, starting at 1. Pagination stops at 1,000 articles."),
    ] = 1,
    truncate: Annotated[
        Truncate | None,
        Field(
            description=(
                "Set to 'content' to cut article content to 250 characters. "
                "Always on for the Free plan."
            )
        ),
    ] = None,
) -> NewsResult:
    """Search GNews for articles matching a query.

    Use this for targeted keyword or phrase searches. Results default to newest
    first. `total_articles` is the number of matches, which may be larger than
    the number of articles returned; use `page` to fetch further pages.
    """
    try:
        return await client.search(
            q=q,
            lang=lang,
            country=country,
            max_articles=max_articles,
            search_in=search_in,
            nullable=nullable,
            from_date=from_date,
            to_date=to_date,
            sortby=sortby,
            page=page,
            truncate=truncate,
        )
    except GNewsError as exc:
        raise _as_tool_error(exc) from exc


@mcp.tool(title="Get top headlines", annotations=READ_ONLY)
async def top_headlines(
    category: Annotated[
        HeadlineCategory,
        Field(description="News category to browse."),
    ] = "general",
    lang: Annotated[
        TopHeadlinesLanguage | None,
        Field(description="Only return headlines written in this language."),
    ] = None,
    country: Annotated[
        TopHeadlinesCountry | None,
        Field(description="Return headlines from or about this country."),
    ] = None,
    max_articles: Annotated[
        int,
        Field(
            ge=1,
            le=100,
            description="Articles per page, 1-100. The Free plan is limited to 10.",
        ),
    ] = 10,
    q: Annotated[
        str | None,
        Field(
            max_length=200,
            description=(
                "Optional query the headlines must match. Supports exact phrases, "
                "parentheses, and AND, OR, and NOT."
            ),
        ),
    ] = None,
    nullable: Annotated[
        list[NullableField] | None,
        Field(
            description=(
                "Fields allowed to be null. By default, GNews drops articles "
                "missing a description, content, or image."
            )
        ),
    ] = None,
    from_date: Annotated[
        str | None,
        Field(
            description="Earliest publication time, ISO 8601 with a time zone.",
            examples=["2026-12-01T00:00:00Z"],
        ),
    ] = None,
    to_date: Annotated[
        str | None,
        Field(
            description="Latest publication time, ISO 8601 with a time zone.",
            examples=["2026-12-13T00:00:00Z"],
        ),
    ] = None,
    page: Annotated[
        int,
        Field(ge=1, description="Page number, starting at 1. Pagination stops at 1,000 articles."),
    ] = 1,
    truncate: Annotated[
        Truncate | None,
        Field(
            description=(
                "Set to 'content' to cut article content to 250 characters. "
                "Always on for the Free plan."
            )
        ),
    ] = None,
) -> NewsResult:
    """Get current top headlines from GNews, ranked by Google News.

    Use this to browse the news by category, language, or country. Pass `q` to
    narrow the headlines to a topic. `total_articles` counts all matching
    headlines, which may be more than the page returns.
    """
    try:
        return await client.top_headlines(
            category=category,
            lang=lang,
            country=country,
            max_articles=max_articles,
            q=q,
            nullable=nullable,
            from_date=from_date,
            to_date=to_date,
            page=page,
            truncate=truncate,
        )
    except GNewsError as exc:
        raise _as_tool_error(exc) from exc


def _as_tool_error(exc: GNewsError) -> ToolError:
    """Turn a client failure into an error the model can read and act on."""
    if isinstance(exc, GNewsAPIError):
        hint = _STATUS_HINTS.get(exc.status_code)
        message = str(exc)
        if hint:
            message = f"{message} {hint}"
        return ToolError(message)
    return ToolError(str(exc))
