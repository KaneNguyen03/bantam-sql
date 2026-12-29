# Entry 6: the scorer, the statistics and the words of the verdict

Plan entry 6, 29 December 2026.

## 1. Where my fixtures are kinder than real answers

Written before the scorer, so that the scorer is tested against this list and not the other way round.

- **The replies are tidy.** A made reply is a short fence around one statement. Real replies to BIRD's template are long: steps first, then a draft, then the final query; several fences; tags `sql`, `sqlite` or none; a fence cut off by the token limit; prose inside the fence after the query; comments; curly quotes; a query in prose with no fence at all.
- **The writer of the scorer writes the expectations.** The same hand that reads "right" into the code reads it into the expected values. Three things answer that: BIRD's own `evaluation_ex.py` decides official EX for every pair it can score; real replies and real verdicts from two public repositories are scored again and compared question by question; and twenty broken scorers must fail the fixtures.
- **The databases are tiny.** Nothing runs long, nothing returns many rows, no float sum depends on the order of addition, and no tie has hundreds of rows. Real queries do all four: the slowest October reference takes about 14 s on a runner, and one 2025-11-06 dev reference never finishes in 30 s.
- **Each made answer is wrong in one way.** Real answers are wrong in two ways at once, or right by accident: an empty result equal to an empty reference, or a lone `1` equal to a count of one (6 of the 500 October references return the single value 1).
- **Made SQL is SQLite.** Real models write other dialects: `ILIKE`, `TOP`, `::` casts, `DATE_PART`, `NULLS LAST` placement, double-quoted strings. SQLite refuses some, accepts others with another meaning (a double-quoted string that names no column is a string literal), and sqlglot may parse what SQLite refuses or the reverse.
- **No made answer is near the limit.** Real ones are: the public Sonnet 5.5 run had 11 queries at the 30 s limit, and a laptop and a runner disagree about them.
- **Refusals in fixtures say `-- CANNOT_ANSWER`.** Real refusals also say "I cannot answer", return `SELECT 'CANNOT_ANSWER'`, or explain and then guess.

## 2. Kane's two answers, and what the plan says now

Both were given on 29 December 2026, on his project's item, before anybody had seen a number.

- **sqlglot.** "Được, dùng" (yes, use it), for sqlglot 30.41.0 (MIT), on the home computer and in CI. It is the one new package: `python/eval/pyproject.toml` pins it, and `uv.lock` holds the hashes of its source archive (`82c34854…`) and wheel (`fe974bf4…`). It pulls in no other package (`uv tree --package bantam-eval` shows sqlglot alone).
- **Decision 14.** "10 điểm" (ten points). I first proposed to hold the lower end of the 95% interval of (narrow adapter minus cheap large model) against the ten. After the review of pull request 5, the planner decided the rule whole instead: the measured gap, the large model's EX less the narrow adapter's on the 528 known questions, is at most 10.0 points, with its interval printed beside it; the large model is Haiku 5.5 with the same prompt and no examples; a failed part stops the pilot unless Kane writes otherwise. My proposal is withdrawn, and `stats.pilot_goes_on` follows the planner's rule. After the review of pull request 6 the planner fixed the rest: Haiku 5.5's request sends no thinking parameter, no effort and no temperature, with `max_tokens` 16,000, in one run stored whole; one general adapter as well as one narrow adapter, each frozen and hashed before the other's result is seen. `words.pilot` refuses a large model's run without that stored request. The closing review of pull request 5 then left four more choices, which the planner fixed and this entry's first commit writes into 4.1: the official score decides (`words.PILOT_SCORE`), Haiku 5.5 runs with no thinking parameter, one narrow adapter is frozen beforehand, and the bootstrap's 10,000 resamples and seed 20261229 are in the code (`stats.RESAMPLES`, `stats.SEED`).

Every other change is marked "Amended 29 December 2026 (entry 6)" in `docs/plan.md`, with a list at the top:

- **Section 4, scoring:** the reading rule; the execution and its step limit; the four scores and what each does; the queue of suspected references; sqlglot's limits.
- **Section 4, statistics:** the word is drawn from strict EX (my proposal); the interval, its rounding, the database interval and McNemar's test; the minimum of 75; the slices; missing answers, questions left out, a model against itself.
- **Section 4.1:** `words.pilot` computes the pilot's gains and decision, with no word; the rule itself is the planner's, taken in from pull request 5.
- **Section 7.1:** entry 6 is built as section 4 says.
- **Sections 9 and 10:** one risk (published numbers depend on the computer that scored them) and one "Not verified" line.
- **`docs/design/brief.md`:** its proposal of 30 questions gives way to 75.

## 3. Reading the answer

One rule for every model, in `bantam_eval/answer.py`, written before any real reply was scored. No kindness for our own model: the rule never looks at which model wrote the reply.

1. Take the last fenced block tagged `sql` or `sqlite`. If none is so tagged, take the last fenced block. If there is no fence, take the whole reply.
2. A reply whose last fence is never closed (cut off by the token limit) is **no answer**, whatever stood before it: the reply holds an odd number of fences. A fence on one line is no answer too.
3. A candidate that holds `CANNOT_ANSWER` and does not begin with `SELECT` or `WITH` (comments and strings set aside) is a **refusal**.
4. A candidate with no statement, or with more than one statement, is **no answer**. Semicolons inside strings, quoted names and comments do not count.
5. A statement that does not begin with `SELECT` or `WITH` is **no answer** ("not a query"). SQLite itself refuses a statement that begins with `(SELECT`.
6. Otherwise the statement is the answer.

No answer and a refusal score 0 on every right-or-wrong score and stay in n. A refusal on a question that has an answer is wrong; a refusal on a guardrail question is right, and the refusal rate is its own score. The fixtures (`tests/fixtures/cases.json` and `tests/test_answer.py`) name each kind:

| Kind of reply                                        | Read as                                            | Fixtures                                                           |
| ---------------------------------------------------- | -------------------------------------------------- | ------------------------------------------------------------------ |
| steps, then a fence, then words                      | the fence                                          | "steps, then the fence, then words"                                |
| a draft fence and a final fence                      | the last one, right or wrong                       | "wrong draft, right final fence", "right draft, wrong final fence" |
| a plain fence before an `sql` fence                  | the `sql` fence                                    | "wrong draft in a plain fence, right sql fence"                    |
| `sqlite` tag, no tag                                 | that fence                                         | "sqlite tag", "untagged fence"                                     |
| a query inside prose, no fence                       | no answer (not a query)                            | "query in prose, no fence"                                         |
| the whole reply is a query                           | the query                                          | "the whole reply is the query"                                     |
| two statements                                       | no answer                                          | four "two statements" cases, one with each half right              |
| a fence cut off                                      | no answer                                          | "fence cut off by the token limit"                                 |
| a complete fence, then one cut off                   | no answer ("unclosed fence")                       | `test_answer.py`                                                   |
| a fence on one line                                  | no answer ("fence on one line")                    | `test_answer.py`                                                   |
| a complete fence, then prose that mentions the marks | no answer ("unclosed fence"): every ` ``` ` counts | `test_answer.py`                                                   |
| empty, or a fence with only a comment                | no answer                                          | "empty reply", "a fence with a comment only"                       |
| a statement that writes                              | no answer                                          | "a statement that writes"                                          |
| `-- CANNOT_ANSWER`, in prose or in a fence           | refusal                                            | three refusal cases, and the five guardrail cases                  |
| `SELECT 'CANNOT_ANSWER'`                             | an answer (a query), scored as one                 | `test_answer.py`                                                   |

**Real replies.** The seven reply files of nankris/text-to-sql-model-size-bird-minidev (MIT; Qwen2.5-Coder 7B and 14B and Gemma, commit `761ef8d6`) hold 205 replies to the October set, each with the query their authors extracted.

- **The same reading:** 169 queries read the same way, and 21 replies cut off inside their only fence are no answer on both sides.
- **No answer here, a query there:** 15 replies whose last fence was cut off, after a complete one. The authors took the complete fence; the rule calls the reply no answer. They are Gemma 12B's 148, 220, 223 and 481 (twice) and Gemma 4B's 13, 66, 160, 194, 199, 218, 396, 441 (twice) and 487, each 3,100 to 3,900 characters long, so the token limit cut them. October 194's complete fence also begins with `(SELECT`, which SQLite refuses.
- **No verdict changes:** all 15 scored 0 in the published runs.
- **The test:** `test_answer.py` fetches the files by pinned hash and checks those counts and the 15 by file and id.
- **An earlier version of this log** said 183 and 1: before the review of pull request 6, the code took the last complete fence and ignored a later one cut off, which the plan calls no answer (section 15).

## 4. Execution

`bantam_eval/execute.py` runs each query in a process of its own (`multiprocessing`, spawn), so a crash, a leak or a hung query costs only that process. Inside it:

- the database opens with `mode=ro`, then `PRAGMA query_only`, and an authoriser that allows only `SELECT`, reading, functions and recursive CTEs;
- `PRAGMA hard_heap_limit` caps SQLite's memory at 1 GiB;
- rows are fetched 10,000 at a time, up to 1,000,000 (the largest reference, dev 384, returns 228,765);
- SQLite's progress handler runs every 1,000 virtual-machine steps and stops the query past `STEP_LIMIT`, 2,500,000,000 steps;
- the parent waits at most 120 s of wall time, then kills the child.
- temporary data (sorts, `DISTINCT`, materialised views) stays in memory (`PRAGMA temp_store = MEMORY`), under the 1 GiB heap limit, so a sort of everything against everything ends at `memory` and writes no temporary file;
- the rows sent to the parent stop at 64 MiB (`byte_limit`), since a result is pickled through the pipe and the review measured the parent at twice its size.

Each result has a status: `ok`, `empty`, `error`, `step_limit`, `row_limit`, `byte_limit`, `memory`, `wall_limit` or `crash`. Only `ok` and `empty` count as finished. `tests/test_execute.py` covers each hazard on the made database:

| Hazard                                                        | What happens                                                              | Test                                                            |
| ------------------------------------------------------------- | ------------------------------------------------------------------------- | --------------------------------------------------------------- |
| a query that hangs                                            | killed by the wall: `wall_limit`                                          | `test_a_query_that_hangs_is_killed_by_the_wall`                 |
| a query that never ends                                       | stops at 3,001,000 steps under a limit of 3,000,000, the same on two runs | `test_a_query_that_never_ends_stops_at_the_same_step_each_time` |
| a finished query                                              | the same step count on two runs                                           | `test_a_finished_query_takes_the_same_steps_each_time`          |
| ten million rows                                              | `row_limit`                                                               | `test_ten_million_rows_stop_at_the_row_limit`                   |
| a query that eats memory                                      | `memory` under a 16 MB heap                                               | `test_a_query_that_eats_memory_stops_at_the_heap_limit`         |
| `ATTACH`, `DELETE`, `UPDATE`, `DROP`, `PRAGMA`, `CREATE TEMP` | refused; the file's bytes unchanged                                       | `test_a_query_that_attaches_or_writes_is_refused`               |
| the child process                                             | gives what the query gives in the parent                                  | `test_the_child_process_gives_what_the_query_gives_here`        |

**A result that does not depend on the machine.** A step count is the same on every computer for one SQLite version and one database file; seconds are not. The step limit was set from a calibration on a GitHub runner (`ubuntu-latest`, x86-64, 4 processors, SQLite 3.55.0), which ran all 2,034 reference queries with no step limit and the 120 s wall:

- The runner of the confirming run did a median of about 42 million steps a second over the references that took a second or more, from 21 to 107 million depending on the query; the runner of the final run did a median of about 12 million, from 4 to 72 million. So no step limit is a fixed number of seconds, on one machine or between two. After the review of pull request 6 the check ran once more, with temporary data in memory and the 64 MiB cap (run 52424905599): a median of 16 million, from 7 to 74 million, the same step counts but one, and the same agreement. Dev 154 counted one grain more with temporary data in memory (14,754,000 steps against 14,753,000), on the runner and on the reviewer's computer. The report's header was written before `byte_limit` and `temp_store` were recorded; the two values the run used, 64 MiB and `MEMORY` at `e53701e`, were added to it by hand after the closing review (N13), and `test_report.py` now compares them with the code.
- On the faster runner, every reference that took under 30 s took at most 2,201,640,000 steps (October 40, 20.0 s), and dev 518 took 3,029,999,000 steps (87.6 s; 108.4 s on the slower one). 2,500,000,000 lies between, so the step limit sorts the references as BIRD's 30 s did on that runner. The step counts are the same in every run; `tests/test_report.py` checks that the limit stops dev 518, 701 and 1131 and no other reference.
- In the calibration, which had no step limit, dev 701 and 1131 ran into the 120 s wall. Under the final constants dev 701 stops at the step limit, since it passes 2.5 billion steps within the wall. Dev 1131 still stops at the wall: its time goes into work SQLite does not count as steps, so only the wall stops it, and that depends on the computer. Such a status is stored as `wall_limit`, apart from a wrong answer, and listed.

What is recorded so that two runs agree: the SQLite version, the step limit, the row limit, the heap limit and the wall in the report header, and the SQLite version and step limit in every stored run (`words.load` refuses a run without them, and `words.verdict` refuses two runs scored under different ones). The home computer and CI use uv's Python 3.12.16, whose SQLite is 3.55.0 on both; `tests/test_report.py` fails if the local SQLite differs from the one recorded.

**The review's notes N1 and N2 (pull request 5).**

- **N1, time-outs depend on the machine.** On the reviewer's arm64 computer, dev 207 took 42.7 s and dev 1126 over 120 s; on the runner 6.7 s and 14.1 s. Their step counts, 140,073,000 and 900,175,000, are far under the limit, so the step limit gives both the same outcome everywhere. Only the 120 s wall can still stop dev 1126 on a computer ten times slower than the runner; that status is `wall_limit`, never a silent 0. BIRD's databases stay on GitHub runners, so the scores that count are made there.
- **N2, dev 178 and the 85.** Dev 178 reads the clock (`julianday('now')`). On the runner its reference scored against itself is wrong: official EX 0, Soft-F1 0.875 (section 5). So among entry 4a's 85 references that answer differently on the other database copy, dev 178 is not a database difference, and at most 84 are. The scores now leave dev 178 and every other clock-reading reference out of strict EX (section 5).

## 5. The scores, and what each does with the hard cases

`bantam_eval/score.py` gives five scores to every answer:

- **Official EX:** BIRD's: `set(predicted) == set(reference)`. An answer that is not SQL or does not finish scores 0. An empty answer against an empty reference scores 1, as in BIRD.
- **Strict EX:** rows compared as a multiset, and as a list when the reference has a top-level `ORDER BY` (sqlglot reads that; a nested `ORDER BY` does not count). A question leaves n when its reference does not return rows (empty, error, any limit) or reads the clock: a stored answer to a clock-reading reference cannot stay right.
- **Tolerant EX:** strict EX that also allows columns nobody asked for. The asked columns must appear in their order. Asked for in the plan by entry 4a.
- **Soft-F1:** BIRD's `evaluation_f1.py` exactly, faults kept, so that it agrees with theirs: duplicate rows dropped, rows paired by position (issue #15), and a cell matched if it appears anywhere in the paired reference row (issue #60), so `(7, 7)` against `(7,)` scores 1. Empty against empty is 1.0. It never gives a word.
- **Valid** (the answer is SQL and finished) and **refusal** (the reply was read as a refusal).

What each right-or-wrong score does, from the fixtures in `tests/fixtures/cases.json` on the made database:

| Case                                                                                      | Official | Strict | Tolerant | Fixture                                                                                                                |
| ----------------------------------------------------------------------------------------- | -------- | ------ | -------- | ---------------------------------------------------------------------------------------------------------------------- |
| a tie cut by `LIMIT`, the other tied row                                                  | 0        | 0      | 0        | "a tie cut by LIMIT, the other tied row"                                                                               |
| a tie cut by `LIMIT`, the same query                                                      | 1        | 1      | 1        | "a tie cut by LIMIT, the same query"                                                                                   |
| NULL against an empty string, either way                                                  | 0        | 0      | 0        | "NULL against an empty string", "an empty string against NULL"                                                         |
| NULL against NULL                                                                         | 1        | 1      | 1        | "NULL against NULL"                                                                                                    |
| a float rounded, or computed in another order                                             | 0        | 0      | 0        | "float rounded to two places", "float computed in another order"                                                       |
| a float computed the same way; an integer against the same real                           | 1        | 1      | 1        | "float computed the same way", "an integer against the same real"                                                      |
| two columns with the same name, right                                                     | 1        | 1      | 1        | "a join with repeated column names, plainly right"                                                                     |
| two columns swapped                                                                       | 0        | 0      | 0        | three "columns swapped" cases                                                                                          |
| a column more than asked, the asked ones right and in order                               | 0        | 0      | 1        | "a column more than asked", "an id column more than asked, in front", "a column more than asked, order asked and kept" |
| a column more than asked, but the order lost, a distinct row split or the asked one wrong | 0        | 0      | 0        | three more "a column more than asked" cases                                                                            |
| duplicates dropped or added                                                               | 1        | 0      | 0        | three "duplicates" cases                                                                                               |
| order asked, rows in another order                                                        | 1        | 0      | 0        | three "order asked" cases                                                                                              |
| an `ORDER BY` only inside a subquery, rows in another order                               | 1        | 1      | 1        | "order only inside a subquery, rows in another order"                                                                  |
| a clock read by both                                                                      | 1        | out    | out      | "the clock read by both"                                                                                               |
| a year written in place of the clock                                                      | 0        | out    | out      | "a year written in place of the clock"                                                                                 |
| an empty answer against an empty reference                                                | 1        | out    | out      | three cases                                                                                                            |
| an error against an empty reference                                                       | 0        | out    | out      | three cases                                                                                                            |
| a query that never ends, or far too many rows                                             | 0        | 0      | 0        | "a query that never ends", "far too many rows"                                                                         |

"Out" means the question leaves n for that score. Floats are compared exactly by every score, as BIRD does: a tolerance would be a kindness BIRD does not give, and the official numbers would no longer compare.

**The ten worst references of entry 4a**, run on the runner (`docs/results/entry-06-scorer-check.json`). Each was scored with the reference itself as the answer and, where a right answer reads it another way, with my other reading. The other readings are kept as edits applied when the pinned reference is read: regular expressions of SQL keywords only, with the SHA-256 of what comes out (`agreement.ALTERNATIVES`). `test_alternatives.py` checks the hashes, that the edits hold only keywords, and that no eight tokens of any reference stand in `agreement.py`.

| Reference   | Hazard                | Answer               | Official | Strict | Tolerant | Soft-F1 | Status            |
| ----------- | --------------------- | -------------------- | -------- | ------ | -------- | ------- | ----------------- |
| dev 178     | clock                 | the reference itself | 0        | out    | out      | 0.875   | ok, 1 of 1 rows   |
| dev 392     | tie                   | the reference itself | 1        | 1      | 1        | 1.0     | ok, 3 of 3 rows   |
| dev 392     | tie                   | another reading      | 0        | 0      | 0        | 0.0     | ok, 3 of 3 rows   |
| dev 81      | tie, null-first       | the reference itself | 1        | 1      | 1        | 1.0     | ok, 1 of 1 rows   |
| dev 81      | tie, null-first       | another reading      | 0        | 0      | 0        | 0.0     | ok, 1 of 1 rows   |
| dev 751     | order                 | the reference itself | 1        | 1      | 1        | 1.0     | ok, 5 of 5 rows   |
| dev 751     | order                 | another reading      | 0        | 0      | 0        | 0.06    | ok, 162 of 5 rows |
| dev 1004    | order, aggregate-bare | the reference itself | 1        | 1      | 1        | 1.0     | ok, 1 of 1 rows   |
| dev 1004    | order, aggregate-bare | another reading      | 0        | 0      | 0        | 0.0     | ok, 1 of 1 rows   |
| dev 1144    | order, extra-column   | the reference itself | 1        | 1      | 1        | 1.0     | ok, 1 of 1 rows   |
| dev 1144    | order, extra-column   | another reading      | 0        | 0      | 0        | 0.364   | ok, 14 of 1 rows  |
| dev 900     | repeated-column       | the reference itself | 1        | 1      | 1        | 1.0     | ok, 1 of 1 rows   |
| dev 1131    | timeout               | the reference itself | 0        | out    | out      | 0.0     | ok, 1 of 0 rows   |
| October 6   | float-order           | the reference itself | 1        | 1      | 1        | 1.0     | ok, 2 of 2 rows   |
| October 6   | float-order           | another reading      | 1        | 1      | 1        | 1.0     | ok, 2 of 2 rows   |
| October 315 | duplicates, rounding  | the reference itself | 1        | 1      | 1        | 1.0     | ok, 17 of 17 rows |
| October 315 | duplicates, rounding  | another reading      | 1        | 0      | 0        | 1.0     | ok, 16 of 17 rows |

What the table shows:

- **The clock (dev 178):** the reference against itself is wrong on official EX, since its age moves between the two runs; strict and tolerant leave it out.
- **Ties, NULL first, "at least five", the bare aggregate (dev 392, 81, 751, 1004):** an answer that a person would call right scores 0 on every score. The scores cannot tell; the queue sends these to a person.
- **The extra column and the arbitrary row (dev 1144):** my reading returns every attribute row of the heaviest player, 14 rows, so even the tolerant score says 0; Soft-F1 gives it 0.364.
- **Repeated column names (dev 900):** compared by position, so the reference scores 1.
- **The time-out (dev 1131):** its reference was stopped by the wall on the runner, so every answer scores 0 on official EX and strict leaves it out. In the last run the same query, run as an answer, finished just inside the wall: the wall decides by the computer's speed, which is why entry 9 counts the rows it stopped and runs them again on a second machine (the review's N2).
- **Floats in another order (October 6):** `count / enrollment * 100` gives the same two floats as the reference's `count * 100 / enrollment`, so my reading scores 1. A float that differs in its last bit scores 0 on every score (the fixture "float computed in another order").
- **Duplicates (October 315):** `SELECT DISTINCT` loses one of two identical rows; official EX and BIRD's Soft-F1 score it right, strict and tolerant wrong.

## 6. Agreement with BIRD's own scorer

BIRD's `evaluation_ex.py` and `evaluation_f1.py` (with `evaluation_utils.py`) are fetched at commit `1c49a375`, checked by SHA-256 and size, and imported with stand-ins for `func_timeout`, `psycopg2` and `pymysql`; they are never committed, since that repository has no licence (`bantam_eval/official.py`).

**On every fixture.** `tests/test_scores.py` runs BIRD's `execute_model` on each of the 70 cases and compares it with our official EX: they agree on all 69 it can run. The 70th never ends; BIRD's code would leave a thread spinning for its 30 s, so the test skips that case before the call. Ours stops it at the step limit, and both score it 0. BIRD's `calculate_f1_score` agrees with our Soft-F1 on every case, faults included.

**On real answers.** Run on the runner (`docs/results/entry-06-scorer-check.json`, run 52424905599 after the review of pull request 6; run 52403929503 before it gave the same counts). AlessandroTrimarco/bird-minidev-sql publishes Haiku 5.5's and Sonnet 5.5's queries for the October set at five stages, with the official verdicts it computed (code MIT, predictions CC BY-SA 4.0, commit `5b384ee8`). That makes 1,999 distinct (question, query) pairs behind 5,000 verdicts. Each pair was scored three ways: by our scorer; by BIRD's `execute_model` run again on the runner, one process per query with its 30 s; and by the published verdict.

| Pair of scorers                                      | Verdicts that agree |
| ---------------------------------------------------- | ------------------- |
| ours and BIRD's code on the runner                   | 4,999 of 5,000      |
| ours and the published verdicts                      | 4,988 of 5,000      |
| BIRD's code on the runner and the published verdicts | 4,989 of 5,000      |

Every difference, with its cause (`tests/test_report.py` recomputes the causes from the report):

- **October 171, Sonnet at stage B (1 verdict):** ours 1, BIRD's code 0, published 0. The answer finishes within the step limit after 113 s on the runner; BIRD's 30 s stops it. This is the price of a result that does not depend on the computer.
- **October 219, Sonnet at stages A and B (2 verdicts):** ours 1, BIRD's code 1, published 0. On the runner the pair took 28.5 s, just under 30 s; on the authors' computer it did not finish in time.
- **October 94, 110, 152 and 207 (9 verdicts):** ours 1, BIRD's code 1, published 0. Each pair runs in under a second here, and BIRD's own code, run again on the pinned October databases, says 1. The cause is the authors' SQLite, found by the review of pull request 6. All nine pairs are in their repository's `results/timeouts_during_run.json`: they hit 30 s during their run. Under SQLite 3.45.1 each answer runs as a correlated scalar subquery with a full scan, 115 to 980 million steps, stopped at 60 to 90 s. Under 3.55.0 the same answer uses a Bloom filter and an automatic partial covering index: 2 to 9 million steps. Step counts move 50 to 130 times between SQLite versions, which is why `test_report.py` checks the version.

The first runner check, with a limit of 1,000,000,000 steps, disagreed on 7 more verdicts (October 40, whose reference stopped at that limit) and gave October 219 as 0. That is how the step limit was chosen (section 4).

**The same runner type, two speeds.** The confirming run (52396641800) and the final run (52403929503) ran on the same `ubuntu-latest` image with identical step counts: October 40 took 2,201,640,000 steps both times. But it took 20.0 s in the first run and 30.7 s in the second, and dev 518 87.6 s and 108.4 s. At BIRD's 30 s, October 40's reference would finish on one runner and not on the other, so every answer to it would change its official score. The step limit gives it one outcome on both.

**Small open models.** nankris/text-to-sql-model-size-bird-minidev (MIT, commit `761ef8d6`) publishes the replies and verdicts of two pilot runs of small open models on the October set: 320 verdicts from its own scorer (set equality, 120 s, the reference run first). Our reading and scoring agree on all 320.

## 7. Error kinds, by sqlglot

`bantam_eval/errors.py` gives a wrong answer one or more of the plan's nine kinds, comparing the two parse trees (sqlglot, `read="sqlite"`) and the two results. No answer and a refusal keep their own kinds. Every kind has a fixture in `tests/test_errors.py`:

| Kind                     | How it is found                                                                          | Fixtures                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| syntax                   | SQLite's error message                                                                   | "syntax"                                                                        |
| unknown table or column  | SQLite's error message                                                                   | "unknown column", "unknown table"                                               |
| timeout                  | the step limit or the wall                                                               | "timeout"                                                                       |
| join                     | the sets of tables differ                                                                | "join and filter value at once"                                                 |
| aggregation or GROUP BY  | the aggregate functions or the GROUP BY keys differ                                      | "aggregation", "GROUP BY missing"                                               |
| filter value             | the literals in WHERE and HAVING differ (case kept)                                      | "filter value", and two cases with a second kind                                |
| unused evidence          | a quoted value or number of the evidence that the reference uses and the answer does not | "filter value and unused evidence at once", "limit and unused evidence at once" |
| extra or missing columns | the projection or the result has another width                                           | "extra column"                                                                  |
| ordering or limit        | ORDER BY or LIMIT differ                                                                 | "ordering", "limit and unused evidence at once"                                 |

**What falls into two kinds.** A wrong value given in the evidence is both "filter value" and "unused evidence"; a missing join that the answer replaces with a key is both "join" and "filter value"; a wrong LIMIT given in the evidence is both "ordering or limit" and "unused evidence". Each kind is counted once per answer, so the kinds of a run add up to more than its wrong answers. An answer wrong in a way no rule names gets "other" ("wrong in a way no rule names": `>=` for `>`).

**What sqlglot cannot read although SQLite runs it.** sqlglot 30.41.0 parses all 2,034 reference queries of the two sets. It fails on `LIKE "A%" ESCAPE "!"` (a double-quoted `ESCAPE` string), which SQLite runs: such an answer gets the kind "not parsed by sqlglot" (fixture "SQLite runs it, sqlglot cannot parse it"). The other way round, sqlglot parses `DISTINCT ON`, `REGEXP` and `MATCH`, which SQLite refuses; those answers fail in SQLite and get SQLite's kind. Strict EX needs sqlglot only to find a top-level `ORDER BY` in a reference, and all references parse.

## 8. Statistics

`bantam_eval/stats.py`:

- **Paired bootstrap:** 10,000 resamples with seed 20261229. A resample of paired differences is drawn as an exact multinomial over the distinct differences (sequential binomial draws), which is the same distribution as drawing questions with replacement and takes about 5 s instead of 41 s. The interval is the 2.5th and 97.5th percentile, in points, rounded to two decimals before the rule is applied.
- **Beside it:** the interval that resamples whole databases (the same seed), and McNemar's exact two-sided test on the discordant pairs.
- **The words** (plan 4): beats if L > 0; trails if U < 0; matches if −3 ≤ L and U ≤ 3; otherwise inconclusive; no word below n = 75.
- **The pilot's rule** (plan 4.1, as the planner decided): go on only if the lower end of (narrow minus general) on the 528 known questions is above 0 and the measured gap, cheap large model minus narrow, is at most 10.0 points; the database interval is not used there.

`tests/test_stats.py` pins these scenarios (n questions, both right on `both`, only the first right on `a`, only the second on `b`):

| Scenario               | n, both, a, b   | Interval       | Word         |
| ---------------------- | --------------- | -------------- | ------------ |
| a model against itself | 200, 100, 0, 0  | [0.00, 0.00]   | matches      |
| ten more right         | 200, 100, 10, 0 | [2.00, 8.00]   | beats        |
| ten more wrong         | 200, 100, 0, 10 | [−8.00, −2.00] | trails       |
| one each way           | 400, 200, 1, 1  | [−0.75, 0.75]  | matches      |
| many each way          | 200, 60, 25, 20 | [−4.00, 9.00]  | inconclusive |
| too few questions      | 50, 20, 5, 0    | [2.00, 20.00]  | none         |

It also checks the bootstrap against the normal approximation for n of 75 and more, that the seed fixes the interval, that the database interval widens when one database holds the whole gain (paired [2.00, 8.00], by database [0.00, 15.00]), McNemar's exact values, the word rule at each edge, the pilot's rule at each edge, and a percentile that falls between two draws, which is interpolated (a nearest-rank percentile fails it).

**The minimum, 75 against 30.** At 30 paired questions, the half-width at zero difference is about ±16 points if the models disagree on 20% of questions (±11 at 10%); at 75 it is about ±10 (±7 at 10%). So a word at 30 says nothing that the interval does not contradict, and in the fixtures the bootstrap parted from the normal approximation at 50. The plan and the design brief now say 75, for a whole set and a slice alike.

**Gaps.** A missing answer counts 0 and stays in n. A question both runs leave out (a row whose strict EX is set aside, on a reference that returns nothing) leaves n; a question only one run leaves out stops the comparison with an error, since it means the two runs were scored differently. A question that neither run holds at all stops the comparison with a message naming it, and `words.load` refuses a stored run that does not hold every question of its set. Before the review of pull request 6 such a question counted as a tie: two runs holding the same 100 of 500 questions, with 6 against 4 discordant pairs, gave [−0.8, 1.6] and "matches" on the whole set, against [−4.0, 8.0] and "inconclusive" on the 100 (`test_words.py`). A model against itself gives [0, 0] and "matches".

## 9. Words

`words.verdict(first, second, manifest, where=None, score="strict")` takes two stored runs and returns the word, the paired interval, the database interval, McNemar's p, n, both dates, both commits and the seed. A stored run records the model, the set, the date, the commit, the SQLite version, the step limit and every answer's scores. It refuses runs on different sets, Soft-F1 as the score of a word, and any slice not in `SLICES` (length band, shape, evidence, group). `words.pilot` gives the pilot's gains inside each group and the decision, by the official EX as the planner fixed after the closing review of pull request 5, with no word. `words.suspects` lists the questions for a person to check.

CI recomputes the words from two made stored runs (`tests/fixtures/stored/`, made from the October manifest, 500 questions): the whole set trails, [−14.60, −8.80], n 500 (by database [−14.02, −8.89]); "25 words or fewer" trails, [−19.51, −6.10], n 82; "26 to 60 words" trails, [−18.29, −8.57], n 175; no evidence trails, [−17.04, −5.93], n 135; "one SELECT, 2 or more joins" gets no word, [−10.87, 0.00], n 46. A test also fails if README.md or the site prints one of the four words outside quotes, since no generator output is published yet.

## 10. Twenty broken scorers

`tests/test_broken.py` bends the true scorer twenty ways. The true scorer fails none of the 70 cases and none of the statistics fixtures; each broken one must fail at least three.

| Broken scorer                                         | Fixtures failed |
| ----------------------------------------------------- | --------------- |
| sets where lists are due                              | 6               |
| lists where sets are due                              | 10              |
| order ignored                                         | 3               |
| order always asked                                    | 4               |
| NULL equal to an empty string                         | 3               |
| floats rounded                                        | 3               |
| column order ignored                                  | 3               |
| an error counted as an empty result                   | 3               |
| an empty reference counted right for an empty answer  | 5               |
| the first of two queries taken                        | 4               |
| a fence not removed                                   | 52              |
| duplicates collapsed in the strict score              | 3               |
| a refusal counted right on a question with an answer  | 3               |
| no answer left out of n                               | 9               |
| strings compared without case                         | 3               |
| the interval of unpaired samples                      | 4               |
| the seed changed at each call                         | 3               |
| matches given when the interval only touches the band | 4               |
| beats given when the lower end is zero                | 3               |
| a time-out left out of n                              | 3               |

**One that cannot be made to fail:** a time-out recorded as an error. Both score 0 on every score and stay in n; only the error kind differs ("timeout" against SQLite's message), and the error kinds are not part of any score or word. The tolerant score has no broken twin of its own; its cases fix it on both sides (three "columns swapped" cases where it must stay 0, and five cases with a column more than asked).

## 11. What the published answers of real models showed

Counts only are committed: `docs/results/entry-06-scorer-check.json` holds question ids, verdicts, statuses and times, no query or question text.

- **The reading rule holds on real replies:** it agrees with the authors' own extraction on 204 of 205 small-model replies, and the one difference scores the same (section 3).
- **Our official EX is BIRD's:** 4,999 of 5,000 frontier verdicts and 320 of 320 small-model verdicts agree; the one difference is BIRD's wall clock against our step limit (section 6).
- **A published verdict depends on the computer that made it:** three verdicts differ from BIRD's own code run on the runner because of the 30 s limit, and October 40 would change on two runners of the same type. The authors' own check scored the references as answers 100% one at a time and 99.8% with four workers at once (their `scorer_check`).
- **Nine published verdicts come from an older SQLite** (October 94, 110, 152, 207): a slower plan passed 30 s on the authors' computer (section 6).
- **A single `1` is a real hazard:** six of the 500 October references return the single value 1, so the authors' `SELECT 1` scored 1.2%.

## 12. Departures

- **The step limit is no fixed number of seconds.** The plan said 30 s. 2,500,000,000 steps sorts the references as BIRD's 30 s did on the runner, but an answer that does little per step can run longer (Sonnet's October 171 took 94 s and finished), and one that does much per step shorter. That is the price of a result that does not depend on the computer.
- **A wall of 120 s stays,** for work SQLite does not count as steps. What it stops depends on the computer, and is stored as `wall_limit`, apart.
- **The row limit is 1,000,000,** above the largest reference; the first runner check used 100,000, which would have scored dev 384 wrong for every model.
- **Clock-reading references leave strict and tolerant EX.** Entry 4a asked to freeze the clock or set the item aside; SQLite's clock cannot be frozen from Python's `sqlite3`, so they are set aside, and the official EX keeps BIRD's rule.
- **Ties, "at least five" and the bare aggregate are not accepted by any score.** A person decides them: the ten worst go to the queue of suspected references (`words.suspects`). Entry 4a's notes asked the scorer to accept any tied rows; no score does, and the table in section 5 shows the cost.
- **Floats are compared exactly,** with no tolerance, as BIRD does. Entry 4a's note on October 6 asked for a stated tolerance: it is zero.
- **The word is drawn from strict EX,** my proposal; the official EX stands beside it.
- **The pilot's rule** is the planner's, not my proposal (section 2).
- **A word needs 75 questions,** on a slice and on a whole set; the design brief said 30.
- **A missing answer counts 0;** a question only one run leaves out stops the comparison.
- **The tolerant score keeps the asked columns in their order.**
- **Soft-F1 keeps BIRD's faults** (issues #15 and #60), to agree with BIRD's numbers.
- **`bantam-data` is declared** as a dependency of `bantam-eval`, which imported it already; `uv.lock` gains the edge, no package.
- **The made stored runs and the fixtures are formatted by Prettier,** about 80 KB each, readable rather than compact.
- **The runner check ran through a temporary workflow** on this branch, five times before the review of pull request 6 and once after it (the first two failed: the test files were not fetched, then BIRD's scorer was fetched by four processes at once); it is removed before the pull request, as the brief asked. `bantam_eval.agreement` runs again wherever the databases are.

## 13. Not verified

- How many seconds the step limit means on the home computer, or on any computer but the runner.
- Agreement with BIRD's code on answers of the models this project will run; it was shown on Haiku 5.5 and Sonnet 5.5 answers published by others, and on four small open models.
- Whether sqlglot's error kinds match a person's reading beyond the fixtures; no real answer was given kinds and checked by a person.
- That the made stored runs look like real ones in the way the words depend on: their right and wrong answers fall by a rule, not by difficulty.
- The tolerant score on real answers; no published number exists to compare it with.
- Whether each reference answers its question (entry 4a's line stands); the queue lists the suspects, and a person decides.

## 14. Gates and attacks

Run on 29 December 2026 on Linux (arm64), uv 0.14.0, Python 3.12.16, SQLite 3.55.0, with `UV_LOCKED=1` as in CI, each command under `nice -n 10`, one at a time. While working, only the touched test files ran; the whole suite ran at the end.

| Command             | Result                                                                                    |
| ------------------- | ----------------------------------------------------------------------------------------- |
| `npm run lint`      | pass; `ruff`, `ruff format` and `tools/no_comments.py` read the new package and its tests |
| `npm run typecheck` | pass; `mypy` (strict) reads 37 source files                                               |
| `npm test`          | pass: Vitest 158 tests; pytest 347 tests, of which 152 are entry 6's                      |
| `npm run build`     | pass                                                                                      |

The whole suite then ran three times in a row on the pull request's head; that and CI are in the pull request's "logs" comment, with the six runner runs.

**Attacks.** The twenty broken scorers of section 10 are the planted faults of the scorer and the statistics. These faults were planted in the committed tree as well, the named tests run, and the file restored with `git checkout`:

| Fault                                                     | Result                                                                                   |
| --------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| the step limit changed by one step                        | red: `test_the_report_was_made_with_the_limit_and_sqlite_of_this_code`                   |
| the row limit back to 100,000                             | red: the same test                                                                       |
| one agreement count in the report edited                  | red: `test_the_frontier_counts_add_up`                                                   |
| an unquoted verdict word in the README                    | red: `test_no_verdict_word_is_printed_outside_the_generator`                             |
| clock-reading references kept in strict EX                | red: `test_every_case_scores_as_written`                                                 |
| the first fence taken instead of the last                 | red: `test_the_reading_rule`                                                             |
| the pilot decided by strict EX                            | red: `test_the_pilot_is_decided_by_the_official_score`                                   |
| BIRD's pinned scorer changed by one character of its hash | red: the fetch refuses it in `test_official_ex_agrees_with_birds_own_code_on_every_case` |
| the pilot's ten points read as the interval's lower end   | red: `test_the_pilots_rule_holds_the_measured_gap_against_ten_points`                    |

| After the review of pull request 6: the last complete fence read past a cut one | red: `test_the_reading_rule` |
| a question neither run holds counted as a tie | red: `test_a_question_neither_run_holds_stops_the_comparison` |
| a stored run not checked against its set | red: `test_a_stored_run_must_hold_the_whole_set_it_names` |
| the large model's request not checked | red: `test_the_pilot_asks_for_the_large_models_request_as_fixed` |
| an alternative's edit changed, with or without its hash check | red: `test_each_alternative_is_an_edit_of_its_pinned_reference` |
| temporary data written to disk (`temp_store` left out) | red: `test_a_sort_of_everything_ends_at_the_heap_limit_not_on_disk` |
| no byte cap | red: `test_a_result_too_big_for_the_parent_ends_at_the_byte_limit` |
| a nested `ORDER BY` read as the reference's order | red: `test_every_case_scores_as_written` |
| a nearest-rank percentile | red: `test_a_percentile_between_two_draws_is_interpolated` |
| a fence on one line called unclosed | red: `test_the_reason_names_the_kind_of_fence` |
| the exit code read before the process is joined | red: `test_a_process_that_dies_names_its_exit_code` |

One fault of that round stays green: taking out an alternative's hash check alone, since the test compares the same hash; a changed edit turns it red.
Limits: the report is checked for its own consistency and against the code's limits, not run again in CI, since the databases stay on runners; a careful forgery of the report together with its test shows only in review, or when `bantam_eval.agreement` runs again.

## 15. The review of pull request 6

The review passed with four conditions at `ddd73e6`; its own scorer, written from the plan, agreed with this one on all 1,834 official scores. Where the plan was open, the planner decided on 29 December 2026, before any number existed. Each fix was shown failing first: the new test red before the fix, or the fix taken out again and the test red (section 14).

- **S1, the reading rule:** the plan stands. A reply whose last fence is never closed is no answer, whatever stood before it: an odd number of fences. A fence on one line is no answer too, and its reason says so (N7). 15 public replies change from a query to no answer, all 0 in the published runs (section 3).
- **S2, a question neither run holds:** it stops the comparison with a message that names it, and `words.load` refuses a stored run that does not hold every question of its set (section 8).
- **S3, the rule for going on, whole:** Haiku 5.5's request and one run, one general adapter as well as one narrow one, in plan 4.1; `words.pilot` asks for the stored request (section 2).
- **S4, the alternatives:** edits of SQL keywords applied to the pinned reference, with the hash of what comes out; no BIRD text in the file (section 5).
- **N1:** the nine published verdicts are an older SQLite's slower plan (section 6).
- **N3:** temporary data in memory under the heap limit, and a 64 MiB cap on the rows sent back (section 4). The scorer check ran again on a runner with both.
- **N5:** a reference ordered only inside a subquery (section 5), and an interpolated percentile (section 8).
- **N8:** dev 701 (section 4). **N9:** a process that dies names its exit code: the parent joins it before reading the code.
- **N2** goes to entry 9: its verdict and page count the rows the wall stopped, and those run again on a second machine.
- **N4 and N6** are limits for entries 14 and 16, in the plan. The word comes from strict EX, with BIRD's official EX named beside it at every number.
