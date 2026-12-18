"""Runtime namespace for the unified Scoop manifest skill.

The shared implementation lives in sm_core.py; each bucket profile contributes
its overrides from profiles/<profile>.py. activate() builds a fresh namespace
per profile so function globals resolve exactly as they did in the standalone
forks. All CLI commands go through this module as ``import sm_lib as L``.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

_HERE = Path(__file__).resolve().parent
PROFILES = ("main-plus", "extras-plus", "extras-cn")


def __getattr__(name: str):
    # Public names are injected by activate(); this PEP 562 fallback tells
    # static analyzers the module has dynamic members (runtime behavior is
    # unchanged: missing attributes still raise AttributeError).
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _exec_file(path: Path, namespace: dict) -> None:
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), namespace)


def _fresh_core() -> types.ModuleType:
    """Execute sm_core.py into a new module object for one activation."""
    core = types.ModuleType("sm_core")
    core.__file__ = str(_HERE / "sm_core.py")
    core.__package__ = ""
    _exec_file(_HERE / "sm_core.py", core.__dict__)
    return core


def activate(profile: str) -> None:
    """Replace this module's definitions with the requested profile's library."""
    if profile not in PROFILES:
        raise ValueError(
            f"unknown profile {profile!r}; choose from {', '.join(PROFILES)}"
        )
    core = _fresh_core()
    namespace = core.__dict__
    # Fragments import core globals by name (`from sm_core import ...`) while
    # they are exec'd into this same namespace, so the module must be visible
    # in sys.modules for the duration of the activation.
    saved = sys.modules.get("sm_core")
    sys.modules["sm_core"] = core
    try:
        fragment = _HERE / "profiles" / f"{profile}.py"
        if fragment.exists():
            _exec_file(fragment, namespace)
        # Rebind tables that captured function objects at core execution time.
        _exec_file(_HERE / "profiles" / profile / "rebind.py", namespace)
        namespace["ACTIVE_PROFILE"] = profile
        _exec_file(_HERE / "profiles" / "catalog_loader.py", namespace)
    finally:
        if saved is None:
            sys.modules.pop("sm_core", None)
        else:
            sys.modules["sm_core"] = saved
    globals().update({k: v for k, v in namespace.items() if k not in INTERNAL_KEYS})


INTERNAL_KEYS = frozenset(
    {
        "__name__",
        "__file__",
        "__builtins__",
        "__doc__",
        "__package__",
        "__loader__",
        "__spec__",
        "__cached__",
    }
)

activate("extras-plus")
