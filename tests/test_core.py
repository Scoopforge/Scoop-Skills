"""Regression tests for the scoop-create CLI core (P1 + P2 review findings).

Covered:
1. version rewriting matches whole version tokens, never substrings;
2. a URL list (multi-file manifest) is rewritten too;
3. failed hash downloads (--rehash / --fetch-hash) are not persisted as success;
4. http_get / sha256_url refuse non-http(s) schemes;
5. --repo is accepted before and after the subcommand;
6. --from accepts a path that contains directories;
7. a homepage that would break a README table cell is rejected up front, while
   parentheses in a valid URL are percent-encoded in the App cell;
8. invalid checkver regexes fail lint (E005), fail the probe with a note instead
   of a traceback, regex input is capped at MAX_REGEX_TEXT, the `re`/`jp`
   aliases are accepted by lint and probes, and a catastrophic pattern times
   out instead of hanging;
9. GitHub token headers / redirect stripping live in sm_core for every profile,
   GitHub release probes use /releases/latest, and --all network sweeps run on a
   thread pool while keeping manifest order and a failure summary in the exit code;
12. the self-test scans profile subdirectories for hard-coded Scoop roots;
13. the nine portable official bucket names activate the shared `official`
    profile with 32bit support, while main-plus keeps rejecting 32bit and
    nonportable is rejected (it belongs to scoop-create-np).

Every test writes only under a temporary directory; no real bucket is touched.
Run: python -m unittest discover -s tests -v
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scoop-create" / "scripts"
SCRIPT = SCRIPTS / "scoop_manifest.py"
PROFILES = ("main-plus", "extras-plus", "extras-cn", "official")

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sm_lib as L  # noqa: E402

_sm = None


def _load_sm():
    """Import scoop_manifest once; it reads --bucket from sys.argv at import time."""
    global _sm
    if _sm is None:
        saved = sys.argv
        try:
            sys.argv = ["scoop_manifest.py", "--bucket", "extras-plus", "lint"]
            import scoop_manifest as module
        finally:
            sys.argv = saved
        _sm = module
    return _sm


def _run_cli(profile: str, *args: str, cwd: Path | None = None):
    cmd = [sys.executable, str(SCRIPT), "--bucket", profile, *args]
    return subprocess.run(
        cmd,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(cwd) if cwd else str(ROOT),
        timeout=60,
    )


_SPEC = {
    "name": "appfromfile",
    "recipe": "webpage-regex",
    "version": "1.0",
    "desc": "Test app",
    "homepage": "https://example.com",
    "license": "MIT",
    "url": "https://example.com/app-1.0.zip",
    "checkver_url": "https://example.com/download",
    "checkver_regex": r"v([\d.]+)",
}

_GEN_ARGS = (
    "--recipe",
    "webpage-regex",
    "--version",
    "1.0",
    "--desc",
    "Test app",
    "--license",
    "MIT",
    "--url",
    "https://example.com/app-1.0.zip",
    "--checkver-url",
    "https://example.com/download",
    "--checkver-regex",
    r"v([\d.]+)",
    "--no-readme",
)


class _BaseCase(unittest.TestCase):
    def tearDown(self) -> None:
        L.activate("extras-plus")  # restore the default profile

    def make_repo(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name)
        (repo / "bucket").mkdir()
        (repo / "README.md").write_text("# Test bucket\n", encoding="utf-8")
        return repo


class RewriteVersionTests(_BaseCase):
    def setUp(self) -> None:
        self.sm = _load_sm()

    def test_substring_is_not_rewritten(self) -> None:
        for url in (
            "https://example.com/app-11.2.3-x64.zip",
            "https://example.com/app-1.2.3.zip",
            "https://example.com/app-1.20.zip",
            "https://example.com/app-2.1.2.zip",
        ):
            manifest = {"url": url}
            with self.subTest(url=url):
                self.assertEqual(self.sm._rewrite_version(manifest, "1.2", "2.0"), 0)
                self.assertEqual(manifest["url"], url)

    def test_exact_token_is_rewritten(self) -> None:
        manifest = {"url": "https://example.com/app-1.2.zip"}
        self.assertEqual(self.sm._rewrite_version(manifest, "1.2", "2.0"), 1)
        self.assertEqual(manifest["url"], "https://example.com/app-2.0.zip")

        manifest = {"url": "https://example.com/v1.2/app-1.2-x64.exe"}
        self.assertEqual(self.sm._rewrite_version(manifest, "1.2", "2.0"), 1)
        self.assertEqual(manifest["url"], "https://example.com/v2.0/app-2.0-x64.exe")

    def test_list_urls_rewritten_and_checkver_untouched(self) -> None:
        manifest = {
            "url": [
                "https://example.com/app-1.2.zip",
                "https://example.com/helper.ps1",
            ],
            "checkver": {"url": "https://example.com/1.2/notes"},
        }
        self.assertEqual(self.sm._rewrite_version(manifest, "1.2", "2.0"), 1)
        self.assertEqual(manifest["url"][0], "https://example.com/app-2.0.zip")
        self.assertEqual(manifest["url"][1], "https://example.com/helper.ps1")
        self.assertEqual(manifest["checkver"]["url"], "https://example.com/1.2/notes")


class RehashTests(_BaseCase):
    def setUp(self) -> None:
        self.sm = _load_sm()
        L.activate("extras-plus")

    def test_rehash_counts_failure(self) -> None:
        manifest = {"url": "https://example.com/app.zip"}
        with mock.patch.object(L, "sha256_url", side_effect=L.SmError("offline")):
            self.assertEqual(self.sm._rehash(manifest, "app"), (0, 1))
        self.assertNotIn("hash", manifest)

    def test_rehash_success_fills_hash(self) -> None:
        manifest = {"url": "https://example.com/app.zip"}
        with mock.patch.object(L, "sha256_url", return_value="a" * 64):
            self.assertEqual(self.sm._rehash(manifest, "app"), (1, 0))
        self.assertEqual(manifest["hash"], "a" * 64)

    def test_resolve_hash_reports_failures(self) -> None:
        args = SimpleNamespace(
            hash_from_file=None, hash_arm64_from_file=None, fetch_hash=True
        )
        spec = {"url64": "https://example.com/app.zip"}
        with mock.patch.object(L, "sha256_url", return_value="b" * 64):
            self.assertEqual(self.sm._resolve_hash(spec, args, "app"), 0)
        self.assertEqual(spec["hash64"], "b" * 64)

        spec = {"url64": "https://example.com/app.zip"}
        with mock.patch.object(L, "sha256_url", side_effect=L.SmError("offline")):
            self.assertEqual(self.sm._resolve_hash(spec, args, "app"), 1)
        self.assertNotIn("hash64", spec)

    def test_cli_rehash_failure_leaves_manifest_untouched(self) -> None:
        for profile in PROFILES:
            repo = self.make_repo()
            path = repo / "bucket" / "app.json"
            raw = (
                json.dumps(
                    {
                        "version": "1.0",
                        "description": "Test app",
                        "homepage": "https://example.com",
                        "license": "MIT",
                        "url": "http:///app.zip",
                        "hash": "0" * 64,
                    },
                    indent=4,
                )
                + "\n"
            )
            path.write_text(raw, encoding="utf-8")
            proc = _run_cli(
                profile, "--repo", str(repo), "upd", "--name", "app", "--rehash"
            )
            with self.subTest(profile=profile):
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertEqual(path.read_text(encoding="utf-8"), raw)

    def test_cli_fetch_hash_failure_does_not_write(self) -> None:
        for profile in PROFILES:
            repo = self.make_repo()
            proc = _run_cli(
                profile,
                "gen",
                "--repo",
                str(repo),
                "--name",
                "app",
                *_GEN_ARGS,
                "--homepage",
                "https://example.com",
                "--url",
                "http:///app-1.0.zip",
                "--fetch-hash",
            )
            with self.subTest(profile=profile):
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertFalse((repo / "bucket" / "app.json").exists())


class SchemeGuardTests(_BaseCase):
    def test_non_http_schemes_are_rejected(self) -> None:
        bad_urls = (
            "file:///C:/Windows/win.ini",
            "data:text/plain,hello",
            "ftp://example.com/app.zip",
            "app.zip",
        )
        for profile in PROFILES:
            L.activate(profile)
            for url in bad_urls:
                for fn in (L.http_get, L.sha256_url):
                    with (
                        self.subTest(profile=profile, url=url, fn=fn.__name__),
                        self.assertRaises(L.SmError),
                    ):
                        fn(url)

    def test_http_and_https_are_accepted_by_the_guard(self) -> None:
        L.activate("extras-plus")
        self.assertEqual(
            L._require_http_url("https://example.com/a.zip"),
            "https://example.com/a.zip",
        )
        self.assertEqual(
            L._require_http_url("http://example.com/a.zip"),
            "http://example.com/a.zip",
        )


class CliArgumentTests(_BaseCase):
    def test_from_accepts_a_nested_relative_path(self) -> None:
        for profile in PROFILES:
            repo = self.make_repo()
            (repo / "specs").mkdir()
            (repo / "specs" / "batch.json").write_text(
                json.dumps([_SPEC]), encoding="utf-8"
            )
            proc = _run_cli(
                profile,
                "gen",
                "--from",
                "specs/batch.json",
                "--repo",
                str(repo),
                "--no-readme",
                "--force",
                cwd=repo,
            )
            with self.subTest(profile=profile):
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertTrue(
                    (repo / "bucket" / "appfromfile.json").is_file(),
                    proc.stdout + proc.stderr,
                )

    def test_repo_option_after_subcommand(self) -> None:
        for profile in PROFILES:
            repo = self.make_repo()
            proc = _run_cli(profile, "upd", "--name", "missing", "--repo", str(repo))
            combined = proc.stdout + proc.stderr
            with self.subTest(profile=profile, command="upd"):
                self.assertEqual(proc.returncode, 1, combined)
                self.assertIn(str(repo / "bucket" / "missing.json"), combined)
                self.assertNotIn("unrecognized arguments", combined)

            proc = _run_cli(profile, "lint", "--repo", str(repo))
            combined = proc.stdout + proc.stderr
            with self.subTest(profile=profile, command="lint"):
                self.assertEqual(proc.returncode, 0, combined)
                self.assertNotIn("unrecognized arguments", combined)


class HomepageTests(_BaseCase):
    def test_check_homepage_rejects_table_breakers(self) -> None:
        L.activate("extras-plus")
        for bad in (
            "https://x.test/a|b",
            "https://x.test/a b",
            "https://x.test/a\nb",
            "ftp://x.test",
            "not-a-url",
            "",
        ):
            with self.subTest(bad=bad), self.assertRaises(L.SmError):
                L._check_homepage(bad)
        for good in (
            "https://example.com/x?y=1#frag",
            "https://en.wikipedia.org/wiki/Foo_(bar)",
        ):
            with self.subTest(good=good):
                self.assertEqual(L._check_homepage(good), good)

    def test_summary_rows_encode_parentheses_in_links_in_every_profile(self) -> None:
        L.activate("extras-plus")
        homepage = "https://en.wikipedia.org/wiki/Foo_(bar)"
        self.assertEqual(
            L._escape_cell(homepage), "https://en.wikipedia.org/wiki/Foo_%28bar%29"
        )
        readme_three_cols = (
            "# t\n\n{heading}\n\n"
            "| App | Auto-Update | Note |\n"
            "| :-- | :-- | :-- |\n"
            "| [old](https://old.test) | ✓ | |\n"
        )
        for profile, heading in (
            ("extras-plus", "### Tools"),
            ("extras-cn", "### 工具"),
            ("main-plus", "## Summary"),
        ):
            L.activate(profile)
            body = readme_three_cols.format(heading=heading)
            section = heading.split(" ", 1)[1]
            if profile == "main-plus":
                values = {"app": L.app_cell("parenapp", homepage)}
                out, _ = L.insert_summary_row(body, section, values)
            else:
                out, _ = L.insert_summary_row(body, section, "parenapp", homepage)
            with self.subTest(profile=profile):
                inserted = next(line for line in out.splitlines() if "parenapp" in line)
                self.assertIn("%28bar%29", inserted)
                self.assertNotIn("(bar)", inserted)
                self.assertEqual(len(L._split_row(inserted)), 3)

    def test_summary_rows_escape_pipe_in_every_profile(self) -> None:
        readme_three_cols = (
            "# t\n\n{heading}\n\n"
            "| App | Auto-Update | Note |\n"
            "| :-- | :-- | :-- |\n"
            "| [old](https://old.test) | ✓ | |\n"
        )
        for profile, heading in (
            ("extras-plus", "### Tools"),
            ("extras-cn", "### 工具"),
            ("main-plus", "## Summary"),
        ):
            L.activate(profile)
            body = readme_three_cols.format(heading=heading)
            section = heading.split(" ", 1)[1]
            if profile == "main-plus":
                values = {"app": L.app_cell("newapp", "https://x.test/a|b")}
                out, _ = L.insert_summary_row(body, section, values)
            else:
                out, _ = L.insert_summary_row(
                    body, section, "newapp", "https://x.test/a|b"
                )
            with self.subTest(profile=profile):
                self.assertIn(r"\|", out)
                inserted = next(line for line in out.splitlines() if "newapp" in line)
                self.assertEqual(len(L._split_row(inserted)), 3)
                tables = L.parse_summary(out)
                self.assertTrue(tables)
                self.assertEqual(len(tables[0].rows[0]), 3)

    def test_cli_gen_rejects_homepage_breaking_the_table(self) -> None:
        for profile in PROFILES:
            repo = self.make_repo()
            proc = _run_cli(
                profile,
                "gen",
                "--repo",
                str(repo),
                "--name",
                "badhome",
                *_GEN_ARGS,
                "--homepage",
                "https://x.test/a|b",
                "--force",
            )
            with self.subTest(profile=profile):
                self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertFalse((repo / "bucket" / "badhome.json").exists())
                self.assertIn("homepage", (proc.stdout + proc.stderr).lower())

    def test_cli_update_rejects_bad_homepage_without_writing(self) -> None:
        for profile in PROFILES:
            repo = self.make_repo()
            path = repo / "bucket" / "homeapp.json"
            raw = (
                json.dumps(
                    {
                        "version": "1.0",
                        "description": "Test app",
                        "homepage": "https://example.com",
                        "license": "MIT",
                        "url": "https://example.com/app.zip",
                        "hash": "0" * 64,
                    },
                    indent=4,
                )
                + "\n"
            )
            path.write_text(raw, encoding="utf-8")
            for bad in ("https://x.test/a|b", "https://x.test/a b"):
                proc = _run_cli(
                    profile,
                    "--repo",
                    str(repo),
                    "upd",
                    "--name",
                    "homeapp",
                    "--homepage",
                    bad,
                )
                with self.subTest(profile=profile, bad=bad):
                    self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                    self.assertEqual(path.read_text(encoding="utf-8"), raw)


class CheckverRegexTests(_BaseCase):
    def _manifest(self, checkver) -> dict:
        return {
            "version": "1.0",
            "description": "Test app.",
            "homepage": "https://example.com",
            "license": "MIT",
            "url": "https://example.com/app-1.0.zip",
            "hash": "0" * 64,
            "checkver": checkver,
            "autoupdate": {"url": "https://example.com/app-$version.zip"},
        }

    def _e005_regex(self, profile: str, checkver) -> list[str]:
        L.activate(profile)
        text = json.dumps(self._manifest(checkver), indent=4) + "\n"
        return [
            finding.message
            for finding in L.lint_manifest_text(text, "app")
            if finding.rule == "E005" and "regex" in finding.message
        ]

    def _e005_messages(self, profile: str, checkver) -> list[str]:
        L.activate(profile)
        text = json.dumps(self._manifest(checkver), indent=4) + "\n"
        return [
            finding.message
            for finding in L.lint_manifest_text(text, "app")
            if finding.rule == "E005"
        ]

    def test_invalid_regex_is_reported_by_lint_in_every_profile(self) -> None:
        for profile in PROFILES:
            for label, checkver in (
                ("dict", {"url": "https://example.com/dl", "regex": "app-([0-9"}),
                ("non-str", {"url": "https://example.com/dl", "regex": 123}),
                ("alias", {"url": "https://example.com/dl", "re": "app-([0-9"}),
                ("bare", "app-([0-9"),
                (
                    "github-with-regex",
                    {"github": "https://github.com/o/r", "regex": "(unclosed"},
                ),
            ):
                with self.subTest(profile=profile, shape=label):
                    messages = self._e005_regex(profile, checkver)
                    self.assertTrue(
                        any("not a valid regex" in m for m in messages), messages
                    )

    def test_valid_regex_passes_lint_in_every_profile(self) -> None:
        for profile in PROFILES:
            for checkver in (
                {"url": "https://example.com/dl", "regex": r"v([\d.]+)"},
                {"url": "https://example.com/dl", "regex": r"(?<ver>[\d.]+)"},
                r"v([\d.]+)",
            ):
                with self.subTest(profile=profile, checkver=checkver):
                    self.assertEqual(self._e005_regex(profile, checkver), [])

    def test_checkver_aliases_pass_lint_in_every_profile(self) -> None:
        for profile in PROFILES:
            for checkver in (
                {"url": "https://example.com/dl", "re": r"v([\d.]+)"},
                {
                    "url": "https://example.com/dl",
                    "jp": "$.version",
                    "regex": r"v([\d.]+)",
                },
            ):
                with self.subTest(profile=profile, checkver=checkver):
                    self.assertEqual(self._e005_messages(profile, checkver), [])

    def test_normalize_checkver_prefers_canonical_keys(self) -> None:
        L.activate("extras-plus")
        self.assertEqual(
            dict(L.normalize_checkver({"re": "alias", "regex": "canonical"})),
            {"regex": "canonical"},
        )
        self.assertEqual(
            list(L.normalize_checkver({"url": "u", "re": "r"}).items()),
            [("url", "u"), ("regex", "r")],
        )
        self.assertEqual(
            list(L.normalize_checkver({"url": "u", "jp": "$.v"}).items()),
            [("url", "u"), ("jsonpath", "$.v")],
        )

    def test_jp_alias_reads_jsonpath_in_every_profile(self) -> None:
        for profile in PROFILES:
            L.activate(profile)
            namespace = L.detect_latest.__globals__
            with mock.patch.dict(
                namespace, {"http_get": lambda url: b'{"version": "2.1.0"}'}
            ):
                latest, note = L.detect_latest(
                    {
                        "checkver": {
                            "url": "https://e.test/data.json",
                            "jp": "$.version",
                        }
                    }
                )
            with self.subTest(profile=profile):
                self.assertEqual(latest, "2.1.0", note)

    def test_catastrophic_regex_times_out_instead_of_hanging(self) -> None:
        L.activate("extras-plus")
        namespace = L._regex_match.__globals__
        pattern = r"(a+)+$"
        text = "a" * 40 + "!"
        with mock.patch.dict(namespace, {"REGEX_TIMEOUT_SECONDS": 0.3}):
            with self.subTest("direct"):
                self.assertTrue(issubclass(L.RegexTimeoutError, L.SmError))
                with self.assertRaises(L.RegexTimeoutError):
                    L._regex_match(pattern, text)
            with mock.patch.dict(
                namespace, {"http_get": lambda url: text.encode("utf-8")}
            ):
                latest, note = L.detect_latest(
                    {
                        "checkver": {
                            "url": "https://e.test/dl",
                            "regex": pattern,
                        }
                    }
                )
            with self.subTest("detect_latest"):
                self.assertIsNone(latest)
                self.assertIn("checkver regex timed out", note)

    def test_detect_latest_reports_bad_regex_instead_of_raising(self) -> None:
        for profile in PROFILES:
            L.activate(profile)
            namespace = L.detect_latest.__globals__
            for checkver in (
                {"url": "https://e.test/dl", "regex": "app-([0-9"},
                {"url": "https://e.test/dl", "regex": 123},
                "app-([0-9",
            ):
                with self.subTest(profile=profile, checkver=checkver):
                    with mock.patch.dict(
                        namespace, {"http_get": lambda url: b"app-1.2.3"}
                    ):
                        latest, note = L.detect_latest(
                            {"homepage": "https://e.test/", "checkver": checkver}
                        )
                    self.assertIsNone(latest)
                    self.assertIn("invalid checkver regex", note)

    def test_regex_input_is_capped(self) -> None:
        L.activate("extras-plus")
        marker = "TAIL-MARKER"
        long_text = "x" * L.MAX_REGEX_TEXT + marker
        self.assertIsNone(L._regex_match(marker, long_text))
        self.assertIsNotNone(L._regex_match(marker, "x" * 16 + marker))

    def test_reverse_flag_and_re_alias_work_in_every_profile(self) -> None:
        for profile in PROFILES:
            L.activate(profile)
            namespace = L.detect_latest.__globals__
            with mock.patch.dict(namespace, {"http_get": lambda url: b"v1.0 ... v2.3"}):
                latest, note = L.detect_latest(
                    {
                        "checkver": {
                            "url": "https://e.test/dl",
                            "re": r"v([\d.]+)",
                            "reverse": "true",
                        }
                    }
                )
            with self.subTest(profile=profile):
                self.assertEqual(latest, "2.3", note)

    def test_replace_reuses_one_regex_evaluation_in_every_profile(self) -> None:
        for profile in PROFILES:
            L.activate(profile)
            namespace = L.detect_latest.__globals__
            original = namespace["_regex_match"]
            calls: list[tuple] = []

            def counting(
                pattern, text, reverse=False, _original=original, _calls=calls
            ):
                _calls.append((pattern, text, reverse))
                return _original(pattern, text, reverse)

            with mock.patch.dict(
                namespace,
                {
                    "http_get": lambda url: b"tool v1.2.3",
                    "_regex_match": counting,
                },
            ):
                latest, note = L.detect_latest(
                    {
                        "checkver": {
                            "url": "https://e.test/dl",
                            "regex": r"v(?<version>[\d.]+)",
                            "replace": "rel-${version}",
                        }
                    }
                )
            with self.subTest(profile=profile):
                self.assertEqual(latest, "rel-1.2.3", note)
                self.assertEqual(len(calls), 1, calls)

    def test_worker_errors_are_reported_as_notes(self) -> None:
        L.activate("extras-plus")
        namespace = L.detect_latest.__globals__
        cases = (
            (
                SimpleNamespace(returncode=1, stdout="", stderr="Traceback\nboom\n"),
                "checkver regex failed: regex worker failed: boom",
            ),
            (
                SimpleNamespace(returncode=0, stdout="not json", stderr=""),
                "checkver regex failed: regex worker returned invalid JSON",
            ),
        )
        for outcome, expected in cases:
            fake = SimpleNamespace(
                run=lambda *args, _outcome=outcome, **kwargs: _outcome
            )
            with (
                self.subTest(expected=expected),
                mock.patch.dict(
                    namespace,
                    {
                        "http_get": lambda url: b"tool v1.2.3",
                        "subprocess": fake,
                    },
                ),
            ):
                latest, note = L.detect_latest(
                    {
                        "checkver": {
                            "url": "https://e.test/dl",
                            "regex": r"v([\d.]+)",
                        }
                    }
                )
                self.assertIsNone(latest)
                self.assertIn(expected, note)


class TokenHeaderTests(_BaseCase):
    def test_github_token_header_is_used_for_api_github_com(self) -> None:
        for profile in PROFILES:
            L.activate(profile)
            with mock.patch.dict(
                "os.environ", {"GITHUB_TOKEN": "tok-123", "GH_TOKEN": ""}
            ):
                api = L._request_headers(
                    "https://api.github.com/repos/o/r/releases/latest"
                )
                other = L._request_headers("https://example.com/app.zip")
            with self.subTest(profile=profile):
                self.assertEqual(api.get("Authorization"), "token tok-123")
                self.assertIn("User-Agent", api)
                self.assertNotIn("Authorization", other)

    def test_redirect_strips_authorization_across_host_or_scheme(self) -> None:
        L.activate("extras-plus")
        handler = L._TokenSafeRedirect()
        req = urllib.request.Request(
            "https://api.github.com/repos/o/r",
            headers={"Authorization": "token secret"},
        )
        same = handler.redirect_request(
            req, None, 302, "Found", {}, "https://api.github.com/other"
        )
        cross = handler.redirect_request(
            req, None, 302, "Found", {}, "https://evil.test/other"
        )
        downgrade = handler.redirect_request(
            req, None, 302, "Found", {}, "http://api.github.com/other"
        )
        self.assertEqual(same.get_header("Authorization"), "token secret")
        self.assertIsNone(cross.get_header("Authorization"))
        self.assertIsNone(downgrade.get_header("Authorization"))

    def test_redirect_to_non_http_scheme_is_refused(self) -> None:
        L.activate("extras-plus")
        handler = L._TokenSafeRedirect()
        req = urllib.request.Request("https://example.com/app.zip")
        for target in (
            "file:///C:/Windows/win.ini",
            "ftp://example.com/app.zip",
            "data:text/plain,hello",
        ):
            with self.subTest(target=target):
                self.assertIsNone(
                    handler.redirect_request(req, None, 302, "Found", {}, target)
                )

    def test_github_release_probe_uses_latest_endpoint(self) -> None:
        for profile in PROFILES:
            L.activate(profile)
            seen: list[str] = []

            def fake_get(url: str, _seen: list[str] = seen) -> bytes:
                _seen.append(url)
                return json.dumps(
                    {"tag_name": "v2.0.0", "draft": False, "prerelease": False}
                ).encode("utf-8")

            namespace = L.detect_latest.__globals__
            with mock.patch.dict(namespace, {"http_get": fake_get}):
                latest, note = L.detect_latest(
                    {
                        "homepage": "https://github.com/o/r",
                        "url": "https://github.com/o/r/releases/download/v1/a.zip",
                        "checkver": "github",
                    }
                )
            with self.subTest(profile=profile):
                self.assertEqual(latest, "2.0.0", note)
                self.assertIn("github releases of o/r", note)
                self.assertEqual(len(seen), 1)
                self.assertEqual(
                    seen[0], "https://api.github.com/repos/o/r/releases/latest"
                )

    def test_github_release_probe_rejects_unusable_payloads(self) -> None:
        L.activate("extras-plus")
        namespace = L.detect_latest.__globals__
        cases = (
            ({"tag_name": "v2.0.0", "prerelease": True}, "no usable stable release"),
            ({"tag_name": "v2.0.0", "draft": True}, "no usable stable release"),
            ({"tag_name": ""}, "no usable stable release"),
            ([], "not a release object"),
        )
        for payload, expected in cases:
            raw = json.dumps(payload).encode("utf-8")
            with (
                self.subTest(payload=payload),
                mock.patch.dict(namespace, {"http_get": lambda url, b=raw: b}),
            ):
                latest, note = L.detect_latest(
                    {
                        "homepage": "https://github.com/o/r",
                        "url": "https://github.com/o/r/releases/download/v1/a.zip",
                        "checkver": "github",
                    }
                )
                self.assertIsNone(latest)
                self.assertIn(expected, note)


class UpdateSweepTests(_BaseCase):
    def setUp(self) -> None:
        self.sm = _load_sm()
        L.activate("extras-plus")

    def test_all_network_sweep_runs_in_parallel_keeps_order_and_reports_failures(
        self,
    ) -> None:
        repo = self.make_repo()
        for name in ("alpha", "beta", "broken"):
            (repo / "bucket" / f"{name}.json").write_text("{}\n", encoding="utf-8")

        barrier = threading.Barrier(3, timeout=5)
        barrier_errors: list[BaseException] = []
        thread_names: set[str] = set()

        def fake_update(name, args, root, bucket):
            thread_names.add(threading.current_thread().name)
            try:
                barrier.wait()
            except threading.BrokenBarrierError as exc:
                barrier_errors.append(exc)
            if name == "alpha":
                time.sleep(0.05)  # finish last; output must still come first
            print(f"[update] {name}")
            if name == "broken":
                print(f"[update] {name} -> FAIL", file=sys.stderr)
                return 1
            return 0

        args = SimpleNamespace(
            name=None, all=True, checkver=True, rehash=False, repo=str(repo)
        )
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(self.sm, "_update_one", side_effect=fake_update),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            rc = self.sm.cmd_update(args)

        lines = [
            line for line in out.getvalue().splitlines() if line.startswith("[update]")
        ]
        self.assertEqual(lines, ["[update] alpha", "[update] beta", "[update] broken"])
        self.assertEqual(barrier_errors, [])
        self.assertGreaterEqual(len(thread_names), 2)
        self.assertEqual(rc, 1)
        self.assertIn("2/3 ok", err.getvalue())
        self.assertIn("failed: broken", err.getvalue())

    def test_all_network_sweep_success_exits_zero_with_summary(self) -> None:
        repo = self.make_repo()
        for name in ("one", "two"):
            (repo / "bucket" / f"{name}.json").write_text("{}\n", encoding="utf-8")

        def fake_update(name, args, root, bucket):
            print(f"[update] {name}")
            return 0

        args = SimpleNamespace(
            name=None, all=True, checkver=False, rehash=True, repo=str(repo)
        )
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(self.sm, "_update_one", side_effect=fake_update),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            rc = self.sm.cmd_update(args)
        self.assertEqual(rc, 0)
        self.assertIn("update sweep: 2/2 ok", out.getvalue())


class SelftestPathScanTests(_BaseCase):
    def test_nested_profile_scripts_are_scanned_for_hardcoded_roots(self) -> None:
        import sm_selftest

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "pkg"
        (root / "scripts" / "profiles").mkdir(parents=True)
        (root / "assets").mkdir()
        (root / "references").mkdir()
        (root / "SKILL.md").write_text("# stub\n", encoding="utf-8")
        (root / "scripts" / "profiles" / "leak.py").write_text(
            'ROOT = r"C:\\Scoop\\buckets\\main-plus"\n', encoding="utf-8"
        )
        check = sm_selftest.Checker(False)
        with (
            mock.patch.object(L, "skill_root", return_value=root),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            sm_selftest.check_paths(check)
        self.assertTrue(
            any("leak.py" in failure for failure in check.failures), check.failures
        )


class OfficialBucketTests(_BaseCase):
    def test_all_official_bucket_names_share_one_profile(self) -> None:
        for bucket in L.OFFICIAL_BUCKETS:
            with self.subTest(bucket=bucket):
                L.activate(bucket)
                self.assertEqual(L.ACTIVE_PROFILE, "official")
                self.assertEqual(L.ACTIVE_BUCKET, bucket)
                self.assertIn("32bit", L.ARCH_ORDER)
                params = L.load_recipes()["param_docs"]
                self.assertIn("url32", params)
                self.assertIn("hash32", params)

    def test_cli_accepts_official_bucket_names(self) -> None:
        proc = _run_cli("main", "--help")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_nonportable_is_served_only_by_np_skill(self) -> None:
        self.assertEqual(len(L.OFFICIAL_BUCKETS), 9)
        self.assertNotIn("nonportable", L.OFFICIAL_BUCKETS)
        self.assertNotIn("nonportable", L.PROFILES)
        with self.assertRaises(ValueError):
            L.activate("nonportable")
        L.activate("official")
        self.assertNotIn("github_exe_installer", L.BUILDERS)
        params = L.load_recipes()["param_docs"]
        for key in ("msi_mode", "msi_args", "installer_file", "installer_args"):
            self.assertNotIn(key, params)

    def test_portable_msi_builder_never_elevates(self) -> None:
        L.activate("official")
        spec = {
            "name": "app",
            "version": "1.2.3",
            "desc": "Test app",
            "homepage": "https://example.com",
            "license": "MIT",
            "url64": "https://example.com/app.msi#/setup.msi_",
            "hash64": "a" * 64,
        }
        manifest = L.BUILDERS["github_msi"](dict(spec, msi_mode="install"))
        text = L.dumps_manifest(manifest)
        self.assertIn("Expand-MsiArchive", text)
        self.assertNotIn("RunAs", text)
        self.assertNotIn("is_admin", text)

    def test_32bit_policy_is_per_profile(self) -> None:
        L.activate("official")
        self.assertEqual(L.arch_list("32bit+64bit"), ["32bit", "64bit"])
        L.activate("main-plus")
        with self.assertRaises(L.SmError):
            L.arch_list("32bit+64bit")

    def test_official_32bit_manifest_passes_lint(self) -> None:
        L.activate("official")
        spec = {
            "name": "app",
            "version": "1.2.3",
            "desc": "Test app",
            "homepage": "https://example.com",
            "license": "MIT",
            "arch": "32bit+64bit",
            "url32": "https://example.com/app-1.2.3-32.zip",
            "url64": "https://example.com/app-1.2.3-x64.zip",
            "hash32": "2" * 64,
            "hash64": "3" * 64,
        }
        manifest = L.BUILDERS["github_portable_zip"](spec)
        block = manifest["architecture"]
        self.assertEqual(list(block), ["32bit", "64bit"])
        self.assertEqual(block["32bit"]["url"], spec["url32"])
        self.assertEqual(block["32bit"]["hash"], spec["hash32"])
        text = L.dumps_manifest(manifest)
        errors = [
            str(finding)
            for finding in L.lint_manifest_text(text, "app")
            if finding.severity == "error"
        ]
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
