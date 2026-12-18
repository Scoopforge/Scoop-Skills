"""Loader for runtime fragments stored as a single raw string in a .py file.

A profile fragment is Python source that is compiled and exec'd into a host
namespace at runtime. It is stored in a ``.py`` file as one ``r'''...'''``
string so the file is a valid Python module, then unwrapped here before
compile(). Keeping the payload as a string means ruff/ty see a string literal
rather than executable code, so syntax is still verified explicitly by
``sm_selftest.check_fragment_syntax``.
"""

from __future__ import annotations

import ast
from pathlib import Path


def fragment_source(path: Path) -> str:
    """Return the inner Python source of a wrapped fragment file.

    Accepts a module whose only statement is a string expression (the
    ``r'''...'''`` literal). Raises ValueError with the path when the shape is
    wrong, so a malformed wrapper fails loudly instead of silently injecting
    the wrapper text as code.
    """
    text = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(text, filename=str(path))
    except SyntaxError as exc:
        raise ValueError(
            f"{path}: fragment wrapper is not valid Python: {exc}"
        ) from exc
    if len(tree.body) != 1 or not (
        isinstance(tree.body[0], ast.Expr)
        and isinstance(tree.body[0].value, ast.Constant)
        and isinstance(tree.body[0].value.value, str)
    ):
        raise ValueError(f"{path}: expected a single r'''...''' string literal")
    return tree.body[0].value.value
