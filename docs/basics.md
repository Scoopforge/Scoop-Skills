# Skill authoring basics

The short checklist that `skill-inspect` reads a `SKILL.md` against. The
deterministic audit (`scripts/verify.py`) covers structure, identity, scripts
and assets; the items below are judgements a person or an agent makes and marks
`manual` in the report.

## Package shape

A skill package is one directory whose name equals the frontmatter `name` in
`SKILL.md`:

```text
<skill-name>/
├── SKILL.md            # frontmatter + workflow, loaded into context
├── references/         # details read only when SKILL.md points at them
├── scripts/            # executable code the workflow runs
└── assets/             # data files (.jsonc, never bare .json)
```

- `description` is the trigger surface: it names what the skill does and the
  words a user would say. A folded YAML block (`description: >`) is fine when
  the trigger branch survives the fold.
- The body declares its skill type (process / tool / reference ...) in one
  sentence, then gives the workflow. Anything the skill does not cover goes
  under `## Boundaries`.
- Standard library only unless the package documents its interpreter and
  dependencies. No bare `pip install` command in prose or error strings.
- No machine-local absolute path in any file: resolve repo roots and tool paths
  at runtime. Never bake `$Scoop`, `$HOME` or a drive path into the package.

## Boundary: the three-question test

Before writing, answer three questions about the candidate skill:

1. **Can one sentence say what it does?** If the answer needs "and also", it is
   probably two skills: split it or move the second job to a sibling.
2. **Does it own real workflow or judgement?** A skill that only says "call
   tool X" is a pass-through; the tool or the caller can do that. A process
   skill adds ordering, rules, pause points and failure handling around tools.
3. **Does a plausible request stay out of scope?** Name what is not covered in
   `description` or `## Boundaries`. If every request in the domain triggers
   the skill, the boundary is too wide.

When two sibling skills share a domain, each description names the other and
each `## Boundaries` states what it hands off. Two manifest skills can both
mention "manifest"; the elevated words (`RunAs`, `is_admin`, `msiexec install`,
`nonportable`) in one description and the portable exclusions in the other keep
them distinct.

## Triggers

- Put the user's own words in `description`: nouns ("scoop manifest"), verbs
  ("version bump", "rehash"), product names ("Excavator"), and the domain nouns
  that identify the target ("bucket names").
- Avoid bare generic words ("file", "update") unless scoped ("update manifest").
- Never rely on the folder name or body headings for triggering; a router may
  read only the frontmatter.
- Read `description` alone against two requests: one that should match, one that
  should not. Record that as `manual`; no script can prove fuzzy matching.

## Writing steps

Every step is a named section that:

- starts with an imperative verb (`Resolve ...`, `Generate ...`, `Read ...`);
- says what to do (ask, run the script, preview) and what to check;
- ends with a testable completion criterion (an output path, exit code, field
  that must exist, or a refusal).

Bad: "Generate the manifest." (no input, no completed state)
Good: "Preview with `--dry-run`; write; finish with `lint --name <app>` exiting
0."

When a required value is unknown, the step says to ask the user or refuse; it
never tells the agent to invent a hash, URL or version.

## Orchestration

A process skill names its moving parts so the caller can see state:

- **Intermediate artifacts**: every file the workflow reads or writes (spec
  JSON, manifest, report) and where it lives.
- **Paths**: where outputs land (`<repo>/bucket/<app>.json`) and how the root is
  resolved (explicit flag, cwd walk, environment variable).
- **Pause points**: irreversible or network steps sit behind a preview/dry-run
  flag and an explicit apply flag (`--dry-run`, `--apply`), and the body states
  what happens when the step is declined.

If a step depends on an earlier artifact, say so explicitly.

## Length budget

- Soft limit: **5000 tokens and 500 lines** for `SKILL.md`. Long recipes, tables
  and field references belong in `references/`, loaded only when `SKILL.md`
  points at them.

- Run the fixed tool from the repository root:

  ```bash
  python tools/tokencheck.py                 # every SKILL.md in the repo
  python tools/tokencheck.py scoop-create/SKILL.md
  ```

- The tool prints one line per file (`<path>: N tokens / M lines — PASS|FAIL`)
  and a summary, fixing the counting formula so nobody re-derives the number by
  hand. It exits `1` when a file exceeds either limit without a reason.

- Over the limit, end `SKILL.md` with a `篇幅说明` note (heading or labelled
  paragraph) stating why the extra length is necessary and what was kept out of
  `references/`. With that note the tool reports PASS and exits `0`.

- Accept tool numbers only from the tool's output; do not quote an estimate in
  prose as if it were measured.

## References and data

- `SKILL.md` indexes every `references/*.md` file by backticked path; no dead
  reference and no unindexed file.
- Data in `assets/` uses `.jsonc` (strict JSON content). A bare `.json` in a
  skill package is rejected: bucket CI validates changed `.json` files as
  manifests.
- Every rule in code or docs is listed once in the rule reference with the same
  id, severity and title; drift between code and docs is a defect.

## Verification

- The package ships a self-check (`scripts/sm_selftest.py` or equivalent) with a
  real failure primitive, a `__main__` guard and printed summary; it must be
  able to fail.
- `skill-inspect`'s `verify.py` is the deterministic gate; audit read-only first
  and fix only approved findings.
- The repository consistency gate (`tools/parity_check.py`) checks counts across
  packages and the README inventory.

## Anti-patterns

- Skill name that differs from the directory name, or a trigger buried only in
  the body.
- Steps that start with nouns, give no completion criterion, or hide a pause
  point inside a one-liner.
- A `SKILL.md` over budget with no `篇幅说明`, or a hand-counted token figure.
- Duplicating a reference document's full contents inside `SKILL.md`.
- A machine path baked into a script, sample or error message.
- A sibling skill that overlaps completely instead of naming the boundary.
