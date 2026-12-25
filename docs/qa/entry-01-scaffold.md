# Entry 1: scaffold and CI

Plan entry 1: the Python and TypeScript workspaces, the no-comments check in both languages, CI with the jobs `lint`, `types` and `test`, and the documents. Run on 25 December 2026 on Linux (arm64) with Node 26.13.1, npm 11.20.0, uv 0.14.0 and Python 3.12.16. Output is trimmed to the decisive lines; the local checkout path is shown as `.` and the scratch folder as `<scratch>`. Wrangler's banner advertising its `cf` CLI is cut.

## 1. The three gates pass in both languages

| Command             | Runs                                                                                                                                 | Result |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ------ |
| `npm run lint`      | ESLint with `local/no-comments`, Prettier, `ruff check`, `ruff format --check`, `tools/no_comments.py`                               | pass   |
| `npm run typecheck` | `wrangler types --check`, `tsc -b`, `mypy` (strict)                                                                                  | pass   |
| `npm test`          | Vitest (15 tests: the Worker and the ESLint rule), pytest (30 tests: the Python check); 44 and 49 after the review round (section 6) | pass   |
| `npm run build`     | Vite builds the placeholder site into `site/dist/`                                                                                   | pass   |

CI runs the same three commands as the jobs `lint`, `types` and `test`. The run on the pull request head is linked in the pull request's "logs" comment.

## 2. Each gate fails once on a planted fault

Each fault was planted in a new file, the gate was run, and the file was then deleted. Each gate exits non-zero: `npm run` reported 1 here, and `tsc -b` run on its own exits 2 for a type error.

### Lint error in TypeScript

Planted: `worker/planted.ts: export const value: any = 1;`

```text
$ npm run lint
./worker/planted.ts
  1:21  error  Unexpected any. Specify a different type  @typescript-eslint/no-explicit-any
✖ 1 problem (1 error, 0 warnings)
exit code: 1
```

### Lint error in Python

Planted: `python/eval/src/bantam_eval/planted.py: import os`

```text
$ npm run lint
Checking formatting...
All matched files use Prettier code style!
F401 [*] `os` imported but unused
 --> python/eval/src/bantam_eval/planted.py:1:8
  |
1 | import os
  |        ^^
help: Remove unused import: `os`
  |
  - import os
  |
Found 1 error.
[*] 1 fixable with `--fix`.
exit code: 1
```

### Type error in TypeScript

Planted: `worker/planted.ts: export const count: number = "one";`

```text
$ npm run typecheck
✨ Types at worker-configuration.d.ts are up to date.
worker/planted.ts(1,14): error TS2322: Type 'string' is not assignable to type 'number'.
exit code: 1
```

### Type error in Python

Planted: `python/eval/src/bantam_eval/planted.py: count: int = "one"`

```text
$ npm run typecheck
✨ Types at worker-configuration.d.ts are up to date.
python/eval/src/bantam_eval/planted.py:1: error: Incompatible types in assignment (expression has type "str", variable has type "int")  [assignment]
Found 1 error in 1 file (checked 4 source files)
exit code: 1
```

### Failing test in TypeScript

Planted: `worker/planted.test.ts: it("fails on purpose", () => { expect(1 + 1).toBe(3); });`

```text
$ npm run test
 ❯ worker/planted.test.ts:4:17
      2|
      3| it("fails on purpose", () => {
      4|   expect(1 + 1).toBe(3);
       |                 ^
      5| });
      6|
⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯⎯[1/1]⎯
 Test Files  1 failed | 2 passed (3)
      Tests  1 failed | 15 passed (16)
   Start at  13:44:00
   Duration  3.11s (tests 75%, import 22%, transform 3%, worker 1%)
    Isolate  3 workers spawned · ~252ms startup each (spawn + environment, per file)
             at least ~505ms faster with isolate: false — reuses workers across files instead of one per file
exit code: 1
```

### Failing test in Python

Planted: `tools/test_planted.py: def test_fails_on_purpose() -> None: assert 1 + 1 == 3`

```text
$ npm run test
tools/test_planted.py F                                                  [100%]
=================================== FAILURES ===================================
____________________________ test_fails_on_purpose _____________________________
    def test_fails_on_purpose() -> None:
>       assert 1 + 1 == 3
E       assert (1 + 1) == 3
tools/test_planted.py:2: AssertionError
=========================== short test summary info ============================
FAILED tools/test_planted.py::test_fails_on_purpose - assert (1 + 1) == 3
========================= 1 failed, 30 passed in 0.10s =========================
exit code: 1
```

### Planted comment in TypeScript

Planted: `worker/planted.ts: export const total = 1; // add one`

```text
$ npm run lint
./worker/planted.ts
  1:25  error  Remove this comment and let names, types and structure say it. AGENTS.md lists the comments that may stay  local/no-comments
✖ 1 problem (1 error, 0 warnings)
exit code: 1
```

### Planted comment in Python

Planted: `python/eval/src/bantam_eval/planted.py: total = 1  # add one`

```text
$ npm run lint
Checking formatting...
All matched files use Prettier code style!
All checks passed!
6 files already formatted
python/eval/src/bantam_eval/planted.py:1:12: Remove this comment and let names, types and structure say it. AGENTS.md lists the comments that may stay.
exit code: 1
```

## 3. A fresh clone reproduces a green check

The branch was cloned into a new folder from `mktemp -d`, the documented commands were run in order, and the folder was then removed by its exact path. `git status` was clean afterwards, so the check writes no tracked file.

```text
$ npm ci --no-fund --no-audit
added 168 packages in 8s
exit code: 0
$ uv sync
 + pygments==2.21.1
 + pytest==9.2.0
 + ruff==0.17.8
 + typing-extensions==4.16.0
exit code: 0
$ npm run lint
Checking formatting...
All matched files use Prettier code style!
All checks passed!
8 files already formatted
exit code: 0
$ npm run typecheck
> WRANGLER_SEND_METRICS=false wrangler types --check && tsc -b && uv run mypy
 ⛅️ wrangler 4.177.0
✨ Types at worker-configuration.d.ts are up to date.
Success: no issues found in 3 source files
exit code: 0
$ npm test
testpaths: python, tools
collected 30 items
tools/test_no_comments.py ..............................                 [100%]
============================== 30 passed in 0.05s ==============================
exit code: 0
```

## 4. What the no-comments check keeps and rejects

[AGENTS.md](../../AGENTS.md) rule 2 states the checked file types, the keep list and the check's boundary. The tests in `tools/no-comments.test.ts` and `tools/test_no_comments.py` pin each kept and each rejected form. The Python suppression form (`# noqa: F401  # reason`, `# type: ignore[assignment]  # reason`) was checked against ruff 0.17.8 and mypy 2.5.0: both honour it. mypy rejects `# type: ignore[assignment] -- reason` as an invalid comment, so the Python form differs from ESLint's `-- reason`.

## 5. Not verified

- Python on Windows: the workspace resolves for Python 3.12 on every platform, but no check ran on Windows. Entry 2 runs there first.
- The Worker was tested by calling its handler from Vitest in Node, not in workerd, and nothing was deployed.
- What the check cannot judge, by design (AGENTS.md rule 2): whether a comment with a kept link really states a vendor, platform or protocol rule; comments in JSON with comments, YAML, TOML and shell files; `<script>` and `<style>` inside HTML; a string assigned to a throwaway name (`_ = """…"""`).
- The main ESLint pass alone cannot refuse a bare `/* eslint-disable */` that suppresses a real error, because core ESLint has no option for it and a plugin would be a new package. It refuses one that suppresses nothing (unused directive), and the no-inline-config pass refuses every bare form, so `npm run lint` fails on both.

## 6. Review round 1: the no-comments check

The independent review of `91633ed` failed the no-comments check on one Blocker and three Should-fix items. Each item has its own commit, and its new tests were run on the code before that commit.

| Item | Commit    | Change                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| ---- | --------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| B1   | `aed0953` | `local/no-comments` runs in a second ESLint pass, `eslint.no-comments.config.js`, with `noInlineConfig`, wired into `npm run lint`. A suppression naming `local/no-comments` is refused. The main pass reports unused disable directives and unused inline config as errors, and no longer runs the rule.                                                                                                                                                                                                |
| S1   | `c129bb0` | One keep list, `tools/kept-comments.json`, read by both checkers: licence patterns kept only in the leading comment block, and link prefixes matched only as whole URL tokens with a page after the prefix (documentation hosts, this repository's issues and pull requests, the RFC hosts). `eslint-enable` and `/// <reference … />` match only their directive syntax. A doc comment counts only directly on an exported declaration (a public top-level definition in Python), never in a test file. |
| S2   | `218544a` | f-string and bytes statements are refused. `_ = """…"""` is left alone and named as a limit.                                                                                                                                                                                                                                                                                                                                                                                                             |
| S3   | `c6643f8` | `.pyi` files are collected; `.jsx` is linted in both ESLint passes (`.tsx` already was); HTML `<!-- -->` and CSS `/* */` comments are checked; `.ipynb` files are refused.                                                                                                                                                                                                                                                                                                                               |
| Docs | `b037cf4` | AGENTS.md rule 2 states the checked file types, the excluded generated file and why, the files left to review, and the boundary sentence.                                                                                                                                                                                                                                                                                                                                                                |

### New tests failing first

**B1** (Vitest, before `aed0953`): `Tests  19 failed | 2 passed (21)`. The no-inline-config pass did not exist (`ENOENT: ... eslint.no-comments.config.js`), so every test using it failed, and the main pass let a bare `/* eslint-disable */` pass. The two tests that already passed (an unused `eslint-disable-next-line`, and an unused disable of `local/no-comments`) guard behaviour the old config already had. After: `Tests  21 passed (21)`.

New B1 tests failing on the old code:

```text
× reports the directive and the narration under a bare eslint-disable
× reports the directive and the narration under an eslint-disable of the rule without a reason
× reports the directive and the narration under an eslint-disable of the rule with a reason
× reports the directive and the narration under an inline config turning the rule off
× reports the directive and the narration under an eslint-disable-next-line above a narration line
× fails the main pass on a bare eslint-disable that suppresses nothing
```

**S1** (before `c129bb0`): Vitest `Tests  13 failed | 26 passed (39)`; pytest `7 failed, 31 passed in 0.54s`. After: `Tests  39 passed (39)` and `38 passed`.

New S1 tests failing on the old code:

```text
× rejects a documentation host without a page
× rejects a listed host inside an unlisted URL
× rejects a listed host not at a token start
× rejects a another repository's issue
× rejects a licence after code
× rejects a Copyright as a word
× rejects a eslint-enable with narration
× rejects a eslint-enable with a description and no rule
× rejects a triple-slash narration
× rejects a triple-slash reference after code
× rejects a doc comment before export {}
× rejects a doc comment before a re-export
× rejects a doc comment on an export in a test file
FAILED test_rejects[public method docstring]
FAILED test_rejects[documentation host without a page]
FAILED test_rejects[listed host inside an unlisted URL]
FAILED test_rejects[listed host not at a token start]
FAILED test_rejects[another repository's issue]
FAILED test_rejects[licence after code]
FAILED test_rejects[Copyright as a word]
```

**S2** (before `218544a`): pytest `3 failed, 38 passed in 0.82s`. After: `41 passed`.

New S2 tests failing on the old code:

```text
FAILED test_rejects[f-string used as a comment]
FAILED test_rejects[bytes used as a comment]
FAILED test_rejects[f-string in a function body]
```

**S3** (before `c6643f8`): Vitest `Tests  2 failed | 40 passed (42)`; pytest `8 failed, 41 passed in 0.46s`. After: `Tests  42 passed (42)` and `49 passed`. The `.tsx` case passed before: `.tsx` was already linted.

New S3 tests failing on the old code:

```text
× rejects a comment in site/src/planted.jsx
× rejects a comment in site/src/planted.jsx
FAILED test_rejects_markup_comments[page.html]
FAILED test_rejects_markup_comments[style.css]
FAILED test_rejects_markup_comments[late-licence.css]
FAILED test_accepts_markup_comments[page.html]
FAILED test_accepts_markup_comments[style.css]
FAILED test_accepts_markup_comments[linked.css]
FAILED test_accepts_markup_comments[string.css]
FAILED test_checks_stubs_markup_and_refuses_notebooks_in_the_repository
```

### The review's reproductions, before and after

Each reproduction was planted alone, `npm run lint` was run, and the file was deleted. "Before" is `91633ed`; "after" is `b037cf4`. The four configuration-file rows and `_ = """…"""` pass by design, as AGENTS.md rule 2 states. The two "allowed host after narration" rows fail because the link names no page; narration followed by a link to a real page on a listed host still passes, which is the boundary AGENTS.md rule 2 states.

| Item | Reproduction                                    | File                                | Exit before | Exit after | Decisive line after                                                                                            |
| ---- | ----------------------------------------------- | ----------------------------------- | ----------- | ---------- | -------------------------------------------------------------------------------------------------------------- |
| B1   | bare eslint-disable                             | `worker/x.ts`                       | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| B1   | eslint-disable local/no-comments, no reason     | `worker/x.ts`                       | 0           | 1          | `1:1 error Unused eslint-disable directive (no problems were reported from 'local/no-comments')`               |
| B1   | eslint local/no-comments: off                   | `worker/x.ts`                       | 0           | 1          | `1:1 error Unused inline config ('local/no-comments' is not enabled so can't be turned off)`                   |
| B1   | eslint-disable local/no-comments with a reason  | `worker/x.ts`                       | 0           | 1          | `1:1 error Unused eslint-disable directive (no problems were reported from 'local/no-comments')`               |
| B1   | eslint-disable-next-line above a narration line | `worker/x.ts`                       | 0           | 1          | `1:1 error Unused eslint-disable directive (no problems were reported from 'local/no-comments')`               |
| S1   | TS: allowed host after narration                | `worker/x.ts`                       | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S1   | TS: allowed host inside an unlisted URL         | `worker/x.ts`                       | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S1   | TS: another repository's issue                  | `worker/x.ts`                       | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S1   | TS: Copyright after code                        | `worker/x.ts`                       | 0           | 1          | `2:1 error Remove this comment … local/no-comments`                                                            |
| S1   | TS: eslint-enable narration                     | `worker/x.ts`                       | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S1   | TS: eslint-enable -- narration                  | `worker/x.ts`                       | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S1   | TS: triple-slash narration                      | `worker/x.ts`                       | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S1   | TS: doc comment before export {}                | `worker/x.ts`                       | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S1   | TS: doc comment in a test file                  | `worker/x.test.ts`                  | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S1   | Python: allowed host after narration            | `python/eval/src/bantam_eval/x.py`  | 0           | 1          | `python/eval/src/bantam_eval/x.py:1:1: Remove this comment ….`                                                 |
| S1   | Python: allowed host inside an unlisted URL     | `python/eval/src/bantam_eval/x.py`  | 0           | 1          | `python/eval/src/bantam_eval/x.py:1:1: Remove this comment ….`                                                 |
| S1   | Python: another repository's issue              | `python/eval/src/bantam_eval/x.py`  | 0           | 1          | `python/eval/src/bantam_eval/x.py:1:1: Remove this comment ….`                                                 |
| S1   | Python: Copyright after code                    | `python/eval/src/bantam_eval/x.py`  | 0           | 1          | `python/eval/src/bantam_eval/x.py:2:1: Remove this comment ….`                                                 |
| S2   | f-string statement                              | `python/eval/src/bantam_eval/x.py`  | 0           | 1          | `python/eval/src/bantam_eval/x.py:2:1: Remove this comment ….`                                                 |
| S2   | _ = string (named limit)                        | `python/eval/src/bantam_eval/x.py`  | 0           | 0          | `(none: passes, as stated)`                                                                                    |
| S3   | .pyi stub                                       | `python/eval/src/bantam_eval/x.pyi` | 0           | 1          | `python/eval/src/bantam_eval/x.pyi:1:1: Remove this comment ….`                                                |
| S3   | .ipynb notebook                                 | `notebook.ipynb`                    | 0           | 1          | `notebook.ipynb:1:1: Notebooks are refused in this repository. AGENTS.md rule 2 lists the checked file types.` |
| S3   | .jsx file                                       | `site/src/x.jsx`                    | 0           | 1          | `1:1 error Remove this comment … local/no-comments`                                                            |
| S3   | .tsx file                                       | `site/src/x.tsx`                    | 1           | 1          | `1:25 error Remove this comment … local/no-comments`                                                           |
| S3   | HTML comment                                    | `site/x.html`                       | 0           | 1          | `site/x.html:2:1: Remove this comment ….`                                                                      |
| S3   | CSS comment                                     | `site/src/x.css`                    | 0           | 1          | `site/src/x.css:1:1: Remove this comment ….`                                                                   |
| S3   | jsonc comment (allowed, judged in review)       | `x.jsonc`                           | 0           | 0          | `(none: passes, as stated)`                                                                                    |
| S3   | YAML comment (allowed, judged in review)        | `x.yml`                             | 0           | 0          | `(none: passes, as stated)`                                                                                    |
| S3   | TOML comment (allowed, judged in review)        | `x.toml`                            | 0           | 0          | `(none: passes, as stated)`                                                                                    |
| S3   | shell comment (allowed, judged in review)       | `x.sh`                              | 0           | 0          | `(none: passes, as stated)`                                                                                    |

Four B1 forms now stop in the main pass, as an unused directive or inline config, before the second pass runs. The second pass refuses all five on its own:

```text
$ npx eslint --quiet --config eslint.no-comments.config.js worker/x.ts   # /* eslint-disable */
 1:1 error local/no-comments
 2:1 error local/no-comments
 3:26 error local/no-comments
exit 1
$ npx eslint --quiet --config eslint.no-comments.config.js worker/x.ts   # /* eslint-disable local/no-comments */
 1:1 error local/no-comments
 2:1 error local/no-comments
exit 1
$ npx eslint --quiet --config eslint.no-comments.config.js worker/x.ts   # /* eslint local/no-comments: "off" */
 1:1 error local/no-comments
 2:1 error local/no-comments
exit 1
$ npx eslint --quiet --config eslint.no-comments.config.js worker/x.ts   # /* eslint-disable local/no-comments -- r */
 1:1 error local/no-comments
 2:1 error local/no-comments
exit 1
$ npx eslint --quiet --config eslint.no-comments.config.js worker/x.ts   # // eslint-disable-next-line local/no-comments -- r
 1:1 error local/no-comments
 2:21 error local/no-comments
exit 1
```

### Gates and a fresh clone after the round

`npm run lint`, `npm run typecheck`, `npm test` and `npm run build` pass at `b037cf4`. A fresh clone into a new folder from `mktemp -d`, removed afterwards by its exact path, reaches green by the documented commands:

```text
b037cf4
$ npm ci --no-fund --no-audit
added 168 packages in 11s
exit code: 0
$ uv sync
 + pygments==2.21.1
 + pytest==9.2.0
 + ruff==0.17.8
 + typing-extensions==4.16.0
exit code: 0
$ npm run lint
Checking formatting...
All matched files use Prettier code style!
All checks passed!
9 files already formatted
exit code: 0
$ npm run typecheck
> WRANGLER_SEND_METRICS=false wrangler types --check && tsc -b && uv run mypy
 ⛅️ wrangler 4.177.0
✨ Types at worker-configuration.d.ts are up to date.
Success: no issues found in 3 source files
exit code: 0
$ npm test
collected 49 items
tools/test_no_comments.py .............................................. [ 93%]
...                                                                      [100%]
============================== 49 passed in 0.08s ==============================
exit code: 0
$ npm run build
computing gzip size...
site/dist/index.html                0.32 kB │ gzip: 0.22 kB
site/dist/assets/index-BM1yxnUC.js  0.93 kB │ gzip: 0.51 kB
✓ built in 180ms
exit code: 0
$ git status --short
```
