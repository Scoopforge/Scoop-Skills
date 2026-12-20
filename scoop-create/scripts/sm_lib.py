"""Runtime namespace for the unified Scoop manifest skill.

The shared implementation lives in sm_core.py; each bucket profile contributes
its overrides from profiles/<profile>.py. activate() builds a fresh namespace
per profile so function globals resolve exactly as they did in the standalone
forks. All CLI commands go through this module as ``import sm_lib as L``.
"""

from __future__ import annotations

import contextlib
import importlib.machinery
import sys
import types
from collections.abc import Generator
from pathlib import Path

_HERE = Path(__file__).resolve().parent
# The three maintained bucket profiles and the nine portable buckets shipped in
# Scoop's buckets.json. All official buckets share one profile: they differ in
# content, not in manifest shape or README handling. The official nonportable
# bucket (administrator-rights manifests) lives in the sibling scoop-create-np.
OFFICIAL_BUCKETS = (
    "main",
    "extras",
    "versions",
    "nirsoft",
    "sysinternals",
    "php",
    "nerd-fonts",
    "java",
    "games",
)
OFFICIAL_PROFILE = "official"
BUCKET_PROFILES = dict.fromkeys(OFFICIAL_BUCKETS, OFFICIAL_PROFILE)
PROFILES = (
    "main-plus",
    "extras-plus",
    "extras-cn",
    OFFICIAL_PROFILE,
    *OFFICIAL_BUCKETS,
)


def canonical_profile(profile: str) -> str:
    """Return the profile whose files implement *profile* (an official bucket alias)."""
    return BUCKET_PROFILES.get(profile, profile)


def bucket_choices() -> str:
    """Comma-separated bucket names for error messages and --help."""
    return ", ".join(PROFILES)


def __getattr__(name: str):
    # Public names are injected by activate(); this PEP 562 fallback tells
    # static analyzers the module has dynamic members (runtime behavior is
    # unchanged: missing attributes still raise AttributeError).
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


@contextlib.contextmanager
def _no_bytecode() -> Generator[None]:
    """Keep loading skill files from writing __pycache__ into the package."""
    saved = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        yield
    finally:
        sys.dont_write_bytecode = saved


def _exec_file(module: types.ModuleType, path: Path) -> None:
    """Run one source file into *module*'s namespace, like its own module."""
    loader = importlib.machinery.SourceFileLoader(module.__name__, str(path))
    with _no_bytecode():
        loader.exec_module(module)


def _fresh_core() -> types.ModuleType:
    """Execute sm_core.py into a new module object for one activation."""
    core = types.ModuleType("sm_core")
    core.__file__ = str(_HERE / "sm_core.py")
    core.__package__ = ""
    _exec_file(core, _HERE / "sm_core.py")
    return core


def activate(profile: str) -> None:
    """Replace this module's definitions with the requested profile's library."""
    if profile not in PROFILES and profile != OFFICIAL_PROFILE:
        raise ValueError(f"unknown profile {profile!r}; choose from {bucket_choices()}")
    key = canonical_profile(profile)
    core = _fresh_core()
    namespace = core.__dict__
    # Fragments import core globals by name (`from sm_core import ...`) while
    # they are exec'd into this same namespace, so the module must be visible
    # in sys.modules for the duration of the activation.
    saved = sys.modules.get("sm_core")
    sys.modules["sm_core"] = core
    try:
        fragment = _HERE / "profiles" / f"{key}.py"
        if fragment.exists():
            _exec_file(core, fragment)
        # Rebind tables that captured function objects at core execution time.
        _exec_file(core, _HERE / "profiles" / key / "rebind.py")
        namespace["ACTIVE_PROFILE"] = key
        namespace["ACTIVE_BUCKET"] = profile
        _exec_file(core, _HERE / "profiles" / "catalog_loader.py")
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
