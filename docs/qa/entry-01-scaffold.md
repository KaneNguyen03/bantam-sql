# Entry 1: scaffold and CI

Plan entry 1: the Python and TypeScript workspaces, the no-comments check in both languages, CI with the jobs `lint`, `types` and `test`, and the documents. Run on 25 December 2026 on Linux (arm64) with Node 26.13.1, npm 11.20.0, uv 0.14.0 and Python 3.12.16. Output is trimmed to the decisive lines; the local checkout path is shown as `.` and the scratch folder as `<scratch>`. Wrangler's banner advertising its `cf` CLI is cut.

## 1. The three gates pass in both languages

| Command             | Runs                                                                                                   | Result |
| ------------------- | ------------------------------------------------------------------------------------------------------ | ------ |
| `npm run lint`      | ESLint with `local/no-comments`, Prettier, `ruff check`, `ruff format --check`, `tools/no_comments.py` | pass   |
| `npm run typecheck` | `wrangler types --check`, `tsc -b`, `mypy` (strict)                                                    | pass   |
| `npm test`          | Vitest (15 tests: the Worker and the ESLint rule), pytest (30 tests: the Python check)                 | pass   |
| `npm run build`     | Vite builds the placeholder site into `site/dist/`                                                     | pass   |

CI runs the same three commands as the jobs `lint`, `types` and `test`. The run on the pull request head is linked in the pull request's "logs" comment.

## 2. Each gate fails once on a planted fault

Each fault was planted in a new file, the gate was run, and the file was then deleted. Each gate exits with code 1.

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

The keep list is in [AGENTS.md](../../AGENTS.md), rule 2. The tests in `tools/no-comments.test.ts` and `tools/test_no_comments.py` pin each kept kind and each rejected kind: narration, banners, commented-out code, suppressions without a reason, links to unlisted hosts, private doc comments, and in Python module docstrings, private or nested docstrings, and strings used as comments. The Python suppression form (`# noqa: F401  # reason`, `# type: ignore[assignment]  # reason`) was checked against ruff 0.17.8 and mypy 2.5.0: both honour it. mypy rejects `# type: ignore[assignment] -- reason` as an invalid comment, so the Python form differs from ESLint's `-- reason`.

## 5. Not verified

- Python on Windows: the workspace resolves for Python 3.12 on every platform, but no check ran on Windows. Entry 2 runs there first.
- HTML, CSS, YAML and TOML comments are not checked; the rule covers Python and TypeScript, as the plan asks.
- The Worker was tested by calling its handler from Vitest in Node, not in workerd, and nothing was deployed.
