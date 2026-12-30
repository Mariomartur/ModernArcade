"""Literal title search shared by the catalog CLI and preview browser."""

import unicodedata


def title_matches(title: str, query: str | None) -> bool:
    """Ignore case and combining diacritics (including Ñ/N), not punctuation."""
    def folded(value: str) -> str:
        return "".join(char for char in unicodedata.normalize("NFD", value.casefold())
                       if not unicodedata.combining(char))

    return query is None or folded(query) in folded(title)
