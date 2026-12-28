# Entry 4a: the narrower job, and the tests tested before any training

Plan entry 4a, 29 December 2026. It writes Kane's two decisions into the plan and `AGENTS.md`, pins the public test files, checks every reference query on the pinned databases, freezes the prompt and measures the overlap with BIRD's training questions. No model ran, nothing was trained, and no training data was built.

Where things ran: the small files and every test on Linux (arm64) with uv 0.14.0, Python 3.12.16 and SQLite 3.55.0; the databases (about 1.3 GB) only on a GitHub runner (`ubuntu-latest`, x86-64, the same SQLite 3.55.0), by `.github/workflows/references.yml`.

What the tests hold: `python/data/tests/test_testsets.py` renders every line of sections 4, 5 and 8 that starts with a set name in backticks, and the counts sentence of section 5, from the committed files in `testsets/`, and fails when one of them is changed. It also rebuilds `testsets/manifest.json` and `testsets/overlap.json` from the pinned files and fails on any difference, and holds `reference-check.json` to the pins. Numbers elsewhere in the prose are not read by any test.

## 1. Two decisions

- **The job.** On 29 December 2026, on his project's item, Kane chose: "Thu hẹp về ba cơ sở dữ liệu, thử trước rồi mới làm tiếp" (narrow to three databases, try it first, then go on). He had been told that the October 2026 mini-dev is another exam, on which the nearest published tuned 4B model scored 9.0 against 59.1 on the 2025 set.
- **Training.** Anthropic's Usage Policy (effective 8 December 2026, read today) lists as prohibited: "Use outputs to train an AI model (e.g., "model scraping" or "model distillation") without prior authorization from Anthropic". Kane is asking for that in writing. Until he has the answer, no training run, no builder of training data and no training pair. Whatever the answer, no text written by a Claude model enters a training prompt or answer. Both are now `AGENTS.md` rules 8 and 9 and plan decision 13.

## 2. What the plan says now, and what waits for whom

Every change is marked "Amended 29 December 2026 (entry 4a)" where it stands, with the old words kept.

- **Changes on 29 December 2026, after the test was checked:** a new section at the top lists the changes and why.
- **Section 1:** the playground offers the three known databases; the headline is the private questions on them, with the October set beside it as the limit; the pilot gets no verdict word.
- **Section 2.1:** the job is narrowed to questions about three known databases (decision 1).
- **Section 4:** the training data line is held; the October set is called another exam, run on its own databases; the private questions move to the known databases; a pilot set is added; the overlap rule is restated for the public sets.
- **Section 4.1 (new):** the training hold; the pilot (four versions of Granite, gains inside each group, the rule for going on written before any run, no verdict word); the decision; the private questions, with what the research says about their size, mix by length, difficulty and database, and who writes them, left to entry 5; and the table of what goes on now and what waits.
- **Section 7.1:** entries 4 and 5 split in two (4a now, 4b after Anthropic; 5a databases, 5b questions after the pilot); entries 6, 7, 8, the code of 10 and 11 and the untuned rows of 9 go on now; 12 waits for Anthropic and splits in three; 14 shows known and unknown side by side.
- **Section 8:** decision 1 narrowed, 3a waits for Anthropic, 7 moves to the known databases; new 13 (Anthropic's authorization) and 14 (the pilot's limit to a cheap large model, set before any number).
- **Sections 9 and 10:** four risks added; the "Not verified" lines on the mini-dev databases and their error rate answered in part; three new lines.

What waits: **for Anthropic,** 4b, the tuned rows of 9, 12 and everything after 12. **For Kane,** decision 14 before any pilot number, the topics of 5a, the pilot decision before 5b, card evenings for 9 and 11, and decisions 3a, 4 and 7 as before. **Now:** 4a (this entry), 6, 7, 8, the code of 10 and 11, the untuned part of 9.

## 3. The files, their pins, and which databases go with which set

The small files come from Hugging Face by revision and SHA-256 (`python/data/src/bantam_data/sources.py`, and `docs/testsets.md`): BIRD dev at `birdsql/bird_sql_dev_20251106` revision `3c11fb19`, the October set and its schema text, prompt template and official prompts at `birdsql/bird_mini_dev` revision `5b256b5a`, and the 2025 archive in the same repository. The October file's SHA-256 is the one the maintainers' own `data/manifest.json` gives. `train/train.json` is read from the official `train.zip` (8.9 GB) by range requests, about 0.6 MB, pinned by the member's CRC-32 and the file's SHA-256.

**Which databases go with which set** was not written anywhere, so I measured it.

- **Candidates:** BIRD's `dev.zip` (2024-06-29), BIRD's `minidev.zip` (2024-06-20), the "Complete Package" both READMEs link on Google Drive (`minidev_0703.zip`, 2025-07-03), and the eleven Harbor images of October 2026 on Docker Hub, which the October card names, each holding one `seed.sqlite`.
- **The Drive package** holds the same eleven SQLite files as `minidev.zip`: equal sizes and CRC-32 for all eleven, read from both zip directories by range requests. It was not downloaded, so this is a CRC match, not a SHA-256 match.
- **The October seeds** are byte for byte `minidev.zip`'s files for ten databases. The eleventh, `toxicology`, adds one empty table, `element`, which the official schema text already lists. Each image tag carries the first 12 hex digits of its seed's SHA-256, and the fetch checks that.
- **`dev.zip` differs from `minidev.zip` in five databases**, as [issue 50](https://github.com/bird-bench/mini_dev/issues/50) reported: `formula_1`, `thrombosis_prediction` and `toxicology` hold more rows in `dev.zip`, `california_schools.satscores` lost leading zeros in 211 codes, and `european_football_2.Player.height` is stored differently. The two package SHA-256 values the issue gives match mine.
- **The choice:** BIRD dev 2025-11-06 goes with `dev.zip`. On it, every reference returns rows, apart from the time-outs of section 5; on `minidev.zip`'s copy six return nothing, and 85 give another result. The October set goes with its seeds: all 500 references return rows, and none gives another result on `minidev.zip`'s copy. Two of the three known databases, `formula_1` and `thrombosis_prediction`, are among the five that differ, so the pilot's numbers depend on this choice.

## 4. Counts

The bands are by the question's words (25 or fewer, 26 to 60, over 60). The shape is read from the reference query: one SELECT with at most one join, one SELECT with two or more, or nested (more than one SELECT, a WITH, or a set operation). Flags: W WITH, V window, S set operation, G GROUP BY, O ORDER BY, L LIMIT, D DISTINCT, C CASE or IIF, N more than one SELECT, T reads the clock or `random()`.

- `dev-20251106` by database: california_schools 89, card_games 191, codebase_community 186, debit_card_specializing 64, european_football_2 129, financial 106, formula_1 174, student_club 158, superhero 129, thrombosis_prediction 163, toxicology 145.
- `dev-20251106` by band: 25 words or fewer 1,399, 26 to 60 words 133, over 60 words 2.
- `dev-20251106` by shape: nested 233, one SELECT, 2 or more joins 187, one SELECT, at most 1 join 1,114.
- `dev-20251106` by difficulty: challenging 231, moderate 443, simple 860.
- `dev-20251106` by evidence: False 150, True 1,384.
- `dev-20251106`, known, by band: 25 words or fewer 504, 26 to 60 words 24.
- `dev-20251106`, known, by shape: nested 47, one SELECT, 2 or more joins 53, one SELECT, at most 1 join 428.
- `dev-20251106`, known, by difficulty: challenging 55, moderate 181, simple 292.
- `dev-20251106`, unknown, by band: 25 words or fewer 895, 26 to 60 words 109, over 60 words 2.
- `dev-20251106`, unknown, by shape: nested 186, one SELECT, 2 or more joins 134, one SELECT, at most 1 join 686.
- `dev-20251106`, unknown, by difficulty: challenging 176, moderate 262, simple 568.
- `minidev-2026` by database: california_schools 49, card_games 69, codebase_community 31, debit_card_specializing 14, european_football_2 31, financial 46, formula_1 55, student_club 37, superhero 50, thrombosis_prediction 86, toxicology 32.
- `minidev-2026` by band: 25 words or fewer 82, 26 to 60 words 175, over 60 words 243.
- `minidev-2026` by shape: nested 311, one SELECT, 2 or more joins 46, one SELECT, at most 1 join 143.
- `minidev-2026` by difficulty: challenging 460, moderate 32, simple 8.
- `minidev-2026` by evidence: False 135, True 365.

The research's October figures hold: 82, 175 and 243 by band; 143, 46 and 311 by shape; 30.0% WITH (150 of 500); 460 "challenging"; 13 question texts shared with the 2025 set (section 8). BIRD dev has 40 references that read the clock; their answers change with the date the scorer runs. Amended 29 December 2026, review of pull request 5: the flag now also reads SQLite's clock calls with no argument (`date()`, `time()`, `datetime()`, `julianday()`, `unixepoch()`) and `strftime()` with one, which adds dev 1031 (`DATETIME()`, whose answer changes every 1 January) to the 39 found before.

## 5. The references, run read-only

Each reference ran on a connection opened read-only (`mode=ro`), with `PRAGMA query_only`, an authoriser that allows only reads, and the scorer's 30 s limit; one statement per call. It ran twice (a different result is "unstable"), once with `PRAGMA reverse_unordered_selects` (a different set is "order-dependent"), and, when it ends in a top-level `ORDER BY ... LIMIT` and took under 2 s, 16 more times with `RANDOM()` added as a last sort key (more than one set is a "tie at a limit"). It ran once more on the other copy of its databases.

- `dev-20251106` status: ok 1,531, timeout 3.
- `dev-20251106` flags: unstable 0, order_set 6, order_list 231, tie_at_limit 25, duplicates 97, duplicate_columns 2, nulls 51, floats 300.
- `dev-20251106` against `minidev-zip-2024`: 85 give another result.
- `dev-20251106` time-outs: 518, 701, 1131.
- `dev-20251106` empty: none.
- `dev-20251106` errors: none.
- `dev-20251106` unstable: none.
- `dev-20251106` order-dependent sets: 178, 462, 751, 812, 1004, 1144.
- `dev-20251106` ties at a limit: 30, 37, 57, 81, 82, 94, 178, 392, 766, 802, 847, 906, 1002, 1034, 1090, 1117, 1123, 1135, 1284, 1290, 1318, 1365, 1388, 1389, 1517.
- `dev-20251106` repeated column names: 900, 901.
- `minidev-2026` status: ok 500.
- `minidev-2026` flags: unstable 0, order_set 0, order_list 11, tie_at_limit 0, duplicates 2, duplicate_columns 0, nulls 2, floats 166.
- `minidev-2026` against `minidev-zip-2024`: 0 give another result.
- `minidev-2026` time-outs: none.
- `minidev-2026` empty: none.
- `minidev-2026` errors: none.
- `minidev-2026` unstable: none.
- `minidev-2026` order-dependent sets: none.
- `minidev-2026` ties at a limit: none.
- `minidev-2026` repeated column names: none.

What the runs say:

- **Errors:** none in either set.
- **Time-outs:** dev 518 and 701 are the two [issue 43](https://github.com/bird-bench/mini_dev/issues/43) reported; dev 1131 is new. Each is scored 0 for every prediction by the official scorer, and whether it finishes depends on the hardware.
- **Ties at a limit:** the probe finds 15 of the 16 ties [issue 49](https://github.com/bird-bench/mini_dev/issues/49) lists; the sixteenth, dev 1144, ties inside a subquery, which the probe does not rewrite, and shows as order-dependent instead. It also finds ties the issue does not list. Dev 178's flags come from its clock, not from a tie.
- **The October set** has no error, no time-out, no empty result, no unstable result, no order-dependent set and no tie at a limit.
- **Known faults:** `testsets/known-issues.json` lists, by question id, the faults users reported in the maintainers' repository: 78 dev questions are named in 9 issues; 35 of them are on the known databases (card_games 8, formula_1 21, thrombosis_prediction 6). No issue about the October 2026 questions had been filed when I read them. None of these references was repaired here; a wrong reference is named, not changed.

## 6. The ten worst reference queries

By my reading, with what a scorer will do with each. They are entry 6's fixtures, in `testsets/worst-references.json`; the test checks every hazard that the reference report or the manifest can show (tie, order, time-out, repeated column, repeated row, float, clock).

| Set and id  | Database            | Hazard                        | What a scorer does                                                                                                                                     |
| ----------- | ------------------- | ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| dev 178     | financial           | reads the clock               | Its answer is a card's age from `'now'`, so it changes with the moment of scoring; no stored prediction stays right. Freeze the clock or set it aside. |
| dev 392     | card_games          | tie at LIMIT 3                | Hundreds of cards share the earliest ruling date; another three correct names score 0 under set EX.                                                    |
| dev 81      | california_schools  | NULL first, tie               | `ORDER BY Latitude ASC` puts schools with no latitude first, so LIMIT 1 returns one of them, not the southernmost school.                              |
| dev 751     | superhero           | LIMIT 5, no order             | "At least five" powers: any five rows; all of them, or another five, fail set EX.                                                                      |
| dev 1004    | formula_1           | aggregate beside bare columns | `SUM(wins)` with no GROUP BY totals every driver and shows one arbitrary name; the right answer scores 0.                                              |
| dev 1144    | european_football_2 | no order, extra column        | One of many attribute rows, after a tie on weight, plus an `id` nobody asked for.                                                                      |
| dev 900     | formula_1           | repeated column name          | Two columns are both `name`; a scorer that keys rows by name loses one. Compare by position.                                                           |
| dev 1131    | european_football_2 | time-out                      | Over 30 s on the runner, so every prediction scores 0; record a reference time-out apart from a wrong answer.                                          |
| October 6   | california_schools  | float, no rounding            | `count * 100 / enrollment` on REAL columns; `100.0 * count / enrollment` can differ in the last bit and fail exact set EX. State a tolerance.          |
| October 315 | student_club        | repeated rows, rounding       | Two events share a name and must stay two rows; set EX collapses them, so merging them still scores right; `ROUND(…, 2)` half-cases differ.            |

Close behind: October 40 (sixteen columns with labels and NULLs, so one reordered or extra column fails), October 267 (left joins whose NULL rows sit in the sort keys), and the other 39 dev references that read the clock.

## 7. The frozen prompt and its worked examples

- **The form:** one user turn in Granite's chat form, holding BIRD's own `prompt_template.txt` less two sentences, filled with SQLite, the database's text from `schemas/sqlite.json` (official descriptions and example values) and the question block, evidence first when there is one. No system turn: Granite's template adds none, and the trial's system line was written by a Claude agent, which rule 9 keeps out of anything that may become a training prompt. The answer format is the template's own ` ```sql ` block. Amended 29 December 2026, review of pull request 5, decided by the planner: the answer is the query in one code block and nothing else, for every model and version, so the two sentences of BIRD's template (CC BY-SA 4.0) that ask for steps go ("Before generating the final SQL query, please think through the steps of how to write the query." and "Take a deep breath and think step by step to find the correct SQL query."), and every word that stays is BIRD's. Reason: a tuned model answers without steps, some 3,500 replies with steps would not fit one card evening, and two forms would measure the form. How the query is read out of a reply is entry 6's rule, fixed before any run.
- **One function renders it,** `bantam_data.prompt.granite_chat`. It matches five renderings of Granite's own `chat_template.jinja` at revision `c0650403` (SHA-256 `fed2756d…`), made once with Jinja2 3.1.2 in the sandboxed environment transformers uses, kept in `python/data/tests/fixtures/granite_chat.json`. Locally, and not committed, it also reproduces byte for byte the trial's real rendering of a training row by transformers' `apply_chat_template`.
- **The question block** is BIRD's: `bird_prompt` reproduces all 500 of the official baseline prompts of the October set exactly, and the frozen prompt is each of them less the two sentences above (two tests).
- **The worked examples** (the second version of the pilot): three, as earlier user and assistant turns, the schema given once. They are other questions of the same database from the same set, never the question itself, a question whose reference query has the same skeleton (string and number literals masked, aliases and table prefixes dropped), or a question sharing half its words or more; ranked by the SHA-256 of `bantam-examples-v1:<question id>:<candidate id>`. Each answer is the reference in a `sql` block. The draw does not read BIRD's training file, which this entry may only read for the overlap. The October set gets no worked examples. Amended 29 December 2026, review of pull request 5: the skeleton rule replaced "the same normalised reference query", which let dev 727, 774 and 302 each get an example that answers them by changing one literal; their draws changed, and no other. The examples are reference queries of the same test set: 156 questions share a quoted value of four characters or more with one of their examples (the reviewer's count), so version 2 is a row for comparison, not a claim.
- **Hashes:** the manifest holds the hash of each rendered prompt, and of each prompt with its examples, so a changed prompt is seen; for the 528 known questions it also holds the prompt with BIRD's template whole (`prompt_full_template`), for entry 9's extra row.

## 8. Overlap

Against `train/train.json` (9,428 questions on 69 databases), and between the sets. Questions are compared after folding case, punctuation and spacing; queries after folding case, quotes and spacing; near copies share 70% or more of their words (Jaccard), found by prefix filtering.

- `dev-20251106`: databases 0, questions 0, queries 0, near 4.
- `minidev-2026`: databases 0, questions 0, queries 0, near 0.
- `minidev-2026 against dev-20251106`: databases 11, questions 11, queries 23, near 12.
- `minidev-2026 against minidev-2025`: databases 11, questions 13, queries 29, near 13.

- **Against training:** no shared database, no shared question, no shared query. The four near copies in dev are generic wordings on other databases (for example, a question asking for the id of the youngest user in `codebase_community` against one asking for the youngest user's gender in `talkingdata`); the test fails on any near copy on the same database.
- **Between the sets:** the October set shares 13 question texts with the 2025 set and 11 with dev 2025-11-06, all on the same eleven databases.

## 9. What enters the repository, and its size

No question, evidence or SQL text of BIRD enters. Committed from it, with the CC BY-SA notice in `docs/testsets.md` and in each file:

| File                             | Bytes   | What it holds                                                                                                   |
| -------------------------------- | ------- | --------------------------------------------------------------------------------------------------------------- |
| `testsets/manifest.json`         | 658,468 | one line per question: ids, labels, counts and hashes                                                           |
| `testsets/reference-check.json`  | 772,415 | one line per question: outcome, row and column counts, result hashes, flags; the SHA-256 of every database file |
| `testsets/overlap.json`          | 8,362   | ids and row positions of overlaps                                                                               |
| `testsets/known-issues.json`     | 4,395   | issue numbers and question ids                                                                                  |
| `testsets/worst-references.json` | 4,358   | ten ids, hazards and this project's readings                                                                    |

About 1.45 MB in all, generated and skipped by Prettier. The Granite fixture (`python/data/tests/fixtures/granite_chat.json`, 2,798 bytes) holds five renderings of Granite's Apache 2.0 template around test messages I wrote; it is a test file, not training data.

## 10. Packages I would want for entry 6, and why

None was installed. One would help:

- **sqlglot**, 30.41.0 as read on 25 December, MIT. The plan's error categories (section 4) are "by sqlglot rules", and a column-tolerant score needs the projection list. My regex for shapes is approximate: it counts SELECT keywords outside strings and quoted names, and joins in the first FROM clause. Kane is asked before it is added.

## 11. Attacks

Each fault was planted in the committed tree, the named tests were run, and the tree was restored with `git checkout`.

| Fault                                                                                            | Result                                                                                                                                                                              |
| ------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A set under the same name with other content: one byte of the cached `dev_20251106.json` changed | red at once: `FetchError: dev_20251106.json: SHA-256 3e26…, pinned ffd8…`; the file is refused, not fetched again                                                                   |
| A pin changed by one character                                                                   | red: the cached file no longer matches its pin                                                                                                                                      |
| A database of another version: `dev.zip`'s `formula_1` hash pinned as the October 2026 seed      | red: the report's database hashes no longer equal the pins. On the runner the fetch refuses it first (the seed's hash must also match its image tag; a unit test shows both checks) |
| The manifest edited by hand: one count, or one prompt hash                                       | red: the rebuild from the pinned files differs                                                                                                                                      |
| A reference outcome edited by hand (a time-out made "ok")                                        | red: the summary no longer agrees with the results                                                                                                                                  |
| A reported fault on a question id the set does not have                                          | red                                                                                                                                                                                 |
| A count in the plan or in this log changed by one digit                                          | red: the plan test or the log test names the line                                                                                                                                   |
| Granite's fixture, or the renderer, changed by one newline                                       | red                                                                                                                                                                                 |
| A query that writes, with every read-only layer removed (authoriser, `mode=ro`, `query_only`)    | red at the first `INSERT`                                                                                                                                                           |
| The authoriser alone removed                                                                     | red: `ATTACH` then succeeds                                                                                                                                                         |
| `mode=ro` alone, or `query_only` alone, removed                                                  | green, as it should be: the two other layers still refuse every write and the file is unchanged. The test goes red only when writes become possible                                 |
| A query that never ends, with the time limit removed                                             | red: the child process the test starts is killed after 20 s. Before this entry's last commit the test hung instead; it now runs `run()` in a child with a cap                       |

| After the review of pull request 5: the same-skeleton exclusion dropped from the draw | red: `test_the_draw_leaves_out_the_same_id_and_the_same_skeleton` |
| After the review: the same-id exclusion dropped from the draw | red: the same test |
| After the review: the other copy compared as a list, not a set | red: `test_the_other_copy_is_compared_as_a_set` |
| After the review: the clock calls with no time not read | red: `test_every_spelling_of_the_clock_is_flagged` |
| After the review: the manifest built from the template with its step sentences | red: the rebuild from the pinned files differs |
| After the review: this log's clock count 40 made 39 | red: the log test names the line |
Limits: the test cannot tell a careful forgery of the runner's report, made together with matching pins and manifest; that shows only in review, or when the workflow runs again. The tie probe's randomness (section 12) is not attacked here. Two paths the review bent stay without a cheap test: `fetch_package` without its per-database check, and `fetch_seed` without `check_seed`; a wrong file is caught later, when a new report's database hashes meet the pins.

## 12. Departures from the brief

- **The prompt's wording is BIRD's template,** not a short instruction: the only wording available that is not Claude's, and the one the published baselines used.
- **The worked examples come from the test set itself,** leave-one-out on the same database, because the training file may only be read for the overlap. The fairer pool for the narrow adapter's comparison, the pairs it trains on, does not exist yet.
- **The October databases are the Harbor seeds,** not a zip: the October card links only the images. **BIRD dev goes with `dev.zip`,** although its README links the Drive package, whose files are `minidev.zip`'s; section 3 gives the evidence.
- **The tie probe is random:** 16 runs miss a two-way tie with a chance of about 1 in 32,000, and it does not rewrite a LIMIT inside a subquery.
- **CI's test job now fetches about 11 MB** from Hugging Face and the BIRD bucket on a cache miss (`actions/cache`, keyed on the pins). So on a cache miss the required `test` job depends on both services, and reads `train.json` by range requests from an 8.9 GB zip; an outage there fails it until the cache is filled again.
- **Ruff's line length is off for `sources.py` only,** where SHA-256 strings exceed it.
- **The reference workflow stays,** with its push trigger removed: `main` needs it to rebuild `reference-check.json` when a pin changes; it runs only when started by hand.

## 13. Not verified

- Whether each reference answers its question: the run shows that it executes, terminates and returns rows, not that the rows are right, apart from the faults users reported.
- The Drive package's files by SHA-256; its CRC-32 and sizes match `minidev.zip`'s.
- Which database copy the maintainers wrote the 2025-11-06 references against; the empty results point to `dev.zip`.
- The research's claims I did not recompute: the published scores, the size arithmetic for the private set, the Haiku figures by length.
- Anthropic's answer.

## 14. Gates

Run on 29 December 2026 on Linux (arm64), Node 26.13.1, npm 11.20.0, uv 0.14.0, Python 3.12.16, with `UV_LOCKED=1` as in CI.

| Command             | Result                                                                                             |
| ------------------- | -------------------------------------------------------------------------------------------------- |
| `npm run lint`      | pass; `ruff` and `tools/no_comments.py` read the new package and its tests                         |
| `npm run typecheck` | pass; `mypy` (strict) reads 19 source files                                                        |
| `npm test`          | pass: Vitest 158 tests; pytest 194 tests, of which 71 are entry 4a's (56, and 15 after the review) |
| `npm run build`     | pass                                                                                               |

The whole suite was then run three times in a row on the pull request's head, and CI ran on it; both are in the pull request's "logs" comment, with the four runner runs.

## 15. The review of pull request 5

The review passed with five conditions; where the plan had left something open, the planner decided it on 29 December 2026. Each is marked "Amended 29 December 2026 (review of pull request 5)" where it stands.

- **S1, the form of the answer:** one form for every model, the query in one code block and nothing else; the prompt is BIRD's template less its two sentences that ask for steps, and a test says exactly that (plan 2.2, section 7). Reading the query out of a reply is entry 6's rule, fixed before any run. Every prompt hash in the manifest changed.
- **S2:** no worked example whose reference query has the target's skeleton (dev 727, 774 and 302 drew one; their draws changed, no other did); plan 4.1 says that version 2 shows reference queries of the same test set, what that can give away, and that it is a row for comparison (section 7).
- **S3:** the rule for going on, whole, with Kane's "10 điểm": the interval, the gap measure, the large model and its prompt, the force of the rule, and why one comparison needs no correction (plan 4.1, decision 14).
- **S4:** the two quoted questions are paraphrased (section 8).
- **S5:** the clock flag reads every spelling SQLite has; dev 1031 joins, 40 in all (section 4).
- **N3 to N5:** worked examples on BIRD dev only, and a card evening's length as unmeasured (entry 9); entry 12 owns the length limit, and "entry 4" reads "4b" where it meant it (2.2, 2.3, 7.1); decision 3a names BIRD's filtered training set and SynSQL set aside for the first run, and drops "or filtered".
- **N6:** tests for the draw's two exclusions and the set comparison of the other copy (section 11); the two fetch paths stay as section 11 says. **N7:** in section 12.
- **N1 and N2** (time-outs and dev 178's clock) go to entry 6.

**The closing review** passed with two conditions, which became the first commit of entry 6 on 29 December 2026: the old answer form in plan 2.2 is marked as replaced, and the planner fixed the four choices the rule for going on still left open (the official score decides, Haiku 5.5 with no thinking parameter, one narrow adapter frozen before the general adapter's known-question result is seen, the bootstrap's 10,000 resamples and seed 20261229). Its notes: the extra row's 528 prompts are pinned in the manifest as `prompt_full_template` (equal to the prompt hashes before the review); the licence stands beside the quoted sentences; the 15 near copies are named in 4.1; the parentheses are closed. This pull request's body said "commits 2 and 3": the review's fixes were the last two of nine commits, `44dc623` and `842b5e4`.
