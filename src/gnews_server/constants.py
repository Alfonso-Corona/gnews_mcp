"""Reference data and parameter types for the GNews API.

The tuples below mirror the values documented at
https://docs.gnews.io/endpoints/search-endpoint and
https://docs.gnews.io/endpoints/top-headlines-endpoint. They feed both the
Literal aliases used in tool signatures (and therefore the generated JSON
schema) and the per-endpoint validation.
"""

from typing import Literal

SEARCH_LANGUAGES = (
    "ar", "bn", "zh", "nl", "en", "fr", "de", "el", "he", "hi", "id", "it",
    "ja", "ml", "mr", "no", "pt", "pa", "ro", "ru", "es", "sv", "ta", "te",
    "tr", "uk",
)

SEARCH_COUNTRIES = (
    "ar", "au", "bd", "br", "ca", "cn", "co", "eg", "fr", "de", "gr", "hk",
    "in", "id", "ie", "il", "it", "jp", "my", "mx", "nl", "no", "pk", "pe",
    "ph", "pt", "ro", "ru", "sg", "es", "se", "ch", "tw", "tr", "ua", "gb",
    "us",
)

TOP_HEADLINES_LANGUAGES = (
    "ar", "bn", "bg", "ca", "zh", "cs", "nl", "en", "et", "fi", "fr", "de",
    "el", "gu", "he", "hi", "hu", "id", "it", "ja", "ko", "lv", "lt", "ml",
    "mr", "no", "pl", "pt", "pa", "ro", "ru", "sk", "sl", "es", "sv", "ta",
    "te", "th", "tr", "uk", "vi",
)

TOP_HEADLINES_COUNTRIES = (
    "ar", "au", "at", "bd", "be", "bw", "br", "bg", "ca", "cl", "cn", "co",
    "cu", "cz", "eg", "ee", "et", "fi", "fr", "de", "gh", "gr", "hk", "hu",
    "in", "id", "ie", "il", "it", "jp", "ke", "lv", "lb", "lt", "my", "mx",
    "ma", "na", "nl", "nz", "ng", "no", "pk", "pe", "ph", "pl", "pt", "ro",
    "ru", "sa", "sn", "sg", "sk", "si", "za", "kr", "es", "se", "ch", "tw",
    "tz", "th", "tr", "ug", "ua", "ae", "gb", "us", "ve", "vn", "zw",
)

HEADLINE_CATEGORIES = (
    "general", "world", "nation", "business", "technology", "entertainment",
    "sports", "science", "health",
)

SEARCH_IN_FIELDS = ("title", "description", "content")
NULLABLE_FIELDS = ("description", "content", "image")

SearchLanguage = Literal[*SEARCH_LANGUAGES]
SearchCountry = Literal[*SEARCH_COUNTRIES]
TopHeadlinesLanguage = Literal[*TOP_HEADLINES_LANGUAGES]
TopHeadlinesCountry = Literal[*TOP_HEADLINES_COUNTRIES]
HeadlineCategory = Literal[*HEADLINE_CATEGORIES]
SearchInField = Literal[*SEARCH_IN_FIELDS]
NullableField = Literal[*NULLABLE_FIELDS]
SortBy = Literal["publishedAt", "relevance"]
Truncate = Literal["content"]
