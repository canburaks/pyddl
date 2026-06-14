from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

from pyddl.api import ColumnMetadata
from pyddl.postgres.types import postgres_type


def test_builtin_type_mapping():
    metadata = ColumnMetadata()

    assert postgres_type(bool, metadata=metadata) == "boolean"
    assert postgres_type(int, metadata=metadata) == "integer"
    assert postgres_type(float, metadata=metadata) == "double precision"
    assert postgres_type(str, metadata=metadata) == "text"
    assert postgres_type(dt.datetime, metadata=metadata) == "timestamp with time zone"
    assert postgres_type(dt.date, metadata=metadata) == "date"
    assert postgres_type(Decimal, metadata=metadata) == "numeric"
    assert postgres_type(uuid.UUID, metadata=metadata) == "uuid"
    assert postgres_type(dict[str, object], metadata=metadata) == "jsonb"


def test_explicit_db_type_wins():
    assert postgres_type(str, metadata=ColumnMetadata(db_type="varchar(255)")) == (
        "varchar(255)"
    )
