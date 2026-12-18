# scoop-skills

[中文](README.md) · [Design notes](docs/design.en.md)

Three Scoop bucket Agent Skills: `scoop-main-plus`, `scoop-extras-plus`, `scoop-extras-cn`. They turn "upstream shipped something new" or "upstream shipped a new version" into a single command.

Design principles, implementation trade-offs, algorithms and flowcharts are in [docs/design.en.md](docs/design.en.md); the last column of the contents table links straight to each section.

Each skill is a self-contained package: a `SKILL.md` that the model loads on demand, plus `scripts/` (deterministic code), `references/` (long specs, read only when needed) and `assets/` (templates and data that never enter context). A skill's `name` in its frontmatter must equal its directory name, or it will not load.

The three packages are deliberate copy-paste forks, so each one can be carried to another machine on its own. The cost is drift, which is why the repository ships a gate, [`tools/parity_check.py`](tools/parity_check.py), that turns "the engineer remembered to propagate" into "the gate refused".

| Level   | Path                                  | Availability                                                   |
| :------ | :------------------------------------ | :------------------------------------------------------------- |
| User    | `~/.workbuddy/skills/<name>/`         | Every project on this machine                                  |
| Project | `<project>/.workbuddy/skills/<name>/` | That project only, and shared with anyone who gets the project |

## Installing a skill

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

## Working on the three skills

Each package validates itself offline, with no network access:

```bash
python scoop-main-plus/scripts/sm_selftest.py
python scoop-extras-plus/scripts/sm_selftest.py
python scoop-extras-cn/scripts/sm_selftest.py
```

The gate compares the shared scripts, the lint rule sets and the documentation skeleton across the three forks; run it from the repository root:

```bash
python tools/parity_check.py     # 0 = parity holds, 1 = drift
```

**Never add a `.json` data file to a Scoop skill.** The bucket CI validates every *changed* `.json` in the repository against Scoop's manifest schema — repo-wide, because the changed-file listing ignores its path filter. A non-manifest `.json` inside a skill turns CI red. That is why the recipe catalog ships as `assets/recipes.jsonc`: the `.jsonc` name is a deliberate dodge, and its content stays strict JSON rather than using comments.

**Never write a machine-local absolute path into a skill.** Packages get copied and ported, and a hard-coded path becomes wrong the moment it is copied. Refer to the skill itself with the `<this skill dir>` placeholder and to the home directory with `~`, resolve tool and environment locations at run time, and keep any expanded Scoop path out of every file — the self-check fails if one reappears.

## Contents

| Skill                                     | One line                             | Design                                        |
| :---------------------------------------- | :----------------------------------- | :-------------------------------------------- |
| [`scoop-main-plus`](#scoop-main-plus)     | Manifests for the Main-Plus bucket   | [Design](docs/design.en.md#scoop-main-plus)   |
| [`scoop-extras-plus`](#scoop-extras-plus) | Manifests for the Extras-Plus bucket | [Design](docs/design.en.md#scoop-extras-plus) |
| [`scoop-extras-cn`](#scoop-extras-cn)     | Manifests for the Extras-CN bucket   | [Design](docs/design.en.md#scoop-extras-cn)   |
