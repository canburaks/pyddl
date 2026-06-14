from __future__ import annotations

import pytest

from pyddl.registry import clear_registry


@pytest.fixture(autouse=True)
def clear_pyddl_registry() -> None:
    clear_registry()
    yield
    clear_registry()
