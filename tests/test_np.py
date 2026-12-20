"""Regression tests for the scoop-create-np skill.

Covers the split from scoop-create: the np profile accepts the nonportable
bucket alias, ships the administrator-rights recipes with the expected
defaults, and the portable package rejects that bucket and those builders.

Every test runs in a subprocess so each package's ``sm_lib`` module is imported
fresh; nothing outside temporary directories is written.
"""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NP_SCRIPTS = ROOT / "scoop-create-np" / "scripts"


def _run_py(scripts: Path, code: str) -> subprocess.CompletedProcess[str]:
    env_code = (
        "import sys\n"
        f"sys.path.insert(0, {str(scripts)!r})\n"
        "import sm_lib as L\n"
        f"{code}\n"
    )
    return subprocess.run(
        [sys.executable, "-c", env_code],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )


class NpProfileTests(unittest.TestCase):
    def test_nonportable_alias_activates_np_profile(self) -> None:
        proc = _run_py(
            NP_SCRIPTS,
            "assert L.ACTIVE_BUCKET == 'np'\n"
            "L.activate('nonportable')\n"
            "assert L.ACTIVE_PROFILE == 'np', L.ACTIVE_PROFILE\n"
            "assert L.ACTIVE_BUCKET == 'nonportable', L.ACTIVE_BUCKET\n"
            "catalog = L.load_recipes()\n"
            "assert catalog['default_recipe'] == 'github-exe-installer'\n"
            "assert len(catalog['recipes']) == 16, len(catalog['recipes'])\n"
            "assert len(L.RULES) == 23, len(L.RULES)\n"
            "assert 'github_exe_installer' in L.BUILDERS\n"
            "assert 'github_msi' in L.BUILDERS\n"
            "assert {'url32', 'hash32'} <= set(catalog['param_docs'])\n"
            "assert L.arch_list('32bit+64bit+arm64') == ['32bit', '64bit', 'arm64']\n",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_msi_default_is_install_with_runas(self) -> None:
        proc = _run_py(
            NP_SCRIPTS,
            "L.activate('nonportable')\n"
            "spec = {'name': 'app', 'version': '1.2.3', 'desc': 'Test app',\n"
            " 'homepage': 'https://example.com', 'license': 'MIT',\n"
            " 'url64': 'https://example.com/app.msi#/setup.msi_',\n"
            " 'hash64': 'a' * 64}\n"
            "install = L.dumps_manifest(\n"
            "    L.build_manifest(dict(spec, recipe='github-msi')))\n"
            "assert 'is_admin' in install and 'RunAs' in install\n"
            "extract = L.dumps_manifest(\n"
            "    L.BUILDERS['github_msi'](dict(spec, msi_mode='extract')))\n"
            "assert 'Expand-MsiArchive' in extract and 'RunAs' not in extract\n",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_exe_installer_emits_installer_block(self) -> None:
        proc = _run_py(
            NP_SCRIPTS,
            "L.activate('np')\n"
            "spec = {'name': 'app', 'version': '1.2.3', 'desc': 'Test app',\n"
            " 'homepage': 'https://example.com', 'license': 'MIT',\n"
            " 'url64': 'https://example.com/app.exe#/setup.exe',\n"
            " 'hash64': 'a' * 64, 'arch': '64bit',\n"
            " 'installer_script': 'if (!(is_admin)) { error \"admin\" }; "
            'Start-Process -Verb RunAs "$dir\\\\setup.exe"\'}\n'
            "manifest = L.BUILDERS['github_exe_installer'](spec)\n"
            "script = manifest['installer']['script']\n"
            "assert 'RunAs' in script and 'is_admin' in script, script\n",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_help_lists_nonportable_and_np(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(NP_SCRIPTS / "scoop_manifest.py"),
                "--bucket",
                "nonportable",
                "--help",
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        no_bucket = subprocess.run(
            [sys.executable, str(NP_SCRIPTS / "scoop_manifest.py"), "lint"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        self.assertNotEqual(no_bucket.returncode, 0)
        self.assertIn("nonportable, np", no_bucket.stdout + no_bucket.stderr)

    def test_portable_skill_rejects_nonportable_bucket(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scoop-create" / "scripts" / "scoop_manifest.py"),
                "--bucket",
                "nonportable",
                "lint",
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("nonportable", proc.stderr)


if __name__ == "__main__":
    unittest.main()
