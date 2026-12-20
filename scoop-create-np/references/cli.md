# CLI reference (`scoop-create-np`)

## np

`python scripts/scoop_manifest.py <command> [options]`, runnable from any cwd.
`SKILL.md` states the rules; this file states the flags. This package serves only
the official `nonportable` bucket, under the `np` profile name; `--bucket`
accepts `nonportable` or `np`.

### The three commands

| Command      | Alias   | Job                                                                           | Options                                                                                              |
| :----------- | :------ | :---------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------------- |
| **generate** | `gen`   | Build a manifest from a recipe and fill it in                                 | `--list-recipes`, `--from`, `--recipe`, `--fetch-hash`, `--hash-from-file`, `--arch`, `--url32`, `--msi-mode`, `--dry-run` |
| **update**   | `upd`   | Edit fields / bump version + rewrite URLs / recompute hashes / probe upstream | `--name`, `--all`, `--set`, `--unset`, `--version`, `--url32`, `--rehash`, `--checkver [--apply]`     |
| **lint**     | `check` | Run the 23 rules, repair formatting                                           | `--name`, `--json`, `--strict`, `--fix-format`, `--rules`                                            |

`--bucket nonportable` (or `--bucket np`) names the bucket explicitly. Shared
option `--repo <bucket repo root>` overrides the target and is accepted before or
after the subcommand. Without either, the script walks up from the cwd looking
for a directory holding both `bucket/` and `README.md`, then falls back to
`$env:Scoop/buckets/nonportable` when that is a bucket repo. A `--repo` that is
not a bucket root is rejected rather than trusted.

`gen`'s recipe parameters (`--desc`, `--homepage`, `--license`, `--url64`,
`--shortcut-exe`, ...) are per recipe, so they are not listed above:
`--list-recipes` prints them for the recipe you named, and each one is
documented in `references/recipes.md`.

### generate

The overlay catalog makes `github-exe-installer` the default recipe and defaults
`github-msi` to `msi_mode=install`.

```bash
python scripts/scoop_manifest.py --bucket nonportable gen --name myapp-np \
  --recipe github-exe-installer \
  --version 1.2.3 --desc "Desktop app that must be installed" \
  --homepage https://github.com/o/r --license MIT \
  --url64 "https://github.com/o/r/releases/download/v1.2.3/app-setup.exe#/setup.exe" \
  --installer-script 'if (!(is_admin)) { error "$app requires admin rights to install"; exit 1 }; Start-Process -FilePath "$dir\\setup.exe" -ArgumentList @("/S", "/D=$dir") -Wait -Verb RunAs' \
  --uninstaller-script 'if (!(is_admin)) { error "$app requires admin rights to uninstall"; exit 1 }; Start-Process -FilePath "$dir\\unins000.exe" -ArgumentList @("/SILENT") -Wait -Verb RunAs' \
  --no-readme --dry-run

python scripts/scoop_manifest.py --bucket nonportable gen --name myapp-np \
  --recipe github-msi \
  --version 2.0.1 --desc "Installed through msiexec" \
  --homepage https://github.com/o/r --license MIT \
  --url64 "https://github.com/o/r/releases/download/v2.0.1/app.msi#/setup.msi_" \
  --msi-mode install --msi-arg "/qn" --no-readme --dry-run
```

`--from` reads a spec file, which suits batches: an object or an array of
objects whose keys are the `param_docs` names from the catalog, plus `name`,
`recipe` and `section`. Command-line options win over the file.

Administrator-rights flags:

- `--installer-script <ps>` / `--installer-file <path>` + `--installer-arg <arg>`
  (repeatable) — `github-exe-installer` requires one of the two forms; use
  `--installer-script` for a script with the `is_admin` guard and `RunAs` launch.
- `--uninstaller-script <ps>`, `--pre-install`, `--post-install`,
  `--pre-uninstall`, `--post-uninstall` — hooks for the installed lifecycle.
- `--msi-mode {install,extract}` — how `github-msi` handles the `.msi`:
  `install` (recipe default here) runs `msiexec` with an `is_admin` guard and
  `-Verb RunAs`; `extract` unpacks it into `$dir` with `Expand-MsiArchive` and
  needs no admin rights.
- `--msi-arg <flag>` (repeatable) — extra `msiexec` flag for install mode
  (defaults to `/qn /norestart`).
- `--arch 32bit|64bit|arm64` and `+` combinations; `--url32` / `--hash32` (or
  `--hash32-from-file`) for the 32bit entry. The nonportable bucket uses all three
  architectures.

`--list-recipes` prints when each recipe applies, the required and optional
parameters, and same-kind samples (from this repo where a manifest of that shape
exists, from the upstream bucket otherwise).

Three ways to obtain the hash, **never invented**: `--fetch-hash` streams the
download and computes it; `--hash-from-file <path>` uses a package already on
disk; if neither is given, run `bin/checkhashes.ps1` afterwards (the command
prints that hint).

Rhythm: `--dry-run` to preview, then drop it to write (the README has no summary
table, so row sync is skipped), then `lint --name <app>` to confirm.

### update

```bash
python scripts/scoop_manifest.py --bucket nonportable upd --name myapp-np \
  --set 'description=Desktop app installed with admin rights' --set 'persist=data'

python scripts/scoop_manifest.py --bucket nonportable upd --name myapp-np --checkver
python scripts/scoop_manifest.py --bucket nonportable upd --name myapp-np --checkver --apply --rehash
python scripts/scoop_manifest.py --bucket nonportable upd --name myapp-np --version 1.3.0
python scripts/scoop_manifest.py --bucket nonportable upd --all --checkver --apply --rehash
```

`--version` rewrites the old version hard-coded in every download URL. `--url32`
writes the 32bit URL into `architecture.32bit`; `--rehash` refills a top-level
`hash32` as well and re-downloads every architecture URL.

`--checkver` understands the `github` string, `{"github": ...}`, bare-string
regex (scraped from `homepage`), `{"url", "regex"}`, and `{"url", "jsonpath",
"regex", "replace"}`. The `{"url", "xpath", ...}` and `{"sourceforge": ...}`
forms are valid Scoop manifests but **cannot be probed offline** -- the detector
only follows the `github` and `url` keys; use `bin/checkver.ps1` for those.
**The `{"script": ...}` form needs a Scoop environment and explicitly reports
that it cannot probe offline**; use `bin/checkver.ps1` instead. The manifest
side of each form is tabulated in the "checkver forms" section of
`references/manifest-fields.md`.

`--print-json` prints the resulting manifest only when combined with `--dry-run`
(it does not suppress the write on its own); `--dry-run` previews, and `--force`
lets a change through despite error-level findings.

### lint

```bash
python scripts/scoop_manifest.py --bucket nonportable lint
python scripts/scoop_manifest.py --bucket nonportable lint --name myapp-np
python scripts/scoop_manifest.py --bucket nonportable lint --json
python scripts/scoop_manifest.py --bucket nonportable lint --strict
python scripts/scoop_manifest.py --bucket nonportable lint --fix-format
python scripts/scoop_manifest.py --bucket nonportable lint --rules
```

`--fix-format` touches formatting only (indent / CRLF / trailing newline) and
never JSON semantics.

Exit code: error-level findings give 1; warnings alone give 0, or 1 with
`--strict`. What each rule means, and how to fix it, is in
`references/lint-rules.md`.

### Related files

- Rules and limits, and what this skill refuses to do: `SKILL.md`
- When each recipe applies, and what it emits: `references/recipes.md`
- Manifest fields, checkver forms, canonical key order:
  `references/manifest-fields.md`
- Lint rules and their fixes: `references/lint-rules.md`
- Survey behind the catalog: `references/coverage.md`
- Bucket-specific surprises: `references/gotchas.md`
