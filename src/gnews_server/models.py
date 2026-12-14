"""Pydantic models for GNews API responses."""

from pydantic import BaseModel, ConfigDict, Field


class Source(BaseModel):
    """The publisher of an article."""

    id: str | None = Field(default=None, description="Unique identifier of the source.")
    name: str | None = Field(default=None, description="Display name of the publisher.")
    url: str | None = Field(default=None, description="Home page of the publisher.")
    country: str | None = Field(
        default=None,
        description="2-letter country code the source is based in (search results only).",
    )


class Article(BaseModel):
    """A single news article."""

    model_config = ConfigDict(extra="ignore")

    id: str = Field(description="Unique identifier of the article.")
    title: str = Field(description="Headline of the article.")
    description: str | None = Field(
        default=None, description="Short summary supplied by the publisher."
    )
    content: str | None = Field(default=None, description="Article body or excerpt.")
    url: str = Field(description="Canonical URL of the article.")
    image: str | None = Field(default=None, description="URL of the article's main image.")
    published_at: str = Field(
        description="Publication time in UTC, ISO 8601 (for example 2026-12-13T09:30:00Z)."
    )
    lang: str | None = Field(default=None, description="2-letter language code of the article.")
    source: Source | None = Field(default=None, description="Publisher details.")


class NewsResult(BaseModel):
    """The normalized result of a GNews search or top-headlines request."""

    total_articles: int = Field(
        description="Total articles matching the request, which can exceed the number returned."
    )
    returned: int = Field(description="Number of articles included in this response.")
    articles: list[Article] = Field(description="The articles, newest first unless sorted otherwise.")
    notices: list[str] = Field(
        default_factory=list,
        description=(
            "Free-plan notices from GNews, such as delayed articles or historical "
            "articles removed from the response."
        ),
    )
