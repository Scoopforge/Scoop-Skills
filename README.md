# scoop-skills

[中文](README.zh.md)

Agent Skills for Scoop buckets. They turn "upstream shipped something new" or "upstream shipped a new version" into a single command — and they are what keeps those three buckets tracking upstream automatically.

Design principles, implementation trade-offs, algorithms and flowcharts live in the [Design](#design) section below; the last column of the contents table jumps straight to each package's part.

- **If you only want to install software**, you need nothing from this repository — jump to [Quick start for Scoop users](#quick-start-for-scoop-users).
- **If you want to help maintain the buckets**, the skill install and usage sections follow.

## Quick start for Scoop users

This assumes Scoop itself is installed; if not, run `irm get.scoop.sh | iex` in PowerShell. Three commands add the three buckets:

```powershell
scoop bucket add main-plus   https://github.com/Scoopforge/Main-Plus
scoop bucket add extras-plus https://github.com/Scoopforge/Extras-Plus
scoop bucket add extras-cn   https://github.com/Scoopforge/Extras-CN
```

Once added they behave like the official buckets — just install:

```powershell
scoop install <app>    # app names are listed in each bucket's README summary table
```

Add whichever one fits:

| Bucket        | Positioning                                                                                                                        | For whom                                                               |
| :------------ | :--------------------------------------------------------------------------------------------------------------------------------- | :--------------------------------------------------------------------- |
| `main-plus`   | A CLI enhancement of the official `main`: almost all `bin`-delivered, strict key order and conventions                             | Command-line tool users                                                |
| `extras-plus` | A desktop-app supplement to the official `extras`: shortcut-led, English README                                                    | Users whose GUI app is missing from `extras`                           |
| `extras-cn`   | Chinese-oriented: the summary table carries Chinese display names, plus an open-source-mirror section and a plaintext-mirror table | Chinese-speaking users, and anyone behind a network that needs mirrors |

Most packages carry `checkver` and `autoupdate`, so versions follow upstream through the bucket's Excavator; the bucket repos' README summary tables are the canonical package lists — this README deliberately does not copy counts that would go stale.

- **Want a package a bucket does not have, or found a stale version?** Open an issue in that bucket's repo.
- **Want to send a PR instead?** Use the skills below to generate or bump the manifest locally — the rule engine lints before any write, so most formatting problems CI would flag are caught before you commit.


## Installing a skill

The repository ships **one** package, `scoop-manifest`. The three buckets are runtime
profiles, not three skills: every command takes `--bucket <main-plus|extras-plus|extras-cn>`.
The package is self-contained — standard library only, no shared files outside it.

| Level   | Path                                     | Scope              |
| :------ | :--------------------------------------- | :----------------- |
| User    | `~/.workbuddy/skills/scoop-manifest/`    | all local projects |
| Project | `<project>/.workbuddy/skills/scoop-manifest/` | that project only  |

```bash
cp -r scoop-manifest ~/.workbuddy/skills/scoop-manifest
```

```powershell
# Windows: a directory junction needs no administrator rights
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\scoop-manifest" -Target "<repo>\scoop-manifest"
```

```bash
# macOS / Linux
ln -s "<repo>/scoop-manifest" ~/.workbuddy/skills/scoop-manifest
```

The old `scoop-main-plus`, `scoop-extras-plus` and `scoop-extras-cn` packages are
retired. Remove them from both the repository and the skills directory when upgrading.

## Using a skill

The trigger words are shared across all three buckets: *scoop manifest, generate /
update / lint manifest, checkver, autoupdate, hash, version bump, Excavator* plus the
bucket names. Because one skill serves three targets, **name the bucket** in the request.

### scoop-manifest

```text
Add a manifest for the new ripgrep release to main-plus.
```

```text
Which packages in extras-plus have drifted versions or URLs? Just lint, read-only.
```

```text
给 extras-cn 加一个新包，中文名是「飞书」，并把 README 总结表同步好。
```

These map to `gen --name <app> --recipe <recipe>`, `lint` and
`gen ... --section 跨平台 --readme` respectively. Bucket selection is explicit via
`--bucket`, inferred from `--repo` or the cwd, or taken from the only installed
bucket; ambiguity is refused rather than guessed:

```bash
python scripts/scoop_manifest.py --bucket main-plus lint
python scripts/scoop_manifest.py --bucket extras-cn gen --name myapp --recipe github-portable-zip --version 1.2.3 --desc 'My app' --homepage https://example.com --license MIT --url64 <url> --section 跨平台 --dry-run
python scripts/scoop_manifest.py --bucket extras-plus upd --all --checkver --apply --rehash
```

## Design

One architecture, three bucket profiles: recipe catalog, shared library, three-command
CLI, self-check, and a rule engine that runs before any write. The core lives in
`scripts/sm_core.py`; each profile contributes overrides and a recipe overlay that are
injected at runtime. `BUILDERS` and `LINT_RULES` are rebound after injection so they
point at the active profile's functions.

|             | `main-plus` | `extras-plus` | `extras-cn` |
| :---------- | :---------- | :------------ | :---------- |
| Rules       | 25          | 23            | 23          |
| Recipes     | 18          | 16            | 16          |
| Repo root   | cwd first, then `$Scoop` | installed bucket first | installed bucket first |
| README      | English, three columns | English, five sections | Chinese, four columns with 中文名称 |
| Description rules | English | English | CJK exempt from English wording and period rules |

```mermaid
flowchart TD
    B["--bucket selects a profile: main-plus / extras-plus / extras-cn"] --> S["Resolve bucket root: --repo, cwd, $Scoop"]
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
- **No 32bit**: `arch` accepts `64bit`, `arm64` and `64bit+arm64`.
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

**extras-cn** is Chinese-oriented: 中文名称 leads a four-column table, CJK cells are
padded by display width, tables are split across 跨平台 / Win 专属 / 开源镜像 plus a
plaintext mirror table, and CJK descriptions are exempt from English wording and
period rules. Two upstream bug fixes (jsonpath/xpath regexes, an over-escaped recursive
removal pattern) are promoted into the shared core.

## The consistency gate

The old fork-parity checker compared three copies. The new gate verifies one package
with three profiles: required files, activation of every profile, catalog size and
builder coverage, rule counts (25/23/23), E012 enabled only for main-plus,
documentation indexes, the no-`.json` guard, and both READMEs' package index.

```bash
python tools/parity_check.py     # 0 = consistent, 1 = drift
```

Exit codes match the skill: `0` clean, `1` drift. It imports the skill library but
does no network or `$Scoop` writes.

## Working on the skill

```bash
python scoop-manifest/scripts/scoop_manifest.py --bucket extras-plus lint --rules
python scoop-manifest/scripts/scoop_manifest.py --bucket extras-cn upd --all --checkver --apply --rehash
python scoop-manifest/scripts/sm_selftest.py --bucket all
python tools/parity_check.py
```

Adding a recipe: add it to `assets/recipes-common.jsonc` or a bucket overlay, register
its builder in `sm_lib`, document it in `references/recipes.md`, then run the self-check.
Adding a rule: change `sm_lib` and `references/lint-rules.md` together. Keep prose in
`.md`, data in `.jsonc`, and never write a machine-local path into the package.

## Contents

| Package                           | One-liner                          | Design                                |
| :-------------------------------- | :--------------------------------- | :------------------------------------ |
| [`scoop-manifest`](#scoop-manifest) | One skill for the three bucket manifests | [Design](#design)                 |
