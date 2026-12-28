# Test files: what they are and their notice

The public test files of Bantam SQL, pinned in plan entry 4a. None of their question, evidence or SQL text is in this repository; `testsets/` holds only ids, counts and hashes derived from them. `uv run python -m bantam_data fetch` downloads them into `.data/`, which git ignores, and checks each SHA-256.

## Notice

The files below are by the BIRD team (Li, Hui, Qu and others, "Can LLM already serve as a database interface? A big bench for large-scale database grounded text-to-SQLs", NeurIPS 2023), published under the [Creative Commons Attribution-ShareAlike 4.0 licence](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en). The files in `testsets/` are derived from them, so they are under the same licence, with this notice. The code that derives them is under the repository's MIT licence.

## The sets

| Set                                           | Source and pin                                                                                                                                                                                 | Questions | Databases                                                    |
| --------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------- | ------------------------------------------------------------ |
| BIRD dev, revised 6 November 2025             | [`birdsql/bird_sql_dev_20251106`](https://huggingface.co/datasets/birdsql/bird_sql_dev_20251106), revision `3c11fb193e5439b338e23677fa0aae11e8b85db9`, `data/dev_20251106-00000-of-00001.json` | 1,534     | the 11 of `dev.zip` (2024-06-29)                             |
| BIRD Mini-Dev, October 2026 ("Mini-Dev 1024") | [`birdsql/bird_mini_dev`](https://huggingface.co/datasets/birdsql/bird_mini_dev), revision `5b256b5a9c17478f06ed6912612e9a14d17065c8`, `data/mini_dev_sqlite.jsonl`                            | 500       | the 11 `seed.sqlite` files of the October 2026 Harbor images |

Also pinned, from the same Mini-Dev revision: `baseline_inference/schemas/sqlite.json` (the schema text of the frozen prompt), `baseline_inference/prompt_template.txt` (its wording, less the two sentences that ask for steps), `baseline_inference/mini_dev_sqlite.jsonl` (the official prompts the renderer is tested against) and the 2025-07-04 archive (compared with the October set). BIRD's training questions, `train/train.json` in the official `train.zip`, are read only for the overlap test; nothing is built from them.

The database files are pinned in `python/data/src/bantam_data/sources.py`: each package by size and SHA-256, and each of the 33 SQLite files by its SHA-256. Which databases go with which set, and why, is in [qa/entry-04-tests.md](qa/entry-04-tests.md).

## What is in `testsets/`

| File                    | What it holds                                                                                                                                                                                                                                                     | Rebuilt by                                              |
| ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| `manifest.json`         | per question: set, id, database, difficulty, evidence present, word count, length band, shape and constructs of the reference query, a hash of the reference query and of each rendered prompt, and the worked examples drawn; counts by database, band and shape | `bantam_data manifest`, checked in CI                   |
| `overlap.json`          | databases, normalised questions and queries shared with BIRD's training questions or between the sets, and near copies by shared words                                                                                                                            | `bantam_data overlap`, checked in CI                    |
| `reference-check.json`  | each reference query's outcome on the pinned databases, read-only, with the 30 s limit                                                                                                                                                                            | `bantam_data references`, on a GitHub runner            |
| `known-issues.json`     | the faults users reported to the maintainers, by question id                                                                                                                                                                                                      | by hand, from the issues read on 29 December 2026       |
| `worst-references.json` | the ten worst reference queries by this project's reading, with what a scorer does with each: entry 6's fixtures                                                                                                                                                  | by hand; its machine-readable hazards are checked in CI |
