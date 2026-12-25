# The no-comments rule: the port that no comment can switch off

This fix is not a plan entry. On `main`, a link kept any comment before the rule asked whether it was a directive. So `/* eslint-disable -- <link> */` and `// @TS-NOCHECK <link>` passed lint while the main ESLint pass and `tsc` honoured them. The fix ports the finished rule from [contact-sheet](https://github.com/KaneNguyen03/contact-sheet/pull/8) and [countersign-desk](https://github.com/KaneNguyen03/countersign-desk/pull/1) into `tools/no-comments.ts`, brings `tools/no_comments.py` to the same behaviour for Python's pragmas, and adds a check that every tracked source file is read.

Environment: Node 26.13.1, npm 11.20.0, uv 0.14.0, `npm ci` and `uv sync --locked` from the committed locks, `main` at `efbdd7d`. Every command ran under `nice -n 10`, one at a time.

## The routes on `main` and on this branch

Each row was planted in the working tree, then the whole `npm run lint`, `npm run typecheck` and, for the tracked-file rows, `npm test` ran (Python stages included). Then the row was reverted and `git status` was checked clean. The files in B3, B4 and Q8 were staged with `git add -f` and never committed. Cells are exit codes; a dash means not run.

| Row | Planted                                                                                                      | `main`: lint / types / test | This branch: lint / types / test |
| --- | ------------------------------------------------------------------------------------------------------------ | --------------------------- | -------------------------------- |
| B1  | `worker/probe.ts`: `/* eslint-disable -- <eslint link> */` above an export typed `any`                       | 0 / 0 / -                   | 1 / 0 / -                        |
| B2  | `worker/probe.ts`: `// @TS-NOCHECK <ts link>` above a type error                                             | 0 / 0 / -                   | 1 / 0 / -                        |
| B3  | `worker/node_modules/hidden.ts` with `// @ts-nocheck` above a type error, re-exported from `worker/index.ts` | 0 / 0 / 0                   | 0 / 0 / 1                        |
| B4  | `site/dist/notes.ts` holding narration, imported by nothing                                                  | 0 / 0 / 0                   | 0 / 0 / 1                        |
| Q2b | `probe.py`: `# ruff: noqa: F401  # <ruff link>`, then an unused import                                       | 0 / 0 / -                   | 1 / 0 / -                        |
| Q4b | `probe.py`: `import os  # noqa: F401 <ruff link>`, with no reason                                            | 0 / 0 / -                   | 1 / 0 / -                        |
| Q6  | `probe.py`: `value = 1  # pragma: no cover  # <link>`                                                        | 0 / - / -                   | 1 / - / -                        |
| Q8  | `python/eval/src/bantam_eval/dist/hidden.py` with an unused import                                           | 0 / 0 / 0                   | 0 / 0 / 1                        |
| Q7  | `probe.py`: a type error with `# type: ignore[assignment]  # <link>`, the allowed form                       | 0 / 0 / -                   | 0 / 0 / -                        |

`probe.py` is `python/eval/src/bantam_eval/probe.py`, which mypy reads.

- B1 and B2 fail on this branch in the no-comments pass: `1:1 error Remove this comment … local/no-comments`. `npm run typecheck` alone still passes B2, because `tsc` honours the pragma.
- B3 fails both coverage tests in `tools/no-comments.test.ts`. B4 fails the git one: `× finds no tracked source file under a path ESLint ignores, except the generated Worker types`.
- Q2b, Q4b and Q6 fail in `tools/no_comments.py`: `probe.py:1:1: Remove this comment …`. Q2b exempted every F401 in the file. Q4b suppressed with no reason. Q6 has no effect today, because no coverage tool is installed.
- Q8: `ruff` skips the gitignored `dist/` folder, so the unused import passed `ruff check`. On this branch `test_ruff_reads_every_tracked_python_file` fails with `assert ['python/eval...st/hidden.py'] == []`.
- Q7 is the exact form the keep list allows, and it still hides that one type error. A reviewer judges its reason.

Already refused on `main`, and still refused here (lint 1):

- Q1: `# mypy: ignore-errors  # <link>`. mypy rejects the trailing text, so types is 1 on both.
- Q2: `# ruff: noqa  # <link>` (PGH004).
- Q3: `# type: ignore  # <link>` (PGH003).
- Q4: `# NOQA <link>` (PGH004).
- Q5: `# fmt: off  # <link>`. `ruff format --check` does not honour it with trailing text.

## Tests

The ported TypeScript tests, against the old rule and the old `kept-comments.json`:

```text
Tests  40 failed | 108 passed (148)
```

With the port: `Tests 148 passed (148)`. Of the 42 old TypeScript tests, 41 are kept at the end of the file. One was dropped: "accepts a triple-slash reference". A leading `/// <reference types="vite/client" />` is now refused, as in the ported rule; "refuses a leading reference directive" covers it. Run alone against the new rule, the old file gave `1 failed | 41 passed (42)`, and the failure was that case.

The new Python tests, against the old `no_comments.py`:

```text
16 failed, 57 passed
```

The 16 are the 15 pragmas, licences and links in `rejected_even_with_a_link`, and `copyright with a range of years`. The 49 old Python tests pass unchanged on the new checker. With the change, 73 pass.

The git-based tests, checked by mutation:

| Mutation                            | `tools/no-comments.test.ts`                       | `tools/test_no_comments.py`                                     |
| ----------------------------------- | ------------------------------------------------- | --------------------------------------------------------------- |
| `GIT_DIR=/nonexistent-git-dir`      | fails: `fatal: not a git repository`              | fails: `CalledProcessError … returned non-zero exit status 128` |
| `GIT_INDEX_FILE=/nonexistent-index` | fails: `expected [] to include 'worker/index.ts'` | fails: `assert 'tools/no_comments.py' in set()`                 |

## Files the stricter rules refuse

None. With the new rules in place and before any other change, `npm run lint` exited 0 over every TypeScript, JavaScript, Python, HTML and CSS file. No existing file was rewritten.

## Review round: a pragma written as the reason

The [review of `4f6cc67`](https://github.com/KaneNguyen03/bantam-sql/pull/3#pullrequestreview-6510584020) found that `tools/no_comments.py` took any text as the reason of an allowed pragma, and that Ruff or mypy obeyed a second pragma written there (S1). The fix (`4ad60d0`) makes the reason plain prose. It holds no `#`, no colon right after a word character, no pragma name, and none of `noqa`, `nosec`, `pragma` or `pyre-`, in any letter case. This is the same design as the fix of the same fault in fair-copy.

Each row was planted in `python/eval/src/bantam_eval/probe.py`. The whole `npm run lint`, `npm run typecheck` and `npm test` ran, then the row was reverted and `git status` checked clean. `<90 x>` is a string of 90 `x`, so the line is longer than 88.

| Row | Planted                                                           | `4f6cc67`: lint / types / test | `4ad60d0`: lint / types / test |
| --- | ----------------------------------------------------------------- | ------------------------------ | ------------------------------ |
| R4  | `x = 1;y = 2  # noqa: E702  # fmt: skip`                          | 0 / 0 / 0                      | 1 / 0 / 0                      |
| M1c | `value: int = "<90 x>"  # noqa: E501  # type: ignore[assignment]` | 0 / 0 / 0                      | 1 / 0 / 0                      |
| R4b | `value: int = ( "a" )  # type: ignore[assignment]  # fmt: skip`   | 0 / 0 / 0                      | 1 / 0 / 0                      |
| R7b | `value: int = "<90 x>"  # type: ignore[assignment]  # noqa: E501` | 0 / 0 / 0                      | 1 / 0 / 0                      |
| M1b | `value: int = "<90 x>"  # noqa: E501  # type: ignore`             | 1 / 0 / 0 (Ruff PGH003)        | 1 / 0 / 0                      |

- On `4ad60d0`, R4 to R7b fail in the twin: `probe.py:1:…: Remove this comment …`. M1b still stops at Ruff's PGH003, which runs before the twin.
- Controls on `4f6cc67`: each second pragma has an effect.
  - With an honest reason instead of `# fmt: skip`, R4 and R4b fail `ruff format --check` (`File would be reformatted`).
  - Without the second `type: ignore`, M1c fails mypy with `[assignment]`.
  - Without the second `noqa`, R7b fails Ruff with `E501 Line too long (105 > 88)`.

The new Python cases, against the `4f6cc67` checker (`35 failed, 78 passed`):

- every row of the review, plus the second directives it found ignored (`isort: skip_file`, `isort: off`, a blanket `noqa`, `noqa: E401`, `ruff: noqa`, `fmt: off`, `mypy: ignore-errors`);
- five glued or colon forms: `reexported_isort: skip_file`, `2isort:skip_file`, `stub_type:ignore[assignment]`, `reformat_fmt:off` and `reexported;NOQA`;
- the eight new pragma names (N2): `ty:`, `pyrefly:`, `basedpyright:`, `pyright:` in upper case, `pylint:`, `yapf:`, `mytool : ignore` and a glued `stub_pyright:`, each with an allowed link;
- seven broken keep lists (N1);
- three files the checker cannot read (N3): a UTF-8 BOM, latin-1 and a syntax error.

Five honest reasons pass on both: `re-exported for the test`, `the vendor stub omits it`, `SQLite gives 0 or 1, no bool`, `the URL in this string cannot wrap` and `kept for the public API (issue 12)`. With the fix, 113 pass.

The new TypeScript cases for N1 fail on `4f6cc67` with `TypeError: readKeptComments is not a function` (`8 failed`) and pass with the fix. Through the real tools, with `rfcLink` set to `""`:

- the no-comments pass exits 2 with `Error: tools/kept-comments.json: "rfcLink" must be a non-empty pattern`;
- the twin exits 1 with the same message as a `ValueError`.

N3 through the real twin: an untracked `bom.py` with a UTF-8 BOM gives `bom.py:1:1: Cannot check this file: save it as UTF-8 without a byte order mark, with valid syntax. invalid non-printable character U+FEFF (bom.py, line 1)`, exit 1, while `ruff check` passes it.

N4 (a `//` line in CSS) and N5 (an `<!--` inside an HTML attribute) are left as they are; `AGENTS.md` names them.

## Gates on this branch

At `4ad60d0`:

| Command             | Exit | Result                                                                                                                |
| ------------------- | ---- | --------------------------------------------------------------------------------------------------------------------- |
| `npm run lint`      | 0    | ESLint, the no-comments pass, Prettier, `ruff check`, `ruff format --check` and `tools/no_comments.py`                |
| `npm run typecheck` | 0    | `wrangler types --check`, `tsc -b`, mypy: `Success: no issues found in 3 source files`                                |
| `npm test`          | 0    | Vitest `Tests 158 passed (158)` (150 at `4f6cc67`, 44 on `main`), pytest `113 passed` (73 at `4f6cc67`, 49 on `main`) |
| `npm run build`     | 0    |                                                                                                                       |

## Limits

- `uv` on this machine is 0.13.13, and the repository requires 0.14. Every command ran with an existing uv 0.14.0 binary first on `PATH`, and nothing was upgraded.
- `npm run typecheck` alone still honours `@ts-nocheck` and `# type: ignore`. B3, B4 and Q8 are caught by `test`, not by `lint`.
- The git-based tests read the index, staged or committed. A local untracked file under an ignored path passes every local gate until it is added.
- The plants were never pushed, so their behaviour in CI is inferred from the tests reading git's index.
