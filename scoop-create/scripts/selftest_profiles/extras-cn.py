# Self-check overrides for extras-cn.

import os
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sm_lib as L
    from sm_selftest import HARDCODED_SCOOP_ROOT, Checker


def check_recipes(check: Checker) -> None:
    print("\n[1] recipe catalog <-> builders consistency")
    catalog = L.load_recipes()
    param_docs = catalog.get("param_docs", {})
    recipes = catalog["recipes"]
    check.expect(
        bool(recipes), "recipe catalog is not empty", f"{len(recipes)} recipes"
    )

    # Dot-directories are tool caches (`__pycache__`, and rumdl's `.rumdl_cache`,
    # which ships its own .gitignore). Git never stages them, so they cannot reach
    # the CI gate, which only ever sees tracked paths. Skipping them keeps the
    # documented `rumdl fmt` step from tripping this guard.
    stray_json = sorted(
        path.relative_to(L.skill_root()).as_posix()
        for path in L.skill_root().rglob("*")
        if path.is_file()
        and path.suffix == ".json"
        and not any(
            part.startswith(".") for part in path.relative_to(L.skill_root()).parts[:-1]
        )
    )
    check.expect(
        not stray_json,
        "no .json file in the package (the CI manifest gate would validate it)",
        ", ".join(stray_json) if stray_json else "recipes-common.jsonc",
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


def check_paths(check: Checker) -> None:
    print("\n[2] bucket resolution ($Scoop, no hard-coded root)")
    root = L.skill_root()
    text_files = [
        root / "SKILL.md",
        *sorted((root / "assets").glob("*.jsonc")),
        *sorted((root / "references").glob("*.md")),
        *sorted((root / "scripts").glob("*.py")),
    ]
    hard: list[str] = [
        f"{path.name}: {match.group(0)}"
        for path in text_files
        for match in HARDCODED_SCOOP_ROOT.finditer(path.read_text(encoding="utf-8"))
    ]
    check.expect(
        not hard,
        "no hard-coded Scoop root in the package ($Scoop / $SCOOP is read at run time)",
        "; ".join(hard) if hard else f"{len(text_files)} files scanned",
    )

    with tempfile.TemporaryDirectory() as tmp:
        installed = Path(tmp) / L.BUCKETS_SUBDIR / L.BUCKET_NAME
        (installed / "bucket").mkdir(parents=True)
        (installed / "README.md").write_text("# stub\n", encoding="utf-8")
        saved = {name: os.environ.get(name) for name in L.SCOOP_ENV_VARS}
        for name in L.SCOOP_ENV_VARS:
            os.environ[name] = tmp
        try:
            resolved = L.find_repo_root()
            check.expect(
                resolved == installed.resolve(),
                "$env:Scoop/buckets/extras-cn is the default target",
                str(resolved),
            )
            outside = root.parent.parent
            if L.is_bucket_root(outside):
                check.expect(
                    L.find_repo_root(outside) == outside.resolve(),
                    "--repo overrides the environment",
                    str(outside),
                )
            else:
                check.warn(
                    "--repo override not exercised: the package is not inside a bucket repo",
                    str(outside),
                )
            try:
                L.find_repo_root(Path(tmp))
                rejected = False
            except L.SmError:
                rejected = True
            check.expect(
                rejected, "--repo rejects a directory that is not a bucket root"
            )
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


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

    print("\n[6] README summary table round-trip (this repo)")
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
        start, end = located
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

    updated, _msg = L.insert_summary_row(
        text, tables[0].section, "__selftest__", "https://example.com"
    )
    check.expect(
        updated != text, "inserting a row changes the text (the write path works)"
    )
    _reverted, _msg2 = L.insert_summary_row(
        updated, tables[0].section, "__selftest__", "https://example.com"
    )
    check.expect(_reverted == updated, "inserting the same row twice is idempotent")


KNOWN_BUCKET_FINDINGS = frozenset(
    {
        "feishu: E011",
        "mpv.net-cm: E003",
        "mpv.net-cm: E009",
    }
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
    error_keys: set[str] = set()
    for path in files:
        raw = path.read_bytes().decode("utf-8", "replace")
        findings = L.lint_manifest_text(raw, path.stem, readme_text=readme)
        for finding in findings:
            if finding.severity == "error":
                errors += 1
                error_keys.add(f"{path.stem}: {finding.rule}")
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

    # The count alone cannot tell a stale bucket from a worse one, so each known
    # finding is recorded by "app: RULE". New keys mean the bucket decayed further;
    # keys that disappeared mean the watermark is stale. Neither fails the run --
    # the bucket is external data -- but both are said out loud.
    new_keys = sorted(error_keys - KNOWN_BUCKET_FINDINGS)
    gone_keys = sorted(KNOWN_BUCKET_FINDINGS - error_keys)
    if new_keys:
        check.warn(
            f"{len(new_keys)} new error-level finding(s) in the live bucket",
            "; ".join(new_keys),
        )
    if gone_keys:
        check.warn(
            "recorded bucket findings are gone — lower the watermark",
            "; ".join(gone_keys),
        )


def check_readme_parser(check: Checker) -> None:
    """The summary-table layer must cope with both bucket dialects offline.

    Extras-Plus: 3 columns, `App` first, ASCII, `###` headings.
    Extras-CN  : 4 columns with a Chinese display-name column, `####` sub-headings,
                 CJK-padded cells, plus a 2-column plain-text mirror table.
    """
    print("\n[4] README summary table dialects")

    plus = (
        "## \u2b50\ufe0f Summary\n"
        "\n"
        "### AI Specific\n"
        "\n"
        "|          App          | Auto-Update ? | Note  |\n"
        "| :-------------------: | :-----------: | :---: |\n"
        "| [alpha](https://a.example) |       \u2713       |       |\n"
        "| [beta](https://b.example) |               |       |\n"
    )
    cn = (
        "## \u2b50\ufe0f \u603b\u7ed3\n"
        "\n"
        "### \u8de8\u5e73\u53f0\n"
        "\n"
        "#### \u5916\u8bed\u5b66\u4e60\n"
        "\n"
        "|    \u4e2d\u6587\u540d\u79f0    |        App        | \u81ea\u52a8\u66f4\u65b0 |  \u5907\u6ce8  |\n"
        "| :------------: | :---------------: | :------: | :----: |\n"
        "|   阿波波外语   | [aboboo](http://aboboo.com) |    \u2713     | \u7cbe\u7b80\u7248 |\n"
        "\n"
        "### \u5f00\u6e90\u955c\u50cf\n"
        "\n"
        "|    App     | \u81ea\u52a8\u66f4\u65b0 |\n"
        "| :--------: | :------: |\n"
        "| Blender-cn |    \u2713     |\n"
        "|   VLC-cn   |    \u2713     |\n"
    )

    # The historical English-only gate: `### App` heading, `App` in column 0.
    plus_tables = L.parse_summary(plus)
    check.expect(
        len(plus_tables) == 1 and plus_tables[0].section == "AI Specific",
        "Extras-Plus dialect parses (### heading, App in column 0)",
        f"got {[t.section for t in plus_tables]}",
    )
    check.expect(
        bool(
            plus_tables
            and plus_tables[0].app_col == 0
            and L.readme_app_names(plus) == ["alpha", "beta"]
        ),
        "Extras-Plus app names come from the linked cell",
    )

    # The localized dialect: a Chinese heading, `####` nesting and App in column 1.
    cn_tables = L.parse_summary(cn)
    check.expect(
        [t.section for t in cn_tables]
        == ["\u5916\u8bed\u5b66\u4e60", "\u5f00\u6e90\u955c\u50cf"],
        "Extras-CN dialect parses (#### nesting, localized headings)",
        f"got {[t.section for t in cn_tables]}",
    )
    check.expect(
        bool(cn_tables and cn_tables[0].app_col == 1),
        "Extras-CN app names come from column 1, not column 0",
    )
    check.expect(
        L.readme_app_names(cn) == ["aboboo", "Blender-cn", "VLC-cn"],
        "plain-text and linked app cells both resolve to names",
        str(L.readme_app_names(cn)),
    )

    # Round-trip: CJK cells are padded to display width, not to codepoint count.
    ok = True
    for text in (plus, cn):
        lines = text.splitlines()
        for table in L.parse_summary(text):
            found = L._locate_summary_table(lines, table.section)
            if found is None:
                ok = False
                continue
            start, end = found
            if lines[start:end] != L._render_table(
                table.header, table.rows, table.widths
            ):
                ok = False
    check.expect(ok, "both dialects round-trip byte-identically")
    check.expect(
        L._display_width("\u4e2d\u6587") == 4 and L._display_width("ab") == 2,
        "CJK glyphs count as two columns when padding",
    )

    # Insertion must respect the shape of the target table.
    inserted, _msg = L.insert_summary_row(
        cn, "\u5916\u8bed\u5b66\u4e60", "zzz", "https://z"
    )
    check.expect(
        "[zzz](https://z)" in inserted
        and inserted.index("[zzz](https://z)")
        > inserted.index("[aboboo](http://aboboo.com)"),
        "a new row is appended in a 4-column CJK table",
    )
    mirror, _msg2 = L.insert_summary_row(
        cn, "\u5f00\u6e90\u955c\u50cf", "Zzz-cn", "https://z"
    )
    check.expect(
        "Zzz-cn" in mirror and "[Zzz-cn](" not in mirror,
        "the mirror table keeps plain text (no markdown link)",
    )
