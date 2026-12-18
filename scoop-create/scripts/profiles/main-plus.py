# Profile fragment: main-plus. Executed into sm_lib's namespace.

import difflib
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from collections import OrderedDict
from collections.abc import Mapping
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from typing import cast

    from sm_core import (
        ARCH_HASH_PARAM,
        ARCH_ORDER,
        ARCH_PARAM,
        CHECKVER_ORDER,
        SCOOP_ENV_VARS,
        _PARSE_SUMMARY_MEMO_MAX,
        SmError,
        _LintState,
        _apply_bin,
        _apply_shortcut,
        _b_api_jsonpath,
        _b_github_asset_jsonpath,
        _b_github_exe_installer,
        _b_github_git_clone,
        _b_github_innosetup,
        _b_github_msi,
        _b_github_nsis_7z,
        _b_github_portable_zip,
        _b_github_source_archive,
        _b_non_github_single,
        _b_portable_multifile,
        _b_powershell_gallery,
        _b_redirect_arch,
        _b_webpage_regex,
        _base,
        _finish,
        _pick,
        _place_urls,
        _py_pattern,
        _read_capped,
        _render_table,
        _repo_from_manifest,
        _sorted_by,
        _split_row,
        _validate_catalog,
        assets_dir,
        github_repo_of,
        jsonpath_get,
        load_recipes,
        readme_app_names,
        recipe_by_id,
    )

    # Bound by sm_core at activation; the memo holds this fragment's SummaryTable.
    _parse_summary_memo = cast("OrderedDict[str, list[SummaryTable]]", None)
    _recipes_cache: tuple[dict, dict[str, dict]] | None

USER_AGENT = "scoop-main-plus-skill/1.0 (+https://github.com/Scoopforge/Main-Plus)"


DEFAULT_BUCKET_NAME = "main-plus"


def is_repo_root(path: Path) -> bool:
    """A bucket repo root holds both bucket/ and README.md."""
    return (path / "bucket").is_dir() and (path / "README.md").is_file()


def scoop_root() -> Path | None:
    """$Scoop / %SCOOP%, when it is set and points at an existing directory."""
    for name in SCOOP_ENV_VARS:
        raw = os.environ.get(name)
        if raw:
            cand = Path(raw)
            if cand.is_dir():
                return cand
    return None


def default_repo_root() -> Path | None:
    """The bucket this skill is bound to: $Scoop/buckets/main-plus.

    This is the fallback that lets a globally installed copy of the skill work
    from any working directory.  It returns None rather than raising so the
    caller can report the full resolution order in one message.
    """
    root = scoop_root()
    if root is None:
        return None
    cand = root / "buckets" / DEFAULT_BUCKET_NAME
    return cand if is_repo_root(cand) else None


def _walk_up(start: Path) -> Path | None:
    for cand in [start, *start.parents]:
        if is_repo_root(cand):
            return cand
    return None


def find_repo_root(start: Path | None = None) -> Path:
    """Locate the bucket repo root, in this order:

    1. `--repo`, walked upwards from the given path;
    2. the working directory, walked upwards -- so running inside any bucket
       keeps editing that bucket;
    3. `$Scoop/buckets/main-plus` -- the global fallback that makes an
       installed copy usable from any directory.
    """
    if start is not None:
        found = _walk_up(Path(start).resolve())
        if found is not None:
            return found
        raise SmError(
            f"no bucket repo at or above {Path(start).resolve()} "
            "(a repo root needs both bucket/ and README.md); "
            "check the --repo path."
        )

    found = _walk_up(Path.cwd().resolve())
    if found is not None:
        return found

    fallback = default_repo_root()
    if fallback is not None:
        return fallback

    scoop = scoop_root()
    if scoop is None:
        raise SmError(
            "bucket repo root not found: $Scoop is not set and the working "
            "directory is not inside a bucket. Pass --repo, or run from "
            "inside the repo."
        )
    raise SmError(
        f"bucket repo root not found: the working directory is not inside a "
        f"bucket and {scoop / 'buckets' / DEFAULT_BUCKET_NAME} is missing. "
        "Pass --repo, or clone the bucket to that path."
    )


def _load_recipes_catalog() -> tuple[dict, dict[str, dict]]:
    # The .jsonc extension is deliberate, not a typo. A Scoop bucket's CI runs
    # Import-Bucket-Tests.ps1, which validates every *changed* .json in the repo
    # against scoop's own manifest schema (Get-GitChangedFile -Include '*.json'
    # is repo-wide, its -Path only locates the git root). This catalog is not a
    # manifest, so naming it .json fails CI. The content stays plain JSON; no
    # comments are used, so json.loads() below still parses it. Do not rename it
    # back, and think twice before adding any other .json under this skill.
    global _recipes_cache
    if _recipes_cache is not None:
        return _recipes_cache
    path = assets_dir() / "recipes.jsonc"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise SmError(f"recipe catalog missing: {path}") from exc
    try:
        catalog = json.loads(text, object_pairs_hook=OrderedDict)
    except json.JSONDecodeError as exc:
        raise SmError(f"recipe catalog is invalid JSON: {path} ({exc})") from exc
    _validate_catalog(catalog, path)
    index = {item["id"]: item for item in catalog["recipes"]}
    _recipes_cache = (catalog, index)
    return _recipes_cache


def arch_list(arch_spec: str) -> list[str]:
    parts = [
        p.strip() for p in str(arch_spec).replace("+", ",").split(",") if p.strip()
    ]
    if "32bit" in parts:
        raise SmError(
            "32bit is not supported by this bucket: it ships 64bit and arm64 only. "
            "Drop it from arch, or put the 32bit download in a different bucket."
        )
    unknown = [p for p in parts if p not in ARCH_ORDER]
    if unknown:
        raise SmError(
            f"unsupported architecture {unknown}; available: {', '.join(ARCH_ORDER)}"
        )
    return parts or ["64bit"]


def _first_download_url(spec: dict) -> str | None:
    """The first download URL the spec declares, whichever architecture it is.

    Used to recover `owner/repo` when a recipe was handed a download URL but no
    `repo_url`: Scoop's bare-string `github` checkver never falls back to the
    download URL, so the builder has to do it (see E012).
    """
    for key in ("url", *ARCH_PARAM.values()):
        value = spec.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def _apply_checkver(manifest: OrderedDict, spec: dict) -> None:
    """Emit checkver in one of Scoop's supported shapes.

    `github` / `sourceforge` resolve the version without any url, so they need
    no regex; `url` and `script` must be paired with one. A regex on its own
    collapses to the bare string shorthand, which Scoop applies to the
    homepage.
    """
    url = spec.get("checkver_url")
    script = spec.get("checkver_script")
    sourceforge = spec.get("checkver_sourceforge")
    github = _pick(spec, "checkver_github") or (
        None if (url or script or sourceforge) else spec.get("repo_url")
    )

    block = OrderedDict()
    if github:
        block["github"] = github
    if url:
        block["url"] = url
    if sourceforge:
        block["sourceforge"] = sourceforge
    if script:
        block["script"] = script
    for key, param in (
        ("jsonpath", "checkver_jsonpath"),
        ("xpath", "checkver_xpath"),
        ("regex", "checkver_regex"),
        ("replace", "checkver_replace"),
    ):
        if spec.get(param):
            block[key] = spec[param]
    if spec.get("checkver_useragent"):
        block["useragent"] = spec["checkver_useragent"]
    if spec.get("checkver_reverse"):
        block["reverse"] = spec["checkver_reverse"]

    if not block:
        # The bare string only works when the homepage is the repository itself,
        # because that is where Scoop looks; otherwise emit the explicit form so
        # the check does not depend on `homepage` at all (see E012).
        if str(spec.get("homepage") or "").startswith("https://github.com/"):
            manifest["checkver"] = "github"
            return
        repo = github_repo_of(_first_download_url(spec))
        if not repo:
            raise SmError(
                "cannot emit checkver: the homepage is not a github.com URL and "
                "no owner/repo could be derived from the download URL -- pass "
                "--repo-url (or --checkver-github)"
            )
        manifest["checkver"] = OrderedDict([("github", f"https://github.com/{repo}")])
        return
    if list(block.keys()) == ["regex"]:
        # Scoop falls back to $json.homepage when checkver.url is absent, so a
        # bare regex string is the shorthand for "scrape the homepage".
        manifest["checkver"] = block["regex"]
        return
    manifest["checkver"] = OrderedDict(
        (key, block[key]) for key in _sorted_by(list(block.keys()), CHECKVER_ORDER)
    )


def _arch_urls(spec: dict, arches: list[str]) -> tuple[OrderedDict, OrderedDict]:
    """Per-architecture url / hash, keyed by the arch name.

    The parameter names follow Scoop's historical spelling: 64bit keeps
    `url64`; arm64 is `url_arm64`.
    """
    urls: OrderedDict = OrderedDict()
    hashes: OrderedDict = OrderedDict()
    for arch in arches:
        urls[arch] = _pick(spec, ARCH_PARAM[arch])
        hashes[arch] = _pick(spec, ARCH_HASH_PARAM[arch], "hash") or None
    return urls, hashes


def _force_arch(spec: dict, arches: list[str]) -> bool:
    """Whether the output keeps an architecture block even for a single arch.

    This bucket writes a one-key `architecture.64bit` block for 19 of its 39
    manifests and only 6 top-level `url`/`hash` pairs, so the recipes that model
    its mainstream shapes ask for the block; upstream is the same way (603
    against 288). Pass `--flat-url` to force the historical collapsed form.
    """
    return len(arches) > 1 or bool(spec.get("arch_block"))


def _b_github_single_exe(spec: dict) -> OrderedDict:
    """A bare exe, optionally one per architecture: this repo ships 64bit+arm64 pairs."""
    arches = arch_list(spec.get("arch", "64bit"))
    manifest = _base(spec)
    urls, hashes = _arch_urls(spec, arches)
    _place_urls(manifest, urls, hashes, force_arch=_force_arch(spec, arches))
    _apply_bin(manifest, spec)
    _apply_shortcut(manifest, spec)
    return _finish(manifest, urls, spec)


def _b_github_cli_archive(spec: dict) -> OrderedDict:
    """A CLI tool: the download holds executables and bin shims are the entire install.

    Deliberately refuses shortcuts. This bucket installs 38 of its 39 packages
    through bin alone, so a shortcut here is almost always a wrong recipe rather
    than a preference.
    """
    if spec.get("shortcut_exe") or spec.get("shortcut_entries"):
        raise SmError(
            "github-cli-archive puts nothing outside PATH: drop shortcut_exe / "
            "shortcut_entries, or use the github-portable-zip recipe"
        )
    arches = arch_list(spec.get("arch", "64bit"))
    manifest = _base(spec)
    urls, hashes = _arch_urls(spec, arches)
    _place_urls(manifest, urls, hashes, force_arch=_force_arch(spec, arches))
    if spec.get("extract_dir"):
        manifest["extract_dir"] = spec["extract_dir"]
    if spec.get("pre_install"):
        manifest["pre_install"] = spec["pre_install"]
    _apply_bin(manifest, spec)
    return _finish(manifest, urls, spec)


def _b_toolchain_env(spec: dict) -> OrderedDict:
    """A compiler / SDK / runtime wired up through the environment instead of a shim."""
    if not (spec.get("env_add_path") or spec.get("env_set")):
        raise SmError(
            "toolchain-env installs through the environment: pass env_add_path "
            "(a directory put on PATH) or env_set (a *_HOME variable)"
        )
    arches = arch_list(spec.get("arch", "64bit"))
    manifest = _base(spec)
    urls, hashes = _arch_urls(spec, arches)
    _place_urls(manifest, urls, hashes, force_arch=_force_arch(spec, arches))
    if spec.get("pre_install"):
        manifest["pre_install"] = spec["pre_install"]
    if spec.get("extract_dir"):
        manifest["extract_dir"] = spec["extract_dir"]
    if spec.get("uninstaller_script"):
        manifest["uninstaller"] = OrderedDict([("script", spec["uninstaller_script"])])
    _apply_bin(manifest, spec)
    _apply_shortcut(manifest, spec)
    return _finish(manifest, urls, spec)


BUILDERS = {
    "github_portable_zip": _b_github_portable_zip,
    "github_cli_archive": _b_github_cli_archive,
    "toolchain_env": _b_toolchain_env,
    "github_nsis_7z": _b_github_nsis_7z,
    "github_innosetup": _b_github_innosetup,
    "github_exe_installer": _b_github_exe_installer,
    "github_single_exe": _b_github_single_exe,
    "webpage_regex": _b_webpage_regex,
    "api_jsonpath": _b_api_jsonpath,
    "redirect_arch": _b_redirect_arch,
    "github_git_clone": _b_github_git_clone,
    "github_asset_jsonpath": _b_github_asset_jsonpath,
    "github_source_archive": _b_github_source_archive,
    "github_msi": _b_github_msi,
    "powershell_gallery": _b_powershell_gallery,
    "non_github_single": _b_non_github_single,
    "portable_multifile": _b_portable_multifile,
}


def build_manifest(spec: dict) -> OrderedDict:
    """Build a manifest from spec['recipe']. recipe may be omitted, defaulting to default_recipe."""
    catalog = load_recipes()
    raw_id = spec.get("recipe") or catalog.get("default_recipe")
    if not isinstance(raw_id, str):
        raise SmError(
            "no recipe given: pass spec['recipe'], or set default_recipe in recipes.jsonc"
        )
    recipe_id = raw_id
    recipe = recipe_by_id(recipe_id)
    merged = dict(recipe.get("defaults") or {})
    merged.update({k: v for k, v in spec.items() if v is not None})
    merged.setdefault("app_name", spec.get("name"))
    missing = [k for k in recipe.get("required", []) if merged.get(k) in (None, "")]
    if missing:
        docs = catalog.get("param_docs", {})
        lines = [f"recipe '{recipe_id}' is missing required parameters:"]
        lines.extend(f"  - {key}: {docs.get(key, '')}" for key in missing)
        raise SmError("\n".join(lines))
    builder = BUILDERS.get(recipe["builder"])
    if builder is None:
        raise SmError(
            f"recipe '{recipe_id}' has no implementation for builder '{recipe['builder']}'"
        )
    return builder(merged)


def _request_headers(url: str) -> dict[str, str]:
    """User-Agent, plus a GitHub token when one sits in the environment.

    Unauthenticated api.github.com calls are capped at 60 requests per hour,
    which a `--all --checkver` sweep blows through; past the cap every
    GitHub-backed manifest reports "GitHub API returned 403" and looks broken.
    GITHUB_TOKEN / GH_TOKEN lift the cap and cost nothing when unset.
    """
    headers = {"User-Agent": USER_AGENT}
    if urlsplit(url).hostname == "api.github.com":
        for name in ("GITHUB_TOKEN", "GH_TOKEN"):
            token = os.environ.get(name, "").strip()
            if token:
                headers["Authorization"] = f"token {token}"
                break
    return headers


class _TokenSafeRedirect(urllib.request.HTTPRedirectHandler):
    """Strip Authorization when a redirect crosses host or downgrades to http.

    urllib copies request headers onto the redirect target (only content
    headers are dropped). Without this guard a 30x from api.github.com to a
    CDN or an attacker-controlled host would forward GITHUB_TOKEN / GH_TOKEN.
    A hostname-only check still leaks on https -> http to the same host, so
    the scheme must be https as well.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None:
            old = urlsplit(req.full_url)
            new = urlsplit(newurl)
            if new.hostname != old.hostname or new.scheme != "https":
                redirected.remove_header("Authorization")
        return redirected


_TOKEN_OPENER = urllib.request.build_opener(_TokenSafeRedirect)


def http_get(url: str, timeout: int = 30) -> bytes:
    request = urllib.request.Request(url, headers=_request_headers(url))
    with _TOKEN_OPENER.open(request, timeout=timeout) as response:
        return _read_capped(response, url)


def sha256_url(url: str, timeout: int = 120) -> str:
    """Stream the download and compute sha256; the #/fragment anchor is dropped."""
    clean = url.split("#", 1)[0]
    request = urllib.request.Request(clean, headers=_request_headers(clean))
    digest = hashlib.sha256()
    with _TOKEN_OPENER.open(request, timeout=timeout) as response:
        while True:
            chunk = response.read(1 << 20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _reverse_flag(value) -> bool:
    """`checkver.reverse` is spelled either "true" or a JSON boolean; accept both."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)


def _regex_match(pattern: str, text: str, reverse: bool = False):
    """The first match, or Scoop's last one when `checkver.reverse` is set.

    Scoop applies the same flag to the regex stage, so a manifest listing many
    candidates newest-last needs the last match to describe the real version.
    """
    pattern = _py_pattern(pattern)
    if reverse:
        matches = list(re.finditer(pattern, text))
        return matches[-1] if matches else None
    return re.search(pattern, text)


def _regex_version(pattern: str, text: str, reverse: bool = False) -> str | None:
    match = _regex_match(pattern, text, reverse)
    if not match:
        return None
    if "version" in match.re.groupindex:
        return match.group("version")
    if match.groups():
        return match.group(1)
    return match.group(0)


def detect_latest(manifest: dict, name: str = "") -> tuple[str | None, str]:
    """Return (latest version, note). version is None when detection fails."""
    checkver = manifest.get("checkver")
    if checkver is None:
        return None, "manifest declares no checkver"
    if isinstance(checkver, str) and checkver.lower() != "github":
        # Regex shorthand: Scoop scrapes the homepage with it.
        homepage = manifest.get("homepage")
        if not homepage:
            return None, "bare-string checkver needs a homepage to scrape"
        checkver = OrderedDict([("url", homepage), ("regex", checkver)])
    bare_github_mismatch = ""
    if isinstance(checkver, str):
        repo = _repo_from_manifest(manifest)
        if not repo:
            return (
                None,
                "checkver is github but no repo can be derived from url/homepage",
            )
        # This emulation is deliberately more forgiving than Scoop, which refuses
        # to derive the repo from the download URL -- so say so out loud, or the
        # probe reports "up to date" for a manifest whose CI job still fails.
        if not str(manifest.get("homepage") or "").startswith("https://github.com/"):
            bare_github_mismatch = (
                "; but checkver is the bare string 'github' while homepage is not "
                "github.com, so bin/checkver.ps1 fails on this manifest -- the repo "
                "above came from the download URL, which Scoop does not use (E012)"
            )
        checkver = OrderedDict([("github", f"https://github.com/{repo}")])
    if not isinstance(checkver, dict):
        return None, "checkver structure is invalid"

    if checkver.get("script"):
        return (
            None,
            "checkver uses the script form and needs a Scoop environment (bin/checkver.ps1) to probe",
        )

    target = checkver.get("github") or checkver.get("url")
    if not target:
        return None, "checkver has neither github nor url"
    if checkver.get("github"):
        repo = github_repo_of(checkver["github"]) or _repo_from_manifest(manifest)
        if not repo:
            return None, "cannot derive owner/repo from checkver.github"
        api = f"https://api.github.com/repos/{repo}/releases?per_page=30"
        try:
            payload = json.loads(http_get(api).decode("utf-8", "replace"))
        except urllib.error.HTTPError as exc:
            return None, f"GitHub API returned {exc.code} ({api})"
        except Exception as exc:  # noqa: BLE001
            return None, f"GitHub API request failed: {exc}"
        if not isinstance(payload, list):
            return None, "GitHub API response is not a release list"

        def _version_key(tag: str) -> tuple[int, ...]:
            parts = re.findall(r"\d+", tag.lstrip("vV"))
            return tuple(int(part) for part in parts) if parts else (0,)

        tags = []
        for release in payload:
            if release.get("draft") or release.get("prerelease"):
                continue
            tags.append(release.get("tag_name") or "")
        if not tags:
            return None, f"{repo} has no usable stable release"
        tag = max(tags, key=_version_key)
        return tag.lstrip("vV"), f"github releases of {repo}{bare_github_mismatch}"

    try:
        body = http_get(target).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return None, f"request to {target} returned {exc.code}"
    except Exception as exc:  # noqa: BLE001
        return None, f"request to {target} failed: {exc}"

    if checkver.get("jsonpath"):
        try:
            payload = json.loads(body)
        except json.JSONDecodeError as exc:
            return None, f"checkver.url response is not valid JSON: {exc}"
        value = jsonpath_get(payload, checkver["jsonpath"])
        if value is None:
            return None, f"jsonpath {checkver['jsonpath']} matched nothing"
        body = str(value)

    reverse = _reverse_flag(checkver.get("reverse"))

    version = None
    if checkver.get("regex"):
        version = _regex_version(checkver["regex"], body, reverse)
        if version is None:
            return None, f"regex {checkver['regex']} matched nothing"
    else:
        version = body.strip()

    if checkver.get("replace"):
        template = checkver["replace"]
        match = (
            _regex_match(checkver["regex"], body, reverse)
            if checkver.get("regex")
            else None
        )
        if match and match.groupdict():
            for key, value in match.groupdict().items():
                template = template.replace("${" + key + "}", value or "")
        version = template
    return version, f"checkver {target}"


RULES = OrderedDict(
    [
        ("E001", ("error", "manifest is not valid JSON / top level is not an object")),
        ("E002", ("error", "file is not UTF-8, or contains a BOM")),
        (
            "E003",
            (
                "error",
                "missing required field (version/description/homepage/license/checkver/autoupdate)",
            ),
        ),
        ("E004", ("error", "version is missing or not a string")),
        ("E005", ("error", "checkver structure is invalid")),
        (
            "E006",
            ("error", "autoupdate has neither a top-level url nor architecture.url"),
        ),
        ("E007", ("error", "architecture exists but has no 64bit entry")),
        ("E008", ("error", "shortcut entry does not start with [exe, name]")),
        ("E009", ("error", "file name does not match ^[a-z0-9][a-z0-9-]*$")),
        (
            "E010",
            (
                "error",
                "script matches a dangerous pattern (Invoke-Expression / -EncodedCommand / plaintext credentials, etc.)",
            ),
        ),
        (
            "E011",
            (
                "error",
                "hash is not a 64-char lowercase sha256 and no autoupdate hash source is given",
            ),
        ),
        (
            "E012",
            (
                "error",
                "checkver is the bare string 'github' but homepage is not a github repository",
            ),
        ),
        ("E013", ("error", "a checkver field has a type Scoop's schema rejects")),
        (
            "W101",
            (
                "warning",
                "description ends with a period / exceeds 120 chars / starts lowercase",
            ),
        ),
        ("W102", ("warning", "download URL uses plaintext http://")),
        (
            "W103",
            (
                "warning",
                "architecture exists but autoupdate does not cover per-architecture URLs",
            ),
        ),
        (
            "W104",
            (
                "warning",
                "version hard-coded in the URL does not match the version field",
            ),
        ),
        (
            "W105",
            (
                "warning",
                "app is missing from the README summary table / listed more than once",
            ),
        ),
        (
            "W106",
            (
                "warning",
                "license is neither an SPDX identifier nor an {identifier,url} object",
            ),
        ),
        (
            "W107",
            (
                "warning",
                "version contains non-numeric characters, autoupdate may misbehave",
            ),
        ),
        (
            "W108",
            ("warning", "top-level url and architecture coexist; redundant field"),
        ),
        (
            "W109",
            (
                "warning",
                "formatting does not match .editorconfig (indentation / CRLF / trailing newline)",
            ),
        ),
        (
            "W110",
            (
                "warning",
                "autoupdate URL has no $version, so the download URL stays stale after a bump",
            ),
        ),
        (
            "W111",
            (
                "warning",
                "checkver.github points at api.github.com, which Scoop turns into a 404",
            ),
        ),
        (
            "W112",
            (
                "warning",
                "a text file in the repo is not CRLF (.editorconfig requires crlf)",
            ),
        ),
    ]
)


def _rule_E012(state: _LintState, checkver: str) -> None:
    # Scoop reads the bare string as "the homepage is the repository": it
    # refuses to fall back to the download URL, so a non-github homepage makes
    # it probe <homepage>/releases/latest instead.
    manifest = state.manifest
    if manifest is None:
        return
    if not str(manifest.get("homepage") or "").startswith("https://github.com/"):
        state.add(
            "E012",
            "checkver is the bare string 'github' but homepage is not a "
            "github repository; Scoop reports 'checkver expects the "
            "homepage to be a github repository' and then scrapes "
            "<homepage>/releases/latest -- use "
            '{"github": "https://github.com/<owner>/<repo>"}',
            "checkver",
        )


def _rule_E013(state: _LintState, checkver: dict) -> None:
    string_fields = (
        "github",
        "url",
        "jsonpath",
        "xpath",
        "regex",
        "replace",
        "useragent",
    )
    for key in string_fields:
        if key in checkver and not isinstance(checkver[key], str):
            state.add(
                "E013",
                f"checkver.{key} must be a string, found "
                f"{type(checkver[key]).__name__}",
                "checkver",
            )
    if "sourceforge" in checkver and not isinstance(
        checkver["sourceforge"], (str, dict)
    ):
        state.add(
            "E013",
            "checkver.sourceforge must be a string or an object",
            "checkver",
        )
    if "script" in checkver:
        script_value = checkver["script"]
        if not (
            isinstance(script_value, str)
            or (
                isinstance(script_value, list)
                and all(isinstance(line, str) for line in script_value)
            )
        ):
            state.add(
                "E013",
                "checkver.script must be a string or a list of strings",
                "checkver",
            )
    if "reverse" in checkver and not isinstance(checkver["reverse"], bool):
        state.add(
            "E013",
            "checkver.reverse must be a JSON boolean -- the string 'true' "
            "behaves at runtime but the schema gate rejects it",
            "checkver",
        )


def _rule_E005(state: _LintState) -> None:
    manifest = state.manifest
    if manifest is None:
        return
    checkver = state.checkver
    if isinstance(checkver, str):
        if checkver.lower() == "github":
            _rule_E012(state, checkver)
        elif not manifest.get("homepage"):
            # Any other string is the regex shorthand, which Scoop runs against
            # the homepage -- so without one there is nothing to scrape.
            state.add(
                "E005", "bare-string checkver needs a homepage to scrape", "checkver"
            )
        return
    if isinstance(checkver, dict):
        if not checkver:
            state.add("E005", "checkver is an empty object", "checkver")
        known = set(CHECKVER_ORDER)
        unknown = [k for k in checkver if k not in known]
        if unknown:
            state.add(
                "E005", "checkver has unknown keys: " + ", ".join(unknown), "checkver"
            )
        _rule_E013(state, checkver)
        if not (
            checkver.get("github")
            or checkver.get("url")
            or checkver.get("script")
            or checkver.get("sourceforge")
        ):
            state.add(
                "E005",
                "checkver lacks github / url / sourceforge / script",
                "checkver",
            )
        if checkver.get("github") or checkver.get("sourceforge"):
            return  # these two resolve the version themselves, need no regex
        if checkver.get("script"):
            if not checkver.get("regex"):
                state.add(
                    "E005", "checkver using script must also provide regex", "checkver"
                )
        elif not checkver.get("regex"):
            state.add("E005", "checkver using url must also provide regex", "checkver")
        return
    if checkver is not None:
        state.add(
            "E005",
            f"unexpected checkver type: {type(checkver).__name__}",
            "checkver",
        )


def _rule_W105(state: _LintState) -> None:
    readme_text = state.readme_text
    if readme_text is None or not parse_summary(readme_text):
        return
    name = state.name
    occurrences = len(re.findall(rf"\[{re.escape(name)}\]\(", readme_text))
    if occurrences == 1:
        return
    if occurrences == 0:
        documented = readme_app_names(readme_text)
        close = difflib.get_close_matches(name, documented, n=1, cutoff=0.75)
        hint = (
            f"; the README seems to spell it '{close[0]}' (spelling mismatch)"
            if close
            else ""
        )
        state.add("W105", f"{name} is missing from the README summary table{hint}")
    else:
        state.add(
            "W105",
            f"{name} appears {occurrences} times in the README summary table",
        )


APP_COLUMN = "app"


LANGUAGE_COLUMN = "language"


AUTO_COLUMN = "auto"


NOTE_COLUMN = "note"


def column_kinds(header: list[str]) -> dict[int, str]:
    """Map each README column onto the semantic slot the CLI fills in.

    The header is read from the file instead of assumed, because buckets label
    the same three cells differently: Extras-Plus writes
    `App / Auto-Update ? / Note`, Main-Plus writes `App / Language / Auto-Update ?`.
    A column that matches nothing is left exactly as it was.
    """
    kinds: dict[int, str] = {}
    for index, cell in enumerate(header):
        label = cell.strip().lower()
        if index == 0 or label == "app":
            kinds[index] = APP_COLUMN
        elif label == "language":
            kinds[index] = LANGUAGE_COLUMN
        elif "auto" in label:
            kinds[index] = AUTO_COLUMN
        elif label == "note":
            kinds[index] = NOTE_COLUMN
    return kinds


def _pad_rows(rows: list[list[str]], size: int) -> list[list[str]]:
    return [row + [""] * (size - len(row)) if len(row) < size else row for row in rows]


class SummaryTable:
    """One app table in the README, under whatever heading this repo uses."""

    def __init__(
        self,
        section: str,
        header: list[str],
        rows: list[list[str]],
        widths: list[int],
        level: int = 2,
    ):
        self.section = section
        self.header = header
        self.rows = _pad_rows(rows, len(header))
        self.widths = widths
        self.level = level
        self.kinds = column_kinds(header)

    def find(self, name: str) -> int | None:
        for index, row in enumerate(self.rows):
            match = re.match(r"\[([^\]]+)\]\(", row[0])
            if match and match.group(1) == name:
                return index
        return None


def parse_summary(readme_text: str) -> list[SummaryTable]:
    """Every app table in the README, with the heading it sits under.

    A table counts when its first header cell reads "App". The heading may be at
    any level: Extras-Plus nests one `###` table per section inside a `##` block,
    Main-Plus puts a single table straight under `## ⭐️ Summary`.

    The parse is pure but O(README lines), and `cmd_lint` hands the same README text
    to every manifest, so the result is memoized by that string. Each call still
    returns a deepcopy, keeping the fresh, independently mutable objects an uncached
    parse would hand out; the memo keeps its own copy and never leaks it.
    """
    cached = _parse_summary_memo.get(readme_text)
    if cached is not None:
        _parse_summary_memo.move_to_end(readme_text)
        return deepcopy(cached)
    tables = _build_summary_tables(readme_text)
    _parse_summary_memo[readme_text] = tables
    if len(_parse_summary_memo) > _PARSE_SUMMARY_MEMO_MAX:
        _parse_summary_memo.popitem(last=False)
    return deepcopy(tables)


def _build_summary_tables(readme_text: str) -> list[SummaryTable]:
    """The uncached parse behind ``parse_summary``."""
    lines = readme_text.splitlines()
    tables: list[SummaryTable] = []
    section = ""
    level = 2
    index = 0
    while index < len(lines):
        line = lines[index]
        heading = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if heading:
            section = heading.group(2)
            level = len(heading.group(1))
            index += 1
            continue
        if line.strip().startswith("|"):
            block: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                block.append(lines[index])
                index += 1
            if len(block) >= 3:
                header = _split_row(block[0])
                if len(header) >= 2 and header[0].lower() == "app":
                    separator = _split_row(block[1])
                    widths = [len(cell) for cell in separator]
                    rows = [_split_row(row) for row in block[2:]]
                    tables.append(SummaryTable(section, header, rows, widths, level))
            continue
        index += 1
    return tables


def app_cell(name: str, homepage: str) -> str:
    """The first cell of a summary row: a markdown link to the upstream page."""
    return f"[{name}]({homepage})"


def _locate_summary_table(
    lines: list[str], section: str
) -> tuple[int, int, int] | None:
    """Return (header row, separator row, end row) of the app table under a heading."""
    want = section.strip()
    head_index = None
    for index, line in enumerate(lines):
        heading = re.match(r"^#{1,6}\s+(.*?)\s*$", line)
        if heading and heading.group(1) == want:
            head_index = index
            break
    if head_index is None:
        return None
    start = None
    for index in range(head_index + 1, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith("#"):
            break
        if stripped.startswith("|"):
            start = index
            break
    if start is None or start + 1 >= len(lines):
        return None
    end = start
    while end < len(lines) and lines[end].strip().startswith("|"):
        end += 1
    return start, start + 1, end


def insert_summary_row(
    readme_text: str, section: str, values: Mapping[str, str | None]
) -> tuple[str, str]:
    """Insert or update a row of a section's app table, keeping it alphabetical.

    `values` is keyed by semantic slot -- "app", "language", "auto", "note". A
    slot that is absent or None keeps whatever the existing row already holds, so
    a repo without a Note column is never disturbed and a re-run after a version
    bump cannot wipe the language cell. Returns (new text, note).
    """
    lines = readme_text.splitlines()
    found = _locate_summary_table(lines, section)
    if found is None:
        known = ", ".join(t.section for t in parse_summary(readme_text))
        return (
            readme_text,
            f"no summary table found for section '{section}' (present: {known}); README untouched",
        )

    start, separator_index, end = found
    header = _split_row(lines[start])
    kinds = column_kinds(header)
    widths = [len(cell) for cell in _split_row(lines[separator_index])]
    rows = _pad_rows(
        [_split_row(row) for row in lines[separator_index + 1 : end]], len(header)
    )

    linked = values.get(APP_COLUMN)
    if not linked:
        return readme_text, "no app cell given; README untouched"
    match = re.match(r"\[([^\]]+)\]", linked)
    label = match.group(1) if match else linked

    position = None
    for index, existing in enumerate(rows):
        existing_match = re.match(r"\[([^\]]+)\]\(", existing[0])
        if existing_match and existing_match.group(1) == label:
            position = index
            break

    previous = rows[position] if position is not None else [""] * len(header)
    row = []
    for index in range(len(header)):
        value = values.get(kinds.get(index, ""))
        row.append(value if value is not None else previous[index])

    if position is None:
        insert_at = len(rows)
        for index, existing in enumerate(rows):
            existing_match = re.match(r"\[([^\]]+)\]\(", existing[0])
            if existing_match and existing_match.group(1) > label:
                insert_at = index
                break
        rows.insert(insert_at, row)
        action = "inserted"
    else:
        rows[position] = row
        action = "updated"

    for i in range(len(header)):
        widest = max(len(r[i]) for r in [header, *rows]) if rows else widths[i]
        widths[i] = max(widths[i], widest)

    rendered = _render_table(header, rows, widths)
    out = lines[:start] + rendered + lines[end:]
    newline = "\r\n" if "\r\n" in readme_text else "\n"
    return (
        newline.join(out) + newline,
        f"{action} README row in section '{section}': {label}",
    )
