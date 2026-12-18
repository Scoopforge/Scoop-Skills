"""Runtime namespace for the unified Scoop manifest skill.

The shared implementation lives in sm_core.py; each bucket profile contributes
its overrides from profiles/<profile>.py. activate() builds a fresh namespace
per profile so function globals resolve exactly as they did in the standalone
forks. All CLI commands go through this module as ``import sm_lib as L``.
"""

from __future__ import annotations

from pathlib import Path

import sm_fragment

_HERE = Path(__file__).resolve().parent
PROFILES = ("main-plus", "extras-plus", "extras-cn")


def _read(rel: str) -> str:
    return (_HERE / rel).read_text(encoding="utf-8")


def activate(profile: str) -> None:
    """Replace this module's definitions with the requested profile's library."""
    if profile not in PROFILES:
        raise ValueError(
            f"unknown profile {profile!r}; choose from {', '.join(PROFILES)}"
        )
    ns: dict = {"__name__": "sm_lib.runtime", "__file__": str(_HERE / "sm_core.py")}
    exec(compile(_read("sm_core.py"), "sm_core.py", "exec"), ns)
    fragment = _HERE / "profiles" / f"{profile}.py"
    if fragment.exists():
        exec(compile(sm_fragment.fragment_source(fragment), str(fragment), "exec"), ns)
    # Rebind tables that captured function objects at core execution time.
    rebind = _HERE / "profiles" / profile / "rebind.py"
    exec(compile(sm_fragment.fragment_source(rebind), str(rebind), "exec"), ns)
    ns["ACTIVE_PROFILE"] = profile
    catalog = _HERE / "profiles" / "catalog_loader.py"
    exec(compile(sm_fragment.fragment_source(catalog), str(catalog), "exec"), ns)
    globals().update({k: v for k, v in ns.items() if k not in INTERNAL_KEYS})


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
