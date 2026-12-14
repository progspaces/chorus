from dataclasses import dataclass, field
from typing import Any

from .exchange import Message


@dataclass
class Call(Message):
    handler_id: int
    name: str
    args: tuple[Any, ...] = ()
    kwargs: dict[str, Any] = field(default_factory=dict)


@dataclass
class Success(Message):
    result: Any


@dataclass
class Error(Message):
    reason: Any


@dataclass
class Kill(Message):
    pass
