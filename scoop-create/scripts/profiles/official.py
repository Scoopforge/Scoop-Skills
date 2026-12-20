# Profile fragment shared by all nine portable official Scoop buckets.

from sm_core import ARCH_ORDER, RULES

RULES["E007"] = (
    "error",
    "architecture exists but has no supported architecture entry",
)


# Official buckets may ship a 32bit-only architecture block, or 32bit + arm64
# without a 64bit entry. Keep the shared "empty or wrong type" guard but accept
# any supported architecture instead of hard-requiring 64bit.
def _rule_E007(state) -> None:
    manifest = state.manifest
    if manifest is None or "architecture" not in manifest:
        return
    arches = manifest["architecture"]
    if not isinstance(arches, dict) or not any(key in ARCH_ORDER for key in arches):
        state.add("E007", "architecture is empty or of the wrong type", "architecture")
