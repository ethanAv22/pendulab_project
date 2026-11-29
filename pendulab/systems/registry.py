# Lets you register system-builder functions by name using @register_system("name").
from __future__ import annotations

from typing import Callable

from ..symbolic import System

_FACTORIES: dict[str, Callable[..., System]] = {}


def register_system(name: str):
    # Decorator that saves a system-builder function under name so it can be looked up later.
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
