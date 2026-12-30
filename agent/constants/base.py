"""Read-only constant namespaces: the base that every constants class in the agent uses."""

from __future__ import annotations

from typing import Any, NoReturn


class ConstantError:
    """Messages raised when code tries to change or instantiate a constants class."""

    READ_ONLY = "{}.{} is a constant and cannot be changed"
    NOT_INSTANTIABLE = "{} holds constants and cannot be instantiated"


class ConstantNamespaceMeta(type):
    """Metaclass that freezes a constants class once it is defined, so no code can overwrite a shared value at runtime."""

    def __setattr__(cls, name: str, value: Any) -> NoReturn:
        raise AttributeError(ConstantError.READ_ONLY.format(cls.__name__, name))

    def __delattr__(cls, name: str) -> NoReturn:
        raise AttributeError(ConstantError.READ_ONLY.format(cls.__name__, name))

    def __call__(cls, *args: Any, **kwargs: Any) -> NoReturn:
        raise TypeError(ConstantError.NOT_INSTANTIABLE.format(cls.__name__))


class ConstantNamespace(metaclass=ConstantNamespaceMeta):
    """Base class for every group of constants (setting names, API fields, reply texts and so on)."""
