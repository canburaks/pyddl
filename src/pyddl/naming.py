"""Identifier naming helpers."""

from __future__ import annotations

import hashlib
import re

_FIRST_CAP_RE = re.compile("(.)([A-Z][a-z]+)")
_ALL_CAP_RE = re.compile("([a-z0-9])([A-Z])")
_SLUG_RE = re.compile(r"[^a-zA-Z0-9]+")
POSTGRES_IDENTIFIER_LIMIT = 63


def to_snake_case(value: str) -> str:
    first_pass = _FIRST_CAP_RE.sub(r"\1_\2", value)
    return _ALL_CAP_RE.sub(r"\1_\2", first_pass).lower()


def make_identifier(value: str) -> str:
    if len(value) <= POSTGRES_IDENTIFIER_LIMIT:
        return value
    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()[:8]
    prefix_length = POSTGRES_IDENTIFIER_LIMIT - len(digest) - 1
    return f"{value[:prefix_length]}_{digest}"


def quote_ident(value: str) -> str:
    quote = chr(34)
    return f"{quote}{value.replace(quote, quote * 2)}{quote}"


def qualified_name(schema: str, table: str) -> str:
    return f"{quote_ident(schema)}.{quote_ident(table)}"


def slugify(value: str) -> str:
    slug = _SLUG_RE.sub("_", value.strip().lower()).strip("_")
    return slug or "schema_changes"
