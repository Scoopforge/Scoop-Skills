#!/usr/bin/env python3
"""Consistency gate for the unified scoop-create skill.

The skill is one package with three runtime bucket profiles. This gate replaces
the old fork-parity checker: instead of comparing byte-identical copies, it
verifies that every profile can be activated, that its catalog and rule set are
complete, that the merged documentation still indexes every reference, and that
both READMEs index the single package.

Pure filesystem + stdlib + the skill's own library; no network, no $Scoop writes.
Exit 0 = consistent, 1 = drift/damage.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "scoop-create"
PROFILES = ("main-plus", "extras-plus", "extras-cn")
EXPECTED = {
    "main-plus": {"recipes": 18, "rules": 25},
    "extras-plus": {"recipes": 16, "rules": 23},
    "extras-cn": {"recipes": 16, "rules": 23},
}


def _read(rel: str) -> str:
    try:
        return (ROOT / rel).read_text(encoding="utf-8")
    except FileNotFoundError, IsADirectoryError:
        return ""


def check_structure() -> list[str]:
    required = [
        "scoop-create/SKILL.md",
        "scoop-create/scripts/sm_core.py",
        "scoop-create/scripts/sm_lib.py",
        "scoop-create/scripts/sm_fragment.py",
        "scoop-create/scripts/scoop_manifest.py",
        "scoop-create/scripts/sm_selftest.py",
        "scoop-create/scripts/profiles/catalog_loader.py",
        "scoop-create/assets/recipes-common.jsonc",
        "scoop-create/references/lint-rules.md",
    ]
    for profile in PROFILES:
        required.append(f"scoop-create/assets/recipes-{profile}.jsonc")
        if profile == "extras-plus":
            continue  # the baseline profile has no override fragments
        required.extend(
            [
                f"scoop-create/scripts/profiles/{profile}.py",
                f"scoop-create/scripts/profiles/{profile}/rebind.py",
                f"scoop-create/scripts/cli_profiles/{profile}.py",
                f"scoop-create/scripts/selftest_profiles/{profile}.py",
            ]
        )
    return [
        f"[structure] missing {rel}" for rel in required if not (ROOT / rel).is_file()
    ]


def check_runtime() -> list[str]:
    failures: list[str] = []
    sys.path.insert(0, str(PKG / "scripts"))
    import sm_lib as L

    for profile in PROFILES:
        try:
            L.activate(profile)
        except Exception as exc:  # a broken fragment must fail the gate
            failures.append(f"[runtime] {profile}: activation failed: {exc}")
            continue
        bucket = L.DEFAULT_BUCKET_NAME if profile == "main-plus" else L.BUCKET_NAME
        if L.ACTIVE_PROFILE != profile or bucket != profile:
            failures.append(
                f"[runtime] {profile}: wrong active profile ({L.ACTIVE_PROFILE}/{bucket})"
            )
        catalog, index = L._load_recipes_catalog()
        want = EXPECTED[profile]
        if len(catalog["recipes"]) != want["recipes"] or len(index) != want["recipes"]:
            failures.append(
                f"[catalog] {profile}: {len(catalog['recipes'])} recipes, "
                f"expected {want['recipes']}"
            )
        missing_builders = [
            r["id"] for r in catalog["recipes"] if r.get("builder") not in L.BUILDERS
        ]
        if missing_builders:
            failures.append(f"[catalog] {profile}: no builder for {missing_builders}")
        if len(L.RULES) != want["rules"]:
            failures.append(
                f"[rules] {profile}: {len(L.RULES)} rules, expected {want['rules']}"
            )
        if ("E012" in L.RULES) != (profile == "main-plus"):
            failures.append(f"[rules] {profile}: E012 enabled in the wrong profile")
    return failures


def check_docs() -> list[str]:
    failures: list[str] = []
    skill = _read("scoop-create/SKILL.md")
    if not skill:
        return ["[docs] SKILL.md is missing or unreadable"]
    name = re.search(r"^name:\s*(\S+)", skill, re.MULTILINE)
    if not name or name.group(1) != "scoop-create":
        failures.append(
            f"[docs] frontmatter name is {name.group(1) if name else '<missing>'}"
        )
    refs = sorted(p.name for p in (PKG / "references").glob("*.md"))
    missing = [r for r in refs if r not in skill]
    if missing:
        failures.append(f"[docs] SKILL.md does not index {missing}")
    jsons = [
        p.relative_to(ROOT).as_posix()
        for p in PKG.rglob("*.json")
        if "__pycache__" not in p.parts
    ]
    if jsons:
        failures.append(f"[docs] non-manifest .json in package: {jsons}")
    # Each profile's rule set must be documented in its own reference section.
    rules_doc = _read("scoop-create/references/lint-rules.md")
    for profile in PROFILES:
        match = re.search(
            rf"^## {re.escape(profile)}\s*$(.*?)(?=^## |\Z)",
            rules_doc,
            re.MULTILINE | re.DOTALL,
        )
        if not match:
            failures.append(f"[docs] lint-rules.md has no {profile} section")
            continue
        ids = set(re.findall(r"^\|\s*([EW]\d{3})\s*\|", match.group(1), re.MULTILINE))
        want = EXPECTED[profile]["rules"]
        if len(ids) != want:
            failures.append(
                f"[docs] {profile}: {len(ids)} rules documented, expected {want}"
            )
    return failures


def check_inventory() -> list[str]:
    failures: list[str] = []
    for rel in ("README.md", "README.zh.md"):
        text = _read(rel)
        if not text:
            failures.append(f"[inventory] {rel} missing")
            continue
        if (
            "### scoop-create" not in text
            or "[`scoop-create`](#scoop-create)" not in text
        ):
            failures.append(f"[inventory] {rel} does not index scoop-create")
        for old in ("scoop-main-plus", "scoop-extras-plus", "scoop-extras-cn"):
            if f"[`{old}`](#" in text:
                failures.append(f"[inventory] {rel} still indexes retired {old}")
    return failures


def main() -> int:
    failures: list[str] = []
    failures += check_structure()
    failures += check_runtime()
    failures += check_docs()
    failures += check_inventory()
    for line in failures:
        print(f"FAIL {line}", file=sys.stderr)
    print(f"\nparity: {len(failures)} failure(s) across {len(PROFILES)} profiles")
    if failures:
        print("RESULT: drift detected — repair the package.", file=sys.stderr)
        return 1
    print("RESULT: unified package is consistent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
