# Entry 6: one instant and one test for everything laid side by side

30 December 2026, after the review of pull request 10. The planner's two decisions there held for the gate's command only. Here they move to where they hold for every result. Nobody had seen an answer of a tuned model or of a large one, and nobody had a reply of the gate's run.

## 1. The instant is the scorer's

- `execute.py` opens every database through `clock.connect`, so `now` is 2026-12-29 12:00:00 UTC in every query it runs. The process that runs the query counts in UTC, whatever the computer's zone. The gate's command lost its own patch, and still asks for `now` before each go.
- A stored result names the instant: `as_of` beside the limits. `words.load` refuses a result without it, and two results with another instant are not laid side by side.
- `agreement.py` replays BIRD's own code as of the same instant, so that a query that reads the clock cannot differ between the two only because they ran at two moments. That replay was not run again here: it needs the published answers and a GitHub runner. The stored report stands. The replay pins the instant and not the zone.
- **What stays:** the strict EX leaves out a question whose reference reads the clock. The instant would allow counting it, but that would move stored results, so it is not done.

**The hashes `gate.py` pins.** Two of the four moved, `clock.py` and `execute.py`. It is no new choice: the instant and the zone are the ones the plan fixed for the gate, the gate ran the same code by its patch, and the stored rows come back (section 3).

## 2. The exact test decides with the interval

- **"Beats" and "trails"** need the interval on one side of zero **and** McNemar's exact two-sided p below 0.05, compared before it is rounded (`stats.word`).
- **The pilot's rule 4.1 (a)** is the gate's rule, by the same code (`stats.sure_gain`): more won than lost, and p below 0.05. The interval is printed and decides nothing.
- Kane's limit of ten points is another rule and is as it was.

| Won | Lost | p        | The interval alone said, of 528 | Now          |
| --- | ---- | -------- | ------------------------------- | ------------ |
| 4   | 0    | 0.125    | beats                           | matches      |
| 5   | 0    | 0.0625   | beats                           | matches      |
| 6   | 0    | 0.03125  | beats                           | beats        |
| 48  | 30   | 0.053544 | beats                           | inconclusive |
| 49  | 30   | 0.042165 | beats                           | beats        |

"Matches" for 5 to 0 is the plan's rule as it stands: its interval, 0.19 to 1.89, lies within three points.

**Red first.** The new tests on the old code: 18 failed. It printed "beats" for 4 to 0, 5 to 0 and 48 to 30, let the pilot go on for 4 to 0, answered `now` with the day of the test, and laid a result without an instant beside one with it.

## 3. Entry 9's stored rows, scored again as of the instant

**What had to be shown.** `card-1` was scored on 29 December 2026 by the real clock, and its stored scores now carry `as_of`. That is allowed only if the instant gives every stored row the same.

**What a clock can reach.** Of the 4,096 rows, 485 have a reply or a reference that calls one of SQLite's time functions, and 113 of them ask for now. The instant can change those 113 only. The other 372 calls go through the scorer's own functions with the time they name, so they are in the table too.

**What was done.** The replies, on the computer that holds them, went through the scorer of commit `5ffa52f`, whose four scoring files are the ones of this pull request. The rows of "known, no examples" went the whole way, one process a query. The others went through the same function (`run_here`) in one process that counts in UTC, without the wall's clock. Compared were status and steps of the reply and of the reference, every score, the validity and the error kinds, with what `card-1` stores.

| Part                        | Rows      | Scored again | Of those that call a time function | Of those that ask for now | Rows with a field that differs |
| --------------------------- | --------- | ------------ | ---------------------------------- | ------------------------- | ------------------------------ |
| known, no examples          | 528       | 528          | 64 of 64                           | 15 of 15                  | 0                              |
| known, worked examples      | 528       | 486          | 67 of 67                           | 15 of 15                  | 0                              |
| known, BIRD's full template | 528       | 477          | 62 of 63                           | 14 of 14                  | 0                              |
| unknown, no examples        | 1,006     | 898          | 112 of 112                         | 33 of 33                  | 0                              |
| unknown, worked examples    | 1,006     | 898          | 114 of 115                         | 34 of 35                  | 0                              |
| October, no examples        | 500       | 481          | 64 of 64                           | 1 of 1                    | 0                              |
| **All**                     | **4,096** | **3,768**    | **483 of 485**                     | **112 of 113**            | **0**                          |

- **The two left of the 485** are 973 with BIRD's full template and 175 with worked examples. Their replies call no time function and run to the step limit, so they are wrong whatever the reference gives. Their references ran again, 175's being the one that asks for now, and gave the stored status and steps.
- **The reviewer of pull request 11 did it apart from this,** with a program of their own: 795 rows of ten databases through the real scorer, all 113 that ask for now among them, and no field that differs.
- **So the rows were scored by the real clock on 29 December and are the same as of the instant.** The page of entry 9 says that such queries "count as asked at" it.
- By the real clock of 30 December one of the 113 has another score: dev 1235, "known, no examples".
- **Not scored again:** 328 rows. They are the dearest by steps; but for the two above they call no time function. The answers that trivial queries got were compared on 1,882 of the 2,034 questions, and none differs.

## 4. Planted faults

20 faults, each planted alone in a copy and put back. Each turned the named test red.

| Planted fault                                      | Test that failed                                                         |
| -------------------------------------------------- | ------------------------------------------------------------------------ |
| S2: a finished reading replaced by a second        | `test_the_command_goes_from_the_files_to_the_page_and_repeats_its_bytes` |
| S3: a dead process gets no second go               | `test_a_reply_whose_process_dies_runs_once_more_alone`                   |
| S3: a dead process not told beside a verdict       | `test_the_verdict_counts_the_rows_that_were_stopped`                     |
| N50: only the last refusal kept                    | `test_a_reading_refused_after_the_scoring_began_is_told_on_the_page`     |
| N50: the clock compared by its day                 | `test_a_clock_that_is_not_pinned_in_one_of_the_goes_is_refused`          |
| N50: a start without a recorded torch taken        | `test_two_runs_made_differently_are_refused_before_a_reply_is_read`      |
| beats by the interval alone                        | `test_beats_and_trails_need_the_interval_and_the_exact_test`             |
| trails by the interval alone                       | `test_beats_and_trails_need_the_interval_and_the_exact_test`             |
| beats by the exact test alone                      | `test_the_four_words_follow_the_plans_rule`                              |
| p of exactly 0.05 is enough                        | `test_the_four_words_follow_the_plans_rule`                              |
| a loss as sure as a win goes on                    | `test_the_pilot_goes_on_only_by_more_won_than_lost_and_the_exact_test`   |
| p rounded before it is compared                    | `test_the_pilot_goes_on_only_by_more_won_than_lost_and_the_exact_test`   |
| the limit at 0.0626                                | `test_beats_and_trails_need_the_interval_and_the_exact_test`             |
| two instants laid side by side                     | `test_two_runs_scored_under_other_limits_are_refused`                    |
| the scorer reads the real clock                    | `test_the_clock_is_pinned_in_the_process_that_runs_the_query`            |
| the scorer counts in the computer's zone           | `test_the_child_scores_in_utc_whatever_the_computers_zone`               |
| a new result does not name its instant             | `test_a_perfect_model_scores_one_hundred`                                |
| a stored result without its instant taken          | `test_a_stored_run_without_its_limits_or_its_instant_is_refused`         |
| p rounded to two decimals inside the verdict (N59) | `test_beats_and_trails_need_the_interval_and_the_exact_test`             |
| BIRD's own code replayed by the real clock (N59)   | `test_birds_own_code_is_replayed_as_of_the_instant`                      |

## 5. The review of pull request 11

| Finding                                  | What was done                                                                                                                                                           |
| ---------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| S1, section 3 was named and not there    | sections 3 and 4. The plan and the index of the logs now say what section 3 shows, and the page of entry 9 says "count as asked at" where it said "were answered as of" |
| S2 and N60, the runbook                  | [entry-04b-prompt-form.md](entry-04b-prompt-form.md), section 13                                                                                                        |
| N56, the plan's words for "inconclusive" | the interval reaches beyond 3 points, and it holds 0 or p is not below 0.05                                                                                             |
| N58, "the wall" alone                    | both sentences of the results page name a process that died as well                                                                                                     |
| N59, two faults that stayed green        | a test for each, seen red on the bent copy                                                                                                                              |

**Limits, named and not built:**

- **N54.** The gate's command looks for a finished reading when it begins. Of two begun at the same time, the later one writes over the earlier. The reading is started once, by one person; step 21 of the runbook says so.
- **N55.** The gate's command asks a query for `now` and not for the zone, so it would not notice a scorer that does not count in UTC. No reference uses `'localtime'`; 3 of the first run's 4,096 replies use it or `'utc'`, by the reviewer's count.
- **N57.** "Matches" can stand beside an interval that leaves out zero. What the site says beside it is a limit of the plan's entries 14 and 16.
