"""Global model registry populated by the public API."""

from __future__ import annotations

_models: list[type[object]] = []


def register_model(model: type[object]) -> None:
    if model not in _models:
        _models.append(model)


def iter_models() -> tuple[type[object], ...]:
    return tuple(_models)


def clear_registry() -> None:
    _models.clear()
