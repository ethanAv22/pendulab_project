"""Plugin-style registry: ``@register_system("name")`` on a factory function."""
from __future__ import annotations

from typing import Callable

from ..symbolic import System

_FACTORIES: dict[str, Callable[..., System]] = {}


def register_system(name: str):
    """Decorator registering a ``factory(**kwargs) -> System`` under ``name``."""
    def deco(factory: Callable[..., System]) -> Callable[..., System]:
        if name in _FACTORIES:
            raise ValueError(f"system {name!r} already registered")
        _FACTORIES[name] = factory
        return factory
    return deco


def make_system(name: str, **kwargs) -> System:
    try:
        return _FACTORIES[name](**kwargs)
    except KeyError:
        raise KeyError(f"unknown system {name!r}; available: {available_systems()}") from None


def available_systems() -> list[str]:
    return sorted(_FACTORIES)
