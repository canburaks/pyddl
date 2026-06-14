"""PostgreSQL schema introspection."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Protocol, Self, cast

from pyddl.domain.ir import (
    ColumnIR,
    ForeignKeyIR,
    PrimaryKeyIR,
    SchemaIR,
    TableIR,
    UniqueIR,
)


class PostgresIntrospector:
    """Load an existing PostgreSQL schema into PyDDL IR."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def load_schema(self, schema: str) -> SchemaIR:
        import psycopg

        with psycopg.connect(self._database_url) as connection:
            catalog_connection = cast(_Connection, connection)
            table_names = _load_table_names(catalog_connection, schema)
            columns = _load_columns(catalog_connection, schema)
            constraints = _load_constraints(catalog_connection, schema)

        tables = tuple(
            _build_table_from_catalog(
                schema=schema,
                table_name=table_name,
                columns=columns,
                constraints=constraints,
            )
            for table_name in table_names
        )
        return SchemaIR(schema=schema, tables=tables)


class _Cursor(Protocol):
    def __enter__(self) -> Self: ...

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...

    def execute(self, query: str, params: tuple[object, ...]) -> object: ...

    def fetchall(self) -> Sequence[tuple[object, ...]]: ...


class _Connection(Protocol):
    def cursor(self) -> _Cursor: ...


class _ConstraintBundle:
    def __init__(self) -> None:
        self.primary_key: PrimaryKeyIR | None = None
        self.uniques: list[UniqueIR] = []
        self.foreign_keys: list[ForeignKeyIR] = []


def _build_table_from_catalog(
    *,
    schema: str,
    table_name: str,
    columns: dict[str, tuple[ColumnIR, ...]],
    constraints: dict[str, _ConstraintBundle],
) -> TableIR:
    table_constraints = constraints.get(table_name, _ConstraintBundle())
    return TableIR(
        schema=schema,
        name=table_name,
        columns=columns.get(table_name, ()),
        primary_key=table_constraints.primary_key,
        uniques=tuple(table_constraints.uniques),
        foreign_keys=tuple(table_constraints.foreign_keys),
    )


def _load_table_names(connection: _Connection, schema: str) -> tuple[str, ...]:
    query = """
        select c.relname
        from pg_catalog.pg_class c
        join pg_catalog.pg_namespace n on n.oid = c.relnamespace
        where n.nspname = %s
          and c.relkind in ('r', 'p')
        order by c.relname
    """
    with connection.cursor() as cursor:
        cursor.execute(query, (schema,))
        return tuple(str(row[0]) for row in cursor.fetchall())


def _load_columns(
    connection: _Connection, schema: str
) -> dict[str, tuple[ColumnIR, ...]]:
    query = """
        select
            c.relname as table_name,
            a.attname as column_name,
            pg_catalog.format_type(a.atttypid, a.atttypmod) as data_type,
            not a.attnotnull as nullable,
            pg_catalog.pg_get_expr(ad.adbin, ad.adrelid) as default_sql
        from pg_catalog.pg_attribute a
        join pg_catalog.pg_class c on c.oid = a.attrelid
        join pg_catalog.pg_namespace n on n.oid = c.relnamespace
        left join pg_catalog.pg_attrdef ad
          on ad.adrelid = a.attrelid and ad.adnum = a.attnum
        where n.nspname = %s
          and c.relkind in ('r', 'p')
          and a.attnum > 0
          and not a.attisdropped
        order by c.relname, a.attnum
    """
    columns: dict[str, list[ColumnIR]] = {}
    with connection.cursor() as cursor:
        cursor.execute(query, (schema,))
        for (
            table_name,
            column_name,
            data_type,
            nullable,
            default_sql,
        ) in cursor.fetchall():
            table_key = str(table_name)
            table_columns = columns.get(table_key)
            if table_columns is None:
                table_columns = []
                columns[table_key] = table_columns
            table_columns.append(
                ColumnIR(
                    name=str(column_name),
                    data_type=str(data_type),
                    nullable=bool(nullable),
                    default_sql=str(default_sql) if default_sql is not None else None,
                )
            )
    return {table: tuple(table_columns) for table, table_columns in columns.items()}


def _load_constraints(
    connection: _Connection,
    schema: str,
) -> dict[str, _ConstraintBundle]:
    query = """
        select
            table_class.relname as table_name,
            constraint_info.conname as constraint_name,
            constraint_info.contype as constraint_type,
            array(
                select attr.attname
                from unnest(constraint_info.conkey) with ordinality key(attnum, ord)
                join pg_catalog.pg_attribute attr
                  on attr.attrelid = constraint_info.conrelid
                 and attr.attnum = key.attnum
                order by key.ord
            ) as columns,
            ref_namespace.nspname as ref_schema,
            ref_class.relname as ref_table,
            array(
                select attr.attname
                from unnest(constraint_info.confkey) with ordinality key(attnum, ord)
                join pg_catalog.pg_attribute attr
                  on attr.attrelid = constraint_info.confrelid
                 and attr.attnum = key.attnum
                order by key.ord
            ) as ref_columns,
            constraint_info.confdeltype as on_delete
        from pg_catalog.pg_constraint constraint_info
        join pg_catalog.pg_class table_class
          on table_class.oid = constraint_info.conrelid
        join pg_catalog.pg_namespace table_namespace
          on table_namespace.oid = table_class.relnamespace
        left join pg_catalog.pg_class ref_class
          on ref_class.oid = constraint_info.confrelid
        left join pg_catalog.pg_namespace ref_namespace
          on ref_namespace.oid = ref_class.relnamespace
        where table_namespace.nspname = %s
          and constraint_info.contype in ('p', 'u', 'f')
        order by table_class.relname, constraint_info.conname
    """
    bundles: dict[str, _ConstraintBundle] = {}
    with connection.cursor() as cursor:
        cursor.execute(query, (schema,))
        for row in cursor.fetchall():
            (
                table_name,
                constraint_name,
                constraint_type,
                columns,
                ref_schema,
                ref_table,
                ref_columns,
                on_delete,
            ) = row
            table_key = str(table_name)
            bundle = bundles.get(table_key)
            if bundle is None:
                bundle = _ConstraintBundle()
                bundles[table_key] = bundle
            column_names = _column_names(columns)
            if constraint_type == "p":
                bundle.primary_key = PrimaryKeyIR(
                    name=str(constraint_name),
                    columns=column_names,
                )
            elif constraint_type == "u":
                bundle.uniques.append(
                    UniqueIR(name=str(constraint_name), columns=column_names)
                )
            elif constraint_type == "f":
                if ref_schema is None or ref_table is None:
                    continue
                bundle.foreign_keys.append(
                    ForeignKeyIR(
                        name=str(constraint_name),
                        columns=column_names,
                        ref_schema=str(ref_schema),
                        ref_table=str(ref_table),
                        ref_columns=_column_names(ref_columns),
                        on_delete=_decode_on_delete(
                            str(on_delete) if on_delete is not None else None
                        ),
                    )
                )
    return bundles


def _column_names(value: object) -> tuple[str, ...]:
    return tuple(str(item) for item in cast(Iterable[object], value))


def _decode_on_delete(value: str | None) -> str | None:
    if value is None:
        return None
    return {
        "a": None,
        "r": "RESTRICT",
        "c": "CASCADE",
        "n": "SET NULL",
        "d": "SET DEFAULT",
    }.get(value)
