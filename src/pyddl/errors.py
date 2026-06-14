"""PyDDL exceptions."""

from __future__ import annotations


class PyDDLError(Exception):
    """Base error for PyDDL."""


class ModelExtractionError(PyDDLError):
    """Raised when a Python model cannot be converted into IR."""


class UnsupportedTypeError(PyDDLError):
    """Raised when a Python type has no PostgreSQL mapping."""
