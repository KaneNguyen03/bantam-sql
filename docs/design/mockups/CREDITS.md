# Credits for the mock-up data

The questions, evidence, reference SQL, database schemas and result rows in these mock-ups come from **BIRD Mini-Dev**, by the BIRD team (Jinyang Li, Binyuan Hui, Ge Qu and others, "Can LLM Already Serve as a Database Interface? A BIg Bench for Large-Scale Database Grounded Text-to-SQLs", NeurIPS 2023), licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Project site: [bird-bench.github.io](https://bird-bench.github.io/). BIRD does not endorse Bantam SQL.

## Sources

- Questions, evidence and reference SQL: [`data/mini_dev_sqlite.jsonl`](https://huggingface.co/datasets/birdsql/bird_mini_dev) from the BIRD team's official dataset, revision `5b256b5a9c17478f06ed6912612e9a14d17065c8` (last modified 27 October 2026, 18:19 UTC), SHA-256 `926af2a0d1b47e5d0d15a7aa8a34d4721007f4550a881555b6a89496b54a2606`, as listed in that revision's `data/manifest.json`.
- Databases: `superhero.sqlite`, `toxicology.sqlite`, `california_schools.sqlite` and `formula_1.sqlite`, read out of the official `minidev.zip` (the download linked from [the mini-dev repository](https://github.com/bird-bench/mini_dev)) one file at a time, without fetching the whole archive.

Nothing from BIRD is committed except the text, schema and rows shown in the mock-ups and their screenshots.

## Items shown

| Mock-up                                                          | Question | Database           | What is shown                                                                                             |
| ---------------------------------------------------------------- | -------- | ------------------ | --------------------------------------------------------------------------------------------------------- |
| [playground.html](playground.html), [landing.html](landing.html) | q499     | toxicology         | question, evidence, result rows of the reference and of both illustrative answers                         |
| [playground.html](playground.html)                               | q475     | toxicology         | question and the reference result rows                                                                    |
| [playground.html](playground.html)                               | none     | toxicology         | the schema browser: the 4 table names, row counts, columns, types and keys, and the file size             |
| [where-it-loses.html](where-it-loses.html)                       | q336     | superhero          | question, reference SQL, first 6 of 15 reference rows                                                     |
| [where-it-loses.html](where-it-loses.html)                       | q469     | toxicology         | question, evidence, reference SQL, reference row                                                          |
| [where-it-loses.html](where-it-loses.html)                       | q4       | california_schools | question, reference SQL, reference row                                                                    |
| [where-it-loses.html](where-it-loses.html)                       | q474     | toxicology         | question, reference SQL, 6 reference rows                                                                 |
| [where-it-loses.html](where-it-loses.html)                       | q247     | formula_1          | question, reference SQL, reference row                                                                    |
| [scorecard.html](scorecard.html), [landing.html](landing.html)   | all 500  | none               | the size of the set and the count of questions at each difficulty: 8 simple, 32 moderate, 460 challenging |

Each mock-up's footer repeats this credit in short: creator, title, source link, licence link, what the page shows and the note of changes.

## Changes made

- Reference SQL is re-broken into lines and indented for display. No token is changed.
- Question and evidence text is unchanged.
- Result rows were produced by running each SQL read-only on the databases above with SQLite 3.45.1. Long results are cut to their first rows, and the caption says how many there are.
- The "predicted" SQL in the playground and the gallery, and the failing query in the playground's states, are not BIRD's: they were written for the design. Their result rows and error messages are real, from running them on the same databases.
- Rows found only in the reference are marked "−", and rows found only in an answer "+", as text in the first cell.
- These changes, like the BIRD material they adapt, are shared under CC BY-SA 4.0.

## Fonts

Source Serif 4 and Source Sans 3 are by Adobe, under the SIL Open Font Licence 1.1; the files and licence texts are in [`site/src/styles/fonts/`](../../../site/src/styles/fonts).
