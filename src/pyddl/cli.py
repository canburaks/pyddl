"""Command-line interface."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from pyddl.config import load_config
from pyddl.pipeline import generate_migration


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pyddl")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="generate a migration")
    generate.add_argument(
        "--message",
        "-m",
        default="schema changes",
        help="migration filename message",
    )
    generate.add_argument("--config", type=Path, help="path to pyproject.toml")
    generate.add_argument("--database-url", help="PostgreSQL connection URL")
    generate.add_argument("--schema", help="PostgreSQL schema override")
    generate.add_argument("--migrations-dir", type=Path, help="migration directory")
    generate.add_argument(
        "--emit-ir",
        action="store_true",
        help="write desired schema IR beside the migration",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    config = load_config(args.config)
    if args.schema:
        config = config.with_postgres_schema(args.schema)
    if args.migrations_dir:
        config = config.with_migrations_dir(args.migrations_dir)

    result = generate_migration(
        config=config,
        message=args.message,
        database_url=args.database_url,
        emit_ir=args.emit_ir,
    )

    if result.migration_path is None:
        print("No schema changes detected.")
    else:
        print(f"Generated migration: {result.migration_path}")
        if result.ir_path is not None:
            print(f"Generated IR: {result.ir_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
