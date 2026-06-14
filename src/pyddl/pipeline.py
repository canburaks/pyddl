"""Compiler pipeline orchestration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from pyddl.config import ConfigError, PyDDLConfig
from pyddl.diff import diff_schemas
from pyddl.domain.ir import SchemaIR
from pyddl.domain.operations import DiffResult
from pyddl.extractors import extract_schema, import_model_packages
from pyddl.migrations import write_migration
from pyddl.postgres.introspection import PostgresIntrospector
from pyddl.postgres.rendering import render_migration
from pyddl.registry import iter_models


class SchemaIntrospector(Protocol):
    def load_schema(self, schema: str) -> SchemaIR: ...


@dataclass(frozen=True, slots=True)
class GenerationResult:
    desired_schema: SchemaIR
    actual_schema: SchemaIR
    diff: DiffResult
    migration_path: Path | None
    ir_path: Path | None
    sql: str


def generate_migration(
    *,
    config: PyDDLConfig,
    message: str,
    database_url: str | None = None,
    emit_ir: bool = False,
    introspector: SchemaIntrospector | None = None,
    clock: Callable[[], datetime] | None = None,
) -> GenerationResult:
    import_model_packages(config.model_packages)

    desired_schema = extract_schema(
        iter_models(),
        default_schema=config.postgres_schema,
    )
    actual_schema = _load_actual_schema(
        config=config,
        database_url=database_url,
        introspector=introspector,
    )
    diff = diff_schemas(desired_schema, actual_schema)
    if not diff.has_changes:
        return GenerationResult(
            desired_schema=desired_schema,
            actual_schema=actual_schema,
            diff=diff,
            migration_path=None,
            ir_path=None,
            sql="",
        )

    sql = render_migration(diff.operations, diff.unsafe_changes)
    write_result = write_migration(
        migrations_dir=config.migrations_dir,
        message=message,
        sql=sql,
        schema_ir=desired_schema,
        emit_ir=emit_ir,
        clock=clock,
    )

    return GenerationResult(
        desired_schema=desired_schema,
        actual_schema=actual_schema,
        diff=diff,
        migration_path=write_result.migration_path,
        ir_path=write_result.ir_path,
        sql=sql,
    )


def _load_actual_schema(
    *,
    config: PyDDLConfig,
    database_url: str | None,
    introspector: SchemaIntrospector | None,
) -> SchemaIR:
    if introspector is not None:
        return introspector.load_schema(config.postgres_schema)

    resolved_database_url = database_url or config.database_url()
    if not resolved_database_url:
        raise ConfigError(
            f"database URL not provided; set {config.database_url_env} "
            "or pass --database-url"
        )
    return PostgresIntrospector(resolved_database_url).load_schema(
        config.postgres_schema
    )
