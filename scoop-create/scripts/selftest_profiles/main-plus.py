# Self-check overrides for main-plus.

import json
import os
import re
import tempfile
from collections import OrderedDict
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sm_lib as L
    from sm_selftest import DUMMY, Checker


def check_recipes(check: Checker) -> None:
    print("\n[1] recipe catalog, builders and architecture policy")
    catalog = L.load_recipes()
    param_docs = catalog.get("param_docs", {})
    recipes = catalog["recipes"]
    check.expect(
        bool(recipes), "recipe catalog is not empty", f"{len(recipes)} recipes"
    )

    ids = [r["id"] for r in recipes]
    check.expect(len(ids) == len(set(ids)), "recipe ids are unique")
    check.expect(
        catalog.get("default_recipe") in ids,
        "default_recipe points at an existing recipe",
        str(catalog.get("default_recipe")),
    )
    check.expect(
        len(catalog.get("summary_sections", [])) > 0, "declares README sections"
    )

    builders_used: set[str] = set()
    structure_ok = True
    for recipe in recipes:
        for field in ("id", "label", "when", "builder", "required", "refs"):
            if field not in recipe:
                check.fail(f"recipe {recipe.get('id')} lacks field {field}")
                structure_ok = False
        builder = recipe.get("builder")
        builders_used.add(builder)
        if builder not in L.BUILDERS:
            check.fail(
                f"recipe {recipe['id']} has no implementation for builder '{builder}'"
            )
            structure_ok = False
        for key in recipe.get("required", []):
            if key not in param_docs:
                check.fail(
                    f"required parameter '{key}' of recipe {recipe['id']} is not documented in param_docs"
                )
                structure_ok = False
    if structure_ok:
        check.ok("every recipe is well-formed and every builder is implemented")

    unimplemented = sorted(set(L.BUILDERS) - builders_used)
    check.expect(
        not unimplemented, "no orphan builders", ", ".join(unimplemented) or "0"
    )

    # 32bit was deliberately dropped: this bucket ships 64bit and arm64 only, so
    # the whitelist, the parameter maps and every recipe must agree on that.
    check.expect(
        list(L.ARCH_ORDER) == ["64bit", "arm64"],
        "the architecture whitelist is 64bit + arm64",
        ", ".join(L.ARCH_ORDER),
    )
    stale_maps = sorted(
        key
        for mapping in (L.ARCH_PARAM, L.ARCH_HASH_PARAM)
        for key in mapping
        if key not in L.ARCH_ORDER
    )
    check.expect(
        not stale_maps,
        "every url/hash parameter map key is a supported architecture",
        ", ".join(stale_maps),
    )
    for value in ("32bit", "64bit+32bit"):
        try:
            L.arch_list(value)
        except L.SmError:
            check.ok(f"arch_list rejects {value!r}")
        else:
            check.fail(f"arch_list accepted {value!r}, but 32bit is not supported")
    try:
        pair = L.arch_list("64bit+arm64")
    except L.SmError as exc:
        check.fail("arch_list rejects the supported pair 64bit+arm64", str(exc))
    else:
        check.expect(
            pair == ["64bit", "arm64"],
            "arch_list still accepts 64bit+arm64",
            ", ".join(pair),
        )

    params = {
        key
        for recipe in recipes
        for key in (*recipe.get("required", []), *recipe.get("optional", []))
    }
    check.expect(
        not {k for k in params if k.endswith("32")},
        "no recipe declares a 32bit parameter",
        ", ".join(sorted(k for k in params if k.endswith("32"))),
    )
    check.expect(
        "url_arm64" in params and "hash_arm64" in params,
        "arm64 survived the 32bit removal",
        f"{len([k for k in params if k.endswith('arm64')])} arm64 parameters declared",
    )


def check_render(check: Checker) -> None:
    print("\n[2] recipe rendering (offline, virtual parameters)")
    catalog = L.load_recipes()
    for recipe in catalog["recipes"]:
        # Render from the recipe's own declared parameters only: if a builder
        # needs something that neither `required` nor `optional` mentions, that
        # is a catalog bug and this group is where it should surface.
        declared = set(recipe.get("required", [])) | set(recipe.get("optional", []))
        spec = {key: value for key, value in DUMMY.items() if key in declared}
        spec["name"] = "selftest-app"
        spec["recipe"] = recipe["id"]
        try:
            manifest = L.build_manifest(spec)
        except L.SmError as exc:
            check.fail(
                f"{recipe['id']} failed to render", str(exc).replace("\n", " / ")
            )
            continue
        text = L.dumps_manifest(manifest)
        try:
            reparsed = json.loads(text, object_pairs_hook=OrderedDict)
        except json.JSONDecodeError as exc:
            check.fail(f"{recipe['id']} produced invalid JSON", str(exc))
            continue
        findings = L.lint_manifest_text(text, str(spec["name"]))
        errors = [f for f in findings if f.severity == "error"]
        if errors:
            check.fail(
                f"{recipe['id']} output failed self-check",
                "; ".join(f"{f.rule} {f.message}" for f in errors),
            )
            continue
        keys = list(reparsed.keys())
        if keys != L._sorted_by(keys, L.CANONICAL_ORDER):
            check.fail(
                f"{recipe['id']} top-level key order is not canonical", f"{keys}"
            )
            continue
        check.ok(
            f"{recipe['id']}",
            f"{len(keys)} top-level fields from {len(spec) - 2} declared parameters",
        )


def check_repo(check: Checker, repo: Path) -> None:
    bucket = L.bucket_dir(repo)
    files = sorted(bucket.glob("*.json"))
    print(f"\n[5] repo round-trip consistency ({repo.name})")
    if not files:
        check.fail("no manifests under bucket/")
        return

    drift: list[str] = [
        path.stem
        for path in files
        if L.dumps_manifest(L.load_manifest(path), preserve_order=True).encode("utf-8")
        != path.read_bytes()
    ]
    if drift:
        check.warn(
            "formatting differs from the standard (update keeps the original order and will not touch them)",
            ", ".join(drift),
        )
    else:
        check.ok(f"{len(files)} manifests round-trip byte-identically")

    print("\n[6] README summary table round-trip")
    readme_path = repo / "README.md"
    if not readme_path.is_file():
        check.warn("no README.md at the repo root, skipping")
        return
    text = readme_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    tables = L.parse_summary(text)
    if not tables:
        check.fail("could not parse any summary table")
        return
    mismatched = []
    for table in tables:
        located = L._locate_summary_table(lines, table.section)
        if located is None:
            mismatched.append(f"{table.section} (not located)")
            continue
        start, _sep, end = located
        rendered = L._render_table(table.header, table.rows, table.widths)
        actual = lines[start:end]
        if actual == rendered:
            continue
        first = next(
            (
                f"line {i}: want {want!r} got {got!r}"
                for i, (got, want) in enumerate(zip(actual, rendered))
                if got != want
            ),
            f"{len(actual)} lines vs {len(rendered)} rendered",
        )
        mismatched.append(f"{table.section} -> {first[:160]}")
    detail = "; ".join(mismatched)
    if mismatched:
        detail += (
            " | tables in this README use a different header alignment than "
            "the current renderer; running `update` on one app rewrites its "
            "table into the expected layout, or reformat the README by hand"
        )
    check.expect(
        not mismatched,
        f"{len(tables)} summary tables round-trip identically",
        detail if mismatched else "the centering algorithm matches this repo exactly",
    )

    probe = {L.APP_COLUMN: L.app_cell("__selftest__", "https://example.com")}
    updated, _msg = L.insert_summary_row(text, tables[0].section, probe)
    check.expect(
        updated != text, "inserting a row changes the text (the write path works)"
    )
    _reverted, _msg2 = L.insert_summary_row(updated, tables[0].section, probe)
    check.expect(_reverted == updated, "inserting the same row twice is idempotent")

    # This repo's table is App / Language / Auto-Update ?, so a row builder that
    # assumed the Extras-Plus trio would quietly move the language into the
    # auto-update cell. Re-syncing an untouched row must be a byte-for-byte no-op.
    if tables[0].rows:
        first = list(tables[0].rows[0])
        again, _msg3 = L.insert_summary_row(
            text, tables[0].section, {L.APP_COLUMN: first[0]}
        )
        after = list(L.parse_summary(again)[0].rows[0])
        ok = again == text and after == first
        check.expect(
            ok,
            "re-syncing a row is a no-op, so unowned columns survive",
            "" if ok else f"{first} -> {after}",
        )


def check_lint_baseline(check: Checker, repo: Path) -> None:
    print("\n[7] full lint baseline")
    readme = (
        (repo / "README.md").read_text(encoding="utf-8")
        if (repo / "README.md").is_file()
        else None
    )
    files = sorted(L.bucket_dir(repo).glob("*.json"))
    errors = 0
    warnings = 0
    error_detail: list[str] = []
    for path in files:
        raw = path.read_bytes().decode("utf-8", "replace")
        findings = L.lint_manifest_text(raw, path.stem, readme_text=readme)
        for finding in findings:
            if finding.severity == "error":
                errors += 1
                error_detail.append(f"{path.stem}: {finding.rule} {finding.message}")
            else:
                warnings += 1
    print(
        f"      baseline: {len(files)} manifests, {errors} errors, {warnings} warnings"
    )
    if errors:
        for line in error_detail[:10]:
            print(f"        · {line}")
    # The bucket is external data maintained outside this skill package: its
    # manifests can acquire error-level findings at any time. Keep reporting
    # them loudly, but do not fail a package self-test on data we do not own.
    if errors:
        check.warn(
            "external bucket has error-level findings (not owned by this package)",
            f"{errors} errors; see the details above",
        )
    else:
        check.ok("the existing bucket has no error-level findings")


def _mkrepo(path: Path) -> None:
    """The minimum that satisfies is_repo_root(): a bucket/ dir and a README.md."""
    (path / "bucket").mkdir(parents=True, exist_ok=True)
    (path / "README.md").write_text("# fake repo\n", encoding="utf-8")


def check_paths(check: Checker) -> None:
    """The $Scoop contract: read from the environment, never expanded into the skill."""
    print("\n[4] path resolution policy")

    # Nothing in the package may hold the resolved path. The same package has to
    # work on a machine where Scoop lives elsewhere, so a literal here is a latent
    # bug rather than a default worth keeping.
    literal = re.compile(r"[A-Za-z]:[\\/].*[\\/]buckets[\\/]")
    baked: list[str] = []
    for source in sorted(L.skill_root().rglob("*")):
        if not source.is_file() or source.suffix not in {".md", ".py", ".jsonc"}:
            continue
        for lineno, line in enumerate(
            source.read_text(encoding="utf-8").splitlines(), 1
        ):
            if literal.search(line):
                baked.append(f"{source.relative_to(L.skill_root())}:{lineno}")
    check.expect(
        not baked,
        "no expanded $Scoop path is baked into the skill",
        ", ".join(baked) if baked else "$Scoop appears only as the variable",
    )

    check.expect(
        L.DEFAULT_BUCKET_NAME == "main-plus",
        "the global fallback names this bucket",
        L.DEFAULT_BUCKET_NAME,
    )

    # Behaviour, on a throwaway tree: the cwd wins, and $Scoop is the fallback.
    with tempfile.TemporaryDirectory(prefix="scoop-main-plus-selftest-") as tmp:
        scratch = Path(tmp)
        env_repo = scratch / "scoop" / "buckets" / L.DEFAULT_BUCKET_NAME
        cwd_repo = scratch / "checkout"
        no_repo = scratch / "bare"
        _mkrepo(env_repo)
        _mkrepo(cwd_repo)
        no_repo.mkdir()

        saved = {name: os.environ.pop(name, None) for name in L.SCOOP_ENV_VARS}
        started_in = Path.cwd()
        try:
            os.environ["SCOOP"] = str(scratch / "scoop")
            os.chdir(cwd_repo)
            via_cwd = L.find_repo_root()
            os.chdir(no_repo)
            via_env = L.find_repo_root()
        except L.SmError as exc:
            check.fail("find_repo_root() resolves a bucket without --repo", str(exc))
            via_cwd = via_env = None
        finally:
            os.chdir(started_in)
            os.environ.pop("SCOOP", None)
            for name, value in saved.items():
                if value is not None:
                    os.environ[name] = value

        check.expect(
            via_cwd == cwd_repo,
            "the cwd walk-up beats the $Scoop fallback",
            str(via_cwd),
        )
        check.expect(
            via_env == env_repo,
            "with no bucket above the cwd it falls back to $Scoop/buckets/main-plus",
            str(via_env),
        )
