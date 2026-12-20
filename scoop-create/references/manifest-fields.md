# Manifest fields

This document is merged from the three custom bucket builds of the skill, plus the shared `official` profile. Read the section for the profile you are working on; shared mechanics are repeated per section so each profile stays self-contained.

## main-plus

This document describes the fields the Main-Plus repo (`bucket/*.json`)
actually uses. It is derived from statistics over the 41 manifests here, the
1653-manifest survey of the upstream `ScoopInstaller/Main` bucket recorded in
`references/coverage.md`, and the existing CI config; nothing is invented about
Scoop internals. Treat the
[Scoop Wiki · App Manifests](https://github.com/ScoopInstaller/Scoop/wiki/App-Manifests)
as authoritative.

### File-level conventions

| Item          | Convention                                              | Basis                                                                    |
| :------------ | :------------------------------------------------------ | :----------------------------------------------------------------------- |
| File name     | `<app>.json` where `app` matches `^[a-z0-9][a-z0-9-]*$` | 39/39 comply                                                             |
| Encoding      | UTF-8 without BOM                                       | `.editorconfig`'s `charset = utf-8`                                      |
| Indent        | 4 spaces                                                | `.editorconfig`                                                          |
| Line endings  | CRLF                                                    | `.editorconfig`'s `end_of_line = crlf` plus `.gitattributes`' `eol=crlf` |
| Trailing byte | exactly one newline required                            | `.editorconfig`'s `insert_final_newline = true`                          |
| Non-ASCII     | written literally, never \uXXXX-escaped                 | all 41 manifests are plain ASCII today                                   |

Status: of the 39 files only `typst-ts.json` uses LF endings, the single
formatting deviation (`lint` reports W109; `lint --fix-format` repairs it).

### Top-level fields

#### Required fields (CI fails when missing)

| Field         | Type             | Notes                                                                                                 | Sample in this repo                                         |
| :------------ | :--------------- | :---------------------------------------------------------------------------------------------------- | :---------------------------------------------------------- |
| `version`     | string           | Upstream version, **without the leading `v`**. A github `checkver` strips the tag's `v` automatically | all 39                                                      |
| `description` | string           | One-line English description. Capitalized, **no trailing period**, length <= 120                      | 39/39 comply                                                |
| `homepage`    | string           | Upstream homepage or repository URL                                                                   | all 39                                                      |
| `license`     | string or object | Prefer an SPDX identifier; use `{"identifier": ..., "url": ...}` when unsure                          | `choose` uses `GPL-3.0-only`; `android-cli` the object form |
| `checkver`    | string or object | How the version is detected, see the "checkver forms" section                                         | all 39                                                      |
| `autoupdate`  | object           | How URLs change on a version bump, see the "Writing autoupdate" section                               | all 39                                                      |

#### Download and install fields

| Field                              | Type               | Notes                                                                                                                                | Sample in this repo                                         |
| :--------------------------------- | :----------------- | :----------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------- |
| `url`                              | string or string[] | Single-architecture direct download URL. A top-level `url` together with `architecture` is redundant (W108)                          | 6 here, e.g. `micromamba`, `cxx2flow`                       |
| `hash`                             | string or string[] | sha256 of the download. **Must be 64 lowercase hex chars**; when `url` is an array, `hash` must be an array of the same length       | `micromamba`; the array form is upstream only               |
| `architecture`                     | object             | `{"64bit": {...}, "arm64": {...}}`; `64bit` is mandatory                                                                             | 33/39 use it; `choose` is 64bit-only, `typst-ts` adds arm64 |
| `extract_dir`                      | string             | Inner directory name the archive is extracted into                                                                                   | `feynman`, `ltex-ls-plus`, `cargo-update`                   |
| `extract_to`                       | string             | Subdirectory under `$dir` to extract into, usually the same value as `extract_dir`                                                   | none here; 7 upstream                                       |
| `innosetup`                        | bool               | Declares an InnoSetup payload so Scoop unpacks it natively, **instead of** a hand-written `installer.script`                         | none here; 22 upstream (`dvc`, `espanso`)                   |
| `installer`                        | object             | `{"script": ...}` for a custom install script (string or string array), or `{"file": ..., "args": [...]}` to run a bundled setup exe | none here; 46 upstream (`bun`, `go`)                        |
| `uninstaller`                      | object             | `{"script": ...}`, a custom uninstall script                                                                                         | none here; 34 upstream (`ant`, `busybox`)                   |
| `pre_install` / `post_install`     | string or string[] | Hooks before and after install                                                                                                       | `docker-completion`; upstream `ant`, `busybox`              |
| `pre_uninstall` / `post_uninstall` | string or string[] | Hooks before and after uninstall                                                                                                     | none here; 9 and 7 upstream                                 |

#### Integration fields

| Field          | Type                       | Notes                                                                                                          | Sample in this repo                                    |
| :------------- | :------------------------- | :------------------------------------------------------------------------------------------------------------- | :----------------------------------------------------- |
| `bin`          | string or `[exe, alias][]` | Executables to put on PATH. **This is how this bucket installs almost everything: 38 of 39**                   | `choose` uses a string; `open-code-review` uses a pair |
| `shortcuts`    | `[exe, name][]`            | Start-menu shortcuts. A third and fourth item (arguments, icon) are allowed; **the first two must be strings** | none here; 53 upstream                                 |
| `persist`      | string or string[]         | Directories / files kept across versions                                                                       | `micromamba`, `open-code-review`                       |
| `env_set`      | object                     | Environment variables written on install                                                                       | none here; upstream `ant` (`ANT_HOME`)                 |
| `env_add_path` | string or string[]         | Directories appended to PATH                                                                                   | `micromamba` (`envs\base`); upstream `ant` (`bin`)     |
| `psmodule`     | object                     | `{"name": ..., "path": ...}` for a PowerShell module package instead of `bin` / `shortcuts`                    | `docker-completion`                                    |
| `suggest`      | object or string           | Packages suggested alongside                                                                                   | `commix`, `n-m3u8dl-re`                                |
| `depends`      | string or string[]         | Hard dependency                                                                                                | none here; 56 upstream                                 |
| `notes`        | string or string[]         | Message printed after install                                                                                  | `commix`, `micromamba` (the array form)                |
| `##`           | string                     | **The documented way to leave a comment inside a manifest.** Scoop ignores it; use it instead of `_comment`    | none here; 14 upstream                                 |

#### The architecture block

This bucket writes an `architecture` block even when there is only one
architecture: 20 of the 41 manifests carry a one-key `architecture.64bit`, and
only 6 use a top-level `url` / `hash`. Upstream agrees (603 against 288), and so
does Extras in the opposite direction only because it is a desktop bucket.

`gen` therefore sets `arch_block` on the recipes that model this bucket's
mainstream shapes -- `github-cli-archive`, `toolchain-env` and
`github-single-exe` -- so a new manifest looks like its neighbours. Pass
`--flat-url` to collapse a single architecture to the top level instead. The
other recipes keep the collapsed form they have always had.

#### The `#/` fragment in URLs

The trailing `#/name` in a URL decides the file name on disk and
**therefore which way Scoop processes the download**:

| Form                  | Effect                                                                                                              | Sample in this repo               |
| :-------------------- | :------------------------------------------------------------------------------------------------------------------ | :-------------------------------- |
| `...exe#/dl.7z`       | unpack the exe as a 7z archive                                                                                      | none here; 149 upstream URLs      |
| `...exe#/dl.zip`      | unpack as a zip                                                                                                     | none here; 10 upstream URLs       |
| `...exe#/choose.exe`  | pin the saved name and keep the file as an exe                                                                      | `choose`, `cxx2flow`, `json-tui`  |
| `...msi#/setup.msi_`  | keep the MSI as a file; **the trailing `_` hides the extension, so Scoop does not pick `Expand-MsiArchive` for it** | none here; 4 upstream URLs        |

`lib/decompress.ps1` chooses the extraction function from the **on-disk file
name**, matching `\.zip$`, `\.msi$` and (`innosetup` only) `\.exe$`, then falling
back to "is this 7z-readable". A name ending in `_` matches none of those, which
is the whole point of the convention: without the underscore an `.msi` download
is silently unpacked with `Expand-MsiArchive` instead of reaching your
`installer.script`.

The `#/<tool>.exe` form is the one this bucket leans on hardest, because a CLI
release is usually called something like `mytool-x86_64-pc-windows-msvc.exe`
while the shim in `bin` has to be `mytool.exe`. No recipe renames for you: put
the fragment in the URL.

### checkver forms

| Form          | Structure                                            | Use when                                                       | Sample in this repo                                             |
| :------------ | :--------------------------------------------------- | :------------------------------------------------------------- | :-------------------------------------------------------------- |
| string        | `"checkver": "github"`                               | `homepage` is the repository itself (`https://github.com/o/r`) | 22 of 40, e.g. `choose`, `sttr`                                 |
| github object | `{"github": "https://github.com/o/r"}`               | the homepage is not GitHub but releases are                    | `calepin`, `moviebox`, `typst-ts`                               |
| bare regex    | `"checkver": "Version ([\\d.]+)"`                    | the homepage itself lists the version and a regex can read it  | none here; 47 upstream (`cacert`)                               |
| url + regex   | `{"url": ..., "regex": ...}`, optionally `+ replace` | upstream is a website / own CDN / vendor endpoint              | `android-cli`, `docker-completion`, `micromamba`, `n-m3u8dl-re` |
| jsonpath      | `{"url": ..., "jsonpath": ..., "regex": ...}`        | only an API or rolling builds are offered                      | none here; upstream `chromedriver`, `dart`                      |
| xpath         | `{"url": ..., "xpath": ..., "regex": ...}`           | the version lives in an XML / RSS document                     | none here; 4 upstream                                           |
| sourceforge   | `{"sourceforge": "project/path", "regex": ...}`      | upstream is a SourceForge project                              | none here; upstream `boost`, `gdisk`                            |
| script        | `{"script": [...], "regex": ...}`                    | a PowerShell request is needed to get the value                | none here; upstream `cangjie`, `pnpm`                           |

Key points:

- The **`github` and `sourceforge` forms need no `regex`**; `url`, `script`,
  `xpath` and `jsonpath` must have one.
- **`checkver` with no `url` scrapes `homepage`** -- `bin/checkver.ps1` sets
  `$url = $json.homepage` under its "Not Specified" branch. A regex on its own
  is the shorthand for exactly that.
- **`"checkver": "github"` reads `homepage`, never `url`.** Scoop skips the
  manifest unless that homepage starts with `https://github.com/`, so a project
  whose homepage is a Pages site or its own domain needs the object form.
  `moviebox` and `music-dl` both failed CI this way. The skill's own probe is
  laxer -- it falls back to the repository in the download URL -- which is why
  `lint` stayed green while the Excavator complained.
- `reverse`, `replace` and `useragent` need the **object** form; a bare string
  cannot carry them.
- A `checkver.github` value must be a repository URL, **never an
  `api.github.com` one**: Scoop appends `/releases/latest` unconditionally, so
  the API path turns into a 404 (W111). Put the API endpoint in `checkver.url`.
  83 upstream manifests get this wrong; this repo currently has none.
- Prefer a `(?<version>...)` named group; without one Scoop takes the first
  group. `n-m3u8dl-re` carries a second one, `(?<date>...)`, into `autoupdate`.
- `jsonpath` may also be spelled `jp`; both are read, and one upstream manifest
  uses `re` as an alias for `regex`.
- A leading `v` in the upstream tag needs no handling; Scoop strips it.
- The `script` form needs a Scoop environment, so this skill's `update --checkver`
  cannot probe it offline and says so explicitly.

### Writing autoupdate

`autoupdate` describes what the URL looks like once the version is `$version`.

| Case                       | Form                                                                            | Sample in this repo             |
| :------------------------- | :------------------------------------------------------------------------------ | :------------------------------ |
| top-level `url`            | `{"url": ".../v$version/app-$version.zip"}`                                     | `micromamba`, `cxx2flow`        |
| `architecture`             | `{"architecture": {"64bit": {"url": ...}, "arm64": {"url": ...}}}`              | `calepin`, `typst-ts`           |
| hash from a checksum file  | `{"url": ..., "hash": {"url": "$url.sha256", "regex": "$sha256\\s+$basename"}}` | upstream `cacert`, `ant`        |
| hash from a web page       | `{"url": ..., "hash": {"url": ..., "regex": ...}}`                              | upstream `busybox`              |
| `extract_dir` re-templated | `{"extract_dir": "...-$version", ...}`                                          | `feynman`, `ltex-ls-plus`       |

**Two hard constraints (`lint` checks both)**:

1. If a manifest uses `architecture`, `autoupdate` must also supply
   per-architecture URLs (W103); otherwise Excavator will not update them on a
   bump. This repo has no such finding today; upstream has 29.
2. If the current download URL carries a version, the `autoupdate` URL must
   carry `$version` (W110); otherwise the version rises while the URL stays put
   and the package goes stale forever. This repo has no such finding today.

One thing no rule catches, worth fixing by hand: `typst-ts` installs from
`...-x86_64-pc-windows-msvc.zip` but its `autoupdate` points at the same asset
with a `.tar.gz` suffix. Scoop copes -- both unpack -- but the manifest
mislabels what it will fetch after the next Excavator run.

### Canonical key order

Field order produced by `gen` (`CANONICAL_ORDER` in `sm_core.py`):

```text
### → version → description → homepage → license → notes → architecture → url32 → hash32 → url
→ hash → pre_install → installer → innosetup → extract_dir → extract_to
→ post_install → psmodule → bin → shortcuts → persist → env_set → env_add_path
→ suggest → depends → uninstaller → pre_uninstall → post_uninstall
→ checkver → autoupdate
```

Nested levels have their own order:

| Parent                      | Order                                                                                                                                          |
| :-------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------- |
| `architecture`              | `32bit` → `64bit` → `arm64`                                                                                                                   |
| `architecture.<arch>`       | `url`, `hash`, `pre_install`, `installer`, `innosetup`, `extract_dir`, `extract_to`, `post_install`, `psmodule`, `bin`, `shortcuts`, `persist` |
| `checkver`                  | `github`, `url`, `sourceforge`, `script`, `jsonpath`, `xpath`, `regex`, `replace`, `reverse`, `useragent`                                      |
| `autoupdate`                | `architecture`, `url`, `hash`, `extract_dir`, `bin`, `shortcuts`                                                                               |
| `installer` / `uninstaller` | `script`, `args`                                                                                                                               |
| `hash`                      | `url`, `regex`, `jsonpath`                                                                                                                     |

`update` **does not rewrite the whole file** (avoiding huge diffs): existing
fields keep their position and only new fields are inserted in the order
above. Pass `--reorder` to rewrite everything.

### The README summary table

The README carries one table of every app, under `## ⭐️ Summary`, with **three
columns**:

| Column          | Filled from                                           |
| :-------------- | :---------------------------------------------------- |
| `App`           | `[<name>](<homepage>)`, inserted alphabetically       |
| `Language`      | `--language` (Rust / Go / Python / C++ / ...)         |
| `Auto-Update ?` | `✓`, taken from `readme.auto_mark` in `recipes.jsonc` |

The section is detected, not hard-coded: with a single table in the file
`--section` can be omitted, and the column meaning is read from the header, so a
bucket that labels the third column `Note` instead (Extras-Plus) keeps working.
A column the skill does not recognise is left exactly as it was, which is what
makes re-syncing an existing row a no-op.

Six manifests are currently missing from the table (W105): `android-cli`,
`calepin`, `docker-completion`, `muscle`, `seqkit`, `vsearch`.

### When not to use this skill

- PowerShell build outputs, MSI customisation, or private unpacking logic
  beyond `$PLUGINSDIR` -- writing the manifest by hand is easier.
- Upstream ships an installer that needs interaction and cannot run silently.
- Archives over 2GB (Scoop's `aria2` and hash verification degrade).

### Related files

- Which recipe applies, and what it emits: `references/recipes.md`
- Where the recipes came from, and what is not covered: `references/coverage.md`
- Lint rules: `references/lint-rules.md`
- Recipe data (single source of truth): `assets/recipes.jsonc`

## extras-plus

This document describes the fields the Extras-Plus repo (`bucket/*.json`)
actually uses. It is derived from statistics over the 65 manifests here, the
2,389-manifest survey in `references/coverage.md`, and the existing CI config;
nothing is invented about Scoop internals.
[Scoop Wiki · App Manifests](https://github.com/ScoopInstaller/Scoop/wiki/App-Manifests)
as authoritative.

### File-level conventions

| Item          | Convention                                              | Basis                                                                    |
| :------------ | :------------------------------------------------------ | :----------------------------------------------------------------------- |
| File name     | `<app>.json` where `app` matches `^[a-z0-9][a-z0-9-]*$` | 56/56 comply                                                             |
| Encoding      | UTF-8 without BOM                                       | `.editorconfig`'s `charset = utf-8`                                      |
| Indent        | 4 spaces                                                | `.editorconfig`                                                          |
| Line endings  | CRLF                                                    | `.editorconfig`'s `end_of_line = crlf` plus `.gitattributes`' `eol=crlf` |
| Trailing byte | exactly one newline required                            | `.editorconfig`'s `insert_final_newline = true`                          |
| Non-ASCII     | written literally, never \uXXXX-escaped                 | all 65 manifests are plain ASCII today                                   |

Status: of the 56 files only `isobuster.json` uses LF endings, the single
formatting deviation (`lint` reports W109; `lint --fix-format` repairs it).

### Top-level fields

#### Required fields (CI fails when missing)

| Field         | Type             | Notes                                                                                                 | Sample in this repo                                              |
| :------------ | :--------------- | :---------------------------------------------------------------------------------------------------- | :--------------------------------------------------------------- |
| `version`     | string           | Upstream version, **without the leading `v`**. A github `checkver` strips the tag's `v` automatically | all 56                                                           |
| `description` | string           | One-line English description. Capitalized, **no trailing period**, length <= 120                      | 55/56 comply (`affinity` ends with a period)                     |
| `homepage`    | string           | Upstream homepage or repository URL                                                                   | all 56                                                           |
| `license`     | string or object | Prefer an SPDX identifier; use `{"identifier": ..., "url": ...}` when unsure                          | `veracrypt` uses `"Apache-2.0"`; `bitcomet` uses the object form |
| `checkver`    | string or object | How the version is detected, see the "checkver forms" section                                         | all 56                                                           |
| `autoupdate`  | object           | How URLs change on a version bump, see the "Writing autoupdate" section                               | all 56                                                           |

#### Download and install fields

| Field                              | Type               | Notes                                                                                                                                | Sample in this repo                                 |
| :--------------------------------- | :----------------- | :----------------------------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------- |
| `url`                              | string or string[] | Single-architecture direct download URL. A top-level `url` together with `architecture` is redundant (W108)                          | `veracrypt` uses a top-level `url`                  |
| `hash`                             | string or string[] | sha256 of the download. **Must be 64 lowercase hex chars**; when `url` is an array, `hash` must be an array of the same length       | `normcap` and `buzz` use the array form             |
| `architecture`                     | object             | `{"64bit": {...}, "arm64": {...}}`; `64bit` is mandatory                                                                             | 40/56 use it; `claude-desktop` covers 64bit + arm64 |
| `extract_dir`                      | string             | Inner directory name the archive is extracted into                                                                                   | `cytoscape`, `comfyui`                              |
| `extract_to`                       | string             | Subdirectory under `$dir` to extract into, usually the same value as `extract_dir`                                                   | `bananas`, `aionui`                                 |
| `innosetup`                        | bool               | Declares an InnoSetup payload so Scoop unpacks it natively, **instead of** a hand-written `installer.script`                         | `scihubeva`, `winhance`, `pastemd`                  |
| `installer`                        | object             | `{"script": ...}` for a custom install script (string or string array), or `{"file": ..., "args": [...]}` to run a bundled setup exe | `vibe`, `texlive`, `cap`                            |
| `uninstaller`                      | object             | `{"script": ...}`, a custom uninstall script                                                                                         | `comfyui-manager`, `linkandroid`                    |
| `pre_install` / `post_install`     | string or string[] | Hooks before and after install                                                                                                       | `veracrypt`, `mogan`                                |
| `pre_uninstall` / `post_uninstall` | string or string[] | Hooks before and after uninstall                                                                                                     | `mogan`, `affinity`                                 |

#### Integration fields

| Field          | Type                       | Notes                                                                                                          | Sample in this repo                            |
| :------------- | :------------------------- | :------------------------------------------------------------------------------------------------------------- | :--------------------------------------------- |
| `bin`          | string or `[exe, alias][]` | Executables to put on PATH                                                                                     | `isobuster` uses a string; `aionui` uses pairs |
| `shortcuts`    | `[exe, name][]`            | Start-menu shortcuts. A third and fourth item (arguments, icon) are allowed; **the first two must be strings** | `dbgate` passes `--user-data-dir`              |
| `persist`      | string or string[]         | Directories / files kept across versions                                                                       | `mogan`, `veracrypt`                           |
| `env_set`      | object                     | Environment variables written on install                                                                       | `TEXMACS_HOME_PATH` in `mogan`                 |
| `env_add_path` | string or string[]         | Directories appended to PATH                                                                                   | `bin\windows` in `texlive`                     |
| `psmodule`     | object                     | `{"name": ..., "path": ...}` for a PowerShell module package instead of `bin` / `shortcuts`                    | none here; `completionpredictor` upstream      |
| `suggest`      | object or string           | Packages suggested alongside                                                                                   | `cytoscape`, `stirlingpdf`                     |
| `depends`      | string or string[]         | Hard dependency                                                                                                | `scoopforge/comfyui` in `comfyui-manager`      |
| `notes`        | string                     | Message printed after install                                                                                  | `dingtalk-en`, `ecopaste`                      |
| `##`           | string                     | **The documented way to leave a comment inside a manifest.** Scoop ignores it; use it instead of `_comment`    | none here; 54 upstream manifests               |

#### The `#/` fragment in URLs

The trailing `#/name` in a URL decides the file name on disk and
**therefore which way Scoop processes the download**:

| Form                                 | Effect                                                                                                              | Sample in this repo              |
| :----------------------------------- | :------------------------------------------------------------------------------------------------------------------ | :------------------------------- |
| `...exe#/dl.7z`                      | unpack the exe as a 7z archive                                                                                      | `dingtalk-en`, `mogan`, `aionui` |
| `...exe#/dl.zip`                     | unpack as a zip                                                                                                     | `claude-desktop`                 |
| `...exe#/setup.exe`                  | keep it as an exe and hand it to `installer.script`                                                                 | `veracrypt`                      |
| `...msi#/setup.msi_`                 | keep the MSI as a file; **the trailing `_` hides the extension, so Scoop does not pick `Expand-MsiArchive` for it** | `affinity`, `normcap`            |
| `...?d=x&v=1#/isobuster_install.exe` | query string and fragment together                                                                                  | `isobuster`                      |

`lib/decompress.ps1` chooses the extraction function from the **on-disk file
name**, matching `\.zip$`, `\.msi$` and (`innosetup` only) `\.exe$`, then falling
back to "is this 7z-readable". A name ending in `_` matches none of those, which
is the whole point of the convention: without the underscore an `.msi` download
is silently unpacked with `Expand-MsiArchive` instead of reaching your
`installer.script`.

### checkver forms

| Form          | Structure                                            | Use when                                                      | Sample in this repo                |
| :------------ | :--------------------------------------------------- | :------------------------------------------------------------ | :--------------------------------- |
| string        | `"checkver": "github"`                               | the GitHub repo can be derived from `url` / `homepage`        | `scihubeva`, `alexandria`          |
| github object | `{"github": "https://github.com/o/r"}`               | the homepage is not GitHub but releases are                   | `bananas`, `mogan`                 |
| bare regex    | `"checkver": "Version ([\\d.]+)"`                    | the homepage itself lists the version and a regex can read it | none here; 147 upstream manifests  |
| url + regex   | `{"url": ..., "regex": ...}`, optionally `+ replace` | upstream is a website / own CDN                               | `veracrypt`, `bitcomet`, `texlive` |
| jsonpath      | `{"url": ..., "jsonpath": ..., "regex": ...}`        | only an API or rolling builds are offered                     | `comfyui-manager`, `filecentipede` |
| xpath         | `{"url": ..., "xpath": ..., "regex": ...}`           | the version lives in an XML / RSS document                    | none here; 15 upstream manifests   |
| sourceforge   | `{"sourceforge": "project/path", "regex": ...}`      | upstream is a SourceForge project                             | none here; 15 upstream manifests   |
| script        | `{"script": [...], "regex": ...}`                    | a PowerShell request is needed to get the value               | `dingtalk-en` (the only one)       |

Key points:

- The **`github` and `sourceforge` forms need no `regex`**; `url`, `script`,
  `xpath` and `jsonpath` must have one.
- **`checkver` with no `url` scrapes `homepage`** — `bin/checkver.ps1` sets
  `$url = $json.homepage` under its "Not Specified" branch. A regex on its own
  is the shorthand for exactly that.
- `reverse`, `replace` and `useragent` need the **object** form; a bare string
  cannot carry them.
- A `checkver.github` value must be a repository URL, **never an
  `api.github.com` one**: Scoop appends `/releases/latest` unconditionally, so
  the API path turns into a 404 (W111). Put the API endpoint in `checkver.url`.
- Prefer a `(?<version>...)` named group; without one Scoop takes the first group.
- `jsonpath` may also be spelled `jp`; both are read.
- A leading `v` in the upstream tag needs no handling; Scoop strips it.
- The `script` form needs a Scoop environment, so this skill's `update --checkver`
  cannot probe it offline and says so explicitly.

### Writing autoupdate

`autoupdate` describes what the URL looks like once the version is `$version`.

| Case                      | Form                                                                            | Sample in this repo    |
| :------------------------ | :------------------------------------------------------------------------------ | :--------------------- |
| top-level `url`           | `{"url": ".../v$version/app-$version.zip"}`                                     | `veracrypt`            |
| `architecture`            | `{"architecture": {"64bit": {"url": ...}, "arm64": {"url": ...}}}`              | `aionui`, `tylina`     |
| hash from a checksum file | `{"url": ..., "hash": {"url": "$url.sha256", "regex": "$sha256\\s+$basename"}}` | `veracrypt`, `texlive` |
| hash from a web page      | `{"url": ..., "hash": {"url": ..., "regex": ...}}`                              | `bitcomet`             |

**Two hard constraints (`lint` checks both)**:

1. If a manifest uses `architecture`, `autoupdate` must also supply
   per-architecture URLs (W103); otherwise Excavator will not update them on
   a bump. Four violate this today: `bitcomet`, `comfyui-manager`, `hermes-one`,
   `mineru`.
2. If the current download URL carries a version, the `autoupdate` URL must
   carry `$version` (W110); otherwise the version rises while the URL stays put
   and the package goes stale forever. `cumora` is exactly that case (URL
   pinned to `v0.1.64` while `version` says 0.18.4).

### Canonical key order

Field order produced by `gen` (`CANONICAL_ORDER` in `sm_core.py`):

```text
### → version → description → homepage → license → notes → architecture → url32 → hash32 → url
→ hash → pre_install → installer → innosetup → extract_dir → extract_to
→ post_install → psmodule → bin → shortcuts → persist → env_set → env_add_path
→ suggest → depends → uninstaller → pre_uninstall → post_uninstall
→ checkver → autoupdate
```

Nested levels have their own order:

| Parent                      | Order                                                                                                                                          |
| :-------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------- |
| `architecture`              | `32bit` → `64bit` → `arm64`                                                                                                                   |
| `architecture.<arch>`       | `url`, `hash`, `pre_install`, `installer`, `innosetup`, `extract_dir`, `extract_to`, `post_install`, `psmodule`, `bin`, `shortcuts`, `persist` |
| `checkver`                  | `github`, `url`, `sourceforge`, `script`, `jsonpath`, `xpath`, `regex`, `replace`, `reverse`, `useragent`                                      |
| `autoupdate`                | `architecture`, `url`, `hash`, `extract_dir`, `bin`, `shortcuts`                                                                               |
| `installer` / `uninstaller` | `script`, `args`                                                                                                                               |
| `hash`                      | `url`, `regex`, `jsonpath`                                                                                                                     |

`arch` takes `64bit`, `arm64`, or a `+` joined combination. In the official
bucket profile it also accepts `32bit`, with `url32` / `hash32` generated and
rewritten by `update`; in the three custom profiles 32bit is out of scope by
decision and is rejected with the list of valid values.

`update` **does not rewrite the whole file** (avoiding huge diffs): existing
fields keep their position and only new fields are inserted in the order
above. Pass `--reorder` to rewrite everything.

### When not to use this skill

- PowerShell build outputs, MSI customisation, or private unpacking logic
  beyond `$PLUGINSDIR` -- writing the manifest by hand is easier.
- Upstream ships an installer that needs interaction and cannot run silently.
- Archives over 2GB (Scoop's `aria2` and hash verification degrade).

### Related files

- Which recipe applies, and what it emits: `references/recipes.md`
- Where the recipes came from, and what is not covered: `references/coverage.md`
- Lint rules: `references/lint-rules.md`
- Recipe data (single source of truth): `assets/recipes.jsonc`

## extras-cn

This document describes the fields the **Extras-CN** repo (`bucket/*.json`)
actually uses. It is derived from statistics over the 92 manifests here, the
2,389-manifest survey in `references/coverage.md`, and the existing CI config;
nothing is invented about Scoop internals. Treat the
[Scoop Wiki · App Manifests](https://github.com/ScoopInstaller/Scoop/wiki/App-Manifests)
as authoritative.

This repo targets Chinese users, so several conventions differ from the
English-language buckets. Those differences are called out inline and
summarised in the "How this repo differs from the English-language buckets" section.

### File-level conventions

| Item          | Convention                                              | Basis                                                                    |
| :------------ | :------------------------------------------------------ | :----------------------------------------------------------------------- |
| File name     | `<app>.json` where `app` matches `^[a-z0-9][a-z0-9-]*$` | 87/88 comply                                                             |
| Encoding      | UTF-8 without BOM                                       | `.editorconfig`'s `charset = utf-8`                                      |
| Indent        | 4 spaces                                                | `.editorconfig`                                                          |
| Line endings  | CRLF                                                    | `.editorconfig`'s `end_of_line = crlf` plus `.gitattributes`' `eol=crlf` |
| Trailing byte | exactly one newline required                            | `.editorconfig`'s `insert_final_newline = true`                          |
| Non-ASCII     | written literally, never \uXXXX-escaped                 | 57 of the 88 descriptions are Chinese and stored as raw UTF-8            |

Status: all 88 files round-trip byte-identically through the serializer, so no
file currently trips W109. The one file-name deviation is `mpv.net-cm.json`:
its stem contains a `.`, which `^[a-z0-9][a-z0-9-]*$` rejects (E009). Renaming
it would be a breaking change for existing users, so it is left as is.

### Top-level fields

#### Required fields (CI fails when missing)

| Field         | Type             | Notes                                                                                                 | Sample in this repo                                                                               |
| :------------ | :--------------- | :---------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------ |
| `version`     | string           | Upstream version, **without the leading `v`**. A github `checkver` strips the tag's `v` automatically | `clash-mi` is `1.0.30.1605`                                                                       |
| `description` | string           | One-line description. **Chinese is expected here**; an English phrase is also fine                    | 57/88 are Chinese (`douyin` is `抖音`)                                                            |
| `homepage`    | string           | Upstream homepage or repository URL                                                                   | all 88                                                                                            |
| `license`     | string or object | Prefer an SPDX identifier; use `{"identifier": ..., "url": ...}` when unsure                          | 10 use the object form (`clash-mi`, `feishu`); 5 of the 78 strings are free text rather than SPDX |
| `checkver`    | string or object | How the version is detected, see the "checkver forms" section                                         | 86/88 (not `edrawmax8`, `mpv.net-cm`)                                                             |
| `autoupdate`  | object           | How URLs change on a version bump, see the "Writing autoupdate" section                               | 86/88                                                                                             |

#### Download and install fields

| Field                              | Type               | Notes                                                                                                                                | Sample in this repo                                                     |
| :--------------------------------- | :----------------- | :----------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------------- |
| `url`                              | string or string[] | Single-architecture direct download URL. A top-level `url` together with `architecture` is redundant (W108)                          | 30 manifests have no `architecture` block at all                        |
| `hash`                             | string or string[] | sha256 of the download. **Must be 64 lowercase hex chars**; when `url` is an array, `hash` must be an array of the same length       | `tts-vue-next` (single, with `#/` fragment)                             |
| `architecture`                     | object             | `{"64bit": {...}, "arm64": {...}}`; `64bit` is mandatory                                                                             | 58/88 use it; arm64 is rare here                                        |
| `extract_dir`                      | string             | Inner directory name the archive is extracted into                                                                                   | 22 manifests; `msys2-cn`, `vlc-cn`, `quicker`                           |
| `extract_to`                       | string             | Subdirectory under `$dir` to extract into, usually the same value as `extract_dir`                                                   | `autotyper`, `utools`, `qunwen`, `feishu`                               |
| `innosetup`                        | bool               | Declares an InnoSetup payload so Scoop unpacks it natively, **instead of** a hand-written `installer.script`                         | `lceda`, `lceda-pro`, `edrawmax`, `qingjian`, `navicat-premium-lite-cn` |
| `installer`                        | object             | `{"script": ...}` for a custom install script (string or string array), or `{"file": ..., "args": [...]}` to run a bundled setup exe | `dehelper`, `miniforge-cn`, `neteasemusic`                              |
| `uninstaller`                      | object             | `{"script": ...}`, a custom uninstall script                                                                                         | `clash-mi`, `miniforge-cn`                                              |
| `pre_install` / `post_install`     | string or string[] | Hooks before and after install                                                                                                       | `miniforge-cn` (both)                                                   |
| `pre_uninstall` / `post_uninstall` | string or string[] | Hooks before and after uninstall                                                                                                     | `clash-mi`                                                              |

#### Integration fields

| Field          | Type                       | Notes                                                                                                                                                       | Sample in this repo                                 |
| :------------- | :------------------------- | :---------------------------------------------------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------- |
| `bin`          | string or `[exe, alias][]` | Executables to put on PATH                                                                                                                                  | 20 manifests; `clash-mi` uses a string              |
| `shortcuts`    | `[exe, name][]`            | Start-menu shortcuts. A third and fourth item (arguments, icon) are allowed; **the first two must be strings**                                              | `msys2-cn`, `tts-vue-next` (which passes flags)     |
| `persist`      | string or string[]         | Directories / files kept across versions                                                                                                                    | `feishu`, `tim`, `vlc-cn` (21 manifests)            |
| `env_set`      | object                     | Environment variables written on install                                                                                                                    | `mogan-cn`, `baidupcs-go`                           |
| `env_add_path` | string or string[]         | Directories appended to PATH                                                                                                                                | **none in this bucket**; `texlive` upstream         |
| `psmodule`     | object                     | `{"name": ..., "path": ...}` for a PowerShell module package instead of `bin` / `shortcuts`                                                                 | none here; `completionpredictor` upstream           |
| `suggest`      | object or string           | Packages suggested alongside                                                                                                                                | `dbeaver-cn`, `libreoffice-cn`                      |
| `depends`      | string or string[]         | Hard dependency, **usually pointing at another bucket**: this repo ships no `comfyui`, so a dependency reads `extras/7zip` rather than `scoopforge/comfyui` | **none in this bucket**; `comfyui-manager` upstream |
| `notes`        | string                     | Message printed after install                                                                                                                               | `wechatdevtools`, `yuque` (13 manifests)            |
| `##`           | string                     | **The documented way to leave a comment inside a manifest.** Scoop ignores it; use it instead of `_comment`                                                 | none here; 54 upstream manifests                    |
| `##`           | string                     | **The documented way to leave a comment inside a manifest.** Scoop ignores it; use it instead of `_comment`                                                 | none here; 54 upstream manifests                    |

#### The `#/` fragment in URLs

The trailing `#/name` in a URL decides the file name on disk and
**therefore which way Scoop processes the download**:

| Form                  | Effect                                                                                                              | Sample in this repo                              |
| :-------------------- | :------------------------------------------------------------------------------------------------------------------ | :----------------------------------------------- |
| `...exe#/dl.7z`       | unpack the exe as a 7z archive                                                                                      | 10 manifests; `douyin`, `tim`, `wpsoffice-cn`    |
| `...exe#/name.zip`    | unpack as a zip                                                                                                     | `tts-vue-next` (`#/tts-vue-next.zip`)            |
| `...exe#/setup.exe`   | keep it as an exe and hand it to `installer.script`                                                                 | `dehelper`, `eshelper`, `frhelper`, `dashplayer` |
| `...msi#/setup.msi_`  | keep the MSI as a file; **the trailing `_` hides the extension, so Scoop does not pick `Expand-MsiArchive` for it** | `libreoffice-cn`, `quicker`                      |
| `...?d=x&v=1#/name`   | query string and fragment together                                                                                  | none here; `isobuster` upstream                  |

`lib/decompress.ps1` chooses the extraction function from the **on-disk file
name**, matching `\.zip$`, `\.msi$` and (`innosetup` only) `\.exe$`, then falling
back to "is this 7z-readable". A name ending in `_` matches none of those, which
is the whole point of the convention: without the underscore an `.msi` download
is silently unpacked with `Expand-MsiArchive` instead of reaching your
`installer.script`.

### checkver forms

| Form          | Structure                                            | Use when                                                      | Sample in this repo                         |
| :------------ | :--------------------------------------------------- | :------------------------------------------------------------ | :------------------------------------------ |
| string        | `"checkver": "github"`                               | the GitHub repo can be derived from `url` / `homepage`        | 8 manifests; `baidupcs-go`, `subrenamer`    |
| github object | `{"github": "https://github.com/o/r"}`               | the homepage is not GitHub but releases are                   | 18 manifests; `lx-music`, `aigcpanel`       |
| bare regex    | `"checkver": "Version ([\\d.]+)"`                    | the homepage itself lists the version and a regex can read it | none here; 147 upstream manifests           |
| url + regex   | `{"url": ..., "regex": ...}`, optionally `+ replace` | upstream is a website / own CDN                               | 50 manifests; `douyin`, `aboboo`, `tim`     |
| jsonpath      | `{"url": ..., "jsonpath": ...}`, `regex` optional    | only an API or rolling builds are offered                     | 7 manifests; `baidunetdisk`, `kicad-cn`     |
| xpath         | `{"url": ..., "xpath": ..., "regex": ...}`           | the version lives in an XML / RSS document                    | none here; 15 upstream manifests            |
| sourceforge   | `{"sourceforge": "project/path", "regex": ...}`      | upstream is a SourceForge project                             | none here; 15 upstream manifests            |
| script        | `{"script": [...], "regex": ...}`                    | a PowerShell request is needed to get the value               | 3 manifests; `i4tools`, `qqmusic`, `feishu` |

Key points:

- The **`github` and `sourceforge` forms need no `regex`**; `url` and `script`
  must have one.
- **`jsonpath` and `xpath` need no `regex` either.** Scoop uses the picked value
  verbatim, so a regex is optional; `hbuilderx`, `wpsoffice-cn` and
  `baidunetdisk` omit it, and 34 of the 210 upstream `jsonpath` blocks do the
  same.
- **`re` and `jp` are accepted synonyms** for `regex` and `jsonpath`. Scoop
  documents the short forms and the upstream `ScoopInstaller/Extras` bucket uses
  them (44 manifests with `re`, 5 with `jp`); `lyx-cn`, `quarkclouddrive` and
  `clash-mi` use them here. `gen` always emits the canonical spelling, and the
  linter normalises before checking, so neither is reported as a typo.
- **`checkver` with no `url` scrapes `homepage`** — `bin/checkver.ps1` sets
  `$url = $json.homepage` under its "Not Specified" branch. A regex on its own
  is the shorthand for exactly that.
- `reverse`, `replace` and `useragent` need the **object** form; a bare string
  cannot carry them. **`reverse: true` means "take the last regex match"**
  (Scoop's `Select-Object -Last 1`), which is what ascending directory listings
  need -- `libreoffice-cn` reads its version out of one.
- A `checkver.github` value must be a repository URL, **never an
  `api.github.com` one**: Scoop appends `/releases/latest` unconditionally, so
  the API path turns into a 404 (W111). Put the API endpoint in `checkver.url`
  — which is exactly what `clash-mi` and `kicad-cn` do here.
- Prefer a `(?<version>...)` named group; without one Scoop takes the first group.
- A leading `v` in the upstream tag needs no handling; Scoop strips it.
- The `script` form needs a Scoop environment, so this skill's `update --checkver`
  cannot probe it offline and says so explicitly.

### Writing autoupdate

`autoupdate` describes what the URL looks like once the version is `$version`.

| Case                      | Form                                                                            | Sample in this repo             |
| :------------------------ | :------------------------------------------------------------------------------ | :------------------------------ |
| top-level `url`           | `{"url": ".../v$version/app-$version.zip"}`                                     | `douyin`, `partition-assistant` |
| `architecture`            | `{"architecture": {"64bit": {"url": ...}, "arm64": {"url": ...}}}`              | `clash-mi`, `hbuilderx`         |
| hash from a checksum file | `{"url": ..., "hash": {"url": "$url.sha256", "regex": "$sha256\\s+$basename"}}` | none here; `veracrypt` upstream |
| hash from a web page      | `{"url": ..., "hash": {"url": ..., "regex": ...}}`                              | none here; `bitcomet` upstream  |

**Two hard constraints (`lint` checks both)**:

1. If a manifest uses `architecture`, `autoupdate` must also supply
   per-architecture URLs (W103); otherwise Excavator will not update them on
   a bump.
2. If the current download URL carries a version, the `autoupdate` URL must
   carry `$version` (W110); otherwise the version rises while the URL stays put
   and the package goes stale forever. `yuque`, `wegame` and `quarkclouddrive`
   are live examples here.

### Canonical key order

Field order produced by `gen` (`CANONICAL_ORDER` in `sm_core.py`):

```text
### → version → description → homepage → license → notes → architecture → url32 → hash32 → url
→ hash → pre_install → installer → innosetup → extract_dir → extract_to
→ post_install → psmodule → bin → shortcuts → persist → env_set → env_add_path
→ suggest → depends → uninstaller → pre_uninstall → post_uninstall
→ checkver → autoupdate
```

Nested levels have their own order:

| Parent                      | Order                                                                                                                                          |
| :-------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------- |
| `architecture`              | `32bit` → `64bit` → `arm64`                                                                                                                   |
| `architecture.<arch>`       | `url`, `hash`, `pre_install`, `installer`, `innosetup`, `extract_dir`, `extract_to`, `post_install`, `psmodule`, `bin`, `shortcuts`, `persist` |
| `checkver`                  | `github`, `url`, `sourceforge`, `script`, `jsonpath`, `xpath`, `regex`, `replace`, `reverse`, `useragent`                                      |
| `autoupdate`                | `architecture`, `url`, `hash`, `extract_dir`, `bin`, `shortcuts`                                                                               |
| `installer` / `uninstaller` | `script`, `args`                                                                                                                               |
| `hash`                      | `url`, `regex`, `jsonpath`                                                                                                                     |

`arch` takes `64bit`, `arm64`, or a `+` joined combination. In the official
bucket profile it also accepts `32bit`, with `url32` / `hash32` generated and
rewritten by `update`; in the three custom profiles 32bit is out of scope by
decision and is rejected with the list of valid values.

`update` **does not rewrite the whole file** (avoiding huge diffs): existing
fields keep their position and only new fields are inserted in the order
above. Pass `--reorder` to rewrite everything.

### When not to use this skill

- PowerShell build outputs, MSI customisation, or private unpacking logic
  beyond `$PLUGINSDIR` -- writing the manifest by hand is easier.
- Upstream ships an installer that needs interaction and cannot run silently.
- Archives over 2GB (Scoop's `aria2` and hash verification degrade).
- Anything that would have to modify `scripts/AppsUtils.psm1`. It is this repo's
  own helper module, imported by 3 manifests; a new app may import it, but the
  skill does not generate or edit it.

### Related files

- Which recipe applies, and what it emits: `references/recipes.md`
- Where the recipes came from, and what is not covered: `references/coverage.md`
- Lint rules: `references/lint-rules.md`
- Recipe data (single source of truth): `assets/recipes.jsonc`

### How this repo differs from the English-language buckets

| Area                  | Extras-CN                          | Why it matters when writing a manifest                                                                                                                                 |
| :-------------------- | :--------------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `description`         | Chinese for 57 of 88               | Write it in Chinese when the app is China-only. W101's capitalization / trailing-period / length rules are skipped for CJK text, so `抖音` is fine.                    |
| README sections       | `跨平台` / `Win 专属` / `开源镜像` | `gen --section` takes one of these, not `General Use` / `Win-Only`. The 跨平台 table is further split by `####` sub-headings (外语学习, 学术研究, 软件开发, 日常使用). |
| `depends` / `suggest` | other buckets only                 | There is no `scoopforge/` app to depend on here; point at `extras/7zip`-style references instead.                                                                      |
| Download hosts        | often no https                     | 9 manifests carry a plaintext `http://` somewhere; do not "fix" W102 on a vendor that offers no TLS.                                                                   |
| `version` shape       | often a date or a build string     | `26H1-25388281`, `2026-06-11`, `1.0.30.1605` are normal; W107 is advisory.                                                                                             |
