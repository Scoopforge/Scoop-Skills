# Gotchas

This document is merged from the three custom bucket builds of the skill, plus the shared `official` profile. Read the section for the profile you are working on; shared mechanics are repeated per section so each profile stays self-contained.

## main-plus

One entry per thing the bucket, its CI or the tooling has surprised us with. Add
a line as soon as a new one shows up -- this is where the density is.

- **A non-manifest `.json` anywhere in this package turns CI red.**
  Symptom: CI fails on a file that is plainly not a manifest.
  Cause: the bucket CI hands Scoop's manifest gate every changed path matching
  its `*.json` include pattern -- a `-like` match on the repo-relative path,
  anywhere in the tree, so the `-Path` argument narrows nothing -- and validates
  each against `schema.json`.
  Action: keep data in `assets/recipes.jsonc` (or a `.py` module). The suffix is
  the whole point -- `*.json` does not match `.jsonc` -- and the content stays
  strict JSON, since the rename dodges the gate rather than licensing comments
  (`json-parse` in skill-inspect would reject those).
- **A resolved `$Scoop` path anywhere fails the self-check.**
  Symptom: `sm_selftest.py` reports a literal `<drive>:\...\buckets\...`.
  Cause: the environment is read on every run precisely so that one package
  works on every machine; a stored copy breaks that promise.
  Action: read `SCOOP`, then `Scoop`, at run time; never bake the result in.
- **`arch 32bit` is refused in main-plus, but supported in official buckets.**
  Symptom: passing `32bit` to main-plus fails with a deliberate message; the
  same value works in any of the nine portable official buckets.
  Cause: main-plus ships 64bit and arm64 only; the shared `official` profile
  adds `--url32` / `--hash32` / `--hash32-from-file`.
  Action: in main-plus use `64bit+arm64`; in an official bucket pass
  `--arch 32bit+64bit` with the matching URL and hash. The 528 upstream files
  that declare `32bit` are survey data in `references/coverage.md`.
- **Official buckets have no single README summary shape.**
  Symptom: `gen --section` is ignored, or `upd --readme` skips the row.
  Cause: the nine portable buckets use different tables; only recognised sections are
  edited so unrelated cells stay byte-identical.
  Action: pass `--section` only for a table this skill recognises, or update the
  README row by hand; the command prints `[SKIP]` with the reason.
- **A `{"script": ...}` checkver cannot be probed offline.**
  Symptom: `--checkver` reports that it cannot probe the manifest.
  Cause: the script form needs a live Scoop environment, which the command does
  not have.
  Action: run `bin/checkver.ps1` instead.
- **`"checkver": "github"` reads `homepage`, never the download URL.**
  Symptom: `ERROR <app> checkver expects the homepage to be a github
  repository`, then a 404 against `<homepage>/releases/latest`.
  Cause: the string form takes the repo from `homepage` alone, so a project
  whose homepage is a Pages site or its own domain breaks it -- `moviebox` and
  `music-dl` both did, while `lint` stayed green because this skill's probe
  falls back to the repository in the download URL.
  Action: use `{"github": "https://github.com/o/r"}` and leave `homepage`
  pointing at the real site.
- **A `checkver` that scrapes an HTML page can go quiet.**
  Symptom: `couldn't match '<regex>' in <url>` -- no update, no 404, no clue.
  Cause: the page now renders its list client-side, so the version never
  reaches the HTML; `anaconda.org/conda-forge/micromamba/files` did this to
  `micromamba`.
  Action: find the JSON endpoint behind it. For anaconda that is
  `api.anaconda.org/release/<owner>/<package>/latest`, which lists only the
  newest release's distributions and is roughly 180x smaller than the full
  file listing.
- **The self-check measures the installed bucket, not this package.**
  Symptom: `sm_selftest.py` fails on a manifest you have never touched.
  Cause: the round-trip and lint-baseline groups read
  `$Scoop/buckets/main-plus`, which grows with every autoupdate commit -- the
  package ships no bucket of its own.
  Action: read the failure as news about the bucket rather than a broken skill;
  the package groups (catalog, docs, name) are the ones judging the package.
- **The line-ending pass reaches outside this skill, and it is read-only.**
  Symptom: `lint` reports files under `bin/`, `scripts/` and `.github/`.
  Cause: `W112` walks the whole working tree, because `.editorconfig` demands
  CRLF for `[*]`; those directories belong to Scoop and to the repo's CI.
  Action: leave them alone. `--fix-format` normalises only the two things this
  skill owns, `bucket/*.json` and `README.md`, and a README sync writes CRLF
  unconditionally, so it cannot quietly strip the endings from a file it only
  meant to add one row to.
- **`github-cli-archive` refuses a shortcut.**
  Symptom: a package that genuinely ships a desktop app cannot use the obvious
  recipe.
  Cause: this bucket is bin-first -- 39 of its 40 packages install through `bin`
  and it declares no `shortcuts` at all -- so the recipe declines one on
  purpose.
  Action: read the refusal as the signal that the package is not a CLI tool, and
  pick a recipe that emits `shortcuts`.
- **The rule engine has a blind spot: archive format versus `autoupdate`.**
  Symptom: `lint` is green, yet the installed build is the wrong one.
  Cause: no rule compares the install archive's extension with the URL
  `autoupdate` points at. `typst-ts` installs from a `.zip` while its
  `autoupdate` points at a `.tar.gz`.
  Action: check that pair by hand.
- **A release that renames its assets breaks `autoupdate`, and no rule sees it.**
  Symptom: Excavator reports `URL ... is not valid`, then
  `ERROR Could not update <app>, hash for <file> failed!`.
  Cause: the manifest's `autoupdate.url` still spells the old asset name, so
  the built URL 404s. `sttr` renamed `sttr_<version>_windows_amd64.zip` to
  `sttr_Windows_x86_64.zip` at 0.2.28 and the manifest sat at 0.2.24.
  Action: compare the URL against the release's asset list
  (`gh api repos/<o>/<r>/releases`), then rehash from the same release. Read
  the new name literally -- do not carry `$version` into the file name.
- **Upstreams that publish tag-only releases make `checkver: "github"` chase
  a version with no binaries.**
  Symptom: Excavator bumps the version, then `Could not update <app>`.
  Cause: `github` reads the newest release, whatever it contains; `shimmy`
  shipped v2.6.2-v2.6.4 with an empty asset list, so only v2.6.1 was
  installable.
  Action: point `checkver.url` at the releases API and match on an asset URL
  instead of the tag -- `/download/v([\d.]+)/<asset>\\.exe` picks the newest
  release that actually ships the file.

## extras-plus

One entry per thing the bucket, its CI or the tooling has surprised us with. Add
a line as soon as a new one shows up -- this is where the density is.

- **A non-manifest `.json` anywhere in this package turns CI red.**
  Symptom: CI fails on a file that is plainly not a manifest.
  Cause: the bucket CI hands Scoop's manifest gate every changed path matching
  its `*.json` include pattern -- a `-like` match on the repo-relative path,
  anywhere in the tree, so the `-Path` argument narrows nothing -- and validates
  each against `schema.json`.
  Action: keep data in `assets/recipes.jsonc` (or a `.py` module). The suffix is
  the whole point -- `*.json` does not match `.jsonc` -- and the content stays
  strict JSON, since the rename dodges the gate rather than licensing comments
  (`json-parse` in skill-inspect would reject those).
- **The installed bucket outranks the cwd.**
  Symptom: run the script from inside a different checkout of this bucket, pass
  no `--repo`, and the manifest lands in the installed copy.
  Cause: the resolution order is `--repo`, then the installed copy under
  `$env:Scoop/buckets/extras-plus`, then a walk up from the cwd -- this build
  deliberately prefers the copy Scoop has installed.
  Action: pass `--repo <path>` whenever you mean the checkout you are standing
  in.
- **The line-ending pass reaches outside this skill, and it is read-only.**
  Symptom: `lint` reports files under `bin/`, `scripts/` and `.github/`.
  Cause: `W112` walks the whole working tree, because `.editorconfig` demands
  CRLF for `[*]`; those directories belong to Scoop and to the repo's CI.
  Action: leave them alone. `--fix-format` normalises only the two things this
  skill owns, `bucket/*.json` and `README.md`, and a README sync writes CRLF
  unconditionally, so it cannot quietly strip the endings from a file it only
  meant to add one row to.
- **README recognition is exact, and an unknown table is skipped.**
  Symptom: a summary row never appears, and nothing is reported as wrong.
  Cause: the header must be exactly the three columns
  `App / Auto-Update ? / Note`; anything else is left untouched rather than
  guessed at, and a missing section skips the sync with an explanation.
  Action: match the existing header -- centering already matches this repo's 5
  tables byte for byte, so an inserted row never disturbs the others.
- **A `{"script": ...}` checkver cannot be probed offline.**
  Symptom: `--checkver` reports that it cannot probe the manifest.
  Cause: the script form needs a live Scoop environment, which the command does
  not have.
  Action: run `bin/checkver.ps1` instead.
- **A `{"script": ...}` checkver still downloads `checkver.url` first.**
  Symptom: the script is never reached -- Excavator reports the download error
  (`The SSL connection could not be established`, `URL <homepage> is not valid`)
  even though the script reads a completely different URL.
  Cause: `bin/checkver.ps1` fetches `checkver.url`, falling back to `homepage`
  under its "Not Specified" branch, and `continue`s on a transport error
  *before* `Invoke-Command` runs the script. A dead homepage therefore sinks a
  script checkver that never uses it (`zlibrary`, whose only reachable upstream
  host is the CDN).
  Action: add a `url` that answers 200 and is cheap -- the script overwrites
  `$page`, so the body is discarded (`https://s3proxy.cdn-zlib.sk/`, 615 bytes).
  Then probe it with `bin/checkver.ps1`: without that fetch step the script is a
  no-op and the symptom looks like a script bug.
- **A prefixed tag or a rolling `latest` release defeats the built-in regex.**
  Symptom: `couldn't match '/releases/tag/(?:v|V)?([\d.]+)' in
  https://api.github.com/repos/o/r/releases/latest`.
  Cause: the default `github` regex assumes the tag is `v<digits>`. Tags such as
  `open-design-v0.24.1` / `note-gen-v0.37.1` never match, and a `/releases/latest`
  that points at a rolling release (`vsnapshot`, `web-39e6ba2f`) never matches
  either -- even when the real versions sit right below it.
  Action: move the endpoint into `checkver.url` and either anchor on
  `"tag_name\"\\s*:\\s*\"<prefix>v([\\d.]+)\""`, or point at the releases *list*
  with `/releases/tag/v([\\d.]+)` -- `Match` takes the first hit in document
  order, so a rolling release is simply skipped (`watt-toolkit`, `linkandroid`).
- **A dash-suffixed version gets truncated, and the truncated URL 404s.**
  Symptom: the app is reported a version that does not exist, the download 404s,
  and Excavator fails with `Could not update <app>`.
  Cause: `jupyterlab-desktop` tags are `v4.6.3-1`; the built-in regex stops at
  the dash and yields `4.6.3`.
  Action: capture the suffix explicitly --
  `"regex": "tag_name\"\\s*:\\s*\"v?([\\d.]+(?:-\\d+)?)\""` -- and read the W107
  warning as a nudge to double-check the comparison, not as a blocker.
- **Upstream can retire the GitHub release assets, or move the repo.**
  Symptom: the API lists a release with an empty `assets` array, or the asset
  names change between versions; hash extraction finds nothing and the fallback
  download 404s.
  Cause: `aionui` moved its installers to `static.aionui.com/releases/$version/`
  and left a note in the release body; `mistweaverco/bananas` renamed itself to
  `dont-be-evil-company/p2p.kiwi` and renamed every asset
  (`bananas-setup_x64.exe` -> `p2p-kiwi-setup_x64.exe`, entry exe
  `bananas.exe` -> `p2p-kiwi.exe`); `debpalash/VoiceStudio` kept its repo, its
  `v` tag and its version scheme but repackaged Tauri -> electron-builder
  between 0.5.3 and 0.5.4, so its MSI (`VoiceStudio_0.5.3_x64_en-US.msi`, still
  published under v0.5.3) stops existing from v0.5.4 on.
  Action: read the release body first, then the project site's JS bundle -- the
  download template is usually a one-liner in it. Rewrite `url` + `autoupdate`,
  and fix `shortcuts` / `bin` when the entry exe was renamed too. Non-GitHub URLs
  get their hash by downloading, which is fine. When `checkver` is healthy and
  only the download 404s, diff the asset list of the last few releases to find
  the migration point instead of trusting the latest one: `voicestudio` 0.5.6
  needed `VoiceStudio-Electron-$version-win-x64.exe#/dl.7z` plus a `shortcuts`
  retarget, `PFiles\VoiceStudio\omnivoice-studio.exe` -> `VoiceStudio.exe`.
- **electron-builder leaves files outside `app-64.7z`, and `extract_dir` drops
  them.**
  Symptom: the app installs and launches, but a bundled sample the vendor
  installer would have placed is missing.
  Cause: the outer NSIS archive of `VoiceStudio` 0.5.6 carries
  `$PLUGINSDIR\app-64.7z`, the `$R0` uninstaller slot *and* plain
  `resources\backend\assets\samples\...`; the dominant
  `extract_dir: "$PLUGINSDIR"` idiom keeps only the first and discards the rest.
  Action: read `7z l` of the installer for top-level entries other than
  `$PLUGINSDIR` -- the inner payload holds only the sample metadata, not the
  clips. When such entries exist, drop `extract_dir` / `extract_to` and clean up
  from `post_install` instead, the shape `ecopaste` and `notegen` use, adding
  the `$R0` slot to the paths it removes.
- **`upd --readme` only fires when another field changed.**
  Symptom: `upd --name X --readme --section "General Use"` prints
  `nothing to change.` and the README keeps its old row.
  Cause: `_sync_readme` sits after the `if not changed: return 0` early exit.
  Action: pair it with a harmless `--set` -- re-setting the same `homepage`
  counts as a change and rewrites identical bytes.
- **Probing versions for real: use the bucket wrapper, with a token.**
  Symptom: `Cannot bind parameter because parameter 'Dir' is specified more than
  once`, or every `api.github.com` URL is reported invalid.
  Cause: `bin/checkver.ps1` in the bucket already forwards `-Dir $dir`, and
  Scoop's `Get-GitHubToken` reads `$env:SCOOP_GH_TOKEN` / `scoop config GH_TOKEN`
  -- not `GITHUB_TOKEN` -- so unauthenticated API calls hit 60/h.
  Action: `$env:SCOOP_GH_TOKEN = (gh auth token)`, then `.\bin\checkver.ps1`
  with no `-Dir`, redirecting `*> $out` because the PowerShell tool drops stdout;
  the file is UTF-16, so decode it before reading. Expect two to four apps per
  run to die with `WebClient 请求期间发生异常` -- this network does that.
- **GitHub's own `digest` is the hash source, so nothing needs downloading.**
  Symptom: none -- this is the cheap path.
  Cause: `get_hash_for_app` runs
  `$..assets[?(@.browser_download_url == '<url>')].digest` against
  `api.github.com/repos/o/r/releases` for every `releases/download/` URL, and
  `sha256:<hex>` normalises to the bare digest.
  Action: pre-fill `hash` from the API instead of downloading a 600 MB
  installer, then spend the download on `7z l` instead: the inner payload name
  differs per version and per architecture (`app-64.7z` on x64 but
  `app-arm64.zip` on arm64 in `aionui` 2.2.2), and only listing the installer
  proves a manifest's `installer.script` still matches.
- **The self-check measures the installed bucket, not this package.**
  Symptom: `sm_selftest.py` fails on a manifest you have never touched.
  Cause: the round-trip and lint-baseline groups read
  `$Scoop/buckets/extras-plus`, which grows with every autoupdate commit -- the
  package ships no bucket of its own.
  Action: read the failure as news about the bucket rather than a broken skill;
  the package groups (catalog, docs, name) are the ones judging the package.
- **`/releases/latest` 404s when every release is a prerelease.**
  Symptom: `api.github.com/repos/o/r/releases/latest` returns 404 even though
  `/releases` lists tagged builds, so a plain `checkver: github` cannot run.
  Cause: GitHub excludes prereleases from the `latest` endpoint; when every tag
  is a beta build (`ohmygame` v0.0.0-beta.*), there is no "latest" release.
  Action: point `checkver.url` at `/releases?per_page=10` and capture the full
  prerelease suffix in the regex, e.g. `v(\d+(?:\.\d+)*(?:-[\w.]+)?)`.
- **Global `--repo` after a subcommand is parsed as `--repo-url`.**
  Symptom: a generated manifest has `"checkver": {"github": "<bucket path>"}`
  instead of the upstream repository URL.
  Cause: the subparser's `--repo-url` accepts the abbreviation `--repo`, so the
  bucket path overwrites `repo_url`.
  Action: put the global `--repo <path>` before `gen` / `upd` / `lint`, and keep
  `--repo-url <url>` after the subcommand.

## extras-cn

One entry per thing this bucket, its CI or the tooling has pulled on us,
written as Symptom / Cause / Action so a reader can check whether it is the
same one. the "Gotchas" section of `SKILL.md` carries the index; add a line here the moment a
new one shows up.

- **A non-manifest `.json` anywhere in this package turns CI red.**
  Symptom: CI fails on a file that is plainly not a manifest.
  Cause: the bucket CI hands Scoop's manifest gate every changed path matching
  its `*.json` include pattern -- a `-like` match on the repo-relative path,
  anywhere in the tree, so the `-Path` argument narrows nothing -- and validates
  each against `schema.json`.
  Action: keep data in `assets/recipes.jsonc` (or a `.py` module). The suffix is
  the whole point -- `*.json` does not match `.jsonc` -- and the content stays
  strict JSON, since the rename dodges the gate rather than licensing comments
  (`json-parse` in skill-inspect would reject those).
- **The installed bucket outranks the cwd, and a bad `--repo` is refused.**
  Symptom: run the script from inside a different checkout, pass no `--repo`,
  and the manifest lands in `$env:Scoop/buckets/extras-cn`; pass a `--repo` that
  is not a bucket root and the run stops.
  Cause: the script prefers the copy Scoop has installed over the cwd, and it
  treats a `--repo` it cannot recognise as an error rather than trusting it.
  Action: pass `--repo <path>` whenever you mean the checkout you are standing
  in.
- **Tauri's `*_x64-setup.exe` has no recipe of its own.**
  Symptom: `github-nsis-7z` over-fits it -- 7z reads the bundle directly and
  there is no `$PLUGINSDIR` payload for that recipe's `pre_install` to strip.
  Cause: Tauri's NSIS bundle is not electron-builder's, so the two shapes differ
  even though both arrive as a `-setup.exe`.
  Action: use `github-portable-zip` with the `#/dl.7z` fragment, then finish
  with `upd --set`, because that recipe emits neither hook: `pre_install`
  removing `$PLUGINSDIR` and `uninstall.exe` (Tauri writes it in lower case),
  and `suggest` `{"Microsoft Edge WebView2": "extras/webview2"}` -- the
  installer would have fetched WebView2 itself, a plain extraction cannot. The
  shortcut target is `<product>-desktop.exe`. Confirm both against
  `7z l <asset>`, which is also how the root tree gets checked. `autoclip` is
  the local example here; `chiri`, `handy` and `easytier-gui` are upstream ones.
- **The line-ending pass reaches outside this skill, and it is read-only.**
  Symptom: `lint` reports files under `bin/`, `scripts/` and `.github/`.
  Cause: `W112` walks the whole working tree, because `.editorconfig` demands
  CRLF for `[*]`; those directories belong to Scoop and to the repo's CI.
  Action: leave them alone. `--fix-format` normalises only the two things this
  skill owns, `bucket/*.json` and `README.md`, and a README sync writes CRLF
  unconditionally, so it cannot quietly strip the endings from a file it only
  meant to add one row to.
- **Valid `--section` values come from the README, not from the catalog.**
  Symptom: a section name that looks right is rejected, or one taken from
  `summary_sections` quietly does nothing.
  Cause: the values are validated against the sections actually parsed out of
  the README, falling back to `summary_sections` only when no README is present
  -- so the tables this repo happens to have decide what is acceptable.
  Action: pass the table's own heading (`外语学习` / `学术研究` / ...), read off
  the README rather than guessed. An unknown name is rejected up front with the
  list of valid values, so nothing is written and the README is left untouched.
- **A `{"script": ...}` checkver cannot be probed offline.**
  Symptom: `--checkver` reports that it cannot probe the manifest.
  Cause: the script form needs a live Scoop environment, which the command does
  not have.
  Action: run `bin/checkver.ps1` instead.
- **The self-check measures the installed bucket, not this package.**
  Symptom: `sm_selftest.py` fails on a manifest you have never touched.
  Cause: the round-trip and lint-baseline groups read
  `$Scoop/buckets/extras-cn`, which grows with every autoupdate commit -- the
  package ships no bucket of its own.
  Action: read the failure as news about the bucket rather than a broken skill;
  the package groups (catalog, docs, name) are the ones judging the package.
- **Plain `rumdl fmt` litters the directory it runs in.**
  Symptom: a `.rumdl_cache/` appears in whatever directory the command ran from.
  Cause: `fmt` caches into the cwd instead of a shared location.
  Action: always `rumdl fmt --no-cache`.
- **A vendor CDN can refuse a download URL that lacks its query string.**
  Symptom: every `francochinois.com` / `frdic.com` download answers
  `410 Gone` while the product page still links it, so `eshelper`,
  `frhelper`, `dehelper` and `eudic` cannot be installed from scratch.
  Cause: that nginx requires the `?v=` parameter the page carries; without
  it the path is refused, and `HEAD` stays refused even with it.
  Action: keep `?v=$version` in the download URL **and** in the autoupdate
  URL. The value is not validated (`?v=2026` serves the same bytes), so it
  is a cache-buster, not a version pin -- never try to resolve it.
- **`releases/latest` means "most recently published", not "newest version".**
  Symptom: the checkver resolves to a rolling tag that has no Windows
  asset, or `{"github": ...}` silently picks one.
  Cause: that endpoint ranks by `published_at`, so a long-lived snapshot
  release climbs back to the top whenever it is republished --
  `aigcpanel`'s `vsnapshot` outranked `v2.4.0` this way, while `releases`
  still orders by `created_at`.
  Action: scrape the `releases` list and anchor the regex on the asset path
  (`/releases/download/v([\d.]+)/AigcPanel-`), which drops non-numeric tags
  for free.
- **Tie the checkver tag to the autoupdate tag with a backreference.**
  Symptom: a version is detected but the autoupdate URL 404s.
  Cause: upstream renames tag schemes -- `qingjian` went from
  `windows-v0.1.3` to the unified `v0.1.4`, one tag now covering Windows,
  macOS and Linux -- while the URL template hard-codes `v$version`.
  Action: spell the asset out --
  `.../download/v([\d.]+)/qingjian-\1-windows-x86_64-setup\.exe` --
  because the backreference binds the tag to the asset version.
  Detection then fails loudly instead of quietly building a wrong URL the
  moment the schemes diverge again.
- **GitHub release assets publish their own sha256 now.**
  Symptom: nothing breaks, but Excavator downloads a 100 MB+ installer only
  to hash it.
  Cause: `assets[].digest` has been served since 2025 and Scoop's built-in
  `github` hash mode reads exactly that field, normalising the `sha256:`
  prefix away -- so `qingjian` and `aigcpanel` need no `autoupdate.hash`.
  Action: cross-check the value against the release's `SHA256SUMS` when it
  ships one; the asset API serves that file with
  `Accept: application/octet-stream` when
  `release-assets.githubusercontent.com` is unreachable.
- **A locked-down CDN can refuse the CI runner while accepting this machine.**
  Symptom: `Could not update adrive, hash for aDrive-6.9.3.exe failed!`
  with `(403) Forbidden`, though the same URL opens here and installs fine.
  Cause: the runner's network, not the request shape -- four header sets, a
  five-connection aria2 split (Scoop's default) and a plain GET all returned
  200 locally, on both the versioned `update/<v>/win32/x64/` path and the
  flat one.
  Action: hand `autoupdate` a `hash` source that never touches the
  installer. For `adrive` that is winget-pkgs' installer YAML
  (`InstallerSha256`), which cannot drift because the checkver reads the
  same project's commit log; confirm the extracted value against one real
  download before trusting it.
- **A Chinese WAF can cut the TLS handshake for the runner alone.**
  Symptom: `cajviewer: The SSL connection could not be established, see inner
  exception.` followed by `URL https://cajviewer.cnki.net/download.html is not
  valid`, every run, while that page opens here.
  Cause: the runner reaches the host and the handshake is cut -- .NET's wording
  for "TCP connected, TLS failed", so this is neither DNS nor routing. The host
  answers with `Set-Cookie: SF_cookie_<id>`, SafeLine's fingerprint, and
  `curl --noproxy '*'`, OpenSSL and .NET 4.8 all finish the same handshake from
  here: leaf plus GlobalSign intermediate, `verify return code: 0`, and TLS 1.2
  and 1.3 both offered. `.NET` failing where three local stacks succeed rules
  the client out; the runner's address is what changed.
  Action: no header set or request shape fixes this, so check whether a
  reachable page publishes the version before hunting for one -- for CNKI none
  does (`download.cnki.net` has no index, `oversea.cnki.net` does not mirror the
  config, and winget, Chocolatey and Scoop's Extras never carried either app).
  With no reachable source, drop `checkver`/`autoupdate` and leave the app
  manual; `lint-rules.md` lists the apps that already sit in E003's known set.
- **An `autoupdate.url` without any `hash` crashes Excavator on `Get-Member`.**
  Symptom: `Autoupdating uu-remote` is followed by
  `Get-Member: You must specify an object for the Get-Member cmdlet` at
  `lib/autoupdate.ps1:384`, and the manifest is still written afterwards.
  Cause: `Invoke-AutoUpdate` appends `hash` to the properties it refreshes
  whenever the autoupdate block carries a `url`. `Update-ManifestProperty`
  then takes the global branch only if `$Manifest.hash` exists; without one it
  falls into the per-arch branch and pipes `$Manifest.architecture` -- absent
  on a single-URL manifest -- into `Get-Member`. The error is
  non-terminating, so the version bump survives and only the log turns red.
  Action: add the real sha256, taken from the file the URL serves (and
  cross-checked against the CDN's own `x-goog-hash` when it publishes one:
  `uu-remote`'s redirect target is a plain file on GCS that carries md5 and
  crc32c). Four more manifests here carry the same latent gap -- `aboboo`,
  `aboboo-full`, `evplayer`, `partition-assistant` -- and only fire on their
  next release, so they need no fix until then. Re-deriving one is a plain
  download and these hosts are slow: `aboboo`'s Portable is 133 MB and its
  Full is 1.6 GB, measured at roughly 100 KB/s on one connection with no
  multi-connection gain (the CDN answers `CN:1` however many segments are
  asked for, and protests with a 200-wrapped "拒绝服务" page when a second
  process joins in).
- **A vendor CDN can throttle concurrent fetches, and that breaks a probing checkver.**
  Symptom: `bin/checkver.ps1 <app>` reports `couldn't match ... in the output of
  script` while a hand-run `curl -I` of the very same URL answers `200` seconds
  later; stopping the unrelated downloads and re-running makes it pass.
  Cause: aboboo's download host refuses a second process fetching anything from
  the same source -- and it does so with **HTTP 200 plus an HTML "拒绝服务"
  page**, not a 4xx -- so every probe inside the script throws and the version
  silently comes out empty.
  Action: run probing checkvers serially, after all downloads finish. When a
  script checkver fails, re-check its URLs with `curl` before blaming the script.
- **A derived package can lag its own main version.**
  Symptom: the URL template `.../Aboboo.Full.$version.zip` 404s for the version
  the main app reports.
  Cause: `aboboo-full` trails `aboboo` -- 3.13.1 existed as Portable only, while
  Full stopped at 3.12.1, and nothing on the site says so.
  Action: probe downward in the script form: the current version first, then
  `oldClientInfo`, then the same minor's lower builds, then the previous minor.
  The page's `oldClientInfo` is the previous release and usually already exists
  in the derived channel, so the loop normally stops on the second try.
- **Version strings on SPA sites must be mined, not scraped.**
  Symptom: a regex over a homepage yields a number that is obviously wrong --
  `edgeless` reported version `8` for months, which every autoupdate then built
  into a nonexistent `..._Beta_8.7z`.
  Cause: `([\d.\d+])` is a character class, not a version pattern, so it matched
  the `8` in `charset="UTF-8"`; a Vue/Angular shell carries no version in its
  HTML at all.
  Action: go to the machine-readable source. `edgeless` has an API
  (`https://legacy.edgeless.top/api/v2/info/hub`, `jsonpath $.version`) and
  serves downloads through the same host's `api/v2/redirect?path=...`, which
  302s to a fresh signed URL -- prefer it over a hard-coded zfile `?sign=`, and
  remember spaces in the path must be `%20`. `aboboo` inlines
  `window.clientInfo` / `oldClientInfo`. `kingdraw` keeps its URLs in
  `js/public.js`, reachable only on `https://www.kingdraw.cn` (the bare
  `http://kingdraw.cn` host answers 403 for every path).
- **An empty `changed` list used to swallow `--readme`.**
  Symptom: the homepage moved, the README table still shows the old link, and
  `upd --name X --readme` only prints `nothing to change.`
  Cause: `cmd_update` returned early on `not changed`, and the README sync sits
  after that return -- so a README-only resync could never be requested, even
  though a moved homepage is exactly what makes one necessary.
  Action: fixed in `scoop_manifest.py` (`if not changed and not args.readme`),
  and the manifest is now left untouched when only `--readme` is asked for. The
  section name still has to be the table's own heading, e.g.
  `--readme --section 外语学习`.
- **`checkver.script` is PowerShell, and it hides two traps.**
  Symptom: the script works when pasted into a console but returns nothing under
  Scoop, or returns a number that appears nowhere in the page.
  Cause: (1) PowerShell variable names are **case-insensitive**, so `$M` and
  `$m` are one variable and `$Maj` / `$Min` / `$Bld` are the safe spelling;
  (2) Scoop runs it via `Invoke-Command ([scriptblock]::Create($script -join
  "`r`n"))`, and anything the script prints joins the captured text, so a bare
  `([\d.]+)` regex can lock onto noise.
  Action: give the last line a marker -- `"VERSION=$found"` matched with
  `"regex": "VERSION=([\\d.]+)"` -- and set
  `$ProgressPreference = 'SilentlyContinue'` first.
- **Upstream can repack the same version, silently invalidating the hash.**
  Symptom: installation fails hash verification although the version and the URL
  never moved, so `scoop update` stops working for a package nobody touched.
  Cause: the 2.32 `edgeless` 7z was rebuilt in place -- the old `ceed1177...`
  no longer matches, while the new digest `ce748483...` reproduced across two
  independent downloads.
  Action: after repairing a checkver, re-download and compare; a working
  checkver says nothing about the hash, and the bytes behind an unchanged URL
  can still have moved.
