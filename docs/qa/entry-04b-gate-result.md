# Entry 4b: the gate's run and its reading

31 December 2026. One question: does the untuned model answer better when each table's names and keys stand once more, on one line each, right before the question? The form, the rule and the way the run is read were fixed before anybody had a reply ([entry-04b-prompt-form.md](entry-04b-prompt-form.md)). The verdict decides the prompt of every later row.

## 1. The expectation, written before the reading

Written and pushed on 31 December 2026, before the command was started. Read until then: `run.json`, the progress lines of `out-1.txt`, and the hashes and line counts of the files. No reply was opened.

**I expect: 38 won, 25 lost, +2.5 points, interval about -0.6 to 5.3, p about 0.13. Not adopted.** I give one chance in three that it is adopted.

- **What the block can mend.** 101 of the first run's 528 replies ask a table for a column of another table, and 72 of them want one that is a declared key away. The block says once more, next to the question, which column stands in which table. I expect it to mend about a third of the 101, and about half of those to come out right, since such a question often has a second fault: about 15 won.
- **What any change of the prompt does.** Two sentences taken back into the prompt (BIRD's full template) changed 178 of 528 replies: 13 won, 18 lost. Three worked examples changed 487: 32 won, 55 lost. The block adds about 580 tokens right before the question, so I expect most replies to change in some word, and 20 to 25 to turn each way by that alone.
- **Together** that is about 38 to 25. The rule asks for 42 won against 25 lost.
- **What would surprise me:** more lost than won, or a gain above five points.

## 2. The run

One start on 31 December 2026, from 14:32:16 to 14:45:42 (+07). What the operator reported was checked against `run.json` and the progress lines, and agrees:

| Point                            | In the files                                                         |
| -------------------------------- | -------------------------------------------------------------------- |
| End                              | `END done status=0`, 528 of 528 replies                              |
| Commit, driver                   | `f57a2d0`, 610.88                                                    |
| Libraries, CUDA, model, revision | as in the first run; the command compares them                       |
| Prompts                          | 528, every hash in the manifest; 1,835,205 tokens, the longest 4,608 |
| Probe, budget                    | 40.86 s; 17,990 tokens throughout, no batch halved, no slow line     |
| Asked alone                      | 20 compared, 2 differ (1 of 20 in the first run)                     |
| Memory, drive at their lowest    | 10.3 GB, 72.0 GB                                                     |

**The limit on the card was changed before the start,** by the coordinator, when nothing of the run existed. The runbook asked for two readings a minute apart, under 1,500 MiB and 5% busy. It became 2,000 MiB, and then 30 readings two seconds apart: the middle under 5%, at most ten at 10% or more, none over 50%. A desktop draws for a moment now and then, so two single readings fail by chance; the busy share touches the speed of the run and not its answers. Before the start the 30 readings had a middle of 1.5%, seven at 10% or more, and 30% as the highest.

**Two starts were called off before it,** and nothing was spent:

- 14:25, the card: 3% busy in the first of the two readings, 27% in the second.
- 14:27, the memory: 1.65 GB available where 6 are asked for. Three minutes earlier it had been 14.4 GB; other programs had taken 32 GB of commit memory in between. It came back by itself.

## 3. The reading

`uv run python -m bantam_eval.gate <run folder> --first-run <first run's folder> --workers 2`, once, on the code of `main` (`2311a60`), with the dev databases fetched by the repository's own code and removed after use. It was not refused.

- **How busy the computer was.** It was to stand under a load of 6 for some minutes, and I waited half an hour for that: 59 readings, the lowest 8.9, the middle 12.4, the highest 20.2, on two processors. So the reading began at 08:21 UTC at 11.5 and ended at 08:43 at 5.5. I gave it two workers in place of four, so that each query got more of the computer.
- **What that did.** The 120 s wall stopped two rows. Both ended at the second go, alone. Every reference has the status and the count of steps that `card-1` stored.
- Nobody opened a reply before `result.json` stood; it was committed as it came (`202feab`).

## 4. The verdict, beside the expectation

|            | Expected         | Came                    |
| ---------- | ---------------- | ----------------------- |
| Won        | 38               | **24**                  |
| Lost       | 25               | **20**                  |
| Difference | +2.5 [-0.6, 5.3] | **+0.76 [-1.70, 3.22]** |
| p          | 0.13             | **0.65**                |
| Adopted    | no               | **no**                  |

The page with every number is [results/entry-04b](../results/entry-04b/README.md). I was right about the verdict and wrong about the way there:

- I expected most replies to change in some word. Only 228 of 528 did.
- I expected the block to mend a third of the 101 replies with a column of another table, about half of them to come out right. It mended 40, and 13 came out right.
- I did not expect that it would make 24 new ones of the same kind.

## 5. Why the two forms differ

All 44 questions that changed sides were read, the old and the new query beside the reference. Each stands in one row.

| What changed                                                                                              | Won, by question id                                                       | Lost, by question id                           |
| --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- | ---------------------------------------------- |
| A column asked of a table that does not have it: gone / new                                               | 13: 364, 409, 521, 522, 850, 857, 881, 1003, 1156, 1181, 1221, 1248, 1293 | 8: 360, 410, 879, 1155, 1157, 1175, 1230, 1238 |
| A table that was missing or not tied to the question, without an error: joined / left out or tied wrongly | 2: 383, 848                                                               | 3: 495, 505, 932                               |
| Which of two tables with the same column is read                                                          | 2: 893, 995                                                               | 1: 941                                         |
| Rows counted, or the things they stand for                                                                | 3: 1223, 1256, 1283                                                       | 1: 386                                         |
| The columns returned: one left out, two made into one, another order                                      | 0                                                                         | 3: 892, 988, 993                               |
| The condition or the formula                                                                              | 2: 864, 940                                                               | 4: 415, 847, 1007, 1015                        |
| Syntax, or a function SQLite does not have                                                                | 2: 1178, 1257                                                             | 0                                              |
| **All**                                                                                                   | **24**                                                                    | **20**                                         |

**The block does what it is for, in both directions.** By SQLite's own error, counted over all 528:

- Before, 101 replies ask a table for a column of another table (the count of entry 9). Now 85 do. 40 are mended and 24 are new.
- **Of the 40 mended,** 13 are right now; 24 run and give other rows; 3 fail in another way. One of the 13 is right by accident: it leaves out a condition the question asks for, and the reference, which has no brackets around its OR, hardly uses that condition either.
- **Of the 24 new ones,** 8 were right before, and 16 were wrong before too.
- 40 against 24 is not sure either (exact two-sided p 0.060). The other changes, 11 won and 12 lost, cancel out.

**The model joins more.** Of the 493 pairs of queries that can be parsed, 45 use more tables than before and 21 fewer. Where it uses more, 13 were won and 1 lost; where it uses fewer, 1 won and 10 lost. It uses exactly the reference's tables 327 times, before 309. This was found by looking, after the verdict and among several counts, so it is a hint for a later form and proves nothing.

**Three of the changes hang on the reference and not on the model.** Two tables hold points, and the questions do not say which is meant. The references of two won questions read one of them, that of a lost question the other.

## 6. The measure, by a second way

Twenty of the 44 were drawn by a hash (SHA-256 of `bantam-gate-by-hand-v1:<id>`, the first twenty): 383, 1248, 386, 1221, 879, 410, 1256, 848, 1230, 941, 988, 892, 1223, 1156, 847, 364, 521, 881, 850, 495. For each, the reference, the old and the new query ran in plain `sqlite3` with no code of this repository, in another version of SQLite (3.45.1, the scorer's is 3.55.0), and I compared the rows and read them. **All 20 agree with the stored scores, both forms.**

## 7. Two of twenty replies change when asked alone

The generator asks twenty questions a second time, each alone and not in a batch. Two came back with another text, one of twenty in the first run. The numbers inside the model differ a little with the batch, and now and then a word tips.

- The new prompts are longer, so they were packed into other batches than the old ones. Some of the 228 changed replies would have changed without the block.
- **How many:** 2 of 20 is 10%, and could be anything from 1% to 32%. Ten percent of 528 are about 53 replies. Of the changed replies, 44 of 228 changed sides, about one in five; so about 10 questions would change sides by the batches alone, some won and some lost, and the difference of the two would lie about 3 to either side of zero.
- **The difference found is 4 questions.** That is the size the batches alone can make. It is no evidence of a small gain.

## 8. What is odd

- **The strict score points the other way:** 18 won and 21 lost, 174 right against 177. It decides nothing. Five of the 24 won are right by BIRD's official score only: their new joins bring the same row several times, which that score does not see and the strict one does. Of the 20 lost it was one.
- Nothing else. The run was not refused, no reference ran otherwise, and no reply was cut.

## 9. What this does not say

- **One model, untuned:** Granite 4.1-3B. A model tuned on prompts with the block could learn to use it; that was not asked.
- **Three databases,** all from BIRD's public development questions, and the difference is not the same in them: 5 to 6, 9 to 9 and 10 to 5.
- **One draw.** Greedy, so the same prompt in the same batch gives the same reply; section 7 says how much the batches move.
- **The form was chosen by looking at the failures of these same questions.** That could only have flattered it.
- **It does not say that the present prompt is good.** The block adds and replaces nothing. A shorter layout, or one without the long descriptions, stays untried (section 4 of [the form's log](entry-04b-prompt-form.md)).
- The power was named before the run: a true gain under about 3 points would probably not be adopted. A gain of 1 or 2 points is neither shown nor excluded: the interval goes from -1.7 to 3.2.

## 10. What follows

- **The present form stays the prompt of every later row:** the training pairs, the narrow and the general adapter, and Haiku 5.5. No base row is measured again.
- The paid run may start as far as the gate goes: `run` takes the settings file as it is (`"form": "no examples"`).
- **It costs what was reckoned:** $0.07 to $0.37, and at most $2.48, by the batch price read on 30 December 2026 ([entry-08-frontier-runner.md](entry-08-frontier-runner.md)). The vendor's page had the same price on 31 December. On the day of the run a price row of that day is needed.

## 11. What changed in the code

- The page of the gate says the verdict in its first sentence and what follows in its second, and has two tables, by database and by what the reply does. It is drawn from the stored rows, so CI recomputes it. `result.json` keeps the bytes the reading wrote.
- **N71:** the runner's last sentence told a person to start again with the same command. That was wrong when the place or the tier changed after the first batch, and after `--not-created`. It now says to keep the folder, that the run goes on there if it can go on, and that a `--not-created` that was taken is not given again.
- **N72:** three rules had no test and have one: a refusal and a cut answer at another price stop the run; a batch that fits is taken from a list with more behind it; a stop before any answer does not say that answers are paid for.
- **N61, N62 and both operators' reports** are worked into [the runbook](../runbook-evening.md).

**Planted faults.** Eight, each planted alone in a copy and put back; each turned the named test red.

| Planted fault                                                  | Test that failed                                                         |
| -------------------------------------------------------------- | ------------------------------------------------------------------------ |
| a refusal or a cut answer at another price goes on             | `test_an_answer_at_another_price_than_the_tables_stops_the_first_batch`  |
| a batch that fits is not taken from a list with more behind it | `test_a_batch_that_fits_is_taken_from_a_list_with_more_behind_it`        |
| "keep this folder", said before any answer                     | `test_a_stop_before_any_answer_does_not_say_that_answers_are_paid_for`   |
| the old sentence, with "the same command"                      | `test_every_stop_after_an_answer_says_to_keep_the_folder`                |
| won and lost exchanged in the page's tables                    | `test_the_command_goes_from_the_files_to_the_page_and_repeats_its_bytes` |
| a lost question listed under what its old reply did            | the same                                                                 |
| every database given all questions                             | the same                                                                 |
| the page's second sentence says the opposite of the first      | the same                                                                 |

## 12. Not verified

- **The causes were read by one reader,** the one who wrote the expectation. The counts by SQLite's error and by tables are from a program; the seven rows of the table in section 5 are judgement, and the ids stand there so that anybody can check them.
- **How much the batches moved** is reckoned from twenty replies. Nobody ran the old prompt in other batches.
- **In the runbook,** three things were written after the run and have not been tried on Windows: the loop that takes the 30 readings of the card, the inner quotes for a path with a space in step 12, and steps 15 and 16.
