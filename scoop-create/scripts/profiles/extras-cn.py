# Profile fragment: extras-cn. Executed into sm_lib's namespace.

import difflib
import json
import os
import re
import unicodedata
import urllib.error
from collections import OrderedDict
from collections.abc import Sequence
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import cast

    from sm_core import (
        BUCKETS_SUBDIR,
        CHECKVER_ORDER,
        SCOOP_ENV_VARS,
        _PARSE_SUMMARY_MEMO_MAX,
        SmError,
        _LintState,
        _py_pattern,
        _render_table,
        _repo_from_manifest,
        _script_texts,
        _split_row,
        github_repo_of,
        http_get,
        is_bucket_root,
        jsonpath_get,
    )

    # Bound by sm_core at activation; the memo holds this fragment's SummaryTable.
    _parse_summary_memo = cast("OrderedDict[str, list[SummaryTable]]", None)

USER_AGENT = "scoop-extras-cn-skill/1.0 (+https://github.com/Scoopforge/Extras-CN)"


CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def has_cjk(text: str) -> bool:
    """True when the text contains Chinese (or CJK) characters."""
    return bool(CJK_RE.search(text))


BUCKET_NAME = "extras-cn"


def scoop_bucket_root() -> Path | None:
    """`$Scoop/buckets/extras-cn`, or None when Scoop is not installed."""
    for name in SCOOP_ENV_VARS:
        home = os.environ.get(name, "").strip()
        if home:
            return Path(home) / BUCKETS_SUBDIR / BUCKET_NAME
    return None


def find_repo_root(explicit: Path | None = None, start: Path | None = None) -> Path:
    """Resolve the bucket repo to operate on.

    Precedence: an explicit `--repo` path, then `$env:Scoop/buckets/extras-cn`,
    so the globally installed skill writes into the bucket Scoop actually reads
    whatever the cwd is, then the nearest ancestor of *start* (the cwd by
    default) holding both bucket/ and README.md, which covers a plain checkout
    on a machine without the Scoop environment.
    """
    if explicit is not None:
        candidate = Path(explicit)
        if not is_bucket_root(candidate):
            raise SmError(
                "--repo is not a bucket root (needs both bucket/ and README.md): "
                f"{candidate}"
            )
        return candidate.resolve()
    installed = scoop_bucket_root()
    if installed is not None and is_bucket_root(installed):
        return installed.resolve()
    base = Path(start).resolve() if start is not None else Path.cwd().resolve()
    for candidate in [base, *base.parents]:
        if is_bucket_root(candidate):
            return candidate
    raise SmError(
        "bucket repo not found: no ancestor of the cwd holds both bucket/ and "
        f"README.md, and {installed or '$Scoop'} is not such a directory. "
        "Set the Scoop environment variable, pass --repo, or run from inside the repo."
    )


CHECKVER_ALIASES = {"re": "regex", "jp": "jsonpath"}


def _regex_match(pattern: str, text: str, reverse: bool = False):
    """Return Scoop's match for `pattern`: the first one, or the last.

    `checkver.reverse` makes Scoop take `Select-Object -Last 1` instead of the
    first match, which is what mirror directory listings need: they are sorted
    ascending, so the newest version is the last one.
    """
    pattern = _py_pattern(pattern)
    matches = list(re.finditer(pattern, text))
    if not matches:
        return None
    return matches[-1] if reverse else matches[0]


def _regex_version(pattern: str, text: str, reverse: bool = False) -> str | None:
    match = _regex_match(pattern, text, reverse)
    if not match:
        return None
    if "version" in match.re.groupindex:
        return match.group("version")
    if match.groups():
        return match.group(1)
    return match.group(0)


def _flag(value) -> bool:
    """Read a Scoop boolean, which may also be spelled as the string "true"."""
    if isinstance(value, str):
        return value.lower() == "true"
    return bool(value)


def normalize_checkver(checkver: dict) -> dict:
    """Map alias keys onto their canonical spelling, keeping the original order.

    A manifest may carry both spellings; the canonical key wins, which matches
    Scoop's own precedence.
    """
    out: OrderedDict = OrderedDict()
    for key, value in checkver.items():
        canonical = CHECKVER_ALIASES.get(key, key)
        if canonical in out:
            continue
        out[canonical] = value
    return out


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
    if isinstance(checkver, str):
        repo = _repo_from_manifest(manifest)
        if not repo:
            return (
                None,
                "checkver is github but no repo can be derived from url/homepage",
            )
        checkver = OrderedDict([("github", f"https://github.com/{repo}")])
    if not isinstance(checkver, dict):
        return None, "checkver structure is invalid"
    if "re" in checkver or "jp" in checkver:
        checkver = normalize_checkver(checkver)
    reverse = _flag(checkver.get("reverse"))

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
        return tag.lstrip("vV"), f"github releases of {repo}"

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


DANGEROUS = [
    # Every pattern needs a launcher that actually reaches the network. Running
    # a PowerShell snippet that a *package on disk* just printed is a documented
    # Scoop idiom, not remote code execution: `miniforge-cn` ends its install
    # with `(& $dir\scripts\conda.exe shell.powershell hook) | ... | Invoke-Expression`,
    # which is verbatim what upstream conda's own hook recipe prescribes.
    (
        re.compile(r"Invoke-Expression|\biex\b", re.IGNORECASE),
        "Invoke-Expression / iex",
    ),
    (re.compile(r"-EncodedCommand", re.IGNORECASE), "-EncodedCommand"),
    (re.compile(r"IEX\s*\(", re.IGNORECASE), "IEX("),
    (re.compile(r"\| *(powershell|pwsh)\b", re.IGNORECASE), "piped into powershell"),
    (
        re.compile(
            r"(?i)(password|passwd|api[_-]?key|secret|token)\s*=\s*[\"'][^\"'$]{6,}[\"']"
        ),
        "looks like a plaintext credential",
    ),
    (
        re.compile(r"(?i)Set-ExecutionPolicy\s+Unrestricted"),
        "Set-ExecutionPolicy Unrestricted",
    ),
    (
        # A recursive delete rooted at a drive root. Written as `C:\\` inside a
        # raw string so the engine sees `C:\`; the inherited `C:\\\\` form
        # compiled to `C:\\` and could never match, making the rule dead code.
        re.compile(r"(?i)Remove-Item\s+.*-Recurse\s+.*[A-Za-z]:\\"),
        "recursive delete of a drive root",
    ),
]


REMOTE_LAUNCH_RE = re.compile(
    r"(?i)\b(?:Invoke-WebRequest|iwr|Invoke-RestMethod|irm|curl|wget|DownloadString|DownloadFile|Start-BitsTransfer|Net\.WebClient)\b"
)


LOCAL_RESOLVER_RE = re.compile(
    r"(?i)\b(?:Join-Path|Split-Path|Resolve-Path|Find-BucketDirectory|\$dir|\$original_dir|\$persist_dir)\b"
)


def is_dangerous_snippet(script: str) -> str | None:
    """Return the label of the first dangerous pattern in the snippet, or None.

    The plain `Invoke-Expression` / `iex` pattern is only reported when the same
    snippet has a way to reach the network and no local path resolver; that
    combination is what distinguishes a supply-chain risk from a package
    invoking a hook script it just installed. The unconditional patterns
    (`-EncodedCommand`, a plaintext credential, `Set-ExecutionPolicy
    Unrestricted`, a piped shell, a recursive delete of `C:\\`) still fire on
    their own.
    """
    for index, (pattern, label) in enumerate(DANGEROUS):
        if not pattern.search(script):
            continue
        if index == 0:
            if REMOTE_LAUNCH_RE.search(script) and not LOCAL_RESOLVER_RE.search(script):
                return label
            continue
        return label
    return None


def _rule_W101(state: _LintState) -> None:
    manifest = state.manifest
    if manifest is None:
        return
    desc = manifest.get("description")
    # Latin-script phrasing rules do not apply to Chinese descriptions.
    if isinstance(desc, str) and has_cjk(desc):
        return
    if not isinstance(desc, str):
        return
    problems = []
    if desc.rstrip().endswith("."):
        problems.append("ends with a period")
    if len(desc) > 120:
        problems.append(f"length {len(desc)} > 120")
    if desc and desc[0].islower():
        problems.append("starts lowercase")
    if problems:
        state.add("W101", "description " + "; ".join(problems), "description")


def _rule_E005(state: _LintState) -> None:
    manifest = state.manifest
    if manifest is None:
        return
    checkver = state.checkver
    if isinstance(checkver, str):
        if checkver.lower() != "github" and not manifest.get("homepage"):
            # Any other string is the regex shorthand, which Scoop runs against
            # the homepage -- so without one there is nothing to scrape.
            state.add(
                "E005", "bare-string checkver needs a homepage to scrape", "checkver"
            )
        return
    if isinstance(checkver, dict):
        # `re` / `jp` are Scoop synonyms, not typos: fold them onto
        # `regex` / `jsonpath` before the checks below.
        checkver = normalize_checkver(checkver)
        state.checkver = checkver
        if not checkver:
            state.add("E005", "checkver is an empty object", "checkver")
        known = set(CHECKVER_ORDER)
        unknown = [k for k in checkver if k not in known]
        if unknown:
            state.add(
                "E005", "checkver has unknown keys: " + ", ".join(unknown), "checkver"
            )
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
        if checkver.get("jsonpath") or checkver.get("xpath"):
            # jsonpath / xpath narrow the source down to the version itself,
            # so Scoop uses the picked value verbatim without a regex.
            return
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


def _rule_E010(state: _LintState) -> None:
    manifest = state.manifest
    if manifest is None:
        return
    for script in _script_texts(manifest):
        label = is_dangerous_snippet(script)
        if label:
            state.add("E010", f"script matches a dangerous pattern: {label}")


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
        cased = next((n for n in documented if n.lower() == name.lower()), None)
        close = difflib.get_close_matches(name, documented, n=1, cutoff=0.75)
        if cased is not None:
            hint = (
                f"; the README lists it as '{cased}' "
                "(display-name casing differs from the manifest name)"
            )
        elif close:
            hint = f"; the README seems to spell it '{close[0]}' (spelling mismatch)"
        else:
            hint = ""
        state.add("W105", f"{name} is missing from the README summary table{hint}")
    else:
        state.add(
            "W105",
            f"{name} appears {occurrences} times in the README summary table",
        )


def _display_width(text: str) -> int:
    """Terminal/markdown column width: East-Asian wide glyphs occupy two cells.

    The Extras-CN README is padded by hand against display width (so `中文名称`
    counts as 8, not 4). Measuring with `len()` would re-render every Chinese
    table differently on the first write, so widths are computed the same way
    a GitHub-rendered table is laid out.
    """
    return sum(
        2 if unicodedata.east_asian_width(char) in ("W", "F") else 1 for char in text
    )


def _center(text: str, width: int) -> str:
    pad = max(width - _display_width(text), 0)
    left = pad // 2
    return " " * left + text + " " * (pad - left)


class SummaryTable:
    """One summary table in the README.

    Layout is detected rather than assumed, because sibling buckets differ:

    - Extras-Plus  : 3 columns, `App` in column 0, cells like `[name](url)`.
    - Extras-CN    : 4 columns, `App` in column 1 (a Chinese display name leads).
    - Extras-CN    : the mirror table has just `App | Auto-Update`, plain text cells.

    `app_col` is the index of the column that carries the app name; `rows` hold
    the raw cells, so a round-trip through `_render_table` is byte-identical.
    """

    def __init__(
        self,
        section: str,
        header: list[str],
        rows: list[list[str]],
        widths: list[int],
        app_col: int = 0,
    ):
        self.section = section
        self.header = header
        self.rows = rows
        self.widths = widths
        self.app_col = app_col

    def app_name(self, row: list[str]) -> str | None:
        """The app name in a row, whether it is linked or plain text."""
        if self.app_col >= len(row):
            return None
        return _cell_app_name(row[self.app_col])

    def find(self, name: str) -> int | None:
        for index, row in enumerate(self.rows):
            if self.app_name(row) == name:
                return index
        return None


def _cell_app_name(cell: str) -> str | None:
    """`[aboboo](http://aboboo.com)` -> 'aboboo'; `Blender-cn` -> 'Blender-cn'."""
    match = re.match(r"\[([^\]]+)\]\(", cell)
    if match:
        return match.group(1)
    text = cell.strip()
    return text or None


def _table_app_col(header: list[str]) -> int | None:
    """Column index carrying the app name, or None if this is not a summary table."""
    for index, cell in enumerate(header):
        if cell.strip().lower() == "app":
            return index
    return None


def readme_app_names(readme_text: str) -> list[str]:
    """Every app name that appears in a summary table."""
    names: list[str] = []
    for table in parse_summary(readme_text):
        for row in table.rows:
            name = table.app_name(row)
            if name:
                names.append(name)
    return names


def parse_summary(readme_text: str) -> list[SummaryTable]:
    """Every summary table under any heading, at any heading level.

    Sections nest differently per bucket: Extras-Plus tables sit directly under a
    `###` heading, while Extras-CN groups its tables under `####` sub-headings
    (with `### 跨平台` as the umbrella). The section label is therefore the
    nearest heading of any level above the table.

    The parse is pure but O(README lines), and cmd_lint hands the same README text to
    every manifest, so the result is memoized by that string. Each call returns a
    deepcopy, so callers still get fresh, independently mutable tables; the memo keeps
    its own copy and never leaks it.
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
    index = 0
    while index < len(lines):
        line = lines[index]
        if re.match(r"^#{2,6}\s", line):
            section = re.sub(r"^#+\s*", "", line).strip()
            index += 1
            continue
        if line.strip().startswith("|"):
            block: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                block.append(lines[index])
                index += 1
            if len(block) >= 3:
                header = _split_row(block[0])
                app_col = _table_app_col(header)
                if app_col is not None:
                    separator = _split_row(block[1])
                    widths = [len(cell) for cell in separator]
                    rows = [_split_row(row) for row in block[2:]]
                    tables.append(SummaryTable(section, header, rows, widths, app_col))
            continue
        index += 1
    return tables


def _heading_matches(line: str, section: str) -> bool:
    """True when `line` is a heading whose text is exactly `section`.

    Some buckets decorate headings with emoji or trailing markers, so the test
    is on the heading text rather than the raw line.
    """
    if not re.match(r"^#{2,6}\s", line):
        return False
    return re.sub(r"^#+\s*", "", line).strip() == section


def _locate_summary_table(lines: Sequence[str], section: str) -> tuple[int, int] | None:
    """Return (header row, end row) of the summary table under a section heading.

    The table may be nested under further sub-headings, so the search descends
    until it finds the first table block under the section heading.
    """
    head_index = None
    for index, line in enumerate(lines):
        if _heading_matches(line, section):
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
    return start, end


def insert_summary_row(
    readme_text: str, section: str, name: str, homepage: str, note: str | None = None
) -> tuple[str, str]:
    """Insert or update a row in a section's summary table, in alphabetical order.

    Returns (new text, note). When note is None: an existing row keeps its note,
    a new row gets an empty one.
    """
    lines = readme_text.splitlines()
    found = _locate_summary_table(lines, section)
    if found is None:
        known = ", ".join(t.section for t in parse_summary(readme_text))
        return (
            readme_text,
            f"no summary table found for section '{section}' (present: {known}); README untouched",
        )

    header_row, end = found
    header = _split_row(lines[header_row])
    app_col = _table_app_col(header)
    if app_col is None:
        return (readme_text, f"section '{section}' has no App column; README untouched")

    separator_index = header_row + 1
    widths = [len(cell) for cell in _split_row(lines[separator_index])]
    rows = [_split_row(row) for row in lines[separator_index + 1 : end]]

    # Extras-CN's mirror table is plain text (no markdown link); elsewhere the
    # app cell is a markdown link. The auto-update column follows the App column
    # and the note column (when present) follows that.
    plain = not any(re.match(r"\[[^\]]+\]\(", row[app_col]) for row in rows)
    app_cell = name if plain else f"[{name}]({homepage})"
    row = ["" for _ in header]
    row[app_col] = app_cell
    auto_col = app_col + 1
    note_col = app_col + 2
    if auto_col < len(header):
        row[auto_col] = "✓"
    if note_col < len(header):
        row[note_col] = note or ""

    position = next(
        (
            i
            for i, existing in enumerate(rows)
            if _cell_app_name(existing[app_col]) == name
        ),
        None,
    )
    if position is None:
        insert_at = len(rows)
        for index, existing in enumerate(rows):
            existing_name = _cell_app_name(existing[app_col]) or ""
            if existing_name > name:
                insert_at = index
                break
        rows.insert(insert_at, row)
        action = "inserted"
    else:
        if note is None:
            row = list(rows[position])
            row[app_col] = app_cell
        rows[position] = row
        action = "updated"

    for i in range(len(header)):
        widest = (
            max(_display_width(r[i]) for r in [header, *rows]) if rows else widths[i]
        )
        widths[i] = max(widths[i], widest)

    rendered = _render_table(header, rows, widths)
    out = lines[:header_row] + rendered + lines[end:]
    newline = "\r\n" if "\r\n" in readme_text else "\n"
    return newline.join(
        out
    ) + newline, f"{action} README row in section '{section}': {name}"
