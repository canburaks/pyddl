"""Typing helpers for model extraction."""

from __future__ import annotations

import types
from dataclasses import dataclass
from typing import Annotated, Union, get_args, get_origin


@dataclass(frozen=True, slots=True)
class ResolvedAnnotation:
    annotation: object
    nullable: bool
    metadata: tuple[object, ...] = ()


def resolve_annotation(
    annotation: object,
    *,
    metadata_items: tuple[object, ...] = (),
) -> ResolvedAnnotation:
    metadata = list(metadata_items)
    current = annotation

    while get_origin(current) is Annotated:
        args = get_args(current)
        current = args[0]
        metadata.extend(args[1:])

    origin = get_origin(current)
    if origin in {Union, types.UnionType}:
        args = get_args(current)
        non_none_args = tuple(item for item in args if item is not type(None))
        if len(non_none_args) == 1 and len(non_none_args) != len(args):
            nested = resolve_annotation(
                non_none_args[0],
                metadata_items=tuple(metadata),
            )
            return ResolvedAnnotation(
                annotation=nested.annotation,
                nullable=True,
                metadata=nested.metadata,
            )

    return ResolvedAnnotation(
        annotation=current,
        nullable=False,
        metadata=tuple(metadata),
    )
