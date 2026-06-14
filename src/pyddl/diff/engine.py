"""Safe additive schema differ."""

from __future__ import annotations

from pyddl.domain.ir import ForeignKeyIR, SchemaIR, TableIR, UniqueIR
from pyddl.domain.operations import (
    AddColumn,
    AddConstraint,
    CreateTable,
    DiffResult,
    MigrationOperation,
    UnsafeChange,
)


def diff_schemas(desired: SchemaIR, actual: SchemaIR) -> DiffResult:
    operations: list[MigrationOperation] = []
    unsafe_changes: list[UnsafeChange] = []
    actual_tables = actual.table_map()

    for desired_table in desired.tables:
        actual_table = actual_tables.get(desired_table.name)
        if actual_table is None:
            operations.append(CreateTable(desired_table))
            continue

        table_operations, table_unsafe = _diff_existing_table(
            desired_table,
            actual_table,
        )
        operations.extend(table_operations)
        unsafe_changes.extend(table_unsafe)

    return DiffResult(
        operations=tuple(operations),
        unsafe_changes=tuple(unsafe_changes),
    )


def _diff_existing_table(
    desired: TableIR,
    actual: TableIR,
) -> tuple[list[MigrationOperation], list[UnsafeChange]]:
    operations: list[MigrationOperation] = []
    unsafe_changes: list[UnsafeChange] = []
    actual_columns = actual.column_map()
    desired_columns = desired.column_map()

    for desired_column in desired.columns:
        actual_column = actual_columns.get(desired_column.name)
        if actual_column is None:
            operations.append(AddColumn(desired, desired_column))
            continue

        if _normalize_sql(actual_column.data_type) != _normalize_sql(
            desired_column.data_type
        ):
            unsafe_changes.append(
                UnsafeChange(
                    kind="column_type_changed",
                    message=(
                        f"{desired.name}.{desired_column.name} type differs: "
                        f"database={actual_column.data_type}, "
                        f"model={desired_column.data_type}"
                    ),
                )
            )
        if actual_column.nullable != desired_column.nullable:
            unsafe_changes.append(
                UnsafeChange(
                    kind="column_nullability_changed",
                    message=(
                        f"{desired.name}.{desired_column.name} nullability differs: "
                        f"database={actual_column.nullable}, "
                        f"model={desired_column.nullable}"
                    ),
                )
            )
        if _normalize_default(actual_column.default_sql) != _normalize_default(
            desired_column.default_sql
        ):
            unsafe_changes.append(
                UnsafeChange(
                    kind="column_default_changed",
                    message=f"{desired.name}.{desired_column.name} default differs",
                )
            )

    for actual_column_name in actual_columns.keys() - desired_columns.keys():
        unsafe_changes.append(
            UnsafeChange(
                kind="column_removed",
                message=f"{desired.name}.{actual_column_name} exists in database only",
            )
        )

    operations.extend(_diff_constraints(desired, actual, unsafe_changes))
    return operations, unsafe_changes


def _diff_constraints(
    desired: TableIR,
    actual: TableIR,
    unsafe_changes: list[UnsafeChange],
) -> list[MigrationOperation]:
    operations: list[MigrationOperation] = []

    if desired.primary_key != actual.primary_key:
        if desired.primary_key is None:
            unsafe_changes.append(
                UnsafeChange(
                    kind="primary_key_removed",
                    message=f"{desired.name} has a database primary key not in model",
                )
            )
        elif actual.primary_key is None:
            operations.append(AddConstraint(desired, desired.primary_key))
        else:
            unsafe_changes.append(
                UnsafeChange(
                    kind="primary_key_changed",
                    message=f"{desired.name} primary key differs",
                )
            )

    actual_uniques = {_unique_key(unique) for unique in actual.uniques}
    for unique in desired.uniques:
        if _unique_key(unique) not in actual_uniques:
            operations.append(AddConstraint(desired, unique))
    desired_uniques = {_unique_key(unique) for unique in desired.uniques}
    for unique in actual.uniques:
        if _unique_key(unique) not in desired_uniques:
            unsafe_changes.append(
                UnsafeChange(
                    kind="unique_removed",
                    message=(
                        f"{desired.name} unique constraint {unique.name} "
                        "exists only in database"
                    ),
                )
            )

    actual_foreign_keys = {
        _foreign_key_key(foreign_key) for foreign_key in actual.foreign_keys
    }
    for foreign_key in desired.foreign_keys:
        if _foreign_key_key(foreign_key) not in actual_foreign_keys:
            operations.append(AddConstraint(desired, foreign_key))
    desired_foreign_keys = {
        _foreign_key_key(foreign_key) for foreign_key in desired.foreign_keys
    }
    for foreign_key in actual.foreign_keys:
        if _foreign_key_key(foreign_key) not in desired_foreign_keys:
            unsafe_changes.append(
                UnsafeChange(
                    kind="foreign_key_removed",
                    message=(
                        f"{desired.name} foreign key {foreign_key.name} "
                        "exists only in database"
                    ),
                )
            )

    return operations


def _unique_key(unique: UniqueIR) -> tuple[str, ...]:
    return unique.columns


def _foreign_key_key(
    foreign_key: ForeignKeyIR,
) -> tuple[tuple[str, ...], str, str, tuple[str, ...], str | None]:
    return (
        foreign_key.columns,
        foreign_key.ref_schema,
        foreign_key.ref_table,
        foreign_key.ref_columns,
        foreign_key.on_delete,
    )


def _normalize_sql(value: str) -> str:
    return " ".join(value.lower().split())


def _normalize_default(value: str | None) -> str | None:
    if value is None:
        return None
    return _normalize_sql(value)
