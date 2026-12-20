# Self-check overrides for the shared official-bucket profile.

import sm_lib as L
from sm_selftest import DUMMY, Checker


def check_profile(check: Checker, profile: str) -> None:
    """Official buckets must keep 32bit end-to-end, not just in the whitelist."""
    print("\n[profile] official buckets: 32bit support")
    catalog = L.load_recipes()
    param_docs = catalog.get("param_docs", {})
    check.expect(
        {"url32", "hash32"} <= set(param_docs),
        "param_docs document url32 and hash32",
        ", ".join(sorted(k for k in ("url32", "hash32") if k not in param_docs)),
    )
    check.expect(
        "32bit" in L.ARCH_ORDER and L.ARCH_PARAM.get("32bit") == "url32",
        "shared architecture maps include 32bit",
        ", ".join(L.ARCH_ORDER),
    )
    arches = L.arch_list("32bit+64bit+arm64")
    check.expect(
        arches == ["32bit", "64bit", "arm64"],
        "arch_list accepts all three architectures",
        ", ".join(arches),
    )
    spec = dict(
        DUMMY,
        arch="32bit+64bit",
        url32="https://example.com/app-9.9.9-32.zip",
        url64="https://example.com/app-9.9.9-x64.zip",
        hash32="2" * 64,
        hash64="3" * 64,
    )
    rendered = L.BUILDERS["github_portable_zip"](spec)
    block = rendered.get("architecture")
    check.expect(
        isinstance(block, dict) and set(block) == {"32bit", "64bit"},
        "a 32bit+64bit recipe renders both architecture entries",
        ", ".join(block) if isinstance(block, dict) else "<missing>",
    )
    if isinstance(block, dict) and "32bit" in block:
        entry = block["32bit"]
        check.expect(
            entry.get("url") == spec["url32"] and entry.get("hash") == spec["hash32"],
            "32bit entry carries url32 and hash32",
            str(entry.get("url")),
        )
