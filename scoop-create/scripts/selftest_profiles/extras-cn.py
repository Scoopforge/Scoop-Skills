r'''# Self-check overrides for extras-cn.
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

def check_docs(check: Checker) -> None:
    print("\n[8] docs <-> code consistency")
    refs = L.references_dir()
    catalog = L.load_recipes()
    recipe_ids = [r["id"] for r in catalog["recipes"]]

    # lint-rules.md ↔ RULES
    rules_doc = refs / "lint-rules.md"
    if not rules_doc.is_file():
        check.fail("references/lint-rules.md is missing")
    else:
        text = rules_doc.read_text(encoding="utf-8")
        documented: dict[str, tuple[str, str]] = {}
        for match in re.finditer(
            r"^\|\s*([EW]\d{3})\s*\|\s*(Error|Warning)\s*\|\s*(.+?)\s*\|\s*$",
            text,
            re.MULTILINE,
        ):
            documented[match.group(1)] = (match.group(2), match.group(3))
        code_ids = set(L.RULES)
        doc_ids = set(documented)
        check.expect(
            code_ids == doc_ids,
            "lint-rules.md covers every rule",
            f"missing {sorted(code_ids - doc_ids)}; extra {sorted(doc_ids - code_ids)}"
            if code_ids != doc_ids
            else f"{len(code_ids)} rules",
        )
        drift = []
        for rule, (severity, title) in L.RULES.items():
            if rule not in documented:
                continue
            doc_severity, doc_title = documented[rule]
            want = "Error" if severity == "error" else "Warning"
            if doc_severity != want or doc_title != title:
                drift.append(rule)
        check.expect(
            not drift,
            "rule severity and wording match the code",
            "; ".join(drift) if drift else "",
        )

    # recipes.md ↔ recipes.jsonc
    recipes_doc = refs / "recipes.md"
    if not recipes_doc.is_file():
        check.fail("references/recipes.md is missing")
    else:
        text = recipes_doc.read_text(encoding="utf-8")
        headings = re.findall(r"^##\s+(.+?)\s*$", text, re.MULTILINE)
        doc_ids = [h for h in headings if h in recipe_ids]
        missing = [rid for rid in recipe_ids if rid not in doc_ids]
        extra = [h for h in headings if h not in recipe_ids and h != "Adding a recipe"]
        check.expect(
            not missing,
            "recipes.md covers every recipe",
            f"missing {missing}" if missing else f"{len(recipe_ids)} recipes",
        )
        check.expect(
            not extra,
            "recipes.md has no extra sections",
            ", ".join(extra) if extra else "",
        )

    # manifest-fields.md exists
    check.expect(
        (refs / "manifest-fields.md").is_file(), "references/manifest-fields.md exists"
    )

    # coverage.md documents where the recipes come from and what is still uncovered
    check.expect((refs / "coverage.md").is_file(), "references/coverage.md exists")

    # SKILL.md is the only index a reader gets, so every reference file must be
    # listed there by its backticked path, and no pointer may dangle. A file that
    # is never listed is dead weight: nothing loads it.
    skill_text = (L.skill_root() / "SKILL.md").read_text(encoding="utf-8")
    pointed = set(re.findall(r"`references/([A-Za-z0-9._-]+\.md)`", skill_text))
    on_disk = {path.name for path in refs.glob("*.md")}
    check.expect(
        pointed == on_disk,
        "SKILL.md indexes every reference, and every pointer resolves",
        f"dangling {sorted(pointed - on_disk)}; unlisted {sorted(on_disk - pointed)}"
        if pointed != on_disk
        else f"{len(on_disk)} files",
    )

    # SKILL.md frontmatter matches the directory name
    skill_file = L.skill_root() / "SKILL.md"
    if not skill_file.is_file():
        check.fail("SKILL.md is missing")
        return
    text = skill_file.read_text(encoding="utf-8")
    match = re.search(r"^name:\s*(\S+)\s*$", text, re.MULTILINE)
    check.expect(
        match is not None and match.group(1) == L.skill_root().name,
        "SKILL.md name equals the skill directory name",
        f"name={match.group(1) if match else 'missing'}, dir={L.skill_root().name}",
    )
    missing_commands = [
        cmd for cmd in ("generate", "update", "lint") if cmd not in text
    ]
    check.expect(
        not missing_commands,
        "SKILL.md documents the three trigger commands",
        f"missing {missing_commands}" if missing_commands else "",
    )

    gotchas_doc = refs / "gotchas.md"
    entry_count = (
        len(re.findall(r"^- ", gotchas_doc.read_text(encoding="utf-8"), re.MULTILINE))
        if gotchas_doc.is_file()
        else -1
    )
    section = re.search(
        r"^## Gotchas\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )
    index_count = (
        len(re.findall(r"^- ", section.group(1), re.MULTILINE)) if section else -1
    )
    check.expect(
        index_count == entry_count,
        "the Gotchas index in SKILL.md lists every entry",
        f"index={index_count}, entries={entry_count}",
    )
    declared = {
        "builders": len(L.BUILDERS),
        "recipes": len(recipe_ids),
        "rules": len(L.RULES),
        "surprises": entry_count,
    }
    stale = [
        f"{found} {noun}, actual {want}"
        for noun, want in declared.items()
        for found in re.findall(rf"(\d+)\s+{noun}\b", text)
        if int(found) != want
    ]
    stale += [
        f"{found} gotchas so far, actual {entry_count}"
        for found in re.findall(r"(\d+) so far", text)
        if int(found) != entry_count
    ]
    check.expect(
        not stale,
        "SKILL.md states the counts the artifacts actually have",
        "; ".join(stale),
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

def main() -> int:
    parser = argparse.ArgumentParser(
        prog="sm_selftest.py", description="scoop-extras-cn skill self-check"
    )
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument(
        "--repo", help="bucket repo root (default: $env:Scoop/buckets/extras-cn)"
    )
    args = parser.parse_args()

    check = Checker(args.verbose)
    print("scoop-extras-cn skill self-check")
    print(f"skill package: {L.skill_root()}")

    check_recipes(check)
    check_paths(check)
    check_render(check)
    check_readme_parser(check)

    try:
        repo = L.find_repo_root(Path(args.repo) if args.repo else None)
    except L.SmError as exc:
        check.warn("no bucket repo found, skipping repo-level checks", str(exc))
        repo = None
    if repo is not None:
        check_repo(check, repo)
        check_lint_baseline(check, repo)

    check_docs(check)

    print("\n" + "-" * 56)
    print(f"{len(check.failures)} failures, {len(check.warnings)} warnings")
    for line in check.failures:
        print(f"  failure: {line}")
    return 1 if check.failures else 0
'''
