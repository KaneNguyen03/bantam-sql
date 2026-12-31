# Entry 4b, the gate: one other form of the prompt, pinned before the run

Plan entry 4b, 29 December 2026. The training pairs carry the prompt, so one question comes before the first pair: does the untuned model skip joins because of the way our prompt shows the tables? One run on the 528 known questions answers it, paired with the run of entry 9. This log records the form, chosen on paper before any reply to it exists. No card was used, no reply was made, and nothing here is training data.

No question, evidence, SQL or schema text of BIRD is in this log.

**What came of it:** the run was made and read on 31 December 2026, and the form is not adopted ([entry-04b-gate-result.md](entry-04b-gate-result.md)). What follows was written before.

## 1. The form

The present prompt stays as it is, to the last character. Right before the question, BIRD's own heading "Database Schema:" stands once more, with one line for each table: its name, its columns and its keys.

An invented schema (not BIRD's), as the present prompt shows it:

```text
Database Schema:
CREATE TABLE `boat` (
    `boat id` INTEGER, -- number on the hull; example: [1, 2]
    `skipper` TEXT, -- who sails it; example: ['Ana', 'Bo']
    `home` INTEGER, -- summer berth; example: [7]
    `winter` INTEGER, -- winter berth; example: [8]
    PRIMARY KEY (`boat id`),
    FOREIGN KEY (`home`) REFERENCES `port` (`id`),
    FOREIGN KEY (`winter`) REFERENCES `port` (`id`)
);

CREATE TABLE `port` (
    `id` INTEGER, -- port; example: [7, 8]
    `name` TEXT, -- its name; example: ['Hoi An']
    PRIMARY KEY (`id`)
);
```

What the new form adds between that and the question:

```text
Database Schema:
`boat` (`boat id`, `skipper`, `home`, `winter`, PRIMARY KEY (`boat id`), FOREIGN KEY (`home`) REFERENCES `port` (`id`), FOREIGN KEY (`winter`) REFERENCES `port` (`id`))
`port` (`id`, `name`, PRIMARY KEY (`id`))
```

**Why this form and no other,** in five sentences:

1. A join needs the tables' keys, and adding foreign keys to a prompt with one line for each table raised execution accuracy on Spider from 71.8 to 73.1 for Codex and from 69.1 to 71.2 for ChatGPT ([Chang and Fosler-Lussier, 2023](https://arxiv.org/abs/2305.11853), section 5.1), though that prompt had no keys before, as ours has, and in the same table a `CREATE TABLE` prompt with its keys does about as well (73.1 and 71.7).
2. The lines stand right before the question because models use best what stands at the beginning or the end of a long input ([Liu et al., 2023](https://arxiv.org/abs/2307.03172)), while in the present prompt each key is the last line of a table's block, behind all its descriptions and example values.
3. The lines are added and replace nothing, because example values help too (2.0 points for Codex and 1.7 for ChatGPT in the first study): a shorter form without them could lose by that loss, and the run would not tell us what the layout did.
4. Saying a thing twice is known to help models that answer without reasoning, in 47 of 70 tests with none worse, where padding to the same length did not ([Leviathan et al., 2025](https://arxiv.org/abs/2512.14982)); those were seven large models, no test was text-to-SQL, and repeating only a part is named there as not yet tried.
5. The lines leave out types, descriptions and example values, which stay above them in the same prompt; and the gain is not sure, since for an open model, Vicuna-33B, foreign keys helped some forms and hurt others, among them the one with one line for each table ([Gao et al., 2023](https://arxiv.org/abs/2308.15363)).

**No word of ours.** If the form is adopted, it goes into the training prompts, where no text written by a Claude model may stand (rule 9). So the added block holds only BIRD's heading and the names and key lines of BIRD's schema text, copied by a program, with brackets and commas between them. A test checks it for all eleven schemas. Every word of the block is BIRD's, and its arrangement was chosen by a Claude agent; Kane knows.

## 2. What is pinned

- `testsets/manifest.json` holds the hash of each of the 528 prompts (`prompt_table_lines`). Everything else in the file is unchanged.
- The order is the first run's: the same blocks of the same questions.
- The rule for reading an answer, the answer's limit of 1,280 tokens, the model, its revision and the decoding are unchanged.
- The rule for adopting the form is at plan entry 4b.

**Tokens.** Counted by a script that rebuilds Granite's tokenizer from its own `tokenizer.json` at the pinned revision. On the 4,096 prompts of the first run it gives the stored count for every one, 10,776,446 in all.

|              | Prompts | Median | 95th percentile | Longest | All       |
| ------------ | ------- | ------ | --------------- | ------- | --------- |
| present form | 528     | 2,904  | 3,953           | 3,991   | 1,527,225 |
| new form     | 528     | 3,711  | 4,570           | 4,608   | 1,835,205 |

- The block adds 305 tokens on `thrombosis_prediction`, 617 on `card_games` and 807 on `formula_1`: 20% more in all.
- **Against the card:** the first run held a prompt of 5,412 tokens with its 1,280 for the answer.
- **Against the training length:** the longest prompt with its reference as the answer takes 4,707 tokens, against 4,090 now. Entry 12 has not set `max_seq_length`; if the form is adopted, 4,096 is too short for `card_games`.
- **If the form is adopted, the other databases get it too.** The block takes at most 1,638 tokens, on `european_football_2`. Prompts of that length with worked examples were not run on the card.

## 3. How long the run takes

About 13 minutes: 1 for the load, the count and the probe, 11 for the replies, 1 for the twenty asked alone.

- The time of a batch was fitted on the 106 measured batches of the first run's "known, no examples" (seconds for each prompt token, padding included, and for each step). The fit gives 550 s for that part again; it took 556 s.
- The new prompts pack into 136 batches instead of 107 at the same budget of 17,461 tokens. With replies as long as the first run's, that is 650 s.
- A reply that runs to 1,280 tokens costs up to 45 s for its batch. The first run had none in this part.

## 4. What the run can show

In the first run, the paired interval reached 2.1 points to each side where 31 of 528 questions changed, and 3.4 points where 87 did. So a true gain under about 3 points will probably not be adopted. That is the price of the rule, and it is known before the run.

In questions, by the rule of 30 December (more won than lost, and an exact two-sided McNemar p below 0.05), the form needs at least:

| Questions lost | Won, at least | p      | Difference and interval | Won, at least, by the interval alone |
| -------------- | ------------- | ------ | ----------------------- | ------------------------------------ |
| 0              | 6             | 0.0313 | +1.14 [0.38, 2.08]      | 4                                    |
| 1              | 8             | 0.0391 | +1.33 [0.38, 2.46]      | 7                                    |
| 2              | 10            | 0.0386 | +1.52 [0.19, 2.84]      | 9                                    |
| 5              | 15            | 0.0414 | +1.89 [0.19, 3.60]      | 14                                   |
| 10             | 23            | 0.0351 | +2.46 [0.38, 4.55]      | 22                                   |
| 15             | 29            | 0.0488 | +2.65 [0.19, 5.11]      | 29                                   |
| 20             | 36            | 0.0440 | +3.03 [0.19, 5.87]      | 35                                   |
| 30             | 49            | 0.0422 | +3.60 [0.38, 6.82]      | 48                                   |
| 40             | 61            | 0.0460 | +3.98 [0.38, 7.77]      | 60                                   |
| 45             | 67            | 0.0467 | +4.17 [0.19, 8.14]      | 66                                   |
| 60             | 85            | 0.0459 | +4.73 [0.19, 9.09]      | 85                                   |

**What a run that adopts nothing does not tell us.** It says that this block, added to the present prompt, is not worth adopting under the rule. It does not say that the prompt is innocent. The form adds and never replaces, so a shorter layout, or one without the long descriptions, stays untried. The form does speak to the failure it is meant for: by the review of pull request 9, 72 of the 101 replies that name a column on the wrong table want one that is one declared key away.

## 5. The two places in the generator

Changed in `training/generate.py` with the coordinator's word, and nothing else in the file:

1. The table of forms gets the new one. Without it, the script refuses every prompt of the gate (23).
2. The references are counted once for each question of the file, not only for prompts without examples. Without it, the gate's file ends in an error after the model is loaded. A prompts file that holds no prompt is now refused before the slot and the load (23; it was 22 after the load).

**The first run's file is treated as before.** `test_the_first_runs_prompts_are_asked_and_stored_as_they_were` was written and committed (`cfe7871`) while the generator was still the old file, SHA-256 `d4adbbc2c07e948ac652aeb51a0c3f421924ad7f50facd5eb1426764b4521327`. It rebuilds the first run's prompts file, whose SHA-256 is the one `run.json` stored, and lets a stand-in for the model answer all 4,096 with the first run's budget. It pins every call in its order: the texts counted, the texts of each batch, the limit, and every stored field but the time. A second test pins the arguments of the model's own `generate` call. Both pass unchanged on the new file, `568e68eaf36230f2cd1a09a2bf49239b3262dbb8b815064cbbc781f6cd7cfb72`.

## 6. The attacks on the form

- **A stranger** (another agent, which knew neither the purpose nor which prompt was new) compared the two prompts of one invented schema. Nothing of the old one is missing from the new one; without the added block the two are the same to the byte; every table, column and key in the lines agrees with the text above; no word is new.
  - It named one thing a reader could take wrongly: two headings "Database Schema:" could be read as two databases. The heading stays, because a heading of our own would be a word of ours.
- **SQLite as a second stranger.** For BIRD's eleven schemas and the invented one, SQLite built the tables once from the old text and once from the new lines. Names, column order, primary keys and foreign keys are the same.
- **The odd cases,** all in the invented schema:

| Case                                                                                        | What the lines show                                                                             |
| ------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| a table with 199 columns                                                                    | all 199, on one line; it stands between the small tables and the question if it is the last one |
| a name with a space, a quote, a backtick, a comma, a bracket or a brace                     | the name as the schema text writes it, in backticks                                             |
| a table with no key                                                                         | its columns alone                                                                               |
| two keys between the same two tables                                                        | both, each with its column                                                                      |
| a foreign key that names no column                                                          | as the text has it, without a column; SQLite reads it as the other table's primary key          |
| a key written on the column's own line, a `UNIQUE` line, or any line the form does not know | refused; nothing is left out in silence. BIRD's eleven texts have none                          |

- **A prompt longer than the present one:** every one is (section 2).

## 7. The notes of the closing review of pull request 8

- **N33.** The page refuses a stored file when a part's rows are not the number it counts, so an edited `sets` can no longer call a part whole. The committed file passes.
- **N34.** The log of entry 9 names SQLite 3.45.1 for dev 102.
- **N35.** The rule at plan entry 4b says where the form is written down, and that a second run or a second form decides nothing.
- **Found on the way:** with the new form known, the page's command would have taken the gate's replies and dropped them without a word. It refuses them now.

## 8. Not verified

- **The generator on the card with the new form.** Only a stand-in for the model has answered these prompts.
- **The minutes,** which are reckoned.
- **What the tokenizer script does on other text** than the 4,096 prompts it was checked on. It is not in the repository.
- **What Windows does with the call against throttling** (section 10).

## 9. Gates and planted faults

Each fault was planted on commit `63d6c51` and put back. Since then only the clock of the generator's tests has changed. Every one turned the named test red.

| Planted fault                                    | Test that failed                                                          |
| ------------------------------------------------ | ------------------------------------------------------------------------- |
| the lines lose the foreign keys                  | `test_the_lines_hold_every_table_column_and_key_of_the_schema`            |
| a line the form does not know skipped in silence | `test_a_line_the_form_would_lose_stops_it`                                |
| a heading of our own                             | `test_the_new_prompt_is_the_frozen_one_and_the_lines_before_the_question` |
| the lines after the question                     | `test_the_new_prompt_is_the_frozen_one_and_the_lines_before_the_question` |
| the gate asks the unknown questions              | `test_the_gate_asks_the_known_questions_in_the_first_runs_order`          |
| one pinned hash edited                           | `test_the_gates_prompts_render_to_their_pinned_hashes`                    |
| the generator does not know the form             | `test_the_gates_prompts_run_alone_and_every_reference_is_counted_once`    |
| references counted only without examples         | `test_the_gates_prompts_run_alone_and_every_reference_is_counted_once`    |
| an empty prompts file let through to the load    | `test_an_empty_prompts_file_is_refused_before_the_slot_and_the_load`      |
| the generator packs fifteen rows, not sixteen    | `test_the_first_runs_prompts_are_asked_and_stored_as_they_were`           |
| a stored field renamed                           | `test_the_first_runs_prompts_are_asked_and_stored_as_they_were`           |
| another argument to the model                    | `test_the_model_gets_the_arguments_of_the_first_run`                      |
| the runbook names the old script                 | `test_the_runbook_names_only_flags_and_exit_codes_the_script_has`         |
| rows and counts not compared (N33)               | `test_a_stored_file_that_lost_its_rows_is_refused`                        |
| the gate's replies dropped in silence            | `test_the_gates_replies_are_not_dropped_without_a_word`                   |

**A test that failed once, and why.** In the third run of the touched tests, on a computer with a load of 50, `test_an_out_of_memory_in_the_alone_check_does_not_end_the_run` failed. The test is older than this change. It timed the stand-in's batches with the real clock, so the noise of the busy computer looked like slow batches; the generator halved its budget each time, down to one prompt a batch, and this stand-in fails every prompt that is alone. A made-up noisy clock brings the same end every time. All tests of the generator now use the stand-in clock. The generator itself is not touched by this.

Before the change, two tests of the generator and the two of N33 were red for the reasons given above. The gates and CI of the last head are in the pull request's comment named "logs".

## 10. The command that reads the run, before anybody has a reply

Written after the review of pull request 9. `uv run python -m bantam_eval.gate <run folder> --first-run <first run's folder>` reads the gate's run and writes one stored result and one page. No reply of that run exists yet. It uses the page's scorer, its second go for walled rows, and `stats.paired`; no package is new.

**Where each point is decided, and which test holds it.** The code is in `python/eval/src/bantam_eval/gate.py`, the tests in `python/eval/tests/test_gate.py`.

| Point                                                              | Decided in                              | Test                                                                                                                                                                                                                                                                  |
| ------------------------------------------------------------------ | --------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. The stored `card-1` rows, by question                           | `compare`                               | `test_the_stored_rows_of_card_1_against_themselves_change_nothing`, `test_rows_that_are_not_each_question_once_are_not_compared`                                                                                                                                      |
| 2. A walled row once more, alone, with 900 s                       | `score_gate`, by `baseline.again`       | `test_a_walled_row_runs_again_once_and_what_is_still_stopped_is_wrong`                                                                                                                                                                                                |
| 3. The scorer of `card-1`                                          | `check_scorer`, `check_references`      | `test_a_scorer_with_other_limits_or_another_sqlite_is_refused`, `test_a_scorer_with_other_code_is_refused`, `test_another_database_or_none_is_refused`                                                                                                                |
| 3. As of one instant                                               | `clock.py`, switched on in `score_gate` | `test_clock.py` (50 tests), `test_a_reply_that_asks_for_today_is_answered_as_of_the_pinned_instant`, and the test of the walled row for both goes                                                                                                                     |
| 4. The two runs made alike                                         | `check_runs`, `generator_sha256`        | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`, `test_either_pinned_generator_and_a_run_in_two_starts_are_taken`, `test_another_first_record_than_the_one_card_1_was_scored_from_is_refused`, `test_the_generators_hash_is_read_from_its_commit` |
| 5. New less present; more won than lost, and an exact p below 0.05 | `compare`, `adopted`                    | `test_the_rule_adopts_only_a_gain_that_is_sure`, `test_more_won_than_lost_and_an_exact_p_below_five_hundredths_adopts`                                                                                                                                                |
| 6. The refusals                                                    | `score_gate`, by `baseline.score_run`   | `test_replies_that_are_not_the_gates_528_are_refused`, `test_the_first_runs_replies_are_refused_as_the_new_ones`                                                                                                                                                      |
| From files to the page, the same bytes twice                       | `main`, `report`                        | `test_the_command_goes_from_the_files_to_the_page_and_repeats_its_bytes`                                                                                                                                                                                              |

- **The same input gives the same bytes,** on any day, but for one thing: how many rows the 120 s wall stops depends on the computer. The page says how many ran again. The verdict of such a row comes from its second go.
- **The page does not decide twice.** With no folder, the command renders the page again from the stored rows, and CI does the same once a result is stored.

**What `card-1` had not stored, and how the equality is shown.**

- It stored the limits and the SQLite version. The command compares them.
- It did not store which code read, ran and scored the answers. The three files (`answer.py`, `execute.py`, `score.py`) are the same bytes at the commit that scored `card-1` (`4c36fbf`) and now, by git. The command holds them to those hashes, so a later change to the scorer is refused until the gate is read.
- **The proof by rows** found what else was not stored: the day.
  - The first run's 528 replies went through today's scorer on 29 and 30 December. 527 verdicts were the stored ones. Dev 1235 was stored as wrong and came out right, with the same code, limits, SQLite and database.
  - Its reference counts an age by calendar years and the reply counts it by days, and both ask for today's date. The two agree or not by the moment they are asked.
  - Of the 528 questions, 16 have a reference (11) or a present reply (15) that asks for today's date. The planner's decision of 30 December: both sides are answered as of 2026-12-29 12:00:00 UTC.
  - As of that instant, today's scorer gives all 528 stored verdicts again, and every other stored field of the 528 rows too, the step counts included. Three rows were stopped by the 120 s wall on the busy computer and ended at the second go as `card-1` has them. The reference of dev 518 is one of them: on the first try, at a higher load, 900 s were not enough for it, so the run is to be read on a quiet computer.
- It did not store the hashes of the databases. The fetch checks them against the pins. Beyond that, the command compares each reference's outcome and its count of steps with `card-1`'s, so a missing or another database is refused and does not pass as a model that got everything wrong.
- It did not store the driver. That stands in the first run's `run.json`, so the command reads that file too, and only if its SHA-256 is the one `card-1` stored.
- Neither run record stores the generator's hash. The command takes the commit from `run.json` and reads the script from git. It cannot see a script that was changed by hand and not committed; the runbook has the hash checked before the start.

**The pinned instant** (`python/eval/src/bantam_eval/clock.py`).

- **How.** In the process that runs a query, SQLite's ten functions that have to do with time are replaced by functions of the same names. Where a call asks for now, they put the instant in its place, and then SQLite itself computes the answer. The text of a query is never touched, so the word "now" as a value stays a word. `answer.py`, `execute.py` and `score.py` are unchanged.
- **Which calls ask for now** was asked of SQLite 3.55.0, the scorer's, and of 3.45.1: both have the same ten functions, and no other built-in one reads the clock. Beside the word in any letter case, the calls without a time value and the three `CURRENT_` words, two more ways turned up: the word `subsec` as the time value, and the word given as a blob. `test_every_way_to_ask_for_now_gets_the_pinned_instant` holds 28 calls against SQLite's own answer for the instant written out, and `test_a_call_that_does_not_ask_for_now_is_answered_by_sqlite_as_ever` holds 19 others against SQLite's own functions.
- **No query has to be recognised.** The clock is pinned for every query, so none can be missed. It costs nothing where no time function is called. Whether a call asks for now can be known only while it runs, since the word can come from the data.
- **What it costs.** 85 of the 1,056 queries (references and present replies) call a time function. Each gave the same status and the same count of steps with the pinned clock as without it. The dearest took 6 s more (6.9 s against 0.7 s). Of those that ask for now, the slowest took 2.1 s. The wall is at 120 s.
- **Why an instant and not a day.** The stored verdicts of all 46 rows of the three known parts that ask for now come out the same as of 00:00:00 and 12:00:00 UTC on 29 December. As of 23:59:59, one does not: dev 1235 again, without examples. It turns at 18:00:00. The stored rows were scored between 10:32 and 11:46.

**The gaps in older tests (N39).** Each rule was there; each now has a test: `test_the_prompts_command_writes_the_gate_only_when_asked`, `test_a_stored_file_with_a_row_too_many_is_refused`, `test_a_first_run_folder_refuses_the_gates_prompts`, `test_a_batch_that_would_pass_the_end_time_is_not_started`. `training/generate.py` keeps every byte.

**The runbook** now says what slowed the first start and how to switch it off, and gives the memory the first run really had. The call was written from Microsoft's pages. The PowerShell lines have not been run: there was no Windows here.

**Planted faults.** 34, each planted on commit `3d4ae55` and put back; every one turned a test red. The three on the lower end belong to the rule of that day; section 11 has the faults of the present one.

| Planted fault                                 | Test that failed                                                           |
| --------------------------------------------- | -------------------------------------------------------------------------- |
| the difference taken the other way round      | `test_the_rule_adopts_only_a_gain_that_is_sure`                            |
| a printed 0.00 adopts                         | `test_the_rule_adopts_only_a_gain_that_is_sure`                            |
| the lower end read before it is rounded       | `test_the_lower_end_decides_as_the_page_prints_it`                         |
| rows not checked to be each question once     | `test_rows_that_are_not_each_question_once_are_not_compared`               |
| the count of replies not checked              | `test_replies_that_are_not_the_gates_528_are_refused`                      |
| a question twice let through                  | `test_replies_that_are_not_the_gates_528_are_refused`                      |
| the prompt's hash not checked                 | `test_replies_that_are_not_the_gates_528_are_refused`                      |
| the first run's part let through              | `test_the_first_runs_replies_are_refused_as_the_new_ones`                  |
| the settings of the runs not compared         | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`        |
| the libraries not compared                    | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`        |
| the driver not compared                       | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`        |
| the generator's hash not checked              | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`        |
| the runs compared after the replies are read  | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`        |
| any first record taken                        | `test_another_first_record_than_the_one_card_1_was_scored_from_is_refused` |
| the scorer's limits not compared              | `test_a_scorer_with_other_limits_or_another_sqlite_is_refused`             |
| the scorer's code not compared                | `test_a_scorer_with_other_code_is_refused`                                 |
| a missing database let through                | `test_another_database_or_none_is_refused`                                 |
| another database let through                  | `test_another_database_or_none_is_refused`                                 |
| walled rows not run again                     | `test_a_walled_row_runs_again_once_and_what_is_still_stopped_is_wrong`     |
| walled rows run again twice                   | `test_a_walled_row_runs_again_once_and_what_is_still_stopped_is_wrong`     |
| the clock not pinned                          | `test_a_walled_row_runs_again_once_and_what_is_still_stopped_is_wrong`     |
| a refused run writes a page                   | `test_the_command_goes_from_the_files_to_the_page_and_repeats_its_bytes`   |
| NOW in capitals missed                        | `test_every_way_to_ask_for_now_gets_the_pinned_instant`                    |
| now as a blob missed                          | `test_every_way_to_ask_for_now_gets_the_pinned_instant`                    |
| now before a zero byte missed                 | `test_every_way_to_ask_for_now_gets_the_pinned_instant`                    |
| a call without a time value missed            | `test_every_way_to_ask_for_now_gets_the_pinned_instant`                    |
| subsec missed                                 | `test_every_way_to_ask_for_now_gets_the_pinned_instant`                    |
| the format of strftime taken for its time     | `test_every_way_to_ask_for_now_gets_the_pinned_instant`                    |
| the second value of timediff missed           | `test_every_way_to_ask_for_now_gets_the_pinned_instant`                    |
| CURRENT_DATE missed                           | `test_every_way_to_ask_for_now_gets_the_pinned_instant`                    |
| a row too many let through (N39)              | `test_a_stored_file_with_a_row_too_many_is_refused`                        |
| --gate ignored (N39)                          | `test_the_prompts_command_writes_the_gate_only_when_asked`                 |
| a run folder takes another prompts file (N39) | `test_a_first_run_folder_refuses_the_gates_prompts`                        |
| the end time ignored before a batch (N39)     | `test_a_batch_that_would_pass_the_end_time_is_not_started`                 |

## 11. The review of pull request 10: no good run lost, and the rule changed

30 December 2026, before the card was asked for. Nobody had a reply of the gate's run. The reviewer's own reader, written before opening the command, agrees with it on 40 of 40 made runs, and got all 528 stored rows back.

**The rule.** The planner replaced the interval by the exact test: more questions won than lost, and an exact two-sided McNemar p below 0.05, compared before it is rounded. The interval stays on the page and decides nothing. For 0 to 120 questions lost, there is no count of questions won that the exact test adopts and the interval does not. Section 4 has the least won for each count lost, by both rules.

- 150 won and 117 lost is the one near the edge where rounding would change the answer: p is 0.049983, and 0.0500 with four decimals. It adopts.
- The values of p in the test were worked out in fractions, apart from the code.

| Finding                                  | Seen first                                                                                      | What was done                                                                                                                                          | Test                                                                                                                                              |
| ---------------------------------------- | ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| S1, a run from a git worktree            | the runbook's line prints `None` in a worktree of this repository, and the 40 digits in a clone | the runbook asks the script itself before the start, and says that a worktree does not do; a run without a commit is still refused, with that reason   | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`                                                                               |
| S1, one failed driver query              | a run whose first start had no driver was refused                                               | another driver is refused, as before; a query that failed is named on the page as "not recorded"; at least one start must have recorded it             | `test_a_start_whose_driver_was_not_recorded_is_named_on_the_page`                                                                                 |
| S1, U+2028, U+2029 and U+0085 in a reply | "2112 replies are stored, not 528"                                                              | one reader for `replies.jsonl`, which splits at line feeds only, in all three places                                                                   | `test_replies_with_every_line_separator_python_knows_are_still_528`                                                                               |
| N42, a clock that is not pinned          | nothing noticed it                                                                              | the command asks for now through the same executor before each go, and refuses any other instant                                                       | `test_a_clock_that_is_not_pinned_in_one_of_the_goes_is_refused`                                                                                   |
| N43, a busy computer                     | a reference stopped twice made the reply wrong                                                  | a reference that finished for `card-1` and is stopped twice refuses the reading, which spends no run; the page says how often the run was read and why | `test_a_reference_that_finished_for_card_1_and_is_stopped_twice_is_refused`, `test_a_reading_refused_after_the_scoring_began_is_told_on_the_page` |
| N44, the computer's time zone            | `'localtime'` gave the zone's hour                                                              | the processes that run queries score in UTC                                                                                                            | `test_the_child_scores_in_utc_whatever_the_computers_zone`                                                                                        |
| N45, two rules without a test            | both faults stayed green                                                                        | a test for each; the rules are unchanged                                                                                                               | `test_a_reference_with_another_count_of_steps_is_refused`, and two starts of which only the first differs                                         |
| N46, "not a pinned one"                  | the same words for a commit the clone does not have                                             | it says that the commit is not in this clone, and `git fetch`                                                                                          | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`                                                                               |
| N47, the PowerShell lines                | read                                                                                            | the number is printed and set anew for each start, and anything but `True` means that nothing was changed                                              | none; not run                                                                                                                                     |

- **How often a run was read.** A reading that the command refuses after its first query shows no verdict, and its reason is kept in `refused-readings.json`. One that somebody stops half way writes nothing and shows nothing, so it is not counted. The first finished reading counts, and the command reads no run after it (section 12).
- **Found on the way, and left:** at a second start the generator itself splits `replies.jsonl` at those three characters. It then drops such a reply as broken, keeps a copy of the file, and asks that question again. No question is lost. `training/generate.py` keeps every byte.

**The 528 stored replies once more,** through this scoring path and with the computer's zone set seven hours off: every stored field of every row came back, the step counts included; 205 are right, as stored. Two rows, 518 and 973, were stopped by the 120 s wall and ended at the second go as `card-1` has them. The clock was asked before each go and was pinned.

**Planted faults.** 20, each planted on commit `a8edfed` and put back; every one turned a test red.

| Planted fault                                    | Test that failed                                                            |
| ------------------------------------------------ | --------------------------------------------------------------------------- |
| a loss as sure as a win adopts                   | `test_more_won_than_lost_and_an_exact_p_below_five_hundredths_adopts`       |
| more won than lost is enough                     | `test_more_won_than_lost_and_an_exact_p_below_five_hundredths_adopts`       |
| p compared after it is rounded                   | `test_more_won_than_lost_and_an_exact_p_below_five_hundredths_adopts`       |
| the limit at 0.06                                | `test_more_won_than_lost_and_an_exact_p_below_five_hundredths_adopts`       |
| the interval decides again                       | `test_more_won_than_lost_and_an_exact_p_below_five_hundredths_adopts`       |
| a start without a driver refused (S1)            | `test_a_start_whose_driver_was_not_recorded_is_named_on_the_page`           |
| no driver recorded at any start let through (S1) | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`         |
| another driver let through (S1)                  | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`         |
| a failed driver query not named on the page (S1) | `test_a_start_whose_driver_was_not_recorded_is_named_on_the_page`           |
| a run without a commit let through (S1)          | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`         |
| replies split at every line separator (S1)       | `test_replies_with_every_line_separator_python_knows_are_still_528`         |
| the clock not asked in the first go (N42)        | `test_a_clock_that_is_not_pinned_in_one_of_the_goes_is_refused`             |
| the clock not asked in the second go (N42)       | `test_a_clock_that_is_not_pinned_in_one_of_the_goes_is_refused`             |
| a reference stopped twice let through (N43)      | `test_a_reference_that_finished_for_card_1_and_is_stopped_twice_is_refused` |
| a reference that never finished refused (N43)    | `test_a_reference_that_finished_for_card_1_and_is_stopped_twice_is_refused` |
| a refused reading not kept (N43)                 | `test_a_reading_refused_after_the_scoring_began_is_told_on_the_page`        |
| the computer's own zone (N44)                    | `test_the_child_scores_in_utc_whatever_the_computers_zone`                  |
| a reference's steps not compared (N45)           | `test_a_reference_with_another_count_of_steps_is_refused`                   |
| only the last start compared (N45)               | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`         |
| an unknown commit called not pinned (N46)        | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`         |

## 12. The closing look at pull request 10: read once is once

30 December 2026, in the first commits of the next pull request, and still before the card was asked for. Nobody had a reply of the gate's run.

| Finding                                         | Seen first                                                                                            | What was done                                                                                                                                                                                                                                 | Test                                                                                                                                                                                                                                                                                             |
| ----------------------------------------------- | ----------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| S2, a finished reading replaced by another      | a second reading of the same run wrote over the first, with another verdict, and the page said "once" | the first finished reading counts: once `result.json` stands, the command refuses a run folder and says so. Without a folder it still draws the page again. A refused reading after a finished one can no longer be lost, since there is none | `test_the_command_goes_from_the_files_to_the_page_and_repeats_its_bytes`, `test_a_reading_refused_after_the_scoring_began_is_told_on_the_page`                                                                                                                                                   |
| S3, a reply whose process dies                  | it counted as wrong after one try, and the page said "Still stopped: 0"                               | such a row runs once more, alone, as a walled one does. Dead twice is wrong and is counted under "still stopped"; a reference dead twice refuses the reading. Entry 9's page keeps its bytes: no stored row died                              | `test_a_reply_whose_process_dies_runs_once_more_alone`, `test_a_reference_whose_process_dies_twice_is_refused`                                                                                                                                                                                   |
| N50, three rules without a test                 | the three faults stayed green                                                                         | a test for each; the rules are unchanged                                                                                                                                                                                                      | two refusals kept in `test_a_reading_refused_after_the_scoring_began_is_told_on_the_page`; an instant one second off in `test_a_clock_that_is_not_pinned_in_one_of_the_goes_is_refused`; a start without a recorded torch in `test_two_runs_made_differently_are_refused_before_a_reply_is_read` |
| N51, "a reading counts from the first query on" | read                                                                                                  | the sentence in section 11 says what is so                                                                                                                                                                                                    | none                                                                                                                                                                                                                                                                                             |
| N48, N49, N52, the steps for the home computer  | read                                                                                                  | see below                                                                                                                                                                                                                                     | `test_the_runbook_names_only_flags_and_exit_codes_the_script_has`; the rest is not run                                                                                                                                                                                                           |

**The steps for the home computer** are written anew in `docs/runbook-evening.md`, in the order one person does them once: what needs no card before the slot is asked for, the slot before the start, and a look at the stored run (528 lines, a commit, a driver) before the slot is given back. The lines against throttling are one script, `training/full-speed.ps1`. It waits for the slot file, so nobody has to catch the minute between the start and the probe.

An agent that had never seen the steps then read them as the person who does them, with the generator beside them. It found 2 places that spoil the run, 10 that cost time and 10 in the words. All are worked in but what only Windows can show. The two that spoil it:

- **A later slot.** A start in another slot under a new driver is stored in `run.json`, and then the whole run is refused. The check of the computer now comes again before a start in another slot.
- **The driver, seen from the wrong window.** The first check ran in the person's own window. The run asks from a process that Windows starts for it, which may not find `nvidia-smi`; no start would then record a driver, and starting again would not help. The command file now runs once with `--check`, started the same way, and must write `610.88`.

Not run: nothing of this was tried on Windows or in PowerShell. The Python lines of the steps ran on Linux and print what the steps say. Whether the process gets a window of its own, which `PATH` it has, and whether `full-speed.ps1` compiles there shows in steps 7 and 8, before the slot is asked for.

## 13. The review of pull request 11: the steps, once more

30 December 2026, still before the card was asked for.

| Finding                                                  | What was done                                                                                                                                                                                                                                                                                                 |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| S2, the steps ended a process by its number              | the line is gone and nothing took its place: the stub counts for three minutes and ends by itself. No other line of the runbook, and none of `training/full-speed.ps1`, ends a process. One line changes one by its number, the call against throttling. It now does so only if the process is named `python` |
| Step 7 made `check.cmd` by editing the real command file | the whole file stands there, with `--check` in it                                                                                                                                                                                                                                                             |
| `HF_HOME` was tested only by the load, in the slot       | `check.cmd` lists the model's folder, as the process that Windows starts sees it                                                                                                                                                                                                                              |
| Plain `nvidia-smi`                                       | the line with the two numbers asked for stands wherever the card is looked at; the plain command also lists what the owner has open                                                                                                                                                                           |
| `%`, the slot file, `STOP`                               | `%%` in every `.cmd`; nobody makes the slot file by hand, since the script would then call itself `BUSY`; `-ItemType File`                                                                                                                                                                                    |
| Read once more from the first line to the last           | every command stands whole: the start of the stub, the memory, the drive and a waiting restart had none. Each step says what is seen when it went well                                                                                                                                                        |

**Never run on Windows:** every PowerShell box, the three `.cmd` files and `training/full-speed.ps1`. What needs no card (steps 1 to 9) can be tried before the evening. The Python inside the boxes ran on Linux.
