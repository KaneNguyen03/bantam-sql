# AGENTS.md

Bantam SQL fine-tunes a small open-weights model to write SQLite queries from English questions.
It quantises the model, serves it on a CPU, and measures it against large frontier models on accuracy, latency and cost.
The site shows the scorecard and a page of where the small model loses, with verdicts the statistics allow.
It is built one plan entry at a time: [docs/plan.md](docs/plan.md), section 7, lists the 25 entries.
All documents are indexed in [docs/README.md](docs/README.md).

## Layout

- `python/`: the uv workspace members. `python/eval/` is the `bantam-eval` package (`src/bantam_eval/`) for scoring, statistics and verdicts (entry 6 on). Later members go beside it, such as `python/data/` for the dataset builder (entry 4). Entry 2 decides whether the training code joins the workspace or keeps its own lock.
- `site/`: the Vite site in plain TypeScript (no framework). It builds to `site/dist/`, which the Worker serves as static assets.
- `worker/`: the Cloudflare Worker. It answers `/api/*`; today only `/api/health`.
- `tools/`: the no-comments checks (`no-comments.ts`, an ESLint rule; `no_comments.py`, for Python, HTML and CSS), their tests, and the keep list both read (`kept-comments.json`).
- `docs/`: every document. `docs/qa/` holds the test logs. The plan puts stored predictions and results in `docs/results/` (entry 9 on) and the design in `docs/design/` (entry 3).
- `pyproject.toml`, `uv.lock`, `.python-version`: the Python workspace root, its lock and the pinned Python (3.12.16).
- `package.json`, `package-lock.json`, `tsconfig.*.json`, `eslint.config.js`, `eslint.no-comments.config.js`, `vitest.config.ts`, `wrangler.jsonc`, `worker-configuration.d.ts`: the TypeScript workspace.
- `.github/workflows/ci.yml`: CI, with the jobs `lint`, `types` and `test`.

## Commands

Needs Node 26 with npm, and uv 0.14 (CI uses 0.14.0; `pyproject.toml` refuses any version outside 0.14, so install 0.14.0 rather than upgrading a shared uv). uv installs Python 3.12.16 itself.

- Install: `npm ci` and `uv sync`.
- Lint: `npm run lint`. It runs ESLint, then ESLint again with only `local/no-comments` and inline configuration ignored, then Prettier, `ruff check`, `ruff format --check` and `tools/no_comments.py`. Fix formatting with `npm run format`.
- Type-check: `npm run typecheck`. It runs `wrangler types --check`, `tsc -b` and `mypy` (strict).
- Test: `npm test`. It runs Vitest, then pytest.
- Build the site: `npm run build`.

Each of the three gates covers both languages and is exactly what the CI job of the same name runs (`typecheck` is the `types` job). With Python only, for example on the training computer, run `uv run ruff check`, `uv run ruff format --check`, `uv run python tools/no_comments.py`, `uv run mypy` and `uv run pytest`.

Run every Wrangler command with `WRANGLER_SEND_METRICS=false`, as the `typecheck` script and CI do. After a change to `wrangler.jsonc`, run `WRANGLER_SEND_METRICS=false npx wrangler types` and commit `worker-configuration.d.ts`.

Pin every dependency to an exact version, and commit `uv.lock` and `package-lock.json` with it. CI sets `UV_LOCKED=1` and runs `npm ci`, so a stale lock fails every job.

## Rules for every pull request

1. One plan entry per pull request. Build exactly that entry.
2. No code comments. Make the code say it through names, types and structure. `npm run lint` fails on any comment outside the keep list below.
   - Checked files:
     - `.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.mts`, `.cts` and `.tsx`, `.d.ts` included: the ESLint rule `local/no-comments`. It runs in its own pass (`eslint.no-comments.config.js`) that ignores inline configuration, so no comment can switch it off and every `eslint` directive is judged as a comment. The main ESLint pass reports an unused disable directive or inline config as an error.
     - `.py`, `.pyi`, `.html` (`<!-- -->`) and `.css` (`/* */`): `tools/no_comments.py`. It also refuses any `.ipynb` file in the repository.
     - Excluded: `worker-configuration.d.ts`, because `wrangler types` generates it and overwrites it on every run, so its comments are Cloudflare's runtime documentation, not ours; and every path git ignores, such as `node_modules/`, `.venv/` and `site/dist/`.
     - Not checked: JSON with comments (`wrangler.jsonc`, `tsconfig*.json`), YAML, TOML and shell files, and `<script>` or `<style>` inside HTML. A comment in a configuration file is allowed only to state a tool's rule, and the reviewer judges it. A string assigned to a throwaway name (`_ = """…"""`) also passes, and the reviewer catches it.
   - The keep list. Both checkers read `tools/kept-comments.json`.
     - A licence comment (`SPDX-License-Identifier: <id>`, or `Copyright` with an optional `(c)`, a year and a holder), only in the leading comment block of a file.
     - A comment with a link. A link counts only as a whole URL token, at the start of the comment or after whitespace, that points at a page under a prefix in `tools/kept-comments.json`: the documentation hosts of the tools in use, this repository's own issues and pull requests, and the RFC Editor and IETF Datatracker. Add a prefix there when a new dependency needs one. The check sees only that a link is present: whether the comment really states a vendor, platform or protocol rule is for the reviewer to judge.
     - A lint suppression in its exact syntax, with a reason, and never naming `local/no-comments`. In TypeScript: `// eslint-disable-next-line <rules> -- <reason>`, `// eslint-disable-line <rules> -- <reason>`, `/* eslint-disable <rules> -- <reason> */` with its `/* eslint-enable <rules> */`, and `// @ts-expect-error <reason>`. In Python: `# noqa: <codes>  # <reason>`, `# ruff: ignore[<codes>]  # <reason>`, `# ruff: disable[<codes>]  # <reason>` with its `# ruff: enable[<codes>]`, and `# type: ignore[<code>]  # <reason>`.
     - A doc comment directly on an exported declaration, never in a test file (`*.test.*` and `*.spec.*`; `test_*.py`, `*_test.py` and `conftest.py`). In TypeScript: a `/** … */` immediately before `export` with a declaration, or `export default`. In Python: a docstring on a public (no leading underscore) top-level function or class.
     - A `/// <reference path|types|lib|no-default-lib="…" />` directive in the leading comment block, and a shebang on the first line of a Python file.

   Strings, f-strings and bytes used as statements count as comments.

3. Title: `type(scope): subject`. Body: at most 40 lines, with these `##` headings in this order, empty ones dropped: `Why`, `What changed`, `Scope`, `Tradeoffs`, `Blast Radius`, `Verification`. Put long logs in one pull request comment named "logs" and link it.
4. Nothing internal in public: no private server address or port, private link, machine name, absolute path of a local machine or credential in code, a commit message, a pull request, a comment or a saved log. Every pushed commit is public for good.
5. Keep the evidence in `docs/qa/`: each entry adds `docs/qa/entry-NN-<name>.md` with the commands it ran and their results, and shows every new gate failing once on a planted fault.
6. Back every quality claim. An accuracy, latency or cost number, or a verdict word ("beats", "matches", "trails", "inconclusive"), appears in the site, a README or a document only when it is computed from stored predictions or results committed in the repository, carries its date, commit and hardware, and a CI test recomputes it. Verdict words follow the rules in plan section 4 and are printed with their 95% interval. A claim CI cannot recompute, such as a live check, needs a log in `docs/qa/`. Plan section 4 lists what is never claimed.
7. CI runs the jobs `lint`, `types` and `test`, and all three must pass. `main` also requires a `qa-review` status, which the coordinator sets after an independent review; the coordinator bot merges.
