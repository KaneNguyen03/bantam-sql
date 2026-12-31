# Bantam SQL

A small open-weights language model, fine-tuned to write SQL from plain-English questions over SQLite databases, then quantised and served on a CPU. It is measured side by side against large frontier models on the same questions, for accuracy, latency and cost. The scorecard says "beats", "matches", "trails" or "inconclusive" only as the statistics allow, and a separate page shows where the small model loses.

## Status

The scaffold stands: CI, a placeholder site and a Cloudflare Worker that answers `/api/health`. So does the evaluation: the scorer, the statistics, and the runner for the large models, which has called nobody yet. The training trial chose the base model, Granite 4.1-3B; what it measured, and what it did not, is in [docs/qa/entry-02-spike.md](docs/qa/entry-02-spike.md). The public test files are pinned and their reference queries checked ([docs/testsets.md](docs/testsets.md)). The untuned model is measured on the public questions ([docs/results/entry-09](docs/results/entry-09/README.md)), and one other form of its prompt was tried and not adopted ([docs/results/entry-04b](docs/results/entry-04b/README.md)). There is no training data and no trained model, so no accuracy, latency or cost is claimed for one; training waits for Anthropic's written answer ([docs/plan.md](docs/plan.md), section 4.1). Nothing is deployed.

The approved build plan is [docs/plan.md](docs/plan.md): 25 entries, one pull request each. Entries 1 to 3, 4a, 6 and 8 are done, and so are the untuned rows of entry 9 and the gate of entry 4b. All documents are indexed in [docs/README.md](docs/README.md).

## Run the checks

Needs Node 26 with npm, and [uv](https://docs.astral.sh/uv/) 0.14.

```sh
npm ci
uv sync
npm run lint
npm run typecheck
npm test
```

[AGENTS.md](AGENTS.md) lists every command and the rules each pull request follows.

## Licence

The code is under the [MIT licence](LICENSE). Data and model weights carry their own licences: the BIRD data is CC BY-SA 4.0, and the licence of the published weights is chosen at plan entry 24 after a legal read (plan section 8, decision 3b).
