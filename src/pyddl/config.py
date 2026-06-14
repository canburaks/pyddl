"""Configuration loading."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast


class ConfigError(ValueError):
    """Raised when PyDDL configuration is invalid."""


@dataclass(frozen=True, slots=True)
class PyDDLConfig:
    model_packages: tuple[str, ...]
    migrations_dir: Path
    database_url_env: str = "DATABASE_URL"
    postgres_schema: str = "public"

    def database_url(self) -> str | None:
        return os.environ.get(self.database_url_env)

    def with_postgres_schema(self, schema: str) -> PyDDLConfig:
        return replace(self, postgres_schema=schema)

    def with_migrations_dir(self, migrations_dir: Path) -> PyDDLConfig:
        return replace(self, migrations_dir=migrations_dir)


def load_config(config_path: Path | None = None) -> PyDDLConfig:
    path = config_path or Path("pyproject.toml")
    if not path.exists():
        raise ConfigError(f"config file not found: {path}")

    data = cast(Mapping[str, object], tomllib.loads(path.read_text(encoding="utf-8")))
    tool = data.get("tool")
    tool_config = tool.get("pyddl") if isinstance(tool, dict) else None
    if tool_config is None:
        raise ConfigError("missing [tool.pyddl] config")
    if not isinstance(tool_config, dict):
        raise ConfigError("[tool.pyddl] must be a table")

    return _parse_tool_config(
        cast(Mapping[str, object], tool_config), base_dir=path.parent
    )


def _parse_tool_config(raw: Mapping[str, object], *, base_dir: Path) -> PyDDLConfig:
    model_packages = raw.get("model_packages")
    if not isinstance(model_packages, list) or not all(
        isinstance(item, str) for item in model_packages
    ):
        raise ConfigError("tool.pyddl.model_packages must be a list of strings")

    migrations_dir = raw.get("migrations_dir")
    if not isinstance(migrations_dir, str) or not migrations_dir:
        raise ConfigError("tool.pyddl.migrations_dir must be a non-empty string")

    database_url_env = raw.get("database_url_env", "DATABASE_URL")
    if not isinstance(database_url_env, str) or not database_url_env:
        raise ConfigError("tool.pyddl.database_url_env must be a non-empty string")

    postgres_schema = raw.get("postgres_schema", "public")
    if not isinstance(postgres_schema, str) or not postgres_schema:
        raise ConfigError("tool.pyddl.postgres_schema must be a non-empty string")

    migration_path = Path(migrations_dir)
    if not migration_path.is_absolute():
        migration_path = base_dir / migration_path

    return PyDDLConfig(
        model_packages=tuple(model_packages),
        migrations_dir=migration_path,
        database_url_env=database_url_env,
        postgres_schema=postgres_schema,
    )
