# Bantam SQL

A small open-weights language model, fine-tuned to write SQL from plain-English questions over SQLite databases, then quantised and served on a CPU. It is measured side by side against large frontier models on the same questions, for accuracy, latency and cost. The scorecard says "beats", "matches", "trails" or "inconclusive" only as the statistics allow, and a separate page shows where the small model loses.

## Status

Nothing is built yet beyond the scaffold: CI, a Python workspace for the evaluation code to come, a placeholder site and a Cloudflare Worker that answers `/api/health`. The training trial chose the base model, Granite 4.1-3B; what it measured, and what it did not, is in [docs/qa/entry-02-spike.md](docs/qa/entry-02-spike.md). The public test files are pinned and their reference queries checked ([docs/testsets.md](docs/testsets.md)). There is no training data, no trained model and no evaluation yet, so no accuracy, latency or cost is claimed; training waits for Anthropic's written answer ([docs/plan.md](docs/plan.md), section 4.1). Nothing is deployed.

The approved build plan is [docs/plan.md](docs/plan.md): 25 entries, one pull request each. Entries 1 to 3 and 4a are done. All documents are indexed in [docs/README.md](docs/README.md).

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
