from collections import OrderedDict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import cast

    from sm_core import (
        _b_api_jsonpath,
        _b_github_asset_jsonpath,
        _b_github_exe_installer,
        _b_github_git_clone,
        _b_github_innosetup,
        _b_github_msi,
        _b_github_nsis_7z,
        _b_github_portable_zip,
        _b_github_single_exe,
        _b_github_source_archive,
        _b_non_github_single,
        _b_portable_multifile,
        _b_powershell_gallery,
        _b_redirect_arch,
        _b_webpage_regex,
        _rule_E001,
        _rule_E002,
        _rule_E003,
        _rule_E004,
        _rule_E005,
        _rule_E006,
        _rule_E007,
        _rule_E008,
        _rule_E009,
        _rule_E010,
        _rule_E011,
        _rule_W101,
        _rule_W102,
        _rule_W103,
        _rule_W104,
        _rule_W105,
        _rule_W106,
        _rule_W107,
        _rule_W108,
        _rule_W109,
        _rule_W110,
        _rule_W111,
    )

    # Defined in profiles/main-plus.py, exec'd into this namespace before rebind;
    # cast gives static analysis a binding without a runtime import.
    _b_github_cli_archive = cast("Callable[[dict], OrderedDict]", None)
    _b_toolchain_env = cast("Callable[[dict], OrderedDict]", None)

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

LINT_RULES = OrderedDict(
    [
        ("E002", _rule_E002),
        ("W109", _rule_W109),
        ("E001", _rule_E001),
        ("E003", _rule_E003),
        ("E004", _rule_E004),
        ("W101", _rule_W101),
        ("W106", _rule_W106),
        ("W107", _rule_W107),
        ("E007", _rule_E007),
        ("E008", _rule_E008),
        ("E005", _rule_E005),
        ("W111", _rule_W111),
        ("E006", _rule_E006),
        ("W103", _rule_W103),
        ("E011", _rule_E011),
        ("W110", _rule_W110),
        ("E009", _rule_E009),
        ("E010", _rule_E010),
        ("W102", _rule_W102),
        ("W104", _rule_W104),
        ("W108", _rule_W108),
        ("W105", _rule_W105),
    ]
)
