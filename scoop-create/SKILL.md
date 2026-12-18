---
name: scoop-create
description: >
  Generate, update and lint Scoop manifests in the main-plus, extras-plus and
  extras-cn buckets (bucket/*.json): scaffold from recipes, bump version, rehash,
  lint 23 rules (25 for main-plus). Triggers: scoop manifest, generate/update/lint
  manifest, checkver, autoupdate, hash, version bump, Excavator, main-plus,
  extras-plus, extras-cn, scoop-main-plus, scoop-extras-plus, scoop-extras-cn,
  生成/更新/检查 manifest.
agent_created: true
---

# Scoop Manifest Forge

**Skill type**: process — a three-command workflow (generate / update / lint) plus a
rule engine. One package serves three buckets; the bucket is a runtime profile,
not a separate skill.

Turn "upstream shipped something new" or "upstream shipped a new version" into one
command. Python standard library only; everything runs offline except `--checkver`,
`--fetch-hash` and `--rehash`.

## Step 1: determine the bucket

**Always resolve the bucket before any write.** In order:

1. An explicit bucket named by the user, passed as `--bucket <name>`;
2. `--repo <path>` containing `buckets/<name>`;
3. A bucket repo found by walking up from the cwd (README identifies the bucket);
4. The only installed bucket under `$Scoop/buckets/`.

If more than one bucket is installed and none of the above resolves, the command
**refuses** with an error. Never guess. Bucket values: `main-plus`, `extras-plus`,
`extras-cn`.

```bash
python scripts/scoop_manifest.py --bucket main-plus lint
python scripts/scoop_manifest.py --bucket extras-cn gen --name myapp --recipe github-portable-zip --version 1.2.3 --desc 'My app' --homepage https://example.com --license MIT --url64 <url> --section 跨平台 --dry-run
python scripts/scoop_manifest.py --bucket extras-plus upd --all --checkver --apply --rehash
```

All commands accept `--repo <bucket repo root>` as an override. Scripts derive the
package root themselves and run from any cwd.

## Hard constraints

- **Output**: `<repo>/bucket/<app>.json`, optionally a README summary row in the
  same repo. Never write to `bin/`, `scripts/` or `.github/`.
- **Preserve existing order**: `update` only slots **new** fields into canonical
  positions; a full reorder needs explicit `--reorder`.
- **Lint before writing**: error-level findings block the write; `--force` overrides.
- **Never invent a hash**: use `--fetch-hash`, `--hash-from-file`, or let the command
  print the `bin/checkhashes.ps1` hint.
- **Never add a `.json` data file to this package.** A bucket CI validates every
  changed `.json` anywhere in the repo against the Scoop manifest schema; a
  non-manifest `.json` here turns CI red. Data lives in `.jsonc` files with strict
  JSON content.
- **Never bake a Scoop path into a file.** `$Scoop` / `$SCOOP` is read at runtime;
  the self-check fails on a literal absolute Scoop root.
- **No 32bit**: `arch` accepts `64bit`, `arm64` and `64bit+arm64` only.

## Commands

| Command | Alias | Job | Main options |
| :-- | :-- | :-- | :-- |
| `generate` | `gen` | Build a manifest from a recipe and fill fields | `--list-recipes`, `--recipe`, `--from`, `--fetch-hash`, `--hash-from-file`, `--section`, `--dry-run` |
| `update` | `upd` | Edit fields / bump version / rehash / probe upstream | `--name`, `--all`, `--set`, `--unset`, `--version`, `--rehash`, `--checkver [--apply]` |
| `lint` | `check` | Run the rules, repair formatting | `--name`, `--json`, `--strict`, `--fix-format`, `--rules`, `--profile` |

Shared option `--repo` overrides target resolution. Exit codes: `0` clean (warnings
allowed), `1` error-level findings, `2` usage/IO error.

### generate

Ask rather than guess: upstream, payload shape, version, entry point / shortcut,
README section. Run `--list-recipes` first and compare with
`references/recipes.md`. `--from <spec.json>` reads an object or array of specs;
CLI options win. Preview with `--dry-run`, write, then `lint --name <app>`.

### update

`--set` takes a dotted path and parses the value as JSON (fallback: string);
`--unset` deletes. `--version` rewrites the version pinned in URLs.
`--checkver` handles `github`, `{"github": ...}`, bare regex, `url+regex` and
`url+jsonpath+regex`; `xpath`, `sourceforge` and `script` forms need
`bin/checkver.ps1`. `upd --readme` syncs the README row only when a manifest field
changed; for main-plus pass `--language`.

### lint

`--fix-format` touches formatting only (indent / CRLF / trailing newline). A full
run also walks the working tree for non-CRLF text files (`W112`, read-only pass).
Baseline and known findings are bucket-specific; see `references/lint-rules.md`.

## Bucket profiles

| | `main-plus` | `extras-plus` | `extras-cn` |
| :-- | :-- | :-- | :-- |
| Rules | 25 (+E012/E013) | 23 | 23 |
| Recipes | 18 | 16 | 16 |
| Repo resolution | cwd first, then `$Scoop` | installed bucket first | installed bucket first |
| Summary table | `App / Language / Auto-Update` | `App / Auto-Update ? / Note` | `中文名称 / App / Auto-Update ? / Note` |
| README | English, `⭐️ Summary` | English, five `###` sections | Chinese, `⭐️ 总结`, mirror tables |
| Language rules | English | English | CJK descriptions exempt from English wording and period rules |

The profile is injected at runtime: `scripts/sm_core.py` holds the shared library;
`scripts/profiles/<bucket>.py` holds that bucket's overrides, followed by
`profiles/<bucket>/rebind.py` and `profiles/catalog_loader.py`. `sm_lib.activate()`
loads each file with `importlib.machinery.SourceFileLoader` into one shared module
registered as `sm_core` for the duration of the call, so fragments are ordinary
Python modules: they import host names at runtime (`from sm_core import ...`) and
ruff and ty check those real imports, with only type-only names kept under
`if TYPE_CHECKING:`. CLI overrides live in `scripts/cli_profiles/<bucket>.py`,
self-check overrides in `scripts/selftest_profiles/<bucket>.py`. `BUILDERS` and
`LINT_RULES` are rebound after loading so they point at the active profile's
functions; `assets/recipes-common.jsonc` plus `assets/recipes-<bucket>.jsonc` form
the catalog.

## References

Read these as needed; they are deliberately out of the load path until referenced.

- `references/manifest-fields.md` — field rules and canonical key order
- `references/recipes.md` — when each recipe applies, what it emits
- `references/lint-rules.md` — all rules, bucket-specific sections and fixes
- `references/coverage.md` — upstream survey behind the recipe catalog
- `references/gotchas.md` — bucket-specific surprises
- `references/cli.md` — complete flag list for all three commands

## Boundaries

Not for interactive installers, MSI customisation, private unpacking logic,
archives over 2GB, 32bit, or any edit under `bin/`, `scripts/` or `.github/`.

## Maintenance

```bash
python scripts/sm_selftest.py --bucket all     # offline self-check (from the skill dir)
```

From the repository root, run `python tools/parity_check.py` for the single-package
consistency gate.

Adding a recipe: add it to the catalog (common or a bucket overlay), register the
builder in `sm_core.py` (or the bucket's profile override), document it in
`references/recipes.md`, then run self-check.
Adding a rule: change `sm_core.py` (and the profile override) and
`references/lint-rules.md` together. Every markdown file passes `rumdl check`;
finish with `rumdl fmt`.
