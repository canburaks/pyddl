"""Metadata extraction helpers."""

from __future__ import annotations

from collections.abc import Iterable

from pydantic.fields import FieldInfo

from pyddl.api import ColumnMetadata, Reference, TableMetadata
from pyddl.errors import ModelExtractionError


def table_metadata(model: type[object]) -> TableMetadata | None:
    metadata = getattr(model, "__pyddl_table__", None)
    if metadata is None:
        return None
    if not isinstance(metadata, TableMetadata):
        raise ModelExtractionError(f"{model.__qualname__} has invalid table metadata")
    return metadata


def column_metadata(items: Iterable[object]) -> ColumnMetadata:
    for item in items:
        if isinstance(item, ColumnMetadata):
            return item
        if isinstance(item, FieldInfo):
            nested = column_metadata(item.metadata)
            if nested != ColumnMetadata():
                return nested
    return ColumnMetadata()


def parse_reference(
    value: str | Reference,
    *,
    default_schema: str,
) -> Reference:
    if isinstance(value, Reference):
        return Reference(
            table=value.table,
            column=value.column,
            schema=value.schema or default_schema,
            on_delete=value.on_delete,
        )

    parts = value.split(".")
    if len(parts) == 2:
        table_name, column_name = parts
        return Reference(
            table=table_name,
            column=column_name,
            schema=default_schema,
        )
    if len(parts) == 3:
        schema_name, table_name, column_name = parts
        return Reference(
            table=table_name,
            column=column_name,
            schema=schema_name,
        )
    raise ModelExtractionError(
        f"foreign_key must look like 'table.column' or 'schema.table.column': {value!r}"
    )
