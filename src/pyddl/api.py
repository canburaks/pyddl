"""User-facing model API."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, ClassVar, TypeVar, cast, overload

from pydantic import BaseModel, ConfigDict
from pydantic import Field as PydanticField
from pydantic.fields import FieldInfo

from pyddl.registry import register_model

_T = TypeVar("_T", bound=type[object])
_UNSET = object()


class OnDeleteAction(str, Enum):
    CASCADE = "CASCADE"
    SET_NULL = "SET NULL"
    RESTRICT = "RESTRICT"
    NO_ACTION = "NO ACTION"
    SET_DEFAULT = "SET DEFAULT"


type OnDeleteInput = OnDeleteAction | str


@dataclass(frozen=True, slots=True)
class Reference:
    """Foreign-key target metadata."""

    table: str
    column: str = "id"
    schema: str | None = None
    on_delete: OnDeleteInput | None = None

    def __post_init__(self) -> None:
        if self.on_delete is not None:
            _validate_on_delete(self.on_delete)


@dataclass(frozen=True, slots=True)
class ColumnMetadata:
    """Database metadata attached to a model field."""

    name: str | None = None
    db_type: str | None = None
    primary_key: bool = False
    unique: bool = False
    nullable: bool | None = None
    foreign_key: str | Reference | None = None
    on_delete: OnDeleteInput | None = None
    default_sql: str | None = None


@dataclass(frozen=True, slots=True)
class TableMetadata:
    """Database metadata attached to a model class."""

    name: str | None = None
    schema: str | None = None


def Field(
    default: object = _UNSET,
    *,
    default_factory: Callable[[], object] | None = None,
    name: str | None = None,
    db_type: str | None = None,
    primary_key: bool = False,
    unique: bool = False,
    nullable: bool | None = None,
    foreign_key: str | Reference | None = None,
    on_delete: OnDeleteInput | None = None,
    default_sql: str | None = None,
    **pydantic_kwargs: object,
) -> Any:
    """Create a Pydantic field with PyDDL database metadata."""

    if on_delete is not None:
        _validate_on_delete(on_delete)

    if default is not _UNSET and default_factory is not None:
        raise TypeError("cannot specify both default and default_factory")

    metadata = ColumnMetadata(
        name=name,
        db_type=db_type,
        primary_key=primary_key,
        unique=unique,
        nullable=nullable,
        foreign_key=foreign_key,
        on_delete=on_delete,
        default_sql=default_sql,
    )
    field_kwargs = dict(pydantic_kwargs)
    if default_factory is not None:
        field_kwargs["default_factory"] = default_factory

    pydantic_field = cast(Callable[..., FieldInfo], PydanticField)
    if default is _UNSET:
        field_info = pydantic_field(**field_kwargs)
    else:
        field_info = pydantic_field(default, **field_kwargs)
    field_info.metadata.append(metadata)
    return field_info


class PyDDLModel(BaseModel):
    """Base class for Pydantic table models."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    __pyddl_table__: ClassVar[TableMetadata | None] = None

    def __init_subclass__(
        cls,
        *,
        table: bool = False,
        name: str | None = None,
        schema: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init_subclass__(**kwargs)
        cls.__pyddl_table__ = TableMetadata(name=name, schema=schema) if table else None
        if table:
            register_model(cls)


@overload
def table(__cls: _T, /) -> _T: ...


@overload
def table(
    *,
    name: str | None = None,
    schema: str | None = None,
) -> Callable[[_T], _T]: ...


def table(
    __cls: _T | None = None,
    /,
    *,
    name: str | None = None,
    schema: str | None = None,
) -> _T | Callable[[_T], _T]:
    """Mark a dataclass or class as a PyDDL table."""

    def decorate(cls: _T) -> _T:
        setattr(cls, "__pyddl_table__", TableMetadata(name=name, schema=schema))
        register_model(cls)
        return cls

    if __cls is None:
        return decorate
    return decorate(__cls)


def _validate_on_delete(value: OnDeleteInput) -> None:
    raw_value = getattr(value, "value", value)
    allowed = ("CASCADE", "SET NULL", "RESTRICT", "NO ACTION", "SET DEFAULT")
    if raw_value not in allowed:
        choices = ", ".join(sorted(allowed))
        raise ValueError(
            f"unsupported on_delete value {value!r}; expected one of {choices}"
        )
