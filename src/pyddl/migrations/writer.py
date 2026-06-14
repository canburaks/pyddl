"""Versioned migration file writing."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from pyddl.domain.ir import SchemaIR
from pyddl.naming import slugify


@dataclass(frozen=True, slots=True)
class MigrationWriteResult:
    migration_path: Path
    ir_path: Path | None = None


def write_migration(
    *,
    migrations_dir: Path,
    message: str,
    sql: str,
    schema_ir: SchemaIR | None = None,
    emit_ir: bool = False,
    clock: Callable[[], datetime] | None = None,
) -> MigrationWriteResult:
    migrations_dir.mkdir(parents=True, exist_ok=True)
    now = clock() if clock is not None else datetime.now(UTC)
    timestamp = now.strftime("%Y%m%d%H%M%S")
    migration_path = migrations_dir / f"{timestamp}_{slugify(message)}.sql"
    migration_path.write_text(sql, encoding="utf-8")

    ir_path = None
    if emit_ir and schema_ir is not None:
        ir_path = migration_path.with_suffix(".ir.json")
        ir_path.write_text(
            json.dumps(asdict(schema_ir), indent=2, sort_keys=True),
            encoding="utf-8",
        )

    return MigrationWriteResult(migration_path=migration_path, ir_path=ir_path)
