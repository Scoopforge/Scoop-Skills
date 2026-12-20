#!/usr/bin/env python3
"""Check SKILL.md length budgets with a fixed token formula.

A skill's SKILL.md is kept short so it loads into context cheaply. The soft
budget is 5000 tokens and 500 lines. Above either limit the ending must carry a
`篇幅说明` note explaining why the extra length is necessary.

Token formula (deterministic, no model tokenizer):

- each CJK character counts as one token;
- each run of ASCII letters, digits and underscores counts as one token;
- each other non-whitespace character counts as one token.

Usage:

    python tools/tokencheck.py                 # every SKILL.md in the repo
    python tools/tokencheck.py PATH [PATH...]  # files or directories

Exit codes: 0 within budget (or an over-budget file carries a `篇幅说明` note),
1 over budget without the note, 2 usage or IO error.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TOKEN_LIMIT = 5000
LINE_LIMIT = 500
NOTE_MARKER = "篇幅说明"
NOTE_TAIL_LINES = 15
SKIP_DIRS = frozenset({".git", ".workbuddy", "__pycache__", "node_modules"})
CJK = r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]"
TOKEN_RE = re.compile(rf"{CJK}|[A-Za-z0-9_]+|[^\s]")
WORD_RE = re.compile(r"\w")


def count_tokens(text: str) -> int:
    """Count tokens with the formula documented in the module docstring."""
    return len(TOKEN_RE.findall(text))


def count_lines(text: str) -> int:
    """Count lines the same way wc -l does (a trailing newline adds no line)."""
    return len(text.splitlines())


def has_length_note(text: str) -> bool:
    """Return True when the ending carries a non-empty 篇幅说明 note."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    tail = "\n".join(lines[-NOTE_TAIL_LINES:])
    pos = tail.find(NOTE_MARKER)
    if pos < 0:
        return False
    rest = tail[pos + len(NOTE_MARKER) :]
    return bool(WORD_RE.search(rest))


def find_skill_files(root: Path) -> list[Path]:
    """Find SKILL.md files under root, skipping tool and cache directories."""
    found: list[Path] = []
    for path in root.rglob("SKILL.md"):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.is_file():
            found.append(path)
    return sorted(found)


def collect_paths(args: list[str]) -> tuple[list[Path], list[str]]:
    """Resolve CLI paths into SKILL.md files plus error messages."""
    errors: list[str] = []
    files: list[Path] = []
    if not args:
        root = Path(__file__).resolve().parent.parent
        return find_skill_files(root), errors
    for raw in args:
        path = Path(raw)
        if not path.exists():
            errors.append(f"{raw}: no such file or directory")
        elif path.is_dir():
            files.extend(find_skill_files(path))
        elif path.is_file():
            files.append(path)
        else:
            errors.append(f"{raw}: not a regular file or directory")
    return sorted(set(files)), errors


def display(path: Path) -> str:
    """Show a path relative to the cwd when possible."""
    try:
        return str(path.resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        return str(path)


def check_file(path: Path) -> tuple[int, int, bool, bool]:
    """Return (tokens, lines, over_budget, passes)."""
    text = path.read_text(encoding="utf-8")
    tokens = count_tokens(text)
    lines = count_lines(text)
    over = tokens > TOKEN_LIMIT or lines > LINE_LIMIT
    if not over:
        return tokens, lines, False, True
    return tokens, lines, True, has_length_note(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check SKILL.md token and line budgets."
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="SKILL.md files or directories; defaults to every SKILL.md in the repo",
    )
    parsed = parser.parse_args(argv)
    files, errors = collect_paths(parsed.paths)
    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 2
    if not files:
        print("tokencheck: no SKILL.md found in scope", file=sys.stderr)
        return 2

    failures = 0
    for path in files:
        try:
            tokens, lines, over, passes = check_file(path)
        except (OSError, UnicodeError) as exc:
            print(f"{display(path)}: cannot read: {exc}", file=sys.stderr)
            return 2
        verdict = "PASS"
        detail = ""
        if over and passes:
            detail = " (篇幅说明 present)"
        elif over:
            verdict = "FAIL"
            detail = " (over budget and the ending has no 篇幅说明)"
            failures += 1
        print(f"{display(path)}: {tokens} tokens / {lines} lines — {verdict}{detail}")

    print(f"tokencheck: {len(files)} file(s), {failures} over budget")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
