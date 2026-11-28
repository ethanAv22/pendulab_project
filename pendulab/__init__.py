"""pendulab: a symbolic physics sandbox, starting with a cart + inverted pendulum."""
from .symbolic import Component, Namespace, System
from .systems import available_systems, make_system, register_system

__version__ = "0.1.0"
__all__ = ["Component", "Namespace", "System", "available_systems", "make_system",
           "register_system", "__version__"]
