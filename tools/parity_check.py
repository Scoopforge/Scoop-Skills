#!/usr/bin/env python3
"""Consistency gate for scoop-create and scoop-create-np.

Checks structure, runtime activation, catalogs, rule counts, docs and README
inventory for both packages. Offline, stdlib plus the skills' own library.
Exit 0 = consistent, 1 = drift/damage.
"""

from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CREATE_BUCKETS = (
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


def _create_aliases() -> dict[str, str]:
    aliases = {p: p for p in ("main-plus", "extras-plus", "extras-cn", "official")}
    aliases.update({name: "official" for name in CREATE_BUCKETS})
    return aliases


PACKAGES = (
    {
        "name": "scoop-create",
        "profiles": ("main-plus", "extras-plus", "extras-cn", "official"),
        "expected": {
            "main-plus": {"recipes": 17, "rules": 25},
            "extras-plus": {"recipes": 15, "rules": 23},
            "extras-cn": {"recipes": 15, "rules": 23},
            "official": {"recipes": 15, "rules": 23},
        },
        "skip_fragments": {"extras-plus"},
        "skip_cli": set(),
        "aliases": _create_aliases(),
        "builders_present": (),
        "builders_absent": ("github_exe_installer",),
        "profiles_absent": ("nonportable",),
    },
    {
        "name": "scoop-create-np",
        "profiles": ("np",),
        "expected": {"np": {"recipes": 16, "rules": 23}},
        "skip_fragments": set(),
        "skip_cli": {"np"},
        "aliases": {"np": "np", "nonportable": "np"},
        "builders_present": ("github_exe_installer", "github_msi"),
        "builders_absent": (),
        "profiles_absent": (),
    },
)


def _read(rel: str) -> str:
    try:
        return (ROOT / rel).read_text(encoding="utf-8")
    except FileNotFoundError, IsADirectoryError:
        return ""


def check_structure() -> list[str]:
    failures: list[str] = []
    for cfg in PACKAGES:
        name = cfg["name"]
        required = [
            f"{name}/SKILL.md",
            f"{name}/scripts/sm_core.py",
            f"{name}/scripts/sm_lib.py",
            f"{name}/scripts/scoop_manifest.py",
            f"{name}/scripts/sm_selftest.py",
            f"{name}/scripts/profiles/catalog_loader.py",
            f"{name}/assets/recipes-common.jsonc",
            f"{name}/references/lint-rules.md",
        ]
        for profile in cfg["profiles"]:
            required.append(f"{name}/assets/recipes-{profile}.jsonc")
            if profile in cfg["skip_fragments"]:
                continue
            required.extend(
                [
                    f"{name}/scripts/profiles/{profile}.py",
                    f"{name}/scripts/profiles/{profile}/rebind.py",
                    f"{name}/scripts/selftest_profiles/{profile}.py",
                ]
            )
            if profile not in cfg["skip_cli"]:
                required.append(f"{name}/scripts/cli_profiles/{profile}.py")
        failures.extend(
            f"[structure:{name}] missing {rel}"
            for rel in required
            if not (ROOT / rel).is_file()
        )
    return failures


def _purge_skill_modules() -> None:
    for mod in ("sm_lib", "sm_core", "sm_selftest", "scoop_manifest"):
        sys.modules.pop(mod, None)


def _check_package_runtime(cfg: dict) -> list[str]:
    name = cfg["name"]
    failures: list[str] = []
    scripts = str(ROOT / name / "scripts")
    sys.path.insert(0, scripts)
    try:
        _purge_skill_modules()
        L = importlib.import_module("sm_lib")
        for alias, want_profile in cfg["aliases"].items():
            try:
                L.activate(alias)
            except Exception as exc:  # noqa: BLE001
                failures.append(f"[runtime:{name}] {alias}: activation failed: {exc}")
                continue
            if want_profile != L.ACTIVE_PROFILE or alias != L.ACTIVE_BUCKET:
                failures.append(
                    f"[runtime:{name}] {alias}: got "
                    f"{L.ACTIVE_PROFILE}/{L.ACTIVE_BUCKET}, want {want_profile}/{alias}"
                )
        for profile in cfg["profiles"]:
            try:
                L.activate(profile)
            except Exception as exc:  # noqa: BLE001
                failures.append(f"[runtime:{name}] {profile}: activation failed: {exc}")
                continue
            catalog, index = L._load_recipes_catalog()
            want = cfg["expected"][profile]
            got_recipes = len(catalog["recipes"])
            if got_recipes != want["recipes"] or len(index) != want["recipes"]:
                failures.append(
                    f"[catalog:{name}] {profile}: {got_recipes} recipes, "
                    f"expected {want['recipes']}"
                )
            missing = [
                r["id"]
                for r in catalog["recipes"]
                if r.get("builder") not in L.BUILDERS
            ]
            if missing:
                failures.append(f"[catalog:{name}] {profile}: no builder for {missing}")
            if len(L.RULES) != want["rules"]:
                failures.append(
                    f"[rules:{name}] {profile}: {len(L.RULES)} rules, "
                    f"expected {want['rules']}"
                )
            if ("E012" in L.RULES) != (profile == "main-plus"):
                failures.append(f"[rules:{name}] {profile}: E012 in wrong profile")
            failures.extend(
                f"[builders:{name}] {builder} should be absent"
                for builder in cfg["builders_absent"]
                if builder in L.BUILDERS
            )
            failures.extend(
                f"[builders:{name}] {builder} is missing"
                for builder in cfg["builders_present"]
                if builder not in L.BUILDERS
            )
            failures.extend(
                f"[profiles:{name}] {bad} should not be listed"
                for bad in cfg["profiles_absent"]
                if bad in L.PROFILES
            )
    finally:
        if scripts in sys.path:
            sys.path.remove(scripts)
        _purge_skill_modules()
    return failures


def check_runtime() -> list[str]:
    failures: list[str] = []
    for cfg in PACKAGES:
        failures.extend(_check_package_runtime(cfg))
    return failures


def _check_package_docs(cfg: dict) -> list[str]:
    name = cfg["name"]
    failures: list[str] = []
    pkg = ROOT / name
    skill = _read(f"{name}/SKILL.md")
    if not skill:
        return [f"[docs:{name}] SKILL.md is missing or unreadable"]
    match = re.search(r"^name:\s*(\S+)", skill, re.MULTILINE)
    got = match.group(1) if match else "<missing>"
    if got != name:
        failures.append(f"[docs:{name}] frontmatter name is {got}")
    refs = sorted(p.name for p in (pkg / "references").glob("*.md"))
    missing = [r for r in refs if r not in skill]
    if missing:
        failures.append(f"[docs:{name}] SKILL.md does not index {missing}")
    jsons = [
        p.relative_to(ROOT).as_posix()
        for p in pkg.rglob("*.json")
        if "__pycache__" not in p.parts
    ]
    if jsons:
        failures.append(f"[docs:{name}] non-manifest .json in package: {jsons}")
    rules_doc = _read(f"{name}/references/lint-rules.md")
    for profile in cfg["profiles"]:
        section = re.search(
            rf"^## {re.escape(profile)}\s*$(.*?)(?=^## |\Z)",
            rules_doc,
            re.MULTILINE | re.DOTALL,
        )
        if not section:
            failures.append(f"[docs:{name}] lint-rules.md has no {profile} section")
            continue
        ids = set(re.findall(r"^\|\s*([EW]\d{3})\s*\|", section.group(1), re.MULTILINE))
        want = cfg["expected"][profile]["rules"]
        if len(ids) != want:
            failures.append(
                f"[docs:{name}] {profile}: {len(ids)} rules documented, expected {want}"
            )
    return failures


def check_docs() -> list[str]:
    failures: list[str] = []
    for cfg in PACKAGES:
        failures.extend(_check_package_docs(cfg))
    return failures


def check_inventory() -> list[str]:
    failures: list[str] = []
    for rel in ("README.md", "README.zh.md"):
        text = _read(rel)
        if not text:
            failures.append(f"[inventory] {rel} missing")
            continue
        failures.extend(
            f"[inventory] {rel} does not index {name}"
            for name in ("scoop-create", "scoop-create-np")
            if f"### {name}" not in text or f"[`{name}`](#{name})" not in text
        )
        failures.extend(
            f"[inventory] {rel} still indexes retired {old}"
            for old in ("scoop-main-plus", "scoop-extras-plus", "scoop-extras-cn")
            if f"[`{old}`](#" in text
        )
    return failures


def main() -> int:
    failures: list[str] = []
    failures += check_structure()
    failures += check_runtime()
    failures += check_docs()
    failures += check_inventory()
    for line in failures:
        print(f"FAIL {line}", file=sys.stderr)
    total = sum(len(cfg["profiles"]) for cfg in PACKAGES)
    print(f"\nparity: {len(failures)} failure(s) across {total} profiles")
    if failures:
        print("RESULT: drift detected -- repair the packages.", file=sys.stderr)
        return 1
    print("RESULT: both packages are consistent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
