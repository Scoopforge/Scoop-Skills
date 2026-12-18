# scoop-skills

[中文](README.zh.md)

Three Scoop bucket Agent Skills: `scoop-main-plus`, `scoop-extras-plus`, `scoop-extras-cn`. They turn "upstream shipped something new" or "upstream shipped a new version" into a single command — and they are what keeps those three buckets tracking upstream automatically.

Design principles, implementation trade-offs, algorithms and flowcharts live in the [Design](#design) section below; the last column of the contents table jumps straight to each package's part.

Pick the right entry point first: **if you only want to install software**, you need nothing from this repository — jump to [Quick start for Scoop users](#quick-start-for-scoop-users). **If you want to help maintain the buckets**, the skill install and usage sections follow.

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

| Bucket          | Positioning                                                                                          | For whom                                                        |
| :-------------- | :--------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------- |
| `main-plus`     | A CLI enhancement of the official `main`: almost all `bin`-delivered, strict key order and conventions | Command-line tool users                                           |
| `extras-plus`   | A desktop-app supplement to the official `extras`: shortcut-led, English README                      | Users whose GUI app is missing from `extras`                    |
| `extras-cn`     | Chinese-oriented: the summary table carries Chinese display names, plus an open-source-mirror section and a plaintext-mirror table | Chinese-speaking users, and anyone behind a network that needs mirrors |

Most packages carry `checkver` and `autoupdate`, so versions follow upstream through the bucket's Excavator; the bucket repos' README summary tables are the canonical package lists — this README deliberately does not copy counts that would go stale.

- **Want a package a bucket does not have, or found a stale version?** Open an issue in that bucket's repo.
- **Want to send a PR instead?** Use the skills below to generate or bump the manifest locally — the rule engine lints before any write, so most formatting problems CI would flag are caught before you commit.

## Installing a skill

Each skill is a self-contained package: a `SKILL.md` that the model loads on demand, plus `scripts/` (deterministic code), `references/` (long specs, read only when needed) and `assets/` (templates and data that never enter context). A skill's `name` in its frontmatter must equal its directory name, or it will not load.

The three packages are deliberate copy-paste forks, so each one can be carried to another machine on its own. The cost is drift, which is why the repository ships a gate, [`tools/parity_check.py`](tools/parity_check.py), that turns "the engineer remembered to propagate" into "the gate refused".

| Level   | Path                                  | Availability                                                   |
| :------ | :------------------------------------ | :------------------------------------------------------------- |
| User    | `~/.workbuddy/skills/<name>/`         | Every project on this machine                                  |
| Project | `<project>/.workbuddy/skills/<name>/` | That project only, and shared with anyone who gets the project |

The simplest install is a copy — the app scans the directory tree on each launch, so a plain copy works with no further steps:

```bash
cp -r <skill> ~/.workbuddy/skills/<skill>            # user level, all projects
cp -r <skill> <project>/.workbuddy/skills/<skill>    # project level, that repo only
```

To keep one editable copy instead, link to it rather than copying:

```powershell
# Windows: a directory junction needs no administrator rights
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\<skill>" -Target "<repo>\<skill>"
```

```bash
# macOS / Linux
ln -s "<repo>/<skill>" ~/.workbuddy/skills/<skill>
```

## Using a skill

None of these skills needs an explicit command to fire. None declares `disable-model-invocation`, so the app loads one by matching your wording against the `description` and its trigger words. Two things follow from that: phrasing the request in the vocabulary the skill already lists is what makes it load, and naming the skill outright is the way to force it when a request could plausibly match more than one.

The examples below use each skill's own trigger words, together with the invocation each will build.

### scoop-main-plus

Triggers: *scoop manifest, generate / update / lint manifest, checkver, autoupdate, hash, version bump, Excavator, main-plus, scoop-main-plus.*

```text
Add a manifest for the new ripgrep release to main-plus.
```

```text
Bump every package in main-plus and recompute the hashes.
```

```text
Lint the main-plus bucket.
```

Under the hood those become `gen --name <app> --recipe <recipe>`, `upd --all --checkver --apply --rehash`, and `lint`, with the bucket resolved from `$Scoop` when you do not pass `--repo`.

### scoop-extras-plus

Triggers: the same set as main-plus, with *scoop-extras-plus* in place of *main-plus*.

```text
Add a manifest for the new IsoBuster release.
```

```text
Which packages in extras-plus have a version that no longer matches their URL?
```

```text
Sync the README summary table for the packages I just added.
```

The second is a read-only question the lint rules answer directly (`W104`), which is a cheaper way to audit than running a bump.

### scoop-extras-cn

Triggers: the same set plus *extras-cn* and *scoop-extras-cn*; the generate, update and lint manifest commands are also matched in Chinese.

```text
Add a new package to extras-cn and put its Chinese display name in the README.
```

```text
Check extras-cn's README summary table — which packages are missing from it?
```

```text
Lint every package in extras-cn and fix the formatting problems.
```

The first exercises the four-column README and the Chinese display-name column that this bucket alone has; the second reaches `W105`, whose hint names the exact spelling it found, which is what makes the display-name-versus-manifest-name mismatch diagnosable without reading the README by hand.

## Design

The three skills are siblings on one architecture: a recipe catalog, a shared library, a three-command CLI, a self-check, and a rule engine that validates the result before it is written.

They differ only where their target repositories force them to. The extras builds are the same skill ported to two buckets with different README conventions and different dominant package shapes; `scoop-extras-cn` additionally documents its divergence from `scoop-extras-plus` in the divergence section of its own `references/lint-rules.md` and at the top of its `references/coverage.md`.

|                 | `scoop-main-plus`          | `scoop-extras-plus`          | `scoop-extras-cn`          |
| :-------------- | :------------------------- | :--------------------------- | :------------------------- |
| Target bucket   | `$Scoop/buckets/main-plus` | `$Scoop/buckets/extras-plus` | `$Scoop/buckets/extras-cn` |
| Recipes         | 18                         | 16                           | 16                         |
| Lint rules      | 25                         | 23                           | 23                         |
| README language | English                    | English                      | Chinese                    |

**Common shape of each.** All three expose the same three trigger commands:

| Command    | Alias   | Job                                                             |
| :--------- | :------ | :-------------------------------------------------------------- |
| `generate` | `gen`   | Build a manifest from a recipe and fill it in                   |
| `update`   | `upd`   | Edit fields, bump the version, recompute hashes, probe upstream |
| `lint`     | `check` | Run the rule catalog and repair formatting                      |

Everything runs offline except `--checkver`, `--fetch-hash` and `--rehash`. Python standard library only, and the repo's Python target is 3.14; the scripts use no version-gated syntax, so an older 3.x still parses them. The scripts derive the package root themselves and run from any working directory. One pipeline sits behind all three commands:

```mermaid
flowchart TD
    S["Resolve the bucket root: --repo, else a walk up from the cwd, else $Scoop/buckets/name"] --> G
    G["Upstream shipped a new package"] --> GEN["generate, alias gen"]
    U["Upstream shipped a new version"] --> UPD["update, alias upd"]
    A["Audit what is already there"] --> LIN["lint, alias check"]
    GEN --> RC["Recipe catalog, assets/recipes.jsonc"]
    RC --> RE["Rule engine, 23 rules; 25 in main-plus"]
    UPD --> RE
    LIN --> RE
    RE --> D{"Error-level findings"}
    D -->|yes| X["The write is blocked, force overrides"]
    D -->|no| W["Write bucket/app.json plus the README summary row"]
```

### Shared guarantees

- **The bucket root is resolved at run time**, never baked in. The expansion order is `--repo <path>`, then a walk up from the current directory, then the bucket's own installed copy under `$Scoop`. No file in any package stores an expanded Scoop path, and the self-check fails if a literal reappears.
- **The rule engine runs before the write.** Error-level findings block it; `--force` overrides. `--dry-run` previews, `--print-json` dumps the result.
- **Existing key order is preserved.** `update` only slots *new* fields into their canonical position; a full reorder needs an explicit `--reorder`.
- **Hashes are never invented.** Either `--fetch-hash` streams the download and computes it, `--hash-from-file` uses a package already on disk, or the run prints the hint to follow up with `bin/checkhashes.ps1`.
- **The README is controlled.** Syncing touches only the summary tables it recognises and leaves every other column byte-identical. A missing section skips the sync with an explanation rather than mangling the file.
- **Line endings are CRLF repo-wide.** `.editorconfig` sets `end_of_line = crlf` for `[*]`, and `.gitattributes` makes the working tree match. A full `lint` walks the tree and reports every text file that is not CRLF (`W112`); that pass is read-only, and `--fix-format` rewrites only the two things the skill owns, `bucket/*.json` and `README.md`.
- **32bit is not supported.** `arch` accepts `64bit` and `arm64` only, so `url32` / `hash32` are neither accepted nor emitted.

The write target is always `<repo>/bucket/<app>.json` plus the README row; `bin/`, `scripts/` and `.github/` belong to Scoop and to each repo's CI and are never written to — the `W112` pass reads them, reports them, and leaves them alone.

### scoop-main-plus design

Manifests for the **Main-Plus** bucket, which is bin-first: 39 of its 40 packages install through `bin` and it declares no `shortcuts` at all. A shortcut is the exception and signals that the package is not really a CLI tool. The bucket resolves to `$Scoop/buckets/main-plus` from any working directory when no `--repo` is given.

`generate` settles six questions up front — upstream, what ships, version, what goes on PATH, whether a shortcut is genuinely wanted, and the implementation language for the README — and asks rather than guesses. This bucket emits canonical key order, uses `--flat-url` to collapse a single-architecture `architecture` block, and documents the population evidence behind each of its 18 recipes in `references/coverage.md`.

`generate` asks before it builds, and the hash has three sanctioned sources:

```mermaid
flowchart TD
    A["generate: upstream shipped a new package"] --> Q["Settle six questions by asking, never guessing"]
    Q --> Q1["Upstream, what ships, version"]
    Q1 --> Q2["What goes on PATH, whether a shortcut is really wanted, README language"]
    Q2 --> R["List the recipes, cross-checked against references/recipes.md"]
    R --> AR["arch takes 64bit and arm64 only, or flat-url to collapse the single-architecture block"]
    AR --> HS{"Where does the hash come from"}
    HS -->|fetch-hash| B["Build, write bucket/app.json, sync the README row"]
    HS -->|hash-from-file| B
    HS -->|neither given| HINT["The command prints the bin/checkhashes.ps1 hint"]
    HINT --> B
    B --> L["lint the app to confirm"]
```

### scoop-extras-plus design

Manifests for the **Extras-Plus** bucket (56 manifests, English-facing). Sixteen recipes; the README carries one `## ⭐️ Summary` table across five `###` sections with the three columns `App / Auto-Update ? / Note`.

`lint` aims at a baseline of **0 error-level findings** anywhere in the bucket, but the package self-check does not treat that as a hard assertion: the external bucket can acquire error-level findings from any upstream commit, so the self-check still prints the details, records only a warning, and reserves failure for issues the package itself can fix. `lint` prints live counts rather than a frozen number, because the bucket grows with every autoupdate commit. `SKILL.md` lists the real issues found so far, each tagged with the rule that caught it — a version pinned in the URL that no longer matches `version`, an `md5:` hash prefix Scoop does not accept, and a few README spellings that drifted from the manifest name.

Most questions about this bucket are answered by `lint` alone:

```mermaid
flowchart TD
    A["A question about extras-plus"] --> Q{"What is being asked"}
    Q -->|which packages have drifted| L["lint, read-only, W104 answers it without a bump"]
    Q -->|add a package| G["gen, 16 recipes, the README row goes into the one Summary table"]
    Q -->|bump a version| U["upd, checkver, apply, rehash"]
    L --> R["Rule engine, 23 rules"]
    G --> R
    U --> R
    R --> C["Report; the baseline is zero errors, so counts print live"]
```

### scoop-extras-cn design

Manifests for the **Extras-CN** bucket (88 manifests, Chinese-facing). Same recipe catalog, same builders, same canonical key order as the Extras-Plus build; the differences are the ones this bucket actually forces, and the divergence section of `references/lint-rules.md` tabulates all of them; the flags and invocations live in `references/cli.md`.

What makes this one distinct:

- **Bilingual descriptions.** 57 of 88 manifests use Chinese, so rules that enforce English phrasing stand down for any string containing CJK — and the trailing-period check with them, since a Chinese sentence legitimately ends with a full-width full stop.
- **A four-column README** (a Chinese display-name column before `App`) with CJK cells padded to display width, split across a cross-platform group, a Windows-only group and an open-source-mirror group, plus a two-column plain-text mirror table.
- **A rule that was dead code elsewhere.** The README check was gated on the literal English heading `## ⭐️ Summary`, which this repo spells with a Chinese heading, so it never fired. Re-gated on "the README has summary tables", it surfaced 35 findings that split cleanly into 17 stable-convention entries and 18 genuine README gaps — a good illustration of why a check nobody can pass is worse than no check.

Two upstream rule fixes were carried into this build because they are latent bugs rather than repo-specific choices: the `jsonpath` / `xpath` regex requirement, and a recursive-delete pattern that was over-escaped and could never match.

The README path is where this build differs most:

```mermaid
flowchart TD
    A["Add or sync a package in extras-cn"] --> B{"Is the description Chinese"}
    B -->|yes, 57 of 88 are| C["English-phrasing rules stand down, the trailing-period check with them"]
    B -->|no| D["The English rules apply as written"]
    C --> E["Sync the README summary row"]
    D --> E
    E --> F["Four columns, Chinese display name before App, CJK cells padded by display width"]
    F --> G{"Does the spelling match the manifest name"}
    G -->|no| H["W105 fires and names the spelling it found"]
    G -->|yes| I["Row written, every other column byte-identical"]
```

## The fork-parity gate

The gate exists because the packages are deliberate copy-paste forks: the price is a fix landing in one fork while the other two silently miss it, with every self-check still green. `tools/parity_check.py` never imports the skill code and never touches the network or `$Scoop` — pure filesystem, hashing and regex — so it is deterministic and runs offline. Five layers:

| Layer          | What it compares                                     | What a failure means                                          |
| :------------- | :--------------------------------------------------- | :------------------------------------------------------------ |
| symbol-present | markers every fork must keep (caching, `--profile`)  | a fork dropped one; this layer pins propagation               |
| value-parity   | rule ids, the `$Scoop` lookup, key signatures        | unrecorded drift fails; recorded warns; retired once unified  |
| doc-parity     | the `SKILL.md` skeleton plus the `references/` index | a section in one copy, missed in the others                   |
| core-parity    | byte-identical bodies in `sm_lib.py`                 | a change in one fork, missed in the other two                 |
| inventory      | both READMEs index each package                      | a package dropped from the index; the only layer that sees it |

The exit code follows the skills' own contract: `0` means parity holds (warnings for recorded divergences are still green), `1` means drift. Run `python tools/parity_check.py` from the repository root; the last line counts failures, recorded divergences and notes.

## Working on the three skills

The three commands also run without any agent: all the deterministic logic lives in `scripts/scoop_manifest.py`, standard library only, executable from any directory. The bucket root resolves in this order: `--repo`, then walking up from the cwd, then `$Scoop/buckets/<name>`:

```bash
python scoop-main-plus/scripts/scoop_manifest.py lint
python scoop-extras-cn/scripts/scoop_manifest.py upd --all --checkver --apply --rehash
```

Each package validates itself offline, with no network access:

```bash
python scoop-main-plus/scripts/sm_selftest.py
python scoop-extras-plus/scripts/sm_selftest.py
python scoop-extras-cn/scripts/sm_selftest.py
```

The gate compares the shared scripts, the lint rule sets and the documentation skeleton across the three forks (see [The fork-parity gate](#the-fork-parity-gate)); run it from the repository root:

```bash
python tools/parity_check.py     # 0 = parity holds, 1 = drift
```

**Never add a `.json` data file to a Scoop skill.** The bucket CI validates every *changed* `.json` in the repository against Scoop's manifest schema — repo-wide, because the changed-file listing ignores its path filter. A non-manifest `.json` inside a skill turns CI red. That is why the recipe catalog ships as `assets/recipes.jsonc`: the `.jsonc` name is a deliberate dodge, and its content stays strict JSON rather than using comments.

**Never write a machine-local absolute path into a skill.** Packages get copied and ported, and a hard-coded path becomes wrong the moment it is copied. Refer to the skill itself with the `<this skill dir>` placeholder and to the home directory with `~`, resolve tool and environment locations at run time, and keep any expanded Scoop path out of every file — the self-check fails if one reappears.

## Contents

| Skill                                     | One line                             | Design                                                    |
| :---------------------------------------- | :----------------------------------- | :-------------------------------------------------------- |
| [`scoop-main-plus`](#scoop-main-plus)     | Manifests for the Main-Plus bucket   | [Design](#scoop-main-plus-design)                         |
| [`scoop-extras-plus`](#scoop-extras-plus) | Manifests for the Extras-Plus bucket | [Design](#scoop-extras-plus-design)                       |
| [`scoop-extras-cn`](#scoop-extras-cn)     | Manifests for the Extras-CN bucket   | [Design](#scoop-extras-cn-design)                         |
