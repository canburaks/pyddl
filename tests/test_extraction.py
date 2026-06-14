from __future__ import annotations

import dataclasses
from typing import Annotated

from pyddl import Field, OnDeleteAction, PyDDLModel, Reference, table
from pyddl.extractors.models import extract_schema
from pyddl.registry import iter_models


def test_extracts_sqlmodel_like_pydantic_tables():
    class Team(PyDDLModel, table=True):
        id: int | None = Field(default=None, primary_key=True)
        name: str

    class User(PyDDLModel, table=True, name="users"):
        id: int | None = Field(default=None, primary_key=True)
        email: str = Field(unique=True)
        team_id: int | None = Field(
            default=None,
            foreign_key=Reference("team"),
            on_delete="SET NULL",
        )

    schema = extract_schema(iter_models())

    tables = schema.table_map()
    assert set(tables) == {"team", "users"}
    users = tables.get("users")
    assert users is not None
    columns = users.column_map()
    id_column = columns.get("id")
    email_column = columns.get("email")
    assert id_column is not None
    assert email_column is not None
    assert id_column.nullable is False
    assert email_column.data_type == "text"
    assert users.primary_key is not None
    assert users.primary_key.columns == ("id",)
    assert users.uniques[0].columns == ("email",)
    assert users.foreign_keys[0].ref_table == "team"
    assert users.foreign_keys[0].ref_columns == ("id",)
    assert users.foreign_keys[0].on_delete == "SET NULL"


def test_extracts_dataclass_tables():
    @table(name="accounts")
    @dataclasses.dataclass
    class Account:
        id: Annotated[int, Field(primary_key=True)]
        email: Annotated[str, Field(unique=True)]

    schema = extract_schema(iter_models(), default_schema="app")

    accounts = schema.table_map().get("accounts")
    assert accounts is not None
    assert accounts.schema == "app"
    assert accounts.primary_key is not None
    assert accounts.primary_key.columns == ("id",)
    assert accounts.uniques[0].columns == ("email",)


def test_extracts_string_foreign_key():
    class Team(PyDDLModel, table=True):
        id: int | None = Field(default=None, primary_key=True)

    class Hero(PyDDLModel, table=True):
        id: int | None = Field(default=None, primary_key=True)
        team_id: int = Field(foreign_key="team.id")

    schema = extract_schema(iter_models())

    hero = schema.table_map().get("hero")
    assert hero is not None
    assert hero.foreign_keys[0].columns == ("team_id",)
    assert hero.foreign_keys[0].ref_schema == "public"
    assert hero.foreign_keys[0].ref_table == "team"
    assert hero.foreign_keys[0].ref_columns == ("id",)


def test_extracts_enum_on_delete_action():
    class Team(PyDDLModel, table=True):
        id: int | None = Field(default=None, primary_key=True)

    class Hero(PyDDLModel, table=True):
        id: int | None = Field(default=None, primary_key=True)
        team_id: int | None = Field(
            default=None,
            foreign_key="team.id",
            on_delete=OnDeleteAction.CASCADE,
        )

    hero = extract_schema(iter_models()).table_map().get("hero")
    assert hero is not None
    assert hero.foreign_keys[0].on_delete == "CASCADE"
