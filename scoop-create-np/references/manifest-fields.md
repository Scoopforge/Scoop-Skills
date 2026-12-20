# Manifest fields (`scoop-create-np`)

## np

This document describes the fields used by manifests in the official
nonportable bucket (`bucket/*.json`). It is based on the 135-manifest survey in
`references/coverage.md` and the bucket's CI config. The
[Scoop Wiki · App Manifests](https://github.com/ScoopInstaller/Scoop/wiki/App-Manifests)
is authoritative for Scoop internals.

### File-level conventions

| Item          | Convention                                              | Basis                                                                    |
| :------------ | :------------------------------------------------------ | :----------------------------------------------------------------------- |
| File name     | `<app>.json` where `app` matches `^[a-z0-9][a-z0-9-]*$` | Bucket naming rule; E009                                                 |
| Encoding      | UTF-8 without BOM                                       | `.editorconfig` `charset = utf-8`; E002                                  |
| Indent        | 4 spaces                                                | `.editorconfig`; W109                                                    |
| Line endings  | CRLF                                                    | `.editorconfig` `end_of_line = crlf`; W109 / W112                        |
| Trailing byte | exactly one newline required                            | `.editorconfig` `insert_final_newline = true`; W109                      |
| Non-ASCII     | written literally, never `\uXXXX`-escaped               | UTF-8 manifests read directly by Scoop                                   |

### Top-level fields

#### Required fields (E003 fails when missing)

| Field         | Type             | Notes                                                                                                      |
| :------------ | :--------------- | :--------------------------------------------------------------------------------------------------------- |
| `version`     | string           | Upstream version without the leading `v`; a GitHub `checkver` strips the tag's `v` automatically            |
| `description` | string           | One-line English description. Capitalized, no trailing period, at most 120 characters (W101)                |
| `homepage`    | string           | Upstream homepage or repository URL                                                                        |
| `license`     | string or object | Prefer an SPDX identifier; use `{"identifier": ..., "url": ...}` when unsure (W106)                         |
| `checkver`    | string or object | How the version is detected; see "checkver forms" below                                                    |
| `autoupdate`  | object           | How download URLs change on a version bump; see "Writing autoupdate" below                                 |

16 upstream manifests lack `checkver` and `autoupdate`; they are legacy entries
Excavator cannot refresh. `lint` reports E003 for them; fix by adding both fields
or leave them out of automated runs with `--name`.

#### Download and install fields

| Field                              | Type               | Notes                                                                                                                     |
| :--------------------------------- | :----------------- | :------------------------------------------------------------------------------------------------------------------------ |
| `url` / `hash`                     | string or array    | Single-architecture download and its sha256; a top-level `url` plus `architecture` is redundant (W108)                     |
| `architecture`                     | object             | `{"32bit": {...}, "64bit": {...}, "arm64": {...}}`; `64bit` is the usual baseline                                         |
| `extract_dir`                      | string             | Inner directory the archive extracts into                                                                                 |
| `extract_to`                       | string             | Subdirectory under `$dir` to extract into; usually the same value as `extract_dir`                                         |
| `innosetup`                        | bool               | Declares an InnoSetup payload so Scoop unpacks it natively instead of running a script                                     |
| `installer`                        | object             | `{"script": ...}` for an install script (string or string array), `{"file": ..., "args": [...]}` to run a bundled setup, or `{"args": [...]}` when the package already carries the setup file |
| `uninstaller`                      | object             | `{"script": ...}` for a custom uninstall script                                                                           |
| `pre_install` / `post_install`     | string or string[] | Hooks before and after installing                                                                                         |
| `pre_uninstall` / `post_uninstall` | string or string[] | Hooks before and after uninstalling                                                                                       |

Generator flags map to these fields: `--installer-script`, `--installer-file`,
`--installer-arg` (repeatable), `--uninstaller-script`, `--pre-install`,
`--post-install`, `--pre-uninstall`, `--post-uninstall`, `--arch`, `--url32`,
`--hash32`.

`msi_mode` and `msi_args` are **generator parameters** for the `github-msi`
recipe, not manifest keys:

- `msi_mode=install` (the default for this profile): emits an `is_admin` guard
  and `Start-Process msiexec -ArgumentList @('/i', target, ...) -Wait -Verb RunAs`
  in `pre_install`, plus `/x` in `pre_uninstall`.
- `msi_mode=extract`: emits `Expand-MsiArchive` into `$dir` and stays portable.
- `msi_args` overrides the default `msiexec` flags (`/qn`, `/norestart`).

#### Integration fields

| Field          | Type                       | Notes                                                                                                       |
| :------------- | :------------------------- | :---------------------------------------------------------------------------------------------------------- |
| `bin`          | string or `[exe, alias][]` | Executables to put on PATH                                                                                  |
| `shortcuts`    | `[exe, name][]`            | Start-menu shortcuts; first two items must be strings, arguments and icon may follow (E008)                 |
| `persist`      | string or string[]         | Directories or files kept across versions                                                                   |
| `env_set`      | object                     | Environment variables written on install                                                                    |
| `env_add_path` | string or string[]         | Directories appended to PATH                                                                                |
| `psmodule`     | object                     | `{"name": ..., "path": ...}` for a PowerShell module package instead of `bin` / `shortcuts`                 |
| `suggest`      | object or string           | Packages suggested alongside                                                                                |
| `depends`      | string or string[]         | Hard dependency                                                                                             |
| `notes`        | string                     | Message printed after install                                                                               |
| `##`           | string                     | Documented way to leave a comment inside a manifest. Scoop ignores it; use it instead of `_comment`          |

#### The `#/` fragment in URLs

The trailing `#/name` decides the file name on disk and therefore how Scoop
processes the download:

| Form                       | Effect                                                                                                                  |
| :------------------------- | :---------------------------------------------------------------------------------------------------------------------- |
| `...exe#/setup.exe`        | keep the `.exe` and hand it to `installer.script`                                                                        |
| `...msi#/setup.msi_`       | keep the MSI as a file; the trailing `_` hides the extension so Scoop does not pick `Expand-MsiArchive` for it           |
| `...7z#/dl.7z_`            | keep a raw 7z archive; the trailing `_` hides the extension so Scoop does not auto-extract it                           |
| `...exe#/installer.exe`    | pin the saved name to `installer.exe` for a script that expects it                                                       |
| `...exe#/dl.7z`            | unpack the exe as a 7z archive                                                                                          |

`lib/decompress.ps1` chooses the extraction function from the on-disk name
(`\.zip$`, `\.msi$`, and `\.exe$` when `innosetup` is set, then 7z fallback). A
name ending in `_` matches none of those, which is the point of the convention:
without the underscore an `.msi` download is silently unpacked instead of
reaching the `installer` block.

### checkver forms

| Form          | Structure                                             | Use when                                                       |
| :------------ | :---------------------------------------------------- | :------------------------------------------------------------- |
| string        | `"checkver": "github"`                                | the homepage is the GitHub repository                          |
| github object | `{"github": "https://github.com/o/r"}`                | releases are on GitHub but the homepage is elsewhere           |
| bare regex    | `"checkver": "Version ([\\d.]+)"`                     | the homepage lists the version and a regex reads it            |
| url + regex   | `{"url": ..., "regex": ...}`, optionally `+ replace`  | the version lives on a website or vendor download page        |
| jsonpath      | `{"url": ..., "jsonpath": ..., "regex": ...}`         | an API or rolling build endpoint is the only source            |
| xpath         | `{"url": ..., "xpath": ..., "regex": ...}`            | the version lives in an XML or RSS document                    |
| sourceforge   | `{"sourceforge": "project/path", "regex": ...}`       | the project is hosted on SourceForge                           |
| script        | `{"script": [...], "regex": ...}`                     | a PowerShell request is needed to obtain the version           |

Key points:

- `github` and `sourceforge` need no `regex`; `url`, `script`, `xpath` and
  `jsonpath` must have one. `jsonpath` may also be spelled `jp`.
- `checkver` without a `url` scrapes `homepage`; a bare regex is shorthand for
  that.
- `reverse`, `replace` and `useragent` require the object form.
- `checkver.github` must be a repository URL, never an `api.github.com` URL
  (W111); put the API endpoint in `checkver.url`.
- Prefer a `(?<version>...)` named group; otherwise Scoop takes the first group.
- A leading `v` in the tag needs no handling; Scoop strips it.
- The `script` form needs a Scoop environment; `update --checkver` cannot probe
  it offline and says so. Use `bin/checkver.ps1` for it, and for `xpath` and
  `sourceforge`.

### Writing autoupdate

`autoupdate` describes the download URLs once the version is `$version`.

| Case                      | Form                                                                            |
| :------------------------ | :------------------------------------------------------------------------------ |
| top-level `url`           | `{"url": ".../v$version/app-$version.zip"}`                                     |
| `architecture`            | `{"architecture": {"64bit": {"url": ...}, "32bit": {"url": ...}}}`              |
| hash from a checksum file | `{"url": ..., "hash": {"url": "$url.sha256", "regex": "$sha256\\s+$basename"}}` |
| hash from a web page      | `{"url": ..., "hash": {"url": ..., "regex": ...}}`                              |
| `extract_dir` re-templated | `{"extract_dir": "...-$version", ...}`                                          |

Two hard constraints, both checked by `lint`:

1. If a manifest uses `architecture`, `autoupdate` must supply per-architecture
   URLs too (W103); otherwise Excavator bumps the version without updating the
   per-arch URLs.
2. If the current download URL carries a version, the `autoupdate` URL must
   carry `$version` (W110); otherwise the package goes stale after a bump.

### Canonical key order

Field order produced by `gen` (`CANONICAL_ORDER` in `sm_core.py`):

```text
### → version → description → homepage → license → notes → architecture → url32 → hash32 → url
→ hash → pre_install → installer → innosetup → extract_dir → extract_to → post_install
→ psmodule → bin → shortcuts → persist → env_set → env_add_path → suggest → depends
→ uninstaller → pre_uninstall → post_uninstall → checkver → autoupdate
```

Nested levels:

| Parent                      | Order                                                                                                                                          |
| :-------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------- |
| `architecture`              | `32bit` → `64bit` → `arm64`                                                                                                                   |
| `architecture.<arch>`       | `url`, `hash`, `pre_install`, `installer`, `innosetup`, `extract_dir`, `extract_to`, `post_install`, `psmodule`, `bin`, `shortcuts`, `persist` |
| `checkver`                  | `github`, `url`, `sourceforge`, `script`, `jsonpath`, `xpath`, `regex`, `replace`, `reverse`, `useragent`                                      |
| `autoupdate`                | `architecture`, `url`, `hash`, `extract_dir`, `bin`, `shortcuts`                                                                               |
| `installer` / `uninstaller` | `script`, `args`                                                                                                                               |
| `hash`                      | `url`, `regex`, `jsonpath`                                                                                                                     |

`--arch` accepts `32bit`, `64bit`, `arm64`, or a `+` joined combination; the
nonportable bucket uses all three. With 32bit in the set supply `url32` and
`hash32`; `update --url32` rewrites the 32bit URL and `--rehash` refills the
hash.

`update` does not rewrite the whole file (avoiding huge diffs): existing fields
keep their position and only new fields are inserted in the order above. Pass
`--reorder` to rewrite everything.

### Nonportable install pattern

Most nonportable manifests run an installer guarded by an administrator check
and re-launch it through `-Verb RunAs`:

```json
"installer": {
  "script": [
    "if (!(is_admin)) { error \"$app requires admin rights to install\" }",
    "Start-Process \"$dir\\setup.exe\" -ArgumentList @('/S', \"/D=$dir\") -Wait -Verb RunAs"
  ]
},
"uninstaller": {
  "script": [
    "if (!(is_admin)) { error \"$app requires admin rights to uninstall\" }",
    "Start-Process \"$dir\\uninstall.exe\" -ArgumentList @('/S') -Wait -Verb RunAs"
  ]
}
```

- Both `if (!(is_admin))` and `if (-not (is_admin))` are accepted.
- `-Verb RunAs` starts the elevated process; `-Wait` keeps the install ordering.
- `RunAs` and `is_admin` are expected here and are not E010 dangerous patterns.
- The generator never injects the guard; pass the full script explicitly.

### README summary table

The upstream Nonportable `README.md` has no `## ⭐️ Summary` table. README row
syncing is skipped with an explanation, and W105 applies only when a summary
table is present. Pass `--no-readme` (or ignore the skipped sync).

### When not to use this skill

- Interactive installers that cannot run silently.
- MSI transforms, properties or repair flows beyond plain `msiexec /i` and
  `Expand-MsiArchive`.
- Private unpacking logic, or archives over 2GB (Scoop's `aria2` and hash
  verification degrade).
- Portable packages: use `scoop-create` instead.

### Related files

- Which recipe applies, and what it emits: `references/recipes.md`
- Where the recipes came from, and what is not covered: `references/coverage.md`
- Lint rules: `references/lint-rules.md`
- Bucket surprises: `references/gotchas.md`
- Recipe data: `assets/recipes-common.jsonc` and `assets/recipes-np.jsonc`
