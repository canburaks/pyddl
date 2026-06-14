"""Python-to-PostgreSQL type mapping."""

from __future__ import annotations

import datetime as dt
import enum
import uuid
from decimal import Decimal
from typing import get_origin

from pyddl.api import ColumnMetadata
from pyddl.errors import UnsupportedTypeError


def postgres_type(annotation: object, *, metadata: ColumnMetadata) -> str:
    if metadata.db_type is not None:
        return metadata.db_type

    origin = get_origin(annotation)
    base = origin or annotation

    if base is bool:
        return "boolean"
    if base is int:
        return "integer"
    if base is float:
        return "double precision"
    if base is str:
        return "text"
    if base is dt.datetime:
        return "timestamp with time zone"
    if base is dt.date:
        return "date"
    if base is dt.time:
        return "time"
    if base is dt.timedelta:
        return "interval"
    if base is bytes:
        return "bytea"
    if base is Decimal:
        return "numeric"
    if base is uuid.UUID:
        return "uuid"
    if base in {dict, list, tuple, set}:
        return "jsonb"
    if isinstance(base, type) and issubclass(base, enum.Enum):
        return "text"

    raise UnsupportedTypeError(f"{annotation!r} has no PostgreSQL type mapping")
