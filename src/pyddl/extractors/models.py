"""Convert supported Python models into schema IR."""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable, Mapping
from dataclasses import MISSING
from typing import TYPE_CHECKING, cast, get_type_hints

from pydantic.fields import FieldInfo

from pyddl.api import ColumnMetadata, PyDDLModel
from pyddl.domain.ir import (
    ColumnIR,
    ForeignKeyIR,
    PrimaryKeyIR,
    SchemaIR,
    TableIR,
    UniqueIR,
)
from pyddl.errors import ModelExtractionError
from pyddl.extractors.metadata import column_metadata, parse_reference, table_metadata
from pyddl.extractors.types import ResolvedAnnotation, resolve_annotation
from pyddl.naming import make_identifier, to_snake_case
from pyddl.postgres.types import postgres_type

if TYPE_CHECKING:
    from _typeshed import DataclassInstance


def extract_schema(
    models: Iterable[type[object]],
    *,
    default_schema: str = "public",
) -> SchemaIR:
    tables = tuple(
        extract_table(model, default_schema=default_schema)
        for model in sorted(
            models, key=lambda item: (item.__module__, item.__qualname__)
        )
    )
    return SchemaIR(schema=default_schema, tables=tables)


def extract_table(model: type[object], *, default_schema: str = "public") -> TableIR:
    metadata = table_metadata(model)
    if metadata is None:
        raise ModelExtractionError(
            f"{model.__qualname__} is not marked as a PyDDL table"
        )

    if issubclass(model, PyDDLModel):
        return _extract_pydantic_table(model, default_schema=default_schema)
    if dataclasses.is_dataclass(model):
        return _extract_dataclass_table(model, default_schema=default_schema)
    raise ModelExtractionError(f"{model.__qualname__} is not a supported model type")


def _extract_pydantic_table(
    model: type[PyDDLModel],
    *,
    default_schema: str,
) -> TableIR:
    table = table_metadata(model)
    if table is None:
        raise ModelExtractionError(f"{model.__qualname__} is not marked as a table")

    schema_name = table.schema or default_schema
    table_name = _table_name(model, table.name)
    columns: list[ColumnIR] = []
    column_meta: dict[str, ColumnMetadata] = {}

    for field_name, field_info in model.model_fields.items():
        metadata = column_metadata(field_info.metadata)
        column = _build_column(
            field_name=field_name,
            annotation=field_info.annotation,
            metadata_items=tuple(field_info.metadata),
            metadata=metadata,
        )
        columns.append(column)
        column_meta[column.name] = metadata

    return _build_table(
        schema_name=schema_name,
        table_name=table_name,
        columns=columns,
        column_meta=column_meta,
    )


def _extract_dataclass_table(
    model: type[object],
    *,
    default_schema: str,
) -> TableIR:
    table = table_metadata(model)
    if table is None:
        raise ModelExtractionError(f"{model.__qualname__} is not marked as a table")

    schema_name = table.schema or default_schema
    table_name = _table_name(model, table.name)
    type_hints = get_type_hints(model, include_extras=True)
    columns: list[ColumnIR] = []
    column_meta: dict[str, ColumnMetadata] = {}

    dataclass_model = cast("type[DataclassInstance]", model)
    for dataclass_field in dataclasses.fields(dataclass_model):
        annotation = type_hints.get(dataclass_field.name)
        if annotation is None:
            raise ModelExtractionError(
                f"{model.__qualname__}.{dataclass_field.name} is missing a type hint"
            )
        resolved = resolve_annotation(annotation)
        metadata_items = list(resolved.metadata)
        if isinstance(dataclass_field.default, FieldInfo):
            metadata_items.extend(dataclass_field.default.metadata)
        pyddl_metadata = dataclass_field.metadata.get("pyddl")
        if pyddl_metadata is not None:
            metadata_items.append(pyddl_metadata)
        if dataclass_field.default_factory is not MISSING and isinstance(
            dataclass_field.default_factory, FieldInfo
        ):
            metadata_items.extend(dataclass_field.default_factory.metadata)

        metadata = column_metadata(metadata_items)
        column = _build_column_from_resolved(
            field_name=dataclass_field.name,
            resolved=resolved,
            metadata=metadata,
        )
        columns.append(column)
        column_meta[column.name] = metadata

    return _build_table(
        schema_name=schema_name,
        table_name=table_name,
        columns=columns,
        column_meta=column_meta,
    )


def _build_column(
    *,
    field_name: str,
    annotation: object,
    metadata_items: tuple[object, ...],
    metadata: ColumnMetadata,
) -> ColumnIR:
    resolved = resolve_annotation(annotation, metadata_items=metadata_items)
    return _build_column_from_resolved(
        field_name=field_name,
        resolved=resolved,
        metadata=metadata,
    )


def _build_column_from_resolved(
    *,
    field_name: str,
    resolved: ResolvedAnnotation,
    metadata: ColumnMetadata,
) -> ColumnIR:
    nullable = resolved.nullable
    if metadata.nullable is not None:
        nullable = metadata.nullable
    if metadata.primary_key:
        nullable = False

    return ColumnIR(
        name=metadata.name or to_snake_case(field_name),
        data_type=postgres_type(resolved.annotation, metadata=metadata),
        nullable=nullable,
        default_sql=metadata.default_sql,
        source_name=field_name,
    )


def _build_table(
    *,
    schema_name: str,
    table_name: str,
    columns: Iterable[ColumnIR],
    column_meta: Mapping[str, ColumnMetadata],
) -> TableIR:
    table_columns = tuple(columns)
    primary_key_columns = tuple(
        column.name
        for column in table_columns
        if _metadata_for(column_meta, column.name).primary_key
    )
    primary_key = (
        PrimaryKeyIR(
            name=make_identifier(f"pk_{table_name}"),
            columns=primary_key_columns,
        )
        if primary_key_columns
        else None
    )

    uniques = tuple(
        UniqueIR(
            name=make_identifier(f"uq_{table_name}_{column.name}"),
            columns=(column.name,),
        )
        for column in table_columns
        if _metadata_for(column_meta, column.name).unique
    )

    foreign_keys: list[ForeignKeyIR] = []
    for column in table_columns:
        metadata = _metadata_for(column_meta, column.name)
        if metadata.foreign_key is None:
            continue
        reference = parse_reference(metadata.foreign_key, default_schema=schema_name)
        on_delete = _on_delete_value(metadata.on_delete or reference.on_delete)
        foreign_keys.append(
            ForeignKeyIR(
                name=make_identifier(
                    f"fk_{table_name}_{column.name}_{reference.table}_{reference.column}"
                ),
                columns=(column.name,),
                ref_schema=reference.schema or schema_name,
                ref_table=reference.table,
                ref_columns=(reference.column,),
                on_delete=on_delete,
            )
        )

    return TableIR(
        schema=schema_name,
        name=table_name,
        columns=table_columns,
        primary_key=primary_key,
        uniques=uniques,
        foreign_keys=tuple(foreign_keys),
    )


def _table_name(model: type[object], override: str | None) -> str:
    if override:
        return override
    tablename = getattr(model, "__tablename__", None)
    if isinstance(tablename, str):
        return tablename
    return to_snake_case(model.__name__)


def _on_delete_value(value: object) -> str | None:
    if value is None:
        return None
    return str(getattr(value, "value", value))


def _metadata_for(
    column_meta: Mapping[str, ColumnMetadata],
    column_name: str,
) -> ColumnMetadata:
    metadata = column_meta.get(column_name)
    if metadata is None:
        raise ModelExtractionError(f"{column_name} is missing column metadata")
    return metadata
