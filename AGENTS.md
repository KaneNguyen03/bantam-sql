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
- `tools/`: the no-comments checks for both languages (`no-comments.ts` for ESLint, `no_comments.py` for Python), their tests, and the documentation hosts they share (`documentation-hosts.json`).
- `docs/`: every document. `docs/qa/` holds the test logs. The plan puts stored predictions and results in `docs/results/` (entry 9 on) and the design in `docs/design/` (entry 3).
- `pyproject.toml`, `uv.lock`, `.python-version`: the Python workspace root, its lock and the pinned Python (3.12.16).
- `package.json`, `package-lock.json`, `tsconfig.*.json`, `eslint.config.js`, `vitest.config.ts`, `wrangler.jsonc`, `worker-configuration.d.ts`: the TypeScript workspace.
- `.github/workflows/ci.yml`: CI, with the jobs `lint`, `types` and `test`.

## Commands

Needs Node 26 with npm, and uv 0.14 (`pyproject.toml` refuses any other uv version). uv installs Python 3.12.16 itself.

- Install: `npm ci` and `uv sync`.
- Lint: `npm run lint`. It runs ESLint with the local no-comments rule, Prettier, `ruff check`, `ruff format --check` and `tools/no_comments.py`. Fix formatting with `npm run format`.
- Type-check: `npm run typecheck`. It runs `wrangler types --check`, `tsc -b` and `mypy` (strict).
- Test: `npm test`. It runs Vitest, then pytest.
- Build the site: `npm run build`.

Each of the three gates covers both languages and is exactly what the CI job of the same name runs (`typecheck` is the `types` job). With Python only, for example on the training computer, run `uv run ruff check`, `uv run ruff format --check`, `uv run python tools/no_comments.py`, `uv run mypy` and `uv run pytest`.

Run every Wrangler command with `WRANGLER_SEND_METRICS=false`, as the `typecheck` script and CI do. After a change to `wrangler.jsonc`, run `WRANGLER_SEND_METRICS=false npx wrangler types` and commit `worker-configuration.d.ts`.

Pin every dependency to an exact version, and commit `uv.lock` and `package-lock.json` with it. CI sets `UV_LOCKED=1` and runs `npm ci`, so a stale lock fails every job.

## Rules for every pull request

1. One plan entry per pull request. Build exactly that entry.
2. No code comments. Make the code say it through names, types and structure. `local/no-comments` (ESLint) and `tools/no_comments.py` (Python) fail `lint` on any other comment. They keep only these:
   - a licence header (`SPDX-License-Identifier:` or `Copyright`);
   - a rule forced by a dependency, platform, vendor or protocol, with a link to its documentation on a host in `tools/documentation-hosts.json`; add the host there when a new dependency needs one;
   - a GitHub issue or pull request link, or an RFC link (RFC Editor or IETF Datatracker), for a constraint the code cannot express;
   - a lint suppression with its reason: `// eslint-disable-next-line <rule> -- <reason>` or `// @ts-expect-error <reason>` in TypeScript; `# noqa: <codes>  # <reason>`, `# ruff: ignore[<codes>]  # <reason>` or `# type: ignore[<code>]  # <reason>` in Python;
   - a public API doc comment: in TypeScript a `/** … */` directly on an exported declaration; in Python a docstring on a public top-level function or class, or on a public method of one, outside test modules;
   - a `/// <reference>` directive, and a shebang on the first line of a Python file.

   A link to any other address does not keep a comment. Strings used as comments count as comments.

3. Title: `type(scope): subject`. Body: at most 40 lines, with these `##` headings in this order, empty ones dropped: `Why`, `What changed`, `Scope`, `Tradeoffs`, `Blast Radius`, `Verification`. Put long logs in one pull request comment named "logs" and link it.
4. Nothing internal in public: no private server address or port, private link, machine name, absolute path of a local machine or credential in code, a commit message, a pull request, a comment or a saved log. Every pushed commit is public for good.
5. Keep the evidence in `docs/qa/`: each entry adds `docs/qa/entry-NN-<name>.md` with the commands it ran and their results, and shows every new gate failing once on a planted fault.
6. Back every quality claim. An accuracy, latency or cost number, or a verdict word ("beats", "matches", "trails", "inconclusive"), appears in the site, a README or a document only when it is computed from stored predictions or results committed in the repository, carries its date, commit and hardware, and a CI test recomputes it. Verdict words follow the rules in plan section 4 and are printed with their 95% interval. A claim CI cannot recompute, such as a live check, needs a log in `docs/qa/`. Plan section 4 lists what is never claimed.
7. CI runs the jobs `lint`, `types` and `test`, and all three must pass. `main` also requires a `qa-review` status, which the coordinator sets after an independent review; the coordinator bot merges.
