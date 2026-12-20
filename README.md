# Scoop-Skills

[中文](README.zh.md)

Agent Skills for Scoop buckets which turn "upstream shipped something new" or "upstream shipped a new version" into a single command.

Design principles, implementation trade-offs, algorithms and flowcharts live in the [Design](#design) section below; the packages are documented under [`scoop-create`](#scoop-create) and [`scoop-create-np`](#scoop-create-np).

## Installing a skill

The repository ships **two** packages: `scoop-create` for portable buckets and
`scoop-create-np` for the official `nonportable` bucket (administrator rights).
`scoop-create` has three custom bucket profiles plus the nine portable official
profiles (`main`, `extras`, `versions`, `nirsoft`, `sysinternals`, `php`,
`nerd-fonts`, `java`, `games` + `official`); `scoop-create-np` has the single
profile `np` (aliases `nonportable`, `np`). Every command takes `--bucket <name>`.
Both packages are self-contained — standard library only, no shared files outside
them.

| Level   | Path                                             | Scope              |
| :------ | :----------------------------------------------- | :----------------- |
| User    | `~/.workbuddy/skills/scoop-create/`              | all local projects |
| User    | `~/.workbuddy/skills/scoop-create-np/`           | all local projects |
| Project | `<project>/.workbuddy/skills/scoop-create/`      | that project only  |
| Project | `<project>/.workbuddy/skills/scoop-create-np/`   | that project only  |

```bash
cp -r scoop-create ~/.workbuddy/skills/scoop-create
cp -r scoop-create-np ~/.workbuddy/skills/scoop-create-np
```

```powershell
# Windows: a directory junction needs no administrator rights
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\scoop-create" -Target "<repo>\scoop-create"
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\scoop-create-np" -Target "<repo>\scoop-create-np"
```

```bash
# macOS / Linux
ln -s "<repo>/scoop-create" ~/.workbuddy/skills/scoop-create
ln -s "<repo>/scoop-create-np" ~/.workbuddy/skills/scoop-create-np
```

## Using a skill

The trigger words are shared across all profiles: *scoop manifest, generate /
update / lint manifest, checkver, autoupdate, hash, version bump, Excavator* plus the
bucket names. Because the packages serve different targets, **name the bucket** in
the request; anything needing administrator rights belongs to `scoop-create-np`.

### scoop-create

```text
Add a manifest for the new ripgrep release to main-plus.
```

```text
Which packages in extras-plus have drifted versions or URLs? Just lint, read-only.
```

These map to `gen --name <app> --recipe <recipe>`, `lint` and
`gen ... --section cross-platform --readme` respectively. Bucket selection is explicit via
`--bucket`, inferred from `--repo` or the cwd, or taken from the only installed
bucket; ambiguity is refused rather than guessed:

```bash
python scripts/scoop_manifest.py --bucket main-plus lint
python scripts/scoop_manifest.py --bucket extras-cn gen --name myapp --recipe github-portable-zip --version 1.2.3 --desc 'My app' --homepage https://example.com --license MIT --url64 <url> --section cross-platform --dry-run
python scripts/scoop_manifest.py --bucket extras-plus upd --all --checkver --apply --rehash
python scripts/scoop_manifest.py --bucket main gen --name myapp --recipe github-portable-zip --arch 32bit+64bit --url32 <url32> --url64 <url64> --hash32 <sha> --hash64 <sha>
```

### scoop-create-np

```text
Add a manifest for the new Notepad++ installer to nonportable (it needs admin).
```

```text
Lint the nonportable bucket; installers elevate through RunAs.
```

```bash
python scripts/scoop_manifest.py --bucket nonportable lint
python scripts/scoop_manifest.py --bucket nonportable gen --name myapp-np --recipe github-exe-installer --version 1.2.3 --desc 'My app' --homepage https://example.com --license MIT --url64 <url> --installer-script 'if (!(is_admin)) { error "$app requires admin rights" }; Start-Process -FilePath "$dir\setup.exe" -Wait -Verb RunAs' --dry-run
python scripts/scoop_manifest.py --bucket nonportable gen --name myapp-np --recipe github-msi --version 1.2.3 --desc 'My app' --homepage https://example.com --license MIT --url64 'https://example.com/app.msi#/setup.msi_' --msi-mode install --dry-run
python scripts/scoop_manifest.py --bucket nonportable upd --all --checkver --apply --rehash
```

## Design

One architecture, five profiles across two packages: a recipe catalog, shared
library, three-command CLI, self-check, and a rule engine that runs before any
write. `scoop-create` has four profiles (`main-plus`, `extras-plus`,
`extras-cn`, and `official`, shared by the nine portable official buckets);
`scoop-create-np` has one profile, `np`, serving the official `nonportable`
bucket and the administrator-rights recipes. The core lives in
`scripts/sm_core.py`; each profile contributes overrides and a recipe overlay that
are injected at runtime. `BUILDERS` and `LINT_RULES` are rebound after injection
so they point at the active profile's functions.

|                   | `main-plus`              | `extras-plus`          | `extras-cn`                                      |
| :---------------- | :----------------------- | :--------------------- | :----------------------------------------------- |
| Rules             | 25                       | 23                     | 23                                               |
| Recipes           | 17                       | 15                     | 15                                               |
| Repo root         | cwd first, then `$Scoop` | installed bucket first | installed bucket first                           |
| README            | English, three columns   | English, five sections | Chinese, four columns with 中文名称              |
| Description rules | English                  | English                | CJK exempt from English wording and period rules |
| `official` (9 portable buckets) | 23          | 15                     | 32bit supported; README row optional             |

`scoop-create-np` profile `np`: 23 rules, 16 recipes, 32bit + 64bit + arm64,
default recipe `github-exe-installer`, `github-msi` defaulting to
`msi_mode=install`, and the upstream nonportable README has no summary table so
README row sync is skipped.

```mermaid
flowchart TD
    B["--bucket selects a profile: main-plus / extras-plus / extras-cn / official"] --> S["Resolve bucket root: --repo, cwd, $Scoop"]
    S --> G["generate / gen"] --> R["Shared catalog + profile overlay"]
    S --> U["update / upd"] --> R
    S --> L["lint / check"] --> R
    R --> E{"Error-level findings?"}
    E -->|yes| X["Block write; --force overrides"]
    E -->|no| W["Write bucket/app.json and the matching README row"]
```

### Shared guarantees

- **Bucket root resolved at run time**, never baked in: `--repo`, then a cwd walk-up,
  then `$Scoop/buckets/<name>` (except main-plus, which prefers the cwd). A self-check
  fails on a literal Scoop path anywhere in the package.
- **The rule engine runs before writing**; error-level findings block, `--force`
  overrides, `--dry-run` previews and `--print-json` reports.
- **Existing key order is preserved**; `update` only slots new fields into canonical
  positions and a full reorder needs `--reorder`.
- **Hashes are never invented**: `--fetch-hash`, `--hash-from-file`, or a hint to
  `bin/checkhashes.ps1`.
- **README is controlled**: only recognised summary tables are touched, other cells
  stay byte-identical, and a missing section is skipped with an explanation.
- **CRLF everywhere**; the full `lint` walks the tree for non-CRLF text (`W112`,
  read-only) while `--fix-format` rewrites only `bucket/*.json` and `README.md`.
- **Architectures**: the nine portable official buckets accept `32bit`, `64bit`,
  `arm64` and `+` combinations, with `--url32` / `--hash32` /
  `--hash32-from-file`; `main-plus` rejects `32bit` by design. The nonportable
  skill also accepts all three.
- **Administrator rights are split out**: `scoop-create` has no elevation guard,
  no `github-exe-installer` recipe and no `msiexec` install mode. Those live in
  `scoop-create-np` alongside the `nonportable` bucket, where `is_admin` and
  `-Verb RunAs` are expected and not dangerous patterns.
- **Never add a `.json` data file** to the skill: bucket CI validates every changed
  `.json` anywhere in the repo against the manifest schema, so data uses `.jsonc`.

### Bucket profiles

**main-plus** is bin-first (39 of 40 packages install through `bin`, no shortcuts),
uses the canonical key order, `--flat-url` to collapse single-architecture blocks, an
optional `language` column in its three-column summary, and two extra rules: E012
(github checkver with a non-GitHub homepage) and E013 (a checkver field Scoop's schema
rejects).

**extras-plus** is shortcut-led with an English README; its single `⭐️ Summary` table
has five `###` sections and columns `App / Auto-Update ? / Note`. The lint baseline is
zero error-level findings and reports live counts because the bucket grows with every
autoupdate commit.

**official** serves the nine portable official buckets: `main`, `extras`,
`versions`, `nirsoft`, `sysinternals`, `php`, `nerd-fonts`, `java` and `games`.
It keeps the shared 23-rule baseline, adds `url32` / `hash32` and allows a
32bit-only or 32bit+arm64 architecture block. README formats differ between these
buckets: the row is only written when `--section` names a recognised table,
otherwise the command skips it with an explanation.

**np** (`scoop-create-np`) serves the official `nonportable` bucket. It adds the
`github-exe-installer` recipe (the default) and `github-msi`'s `msi_mode=install`
path (`is_admin` guard + `Start-Process msiexec ... -Verb RunAs`), keeps 32bit
support, and skips README row sync because the upstream README has no summary
table. The portable counterpart `scoop-create` rejects `nonportable` as a bucket.

## The consistency gate

The gate verifies both packages (five profiles in total): required files,
activation of every profile and bucket alias, catalog size and builder coverage,
rule counts (25/23/23/23 for `scoop-create`, 23 for `np`), E012 enabled only for
main-plus, administrator-rights builders present only in `scoop-create-np`,
documentation indexes, the no-`.json` guard, and both READMEs indexing both
packages.

```bash
python tools/parity_check.py     # 0 = consistent, 1 = drift
```

Exit codes match the skill: `0` clean, `1` drift. It imports the skill library but
does no network or `$Scoop` writes.

## Working on the skill

```bash
python scoop-create/scripts/scoop_manifest.py --bucket extras-plus lint --rules
python scoop-create/scripts/scoop_manifest.py --bucket extras-cn upd --all --checkver --apply --rehash
python scoop-create/scripts/sm_selftest.py --bucket all
python scoop-create-np/scripts/sm_selftest.py --bucket all
python tools/parity_check.py
python tools/tokencheck.py       # SKILL.md token / line budget
```

Adding a recipe: add it to `assets/recipes-common.jsonc` or a bucket overlay,
register its builder in `sm_core.py`, document it in `references/recipes.md`, then
run the self-check. Adding a rule: change `sm_core.py` and
`references/lint-rules.md` together. Keep prose in `.md`, data in `.jsonc`, and
never write a machine-local path into either package.

Skill authoring basics live in [`docs/basics.md`](docs/basics.md) (boundary,
triggers, steps, orchestration, length budget); `tools/tokencheck.py` applies the
5000-token / 500-line soft budget and checks the closing `篇幅说明` note.
