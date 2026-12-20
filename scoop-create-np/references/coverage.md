# Coverage survey (`scoop-create-np`)

## np

The nonportable catalog is `assets/recipes-common.jsonc` overlaid by
`assets/recipes-np.jsonc`. The overlay makes `github-exe-installer` the default
recipe, defaults `github-msi` to `msi_mode=install`, and documents 32bit support.
This document records the survey of the upstream bucket that sized the overlay,
maps the recipes onto the upstream population, and states what is deliberately
left to hand-writing.

### Method

- Corpus: the upstream `ScoopInstaller/Nonportable` bucket, **135** `*.json`
  manifests under `bucket/`, downloaded as a repository archive.
- Offline and read-only analysis: every file is `json.loads`-ed and tallied over
  top-level keys, checkver shapes, architecture blocks, download URL extensions,
  `#/` fragments and installer/elevation flags. Nothing is written to the bucket.
- "manifests" below means *how many files* show a trait; one file counts once per
  trait.
- Measured 2026-12-21. Upstream moves, so the proportions are the durable part;
  re-run the tally when a recipe stops matching the files in front of you.

### Corpus shape

Every manifest has `version`, `description`, `homepage` and `license`. The rest:

| Field                      |  Files | Field              | Files |
| :------------------------- | -----: | :----------------- | ----: |
| `checkver` / `autoupdate`  |    119 | `uninstaller`      |   106 |
| `installer`                |    106 | `shortcuts`        |    34 |
| `architecture`             |     85 | `bin`              |    31 |
| `url` + `hash` (top level) | 60 / 58 | `post_install`    |    29 |
| `pre_uninstall`            |     38 | `notes`            |    24 |
| `pre_install`              |     35 | `##` comment key   |    14 |
| `depends`                  |     11 | `suggest`          |     6 |
| `extract_dir`              |      5 | `persist`          |     2 |
| `env_add_path`             |      2 | `innosetup`        |     2 |
| `post_uninstall`           |      2 | `env_set`          |     0 |

Three figures explain the design:

- **106 of 135 manifests install through `installer` and `uninstaller`.** Most
  carry a PowerShell script, not an archive-extraction recipe: the bucket's
  population is installed applications, banning or bypassing portable layering.
- **68 files contain `RunAs` and 69 contain `is_admin`.** Elevation is the norm,
  not an exception; the elevation guard (`is_admin` check plus `Start-Process ...
  -Verb RunAs`) is expected here and is not a dangerous pattern in the linter.
- **16 files have neither `checkver` nor `autoupdate`.** Excavator cannot
  refresh those; `lint` reports the gap as a warning, not an error.

### Installer shapes

`installer` is counted by structure:

| Shape                      | Files | Recipe / handling                                        |
| :------------------------- | ----: | :------------------------------------------------------- |
| `installer.script`         |    90 | `github-exe-installer` (author writes the script)        |
| `installer.args` only      |    14 | `github-msi` (`msi_mode=install`, or hand-written block)  |
| `installer.args` + `keep`  |     1 | hand-written (`args` with `keep`) -- no recipe           |
| `installer.file`           |     1 | `github-exe-installer` with `--installer-file`           |

URL payload extensions among the first download URL of each manifest:

| Extension          | Files |
| :----------------- | ----: |
| `.exe`             |    79 |
| `.zip`             |    22 |
| `.msi`             |    18 |
| other / no suffix  |     9 |
| `.7z`              |     4 |
| `.appx` / `.msix`  |     2 |
| `.ps1`             |     1 |

`#/` fragments on those URLs:

| Fragment                     | Files |
| :--------------------------- | ----: |
| none                         |    66 |
| `#/setup.exe`                |    30 |
| `#/setup.msi_`               |    17 |
| `#/dl.7z_`                   |     6 |
| `#/installer.exe`            |     4 |
| other named fragments        |    12 |

The `#/setup.msi_` convention dominates MSI downloads: the trailing underscore
hides the `.msi` extension so Scoop does not pick `Expand-MsiArchive` silently,
leaving the file for the manifest's `installer` block.

### Architecture combinations

| Architecture block                    | Files |
| :------------------------------------ | ----: |
| flat (top-level `url` / `hash`)       |    50 |
| `64bit` only                          |    32 |
| `64bit` + `32bit`                     |    29 |
| `64bit` + `arm64`                     |    16 |
| `64bit` + `32bit` + `arm64`           |     5 |
| `32bit` + `64bit`                     |     2 |
| `32bit` + `64bit` + `arm64`           |     1 |

32bit appears in 37 manifests, including the 29 `64bit+32bit` and 5
`64bit+32bit+arm64` blocks. That is why this profile supports all three
architectures (`--arch 32bit+64bit`, `--url32`, `--hash32`) rather than rejecting
`32bit`.

### checkver shapes

The shape is `json`-normalised: `str:github` means the value is the literal
string, `{a,b}` means an object with exactly those keys.

| Shape                                   | Files | Covered by                         |
| :-------------------------------------- | ----: | :--------------------------------- |
| `{regex,url}`                           |    39 | `webpage-regex`                    |
| `{github}`                              |    19 | every `github-*` recipe            |
| *(no checkver)*                         |    16 | --                                 |
| `str:github`                            |    15 | every `github-*` recipe            |
| `str:<regex>`                           |    12 | `webpage-regex`                    |
| `{github,jsonpath,regex}`               |     9 | `github-asset-jsonpath`            |
| `{jsonpath,regex,url}`                  |     6 | `api-jsonpath`                     |
| `{regex,script}`                        |     5 | `checkver-script`                  |
| `{github,jsonpath,regex,script}`        |     4 | hand-written script probe          |
| `{github,regex}`                        |     3 | `github-*` / `webpage-regex`       |
| `{regex,reverse,url}`                   |     2 | hand-written (`reverse` is rare)   |
| other combinations                      |     5 | hand-written                       |

Offline probing in `update --checkver` follows `github` and `url`; the `script`,
`xpath` and `sourceforge` forms need `bin/checkver.ps1`. The GitHub releases API
is what the nonportable bucket mostly scrapes: many apps are GitHub releases that
ship a setup executable.

### Recipe to upstream pattern

| Recipe                 | Upstream pattern it covers                                |
| :--------------------- | :-------------------------------------------------------- |
| `github-exe-installer` | GitHub release plus `installer.script`; **default here**  |
| `github-msi`           | `.msi` download renamed to `#/setup.msi_`; defaults to `msi_mode=install` |
| `github-portable-zip`  | releases that really are portable archives                |
| `github-nsis-7z`       | electron-builder NSIS wrappers unpacked as 7z             |
| `github-innosetup`     | InnoSetup installers unpacked natively                    |
| `github-single-exe`    | bare portable `.exe` releases                             |
| `webpage-regex`        | vendor page or own CDN (nvidia, ti, virtualbox, ...)       |
| `api-jsonpath`         | JSON API rolling builds                                   |
| `checkver-script`      | versions that need a PowerShell probe                     |
| others                 | shared portable shapes (see `references/recipes.md`)      |

Per-recipe samples are listed in `references/recipes.md`; they cite the shared
catalog's registries plus the nonportable shapes (`notepadplusplus-np`,
`everything-np`, `virtualbox-np`, `8gadgetpack-np`).

### Not covered

- **`installer.args` with no script and `keep`**: one manifest needs `args` plus
  `keep`; write the `installer` block by hand.
- **`installer.file` with extra args**: supported by `github-exe-installer`
  (`--installer-file` + `--installer-arg`) but not templated per app.
- **Elevation logic**: the generator never injects the `is_admin` / `RunAs`
  guard. The author supplies `--installer-script` / `--uninstaller-script` with
  the guard appropriate to the app.
- **`.appx` / `.msix` payloads and `.ps1` downloads**: rare upstream shapes, left
  to hand-written manifests.
- **Interactive or custom MSI transforms**: only plain `msiexec /i` and
  `Expand-MsiArchive` are modelled; MSTs, properties and repair flows are not.
- **The installed-app cleanup surface**: registry writes, services and drivers are
  the app installer's job, not the manifest generator's.

### Ideas that were measured and rejected

- **"Auto-insert an `is_admin` guard into every `installer.script`."** Upstream
  uses at least three spellings (`if (!(is_admin))`, `if (-not (is_admin))`,
  and direct `Start-Process -Verb RunAs` without a pre-check), and some scripts
  intentionally do not elevate. Injecting one template would mis-edit healthy
  manifests; the recipe documents the pattern and leaves the script explicit.
- **"Require `msi_mode=install` for every `.msi`."** 18 manifests reference a
  `.msi`, but some `.msi` payloads unpack cleanly into `$dir` (`msi_mode=extract`)
  and stay portable. The default is `install` for nonportable, while `extract`
  remains an explicit choice.
- **"Flag `RunAs` and `is_admin` as dangerous patterns."** 68 and 69 files
  respectively rely on them by design; flagging them would make lint useless for
  this bucket. E010 stays limited to supply-chain hazards.

### Refreshing the survey

The survey script is deliberately **not** shipped: it is a one-off analysis and
would look like a supported tool. To redo it, download the bucket archive, tally
the same shape families (top-level keys, installer shapes, architecture blocks,
checkver shapes, URL extensions and `#/` fragments), and update the affected
recipe plus this document together. The self-check keeps `recipes.md` and
`lint-rules.md` in sync with the code; this file is the evidence behind them.
