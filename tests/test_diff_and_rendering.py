from __future__ import annotations

from pyddl.diff import diff_schemas
from pyddl.domain.ir import ColumnIR, PrimaryKeyIR, SchemaIR, TableIR
from pyddl.domain.operations import AddColumn, CreateTable
from pyddl.postgres.rendering import render_migration


def test_diff_creates_missing_table():
    desired = SchemaIR(
        schema="public",
        tables=(
            TableIR(
                schema="public",
                name="user",
                columns=(ColumnIR(name="id", data_type="integer", nullable=False),),
                primary_key=PrimaryKeyIR(name="pk_user", columns=("id",)),
            ),
        ),
    )
    actual = SchemaIR(schema="public", tables=())

    result = diff_schemas(desired, actual)

    assert isinstance(result.operations[0], CreateTable)
    sql = render_migration(result.operations)
    quote = chr(34)
    assert f"CREATE TABLE {quote}public{quote}.{quote}user{quote}" in sql
    assert f"CONSTRAINT {quote}pk_user{quote} PRIMARY KEY ({quote}id{quote})" in sql


def test_diff_adds_missing_column_and_reports_type_change():
    desired = SchemaIR(
        schema="public",
        tables=(
            TableIR(
                schema="public",
                name="user",
                columns=(
                    ColumnIR(name="id", data_type="integer", nullable=False),
                    ColumnIR(name="email", data_type="text", nullable=False),
                ),
            ),
        ),
    )
    actual = SchemaIR(
        schema="public",
        tables=(
            TableIR(
                schema="public",
                name="user",
                columns=(ColumnIR(name="id", data_type="bigint", nullable=False),),
            ),
        ),
    )

    result = diff_schemas(desired, actual)

    assert any(isinstance(operation, AddColumn) for operation in result.operations)
    assert result.unsafe_changes[0].kind == "column_type_changed"
    sql = render_migration(result.operations, result.unsafe_changes)
    quote = chr(34)
    assert (
        f"ALTER TABLE {quote}public{quote}.{quote}user{quote} "
        f"ADD COLUMN {quote}email{quote} text NOT NULL;"
    ) in sql
    assert "-- Manual actions required:" in sql
