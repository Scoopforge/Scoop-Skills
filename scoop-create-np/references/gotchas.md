# Gotchas (`scoop-create-np`)

## np

One entry per thing the nonportable bucket, its CI, or the tooling has surprised
us with. Add a line when a new one shows up.

- **A non-manifest `.json` anywhere in this package turns CI red.**
  Symptom: CI fails on a file that is plainly not a manifest.
  Cause: the bucket CI hands Scoop's manifest gate every changed path matching
  `*.json` anywhere in the tree and validates each against `schema.json`.
  Action: keep data in `assets/recipes-*.jsonc`; the `.jsonc` suffix dodges the
  gate while the content stays strict JSON.

- **A resolved `$Scoop` path anywhere fails the self-check.**
  Symptom: `sm_selftest.py` reports a literal `<drive>:\...\buckets\...`.
  Cause: the environment is read on every run so one package works on every
  machine.
  Action: read `SCOOP`, then `Scoop`, at run time; never bake the result in.

- **The upstream Nonportable README has no summary table.**
  Symptom: `gen` or `upd --readme` prints `[SKIP]` for the README row.
  Cause: the README carries usage notes and an app list, not a
  `## ⭐️ Summary` table; there is no section to edit.
  Action: expect the skip, or pass `--no-readme`. `--section` is accepted but
  has no table to edit on this bucket; W105 only applies when a summary table is
  present.

- **`RunAs` and `is_admin` are normal here, not dangerous patterns.**
  Symptom: a manifest with an `is_admin` guard and `Start-Process ... -Verb
  RunAs` passes `lint`.
  Cause: E010 targets supply-chain hazards (`Invoke-Expression`,
  `-EncodedCommand`, piped scripts, plaintext credentials, recursive delete of
  `C:\`), not the administrator-elevation guard this bucket exists for.
  Action: keep the guard explicit; never assume lint will inject or validate its
  logic beyond the dangerous-pattern list.

- **`--msi-mode` help says "unpack it (default)", but `github-msi` defaults to
  `install` for this profile.**
  Symptom: generating a `github-msi` manifest without `--msi-mode` emits the
  `is_admin` + `RunAs` `msiexec` path.
  Cause: the CLI flag's own default is unset (builder default is `extract`), while
  the `recipes-np.jsonc` overlay sets `msi_mode=install` for `github-msi`.
  Action: pass `--msi-mode extract` when the payload unpacks cleanly and you want
  the portable path; pass `install` explicitly when scripting a manifest.

- **An `.msi` URL without the `_` fragment is silently unpacked.**
  Symptom: `github-msi` output never reaches the `installer` block.
  Cause: `lib/decompress.ps1` matches `\.msi$` on the on-disk name and runs
  `Expand-MsiArchive`; only a name ending in `_` hides the extension.
  Action: name the download `...msi#/setup.msi_` (the recipe does this).

- **`github-exe-installer` refuses a spec with no script and no file.**
  Symptom: `SmError: github-exe-installer needs installer_script, or
  installer_file (plus installer_args)`.
  Cause: the recipe deliberately refuses to guess the install mechanism.
  Action: pass `--installer-script` for the `is_admin` + `RunAs` script, or
  `--installer-file` plus at least one `--installer-arg` (repeatable) for a setup
  executable shipped in the package.

- **16 upstream manifests lack `checkver` and `autoupdate`.**
  Symptom: `lint` reports E003 for those legacy entries.
  Cause: they are hand-bumped or abandoned; `REQUIRED_FIELDS` still requires all
  six fields.
  Action: add both fields when touching the manifest, or lint a specific app with
  `--name` to keep the legacy finding out of the run.

- **A `{"script": ...}` checkver cannot be probed offline.**
  Symptom: `--checkver` reports that it cannot probe the manifest.
  Cause: the script form needs a live Scoop environment.
  Action: run `bin/checkver.ps1` instead. The `xpath` and `sourceforge` forms
  likewise need it.

- **`"checkver": "github"` reads `homepage`, never the download URL.**
  Symptom: `ERROR <app> checkver expects the homepage to be a github repository`
  or a 404 against `<homepage>/releases/latest`.
  Cause: the string form takes the repository from `homepage` alone, even when
  the download URL points at GitHub.
  Action: use `{"github": "https://github.com/o/r"}` and leave `homepage`
  pointing at the real site.

- **A `checkver` that scrapes an HTML page can go quiet.**
  Symptom: `couldn't match '<regex>' in <url>` with no update and no 404.
  Cause: the page renders its list client-side or moved to another endpoint.
  Action: find the JSON endpoint or the direct download page; use
  `api-jsonpath` or `webpage-regex` accordingly.

- **The self-check without a repo warns and skips repo-level checks.**
  Symptom: `[warn] no bucket repo found, skipping repo-level checks`.
  Cause: bucket resolution found neither an ancestor with `bucket/` +
  `README.md` nor `$Scoop/buckets/nonportable`.
  Action: run from inside the nonportable repo or pass `--repo`; package-level
  checks (catalog, docs, profile) still run without it.

- **The line-ending pass reaches outside this skill, and it is read-only.**
  Symptom: `lint` reports files under `bin/`, `scripts/` and `.github/`.
  Cause: W112 walks the whole working tree because `.editorconfig` demands CRLF
  for `[*]`.
  Action: leave them alone. `--fix-format` normalises only `bucket/*.json` and
  `README.md`, and never JSON semantics.
