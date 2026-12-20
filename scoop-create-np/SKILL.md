---
name: scoop-create-np
description: >
  Generate, update and lint Scoop manifests for the official nonportable bucket
  (apps that need administrator rights): scaffold from recipes including the
  github-exe-installer recipe and MSI install mode (is_admin guard + RunAs),
  bump version, rehash, lint 23 rules. Supports 32bit, 64bit and arm64.
  Triggers: nonportable manifest, scoop manifest needing admin, RunAs,
  is_admin, msiexec install, nonportable bucket, generate/update/lint manifest,
  checkver, autoupdate, hash, version bump, Excavator.
agent_created: true
---

# Scoop Nonportable Manifest Forge (`scoop-create-np`)

**Skill type**: process — a three-command workflow (generate / update / lint) plus a
rule engine. This package serves the official `nonportable` Scoop bucket and the
administrator-elevating manifest shapes. Its portable counterpart `scoop-create`
covers the buckets and recipes that need no administrator rights.

Turn "upstream shipped a nonportable app" or "upstream shipped a new version" into
one command. Python standard library only; everything runs offline except
`--checkver`, `--fetch-hash` and `--rehash`.

## Step 1: resolve the target bucket

**Always resolve the bucket before any write.** The only bucket this package
serves is the official `nonportable` bucket; the profile key is `np`, and both
names are accepted for `--bucket`. In order:

1. `--bucket nonportable` (or `--bucket np`) named by the user;
2. `--repo <path>` pointing at the nonportable bucket root;
3. A bucket repo found by walking up from the cwd (README identifies the bucket);
4. The installed `$Scoop/buckets/nonportable` directory, when it is a bucket repo.

If none of those resolves, the command **refuses** with an error. Never guess.

```bash
python scripts/scoop_manifest.py --bucket nonportable lint
python scripts/scoop_manifest.py --bucket nonportable gen --name myapp-np \
  --recipe github-exe-installer --version 1.2.3 --desc 'My app' \
  --homepage https://github.com/acme/myapp --license MIT --url64 <url> --dry-run
python scripts/scoop_manifest.py --bucket nonportable upd --all --checkver --apply --rehash
```

All commands accept `--repo <bucket repo root>` as an override. Scripts derive the
package root themselves and run from any cwd.

## Hard constraints

- **Output**: `<repo>/bucket/<app>.json`. Never write to `bin/`, `scripts/` or
  `.github/`.
- **Preserve existing order**: `update` only slots **new** fields into canonical
  positions; a full reorder needs explicit `--reorder`.
- **Lint before writing**: error-level findings block the write; `--force` overrides.
- **Never invent a hash**: use `--fetch-hash`, `--hash-from-file`, or let the command
  print the `bin/checkhashes.ps1` hint.
- **Never add a `.json` data file to this package.** Data lives in `.jsonc` files
  with strict JSON content.
- **Never bake a Scoop path into a file.** `$Scoop` / `$SCOOP` is read at runtime;
  the self-check fails on a literal absolute Scoop root.
- **Architectures**: `32bit`, `64bit`, `arm64` and `+` combinations are supported
  (`--url32` / `--hash32` / `--hash32-from-file`). The nonportable bucket uses all
  three.
- **Administrator rights are expected here**: `installer.script` / `uninstaller.script`
  that guard with `is_admin` and re-launch via `Start-Process ... -Verb RunAs` are
  the nonportable pattern and are not flagged as dangerous. Write them only when
  the app genuinely needs elevation.
- **README**: the upstream Nonportable README has no summary table, so README row
  syncing is skipped with an explanation; `--section` is accepted but has no table
  to edit.

## Commands

| Command | Alias | Job | Main options |
| :-- | :-- | :-- | :-- |
| `generate` | `gen` | Build a manifest from a recipe and fill fields | `--list-recipes`, `--recipe`, `--from`, `--fetch-hash`, `--hash-from-file`, `--arch`, `--url32`, `--hash32`, `--msi-mode`, `--msi-arg`, `--installer-script`, `--dry-run` |
| `update` | `upd` | Edit fields / bump version / rehash / probe upstream | `--name`, `--all`, `--set`, `--unset`, `--version`, `--url32`, `--rehash`, `--checkver [--apply]` |
| `lint` | `check` | Run the 23 rules, repair formatting | `--name`, `--json`, `--strict`, `--fix-format`, `--rules`, `--profile` |

Shared option `--repo` overrides target resolution. Exit codes: `0` clean (warnings
allowed), `1` error-level findings, `2` usage/IO error.

### generate

Ask rather than guess: upstream, payload shape, version, which installer must run
and whether it needs admin elevation. Run `--list-recipes` first and compare with
`references/recipes.md`. `--from <spec.json>` reads an object or array of specs;
CLI options win. Preview with `--dry-run`, write, then `lint --name <app>`.

The two administrator-rights recipes:

- `github-exe-installer` (the default recipe here): the installer has to run
  (writes registry keys / installs drivers / files must be moved after installing).
  Provide `--installer-script` (with the `is_admin` + `RunAs` guard) or
  `--installer-file` plus `--installer-arg`, and optionally `--uninstaller-script`,
  `--pre-install`, `--post-install`, `--pre-uninstall`, `--post-uninstall`.
- `github-msi`: an `.msi` download renamed with a `#/*.msi_` fragment. Defaults to
  `msi_mode=install` (`is_admin` guard + `Start-Process msiexec ... -Verb RunAs`);
  `--msi-mode extract` keeps the portable `Expand-MsiArchive` path for payloads
  that unpack cleanly. `--msi-arg` adds msiexec flags (repeatable).

### update

`--set` takes a dotted path and parses the value as JSON (fallback: string);
`--unset` deletes. `--version` rewrites the version pinned in URLs; `--url32`
writes the 32bit URL into `architecture.32bit`. `--checkver` handles `github`,
`{"github": ...}`, bare regex, `url+regex` and `url+jsonpath+regex`; `xpath`,
`sourceforge` and `script` forms need `bin/checkver.ps1`. `--rehash` refills a
top-level `hash32` as well.

### lint

`--fix-format` touches formatting only (indent / CRLF / trailing newline). A full
run also walks the working tree for non-CRLF text files (`W112`, read-only pass).
Known findings and wording are in `references/lint-rules.md`.

## Profile (`np`)

| | `np` |
| :-- | :-- |
| Bucket names | `nonportable`, `np` |
| Rules | 23 |
| Recipes | 16 (shared catalog + `assets/recipes-np.jsonc` overlay) |
| Default recipe | `github-exe-installer` |
| Architecture | `32bit`, `64bit`, `arm64` (+ combinations) |
| Repo resolution | `--repo`, then walk up from cwd, then `$Scoop/buckets/nonportable` |
| README summary table | none upstream; row sync skipped |

The profile is injected at runtime: `scripts/sm_core.py` holds the library;
`scripts/profiles/np.py` holds the profile overrides (relaxed `E007` rule),
followed by `scripts/profiles/np/rebind.py` and
`scripts/profiles/catalog_loader.py`. `sm_lib.activate()` maps `nonportable` to
the `np` profile before loading these files with
`importlib.machinery.SourceFileLoader` into one shared module registered as
`sm_core` for the duration of the call, so fragments are ordinary Python modules:
they import host names at runtime (`from sm_core import ...`) and ruff and ty check
those real imports. `assets/recipes-common.jsonc` plus `assets/recipes-np.jsonc`
form the catalog. Self-check assertions for this profile live in
`scripts/selftest_profiles/np.py`.

## References

Read these as needed; they are deliberately out of the load path until referenced.

- `references/manifest-fields.md` — field rules and canonical key order
- `references/recipes.md` — when each recipe applies, what it emits
- `references/lint-rules.md` — all 23 rules, fixes and nonportable notes
- `references/coverage.md` — upstream survey behind the recipe catalog
- `references/gotchas.md` — nonportable bucket surprises
- `references/cli.md` — complete flag list for all three commands

## Boundaries

Not for interactive installers, MSI customisation beyond the shipped modes,
private unpacking logic, archives over 2GB, double-elevation hacks, or any edit
under `bin/`, `scripts/` or `.github/`. Portable packages belong to
`scoop-create`, not this skill.

## Maintenance

```bash
python scripts/sm_selftest.py --bucket all     # offline self-check (from the skill dir)
```

From the repository root, run `python tools/parity_check.py` for the
consistency gate covering both `scoop-create` and `scoop-create-np`.

Adding a recipe: add it to the catalog (common or `assets/recipes-np.jsonc`),
register the builder in `sm_core.py`, document it in `references/recipes.md`,
then run self-check. Adding a rule: change `sm_core.py` (and the profile override)
and `references/lint-rules.md` together. Every markdown file passes `rumdl check`;
finish with `rumdl fmt`.
