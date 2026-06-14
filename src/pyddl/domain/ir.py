"""Pure schema intermediate representation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ColumnIR:
    name: str
    data_type: str
    nullable: bool
    default_sql: str | None = None
    source_name: str | None = None


@dataclass(frozen=True, slots=True)
class PrimaryKeyIR:
    name: str
    columns: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class UniqueIR:
    name: str
    columns: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ForeignKeyIR:
    name: str
    columns: tuple[str, ...]
    ref_schema: str
    ref_table: str
    ref_columns: tuple[str, ...]
    on_delete: str | None = None


ConstraintIR = PrimaryKeyIR | UniqueIR | ForeignKeyIR


@dataclass(frozen=True, slots=True)
class TableIR:
    schema: str
    name: str
    columns: tuple[ColumnIR, ...]
    primary_key: PrimaryKeyIR | None = None
    uniques: tuple[UniqueIR, ...] = ()
    foreign_keys: tuple[ForeignKeyIR, ...] = ()

    def column_map(self) -> dict[str, ColumnIR]:
        return {column.name: column for column in self.columns}

    def constraints(self) -> tuple[ConstraintIR, ...]:
        constraints: list[ConstraintIR] = []
        if self.primary_key is not None:
            constraints.append(self.primary_key)
        constraints.extend(self.uniques)
        constraints.extend(self.foreign_keys)
        return tuple(constraints)


@dataclass(frozen=True, slots=True)
class SchemaIR:
    schema: str
    tables: tuple[TableIR, ...]

    def table_map(self) -> dict[str, TableIR]:
        return {table.name: table for table in self.tables}
