# Entry 9, second part: the untuned model's answers, scored

Plan entry 9, 29 December 2026. The measuring run on the card is done: 4,096 of 4,096 replies, ended by itself. This log records what was expected before the scoring, how the scoring was checked, and what it found. The page with the figures is [../results/entry-09/README.md](../results/entry-09/README.md).

No question, evidence, SQL or reply text is in this log or anywhere in the repository. The replies stay with Kane.

## 1. What was expected, written before the scoring

Written on 29 December 2026 before any reply was scored. Commit `fc9585a` (10:28 UTC) adds it and holds no score; the scoring began at 10:32 UTC. The ranges below are unchanged since. One sentence, a published figure without its source, was taken out of the first row after the review of pull request 8. Official EX, in points out of 100, on the whole part.

| Part                        | Expected                | Why                                                                                                                                                                                                       |
| --------------------------- | ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| known, no examples          | 25 to 42                | A general 3-billion-parameter model, never tuned for SQL. The three known databases have wide schemas and medical or card-game vocabulary, harder than average.                                           |
| unknown, no examples        | 28 to 45                | The same model on eight databases, some of them simple.                                                                                                                                                   |
| October, no examples        | 4 to 14                 | 460 of its 500 questions are "challenging", and 30% of its references start with WITH. The nearest published case, a tuned 4B model, went from 59.1 on the 2025 set to 9.0 on this one (plan, section 4). |
| known, worked examples      | 3 to 10 above none      | Three examples from the same database show its joins and values; 156 questions share a value with one of their examples (entry 4a).                                                                       |
| unknown, worked examples    | 2 to 8 above none       | The same, on more varied databases.                                                                                                                                                                       |
| known, BIRD's full template | 5 below to 5 above none | The template asks for steps. A small untuned model can gain from them or wander, and an answer with more text has more ways to go wrong.                                                                  |

What would make me look before publishing:

- a part outside its range by more than 5 points;
- a gain from worked examples below zero over the whole part;
- valid SQL under 80%: a schema or encoding fault is likelier than the model;
- a trivial answerer above 5%: the measure would be kinder than it says.

## 2. How it was scored

- **The replies.** `replies.jsonl` (SHA-256 `a4f52ff5e26757d62be527be1f953d4fea5f1e4150b8fad090e9cf0a1535a71d`) and `run.json` (`dd76fa3a418f31aafd8905730ca5cd36a1853691a052bef81e78c0b683f3c2f0`), read in place. 4,096 replies to 4,096 different prompts, every prompt hash the manifest's. The model ran on an RTX 4070 on 29 December 2026, commit `cebb533`.
- **The run ended by itself.** The first start was stopped by its stop file after 9 replies, because Windows had slowed the hidden process. The second start went on from there and finished the order.
- **One set at a time,** because the disk is small. For each set: fetch its databases by the pinned addresses and hashes, score, run the walled rows again, check by hand, remove the folder.

  ```sh
  uv run python -m bantam_eval.baseline <run folder> --name card-1 --sets dev-20251106 --workers 2
  uv run python -m bantam_eval.baseline <run folder> --name card-1 --again --sets dev-20251106
  uv run python -m bantam_eval.baseline <run folder> --name card-1 --sets minidev-2026 --workers 2
  uv run python -m bantam_eval.baseline <run folder> --name card-1 --again --sets minidev-2026
  ```

- **The computer.** Two shared ARM cores, load 5 to 39 while scoring, SQLite 3.55.0. The step limit does not depend on it; the 120 s wall does.

## 3. What was expected, and what came

Official EX, in points out of 100, on whole parts, with the 95% interval. The page holds the figures CI recomputes.

| Part                                  | Expected  | Came              |               |
| ------------------------------------- | --------- | ----------------- | ------------- |
| known, no examples                    | 25 to 42  | 38.8 [34.7, 43.0] | inside        |
| unknown, no examples                  | 28 to 45  | 50.4 [47.3, 53.5] | 5.4 above     |
| October, no examples                  | 4 to 14   | 12.8 [10.0, 15.8] | inside        |
| known, worked examples over none      | +3 to +10 | −4.4 [−7.8, −1.0] | the other way |
| unknown, worked examples over none    | +2 to +8  | −7.0 [−9.5, −4.4] | the other way |
| known, BIRD's full template over none | −5 to +5  | −0.9 [−3.0, +1.1] | inside        |

I was wrong on the prompt. I expected worked examples to help by 2 to 10 points; they cost the model 4.4 on the known questions and 7.0 on the unknown, and both intervals lie below zero.

## 4. What made me look before publishing

Three of the four triggers of section 1 were met.

- **Worked examples lower the score (trigger: a gain below zero).** The prompts and the scorer are not the cause:
  - every one of the 1,534 example sets, drawn again, holds three questions of the same database and never the question itself;
  - no reply repeats an example's query, so the model does not answer the wrong question;
  - the replies changed in form. Without examples, 1 of 1,534 replies names its tables `T1`, `T2`, as BIRD does; with them, 267 do.
  - the model joins less: 0.80 joins a reply against 0.91 on the unknown questions (the references: 1.31), and 0.39 against 0.48 on the known (0.85). It then asks a table for a column that stands in another one. Those errors rise from 155 to 250 on the unknown questions and from 101 to 146 on the known;
  - syntax errors fall, from 81 to 45. The examples teach the dialect and cost the schema.
  - A likely reason, not tested: the examples stand between the schema and the question, and by entry 4a's rule against leaks they never have the shape of the query that is asked for.
- **Valid SQL is under 80% in every part, October too (trigger: a schema or encoding fault).** The model is the cause:
  - of the 1,009 dev replies that fail in SQLite, 750 name a column that exists in the database, but in another table; 76 name a column that exists nowhere; 8 miss a real name by its spaces or signs; 142 have a syntax error; the other 33 are of other kinds. BIRD's own scorer gives such a reply 0 as well;
  - on `california_schools`, where official EX is 13.5 without examples, 34 of 89 replies are syntax errors. The prompt shows the names with spaces in backticks; the model leaves the backticks out.
- **The unknown questions came out 5.4 points above the range (trigger: more than 5 points outside).** The score holds under a second scorer (section 5). The eight databases differ widely, from 13.5 (`california_schools`) and 14.2 (`financial`) to 73.6 (`superhero`), and I had weighed the easy ones too low. BIRD dev has been public since 2023, so the model may have seen it; nothing here can tell.

## 5. Where the numbers could fool us

- **Thirty by hand.** Drawn by SHA-256 of `entry-09 hand <part> <id>`: 13 right and 13 wrong from the dev parts, 2 and 2 from October. Each reply's query and the reference were run by a script that shares no code with the scorer, on SQLite 3.45.1, and I read the question, both queries and the rows. All 30 agree with the scorer. Most of the 15 wrong ones are wrong for a plain reason: a missing join, a name in the wrong table, a filter value the database does not hold, the oldest taken for the youngest, a percentage of another whole.
  - Two of the 15 are arguable. For dev 117 the reference returns ten columns where the question asks for fewer. For October 155 the reply does the same sum and is one minute off by rounding. Official EX is hard on such answers, and the figure leaves them wrong.
  - What the eye adds: two of the 13 "right" dev answers return every row many times where the reference has each once (dev 452 and 290). Official EX compares sets, so they are right; strict EX calls them wrong.
- **All of them by the same second way.** The same script then scored all 4,096 replies, with a 30 s clock of its own. 4,091 agree with the scorer. Its clock stopped the other five on the busy computer (unknown, no examples, dev 102; known, BIRD's full template, dev 507; October 56, 253 and 486). Without a clock, on SQLite 3.55.0, all five agree too. On 3.45.1, dev 102 had not finished after about six minutes when I stopped it.
- **A trivial answerer.** `SELECT 1` for every question gets 33 of 1,534 dev questions (2.2%): those whose answer is the number 1. The count of the first table gets none. On October it gets 6 of 500 (1.2%). So about two points of any dev score need no understanding.
- **References.** Two of the 1,534 dev references (518 and 701) pass the step limit, and none of October's. They stay in the official figure and count as wrong, for this model and for every later one; strict EX leaves them out. No reference of either set fails in SQLite or comes back empty, so no empty answer was counted right. Eleven take more than 100 million steps.
- **The wall.** The first pass stopped 16 rows at 120 s. They were run once more, alone, with a 900 s wall, and none is stopped by the wall now.
  - 11 of them pass the step limit in the reply or in the reference, so they count as timed out anywhere.
  - 5 finish: two replies, and the reference for three replies that were errors already.
  - No official score changed. Strict EX counts three more rows, all wrong.
  - One October reply (184) stopped at the 1 GiB memory limit; it counts as wrong.
- **BIRD's clock.** BIRD's script stops a pair of queries after 30 s; this scorer counts steps instead. How many right answers a clock would have stopped here depends on the moment, because the computer was busy with other work:
  - the clock of 30 s a query in the second scoring above stopped five right pairs (dev 102 and 507; October 56, 253 and 486). Dev 102 was stopped by the plan SQLite 3.45.1 chose for its query, not by the busy computer: 3.55.0 needs seconds for it. The other four were run again only on 3.55.0;
  - the reviewer's own scoring had six right pairs over 30 s (dev 517 in three parts, dev 561 in two, October 197), none of them among those five;
  - I timed all thirteen right rows of these eight questions once more, the reply and the reference together. Two took over 30 s: dev 517 without examples (35.7 s) and October 253 (31.7 s). They used 2.7 s and 6.0 s of processor time; the rest was waiting.
- **The reply that changed.** Of 20 prompts asked again alone, one gave another text (known, no examples, dev 1283). Both texts are wrong, so no score changed. One in twenty has a 95% interval from 0.1% to 25% (exact binomial): a single question's answer is not a fact about the model, and a total can move by at most the share of replies that change.

## 6. How it fails

| Part                        | Right | Other rows | Fails on the database | Does not parse | Not one statement | Timed out | Memory limit | Reference did not finish |
| --------------------------- | ----- | ---------- | --------------------- | -------------- | ----------------- | --------- | ------------ | ------------------------ |
| known, no examples          | 205   | 163        | 119                   | 38             | 1                 | 1         | 0            | 1                        |
| unknown, no examples        | 507   | 280        | 171                   | 43             | 1                 | 3         | 0            | 1                        |
| October, no examples        | 64    | 286        | 103                   | 45             | 0                 | 1         | 1            | 0                        |
| known, worked examples      | 182   | 154        | 166                   | 25             | 1                 | 0         | 0            | 0                        |
| unknown, worked examples    | 437   | 270        | 274                   | 20             | 2                 | 3         | 0            | 0                        |
| known, BIRD's full template | 200   | 172        | 118                   | 35             | 1                 | 1         | 0            | 1                        |

No reply refused. The two replies cut at 1,280 tokens (unknown, worked examples, dev 18 and 111) are the two "not one statement" of that part. No reply was cut in the part with BIRD's full template.

The names of the errors are on the page. BIRD's full template, which asks the model to think in steps, changes nothing that can be told from zero (−0.9 [−3.0, 1.1]).

## 7. The review notes of pull request 7

| Note                                           | What was done                                                                                   |
| ---------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| N17, four things missing from the reply record | a limit, written at plan entry 12                                                               |
| N18, seven bends that passed every test        | a test for each; see below                                                                      |
| N19, a reply stored twice is scored twice      | `score_run` refuses the file                                                                    |
| N20, parts not reached                         | the page lists all six parts with counted and answered, "not reached", and why each start ended |
| N21, "about 1.3 GB"                            | corrected in the runbook, `AGENTS.md` and the first log                                         |
| N22, "the rows that decide the pilot"          | corrected in the plan and the first log                                                         |
| N23, `out_of_memory` among the stored finishes | corrected in the first log                                                                      |
| N24, a stored run's limits against the code's  | a limit, written at plan entry 14                                                               |

**N18.** Four of the seven bends are in the code that drives the card. Their test (`training/test_generate.py`) gives that code a stand-in for `torch`, `transformers` and the Hub, so it checks what the script asks for and how it reads what comes back: left padding, greedy decoding, `length` for a cut reply, and the end token in `tokens_out`. What no test without the card can show is that the real libraries do as they are asked. The other three (a batch across a block's border, blocks counted past a hole, gains drawn from strict EX) are plain logic and are tested whole.

`training/generate.py` is unchanged.

## 8. Departures

- **The walled rows ran again on the same computer,** alone in the scorer and with a 900 s wall, not on a second machine as the plan said. The step limit, which does not depend on the computer, now decides every one of them. The load was not always low: 4 to 24 for BIRD dev and 14 to 22 for October, from other work on the machine.
- **The scorer has two new switches,** `--sets` and `--again`, for a small disk.
- **The trivial answerer is part of the stored scores,** so the page and CI count it.
- **What a walled row was before its second run** is stored as a count of moves, not row by row.

## 9. Not verified

- **That the replies are what the card wrote.** The hashes match the files as I got them; I did not see them written.
- **Why worked examples hurt.** The counts of section 4 show how the replies change; the reason given is a guess. Examples chosen for likeness, or laid out otherwise, were not run.
- **Whether the model has seen BIRD dev.** The memorisation probe waits (plan entry 9).
- **How much a total moves on another run.** Twenty replies were asked twice, and no part was run twice.
- **The counts of section 4** (joins, table names, wrong tables) come from a script outside the repository, since they need the replies' text. CI recomputes the page and nothing in that section.

## 10. Gates and planted faults

Each fault was planted on commit `b6099d0`, one test run, and the file put back. Every one turned the named test red.

| Planted fault                              | Test that failed                                                  |
| ------------------------------------------ | ----------------------------------------------------------------- |
| right padding                              | `test_the_card_pads_left_decodes_greedily_and_labels_each_reply`  |
| sampling instead of greedy                 | `test_the_card_pads_left_decodes_greedily_and_labels_each_reply`  |
| a cut reply stored as `eos`                | `test_the_card_pads_left_decodes_greedily_and_labels_each_reply`  |
| the end token left out of `tokens_out`     | `test_the_card_pads_left_decodes_greedily_and_labels_each_reply`  |
| batches crossing block borders             | `test_no_batch_crosses_a_block`                                   |
| whole blocks counted past a hole           | `test_a_hole_in_an_early_block_counts_no_block_after_it`          |
| gains drawn from strict EX                 | `test_gains_are_drawn_from_the_official_score_not_the_strict_one` |
| a reply stored twice accepted (N19)        | `test_a_reply_stored_twice_is_refused`                            |
| parts not reached left off the page (N20)  | `test_the_page_lists_the_parts_not_reached_and_why_the_run_ended` |
| why the run ended left off the page (N20)  | `test_the_page_lists_the_parts_not_reached_and_why_the_run_ended` |
| two halves that score the same rows joined | `test_two_halves_scored_apart_join_into_one`                      |
| a set run again without counting the first | `test_a_second_set_run_again_adds_up_and_leaves_the_first_alone`  |
| one official score edited in scores.json   | `test_every_committed_result_is_recomputed_from_its_scores`       |
| one figure edited on the page              | `test_every_committed_result_is_recomputed_from_its_scores`       |

The gates (`npm run lint`, `npm run typecheck`, `npm run build`, and `npm test` three times) and CI ran on the pull request's last head; their results are in its comment named "logs".

## 11. The review of pull request 8

The reviewer's own scorer agrees with the stored official EX on all 4,096 replies. No figure moved in this round: every table line of the page is the same as before, `results.json` gained only `scored`, and `scores.json` only `sets`.

| Note                                                | What was done                                                                                                                                                                                                                                                         |
| --------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| S1, a set left out with `--sets` printed as "whole" | seen first on this run's replies with a stand-in for the database: 3,596 rows scored, and the page said "October, no examples, 500, 500, 500, whole". `scores.json` now stores which sets were scored, and the same case prints "answered, not scored" with 0 counted |
| N25, how the examples were laid out                 | on the page                                                                                                                                                                                                                                                           |
| N26, the dev prompts show October's schema          | in [../testsets.md](../testsets.md). Checked here against all 22 databases: one table more in the text (`toxicology`, dev), no column more or fewer, and one key of two shown for `debit_card_specializing` in both sets                                              |
| N27, whether the prompt holds the untuned rows down | a gate at plan entry 4b, before the first training pair                                                                                                                                                                                                               |
| N28, the known and the unknown rows                 | on the page                                                                                                                                                                                                                                                           |
| N29, "SQL dumps"                                    | corrected in the runbook and in `AGENTS.md`: each image holds one SQLite file                                                                                                                                                                                         |
| N30, a published figure without a source            | dropped from section 1; the range is unchanged                                                                                                                                                                                                                        |
| N31, BIRD's 30 s clock                              | on the page, without a count: which rows pass 30 s changes from one run to the next (section 5)                                                                                                                                                                       |
| N32, two refusals without a test                    | a test for each; the code is unchanged                                                                                                                                                                                                                                |

Planted on commit `7f613b5`, each put back:

| Planted fault                                      | Test that failed                                       |
| -------------------------------------------------- | ------------------------------------------------------ |
| a set left out printed as whole                    | `test_a_set_left_out_is_answered_and_not_scored`       |
| the scored sets stored without looking at `--sets` | `test_a_set_left_out_is_answered_and_not_scored`       |
| the joined file keeps only the first half's sets   | `test_two_halves_scored_apart_join_into_one`           |
| the halves of two different runs joined            | `test_the_halves_of_two_different_runs_are_not_joined` |
| the walled rows run again under the ordinary wall  | `test_the_walled_rows_run_again_under_the_longer_wall` |
