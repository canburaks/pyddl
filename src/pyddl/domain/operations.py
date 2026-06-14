"""Migration operation IR."""

from __future__ import annotations

from dataclasses import dataclass

from pyddl.domain.ir import ColumnIR, ConstraintIR, TableIR


@dataclass(frozen=True, slots=True)
class CreateTable:
    table: TableIR


@dataclass(frozen=True, slots=True)
class AddColumn:
    table: TableIR
    column: ColumnIR


@dataclass(frozen=True, slots=True)
class AddConstraint:
    table: TableIR
    constraint: ConstraintIR


MigrationOperation = CreateTable | AddColumn | AddConstraint


@dataclass(frozen=True, slots=True)
class UnsafeChange:
    kind: str
    message: str


@dataclass(frozen=True, slots=True)
class DiffResult:
    operations: tuple[MigrationOperation, ...]
    unsafe_changes: tuple[UnsafeChange, ...] = ()

    @property
    def has_changes(self) -> bool:
        return bool(self.operations or self.unsafe_changes)
