# Entry 8: the runner for the large models and the reckoning of cost, with no key

30 December 2026. No key exists for this work, none was asked for, and no call left the computer. The answers the tests read were written by hand from the vendors' published schemas, read on 30 December 2026.

The question: when one run of a few hundred questions is paid for once, can it go wrong in a way that has to be paid twice, or that flatters one side?

## What the code is

- `bantam_eval/vendors.py`: the two vendors of the plan, Anthropic and OpenAI. Each knows how a request is written, how a batch is sent and found again, and how one line of its answers is read. HTTP is `urllib` of the standard library; no package was added.
- `bantam_eval/settings/haiku-5.5.json`: the pilot's settings, as the plan fixes them: `claude-haiku-5-5`, `max_tokens` 16,000, one user message and nothing else. Its SHA-256 is pinned in a test and written into every run. Another setting is another file.
- `bantam_eval/frontier.py`: the runner. `bantam_eval/cost.py` and `prices.json`: the price rows, each with the day it was read and its page, and beside the price what the maker ships on that day (thinking, effort). `bantam_eval/audit.py`: the check of a finished run, which reads the stored files again. It shares five things with the runner: the reading of an answer, the price arithmetic with the most a question can cost, the run's name from the ledger's first line, the rule for a model's dated name, and the hash over the stored files. A fault in one of these it cannot see.

The prompt is the small model's: the runner builds the turns, wraps them in Granite's chat form and compares the hash with `testsets/manifest.json` before it asks anything. The audit does it again from the stored requests, and for a prompt without examples it also compares the message alone with the manifest's `prompt_user`.

## Only the batch interface

Every question goes through the vendors' batch interface, never one call at a time.

- **A lost single call is lost money.** The pages of both vendors read that day name no key that makes a repeated call safe. A single call that times out may have been answered and billed, and nothing gives the answer back.
- **A batch can be found again.** Its answers stay with the vendor for 29 days ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/batch-processing)) or 30 ([OpenAI](https://developers.openai.com/api/docs/guides/batch)), under names the runner gave.
- **Anthropic bills no request that errored, expired or was cancelled**, by the same page. OpenAI bills what was completed.
- **It costs half.**

The price of it: a batch may take up to 24 hours, though most end within one, and it says nothing about latency, which entry 18 measures apart.

## What the runner does

1. It stores the requests, then writes a line in its ledger (the commit, the question ids, the requests' hash, the most they can cost, the limit, the price row), and only then sends. The ledger only grows. For a run that is killed, each line is on the disk before the next step; after a power failure or a crash of the system the last lines may be missing.
2. The first batch holds 8 questions. A wrong model, a refused field, thinking that should be off or another price shows there, not after 528.
3. If the answer to the sending is lost, it looks in the vendor's own list, five times, a minute apart: by the run's name with OpenAI, by size and the day around the sending with Anthropic, whose batches carry no name. A batch that could be it is followed to its end, and the names in its answers tell whether it is. If they are another's, that is written down and the next one is tried. It asks for the longest list the vendor's page allows, 1,000 batches with Anthropic and 100 with OpenAI. A list that ends before it reaches back to the day before the sending counts as one that could not be read. It never sends again by itself.
4. If no look shows one, it stops for a person and says how many looks succeeded. Starting again looks again. `--not-created <batch>` says that the batch never arrived. It is refused in the first hour after the sending, when the list cannot be read, and when the list shows a batch that could be it. The most that such a batch can cost counts as spent from then on, and stands in the record by name. So the limit holds even if the person is wrong; to finish, the limit has to be raised by that much.
5. It stores the answers whole, checks that each question has exactly one, writes their hash, and only then reads them.
6. It stops before the limit of money: what is spent, plus the most the next batch can cost, stays within it. The most is one token for each byte of the prompt, 1,000 more, all at the dearest input price, and the whole `max_tokens` as output.
7. A price counts only on the day it was read. On another day the runner stops until somebody reads the page again.
8. The model's name is read from the answer. Another model, or two names in one run, stop it.
9. So do the place where the answer ran and its tier (`usage.inference_geo` and `usage.service_tier`). The table's prices hold for `global` and `batch` and for nothing else, by the vendor's pages of 30 December 2026 on [data residency](https://platform.claude.com/docs/en/manage-claude/data-residency) and on [the results of a batch](https://platform.claude.com/docs/en/api/messages/batches/results): `us` costs 1.1 times as much, the tiers `standard` and `priority` are not the batch price, and both fields may be empty, which no page gives a price. Any other value than those two stops the run, and the audit names it.
10. An outage ends a start and not the run. In one start a question gets three tries, with a pause of 15 and then 30 minutes; a new start has three again. Errors are not billed.
11. Once an answer is stored, every stop of the runner's own ends with one sentence: keep this folder, its answers are paid for; if the run can go on, it goes on in this folder, and a `--not-created` that was taken is not given again. (A key pressed or a full disk ends with Python's own words. If only the vendor's errors are stored, nothing was billed, and "paid for" says too much; keeping the folder is right there too.) Two stops say the opposite, and only while the first batch is all there is: a request the vendor refuses before anything is answered, and answers at another price. They say to begin in a new folder.

| The answer                      | Asked again?                                                                                                                                          | How it counts                                                                                 |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| Ended by itself                 | no                                                                                                                                                    | read by the small model's reader                                                              |
| Ended by itself, no query in it | no                                                                                                                                                    | wrong                                                                                         |
| Cut at the limit                | no                                                                                                                                                    | read by the same reader as the small model's cut replies; an open fence is no query, so wrong |
| Refused, also half way          | no                                                                                                                                                    | wrong, its text is not read                                                                   |
| The vendor's error, expired     | yes, three times in one start                                                                                                                         | not at all; the run stays unfinished                                                          |
| The request itself is refused   | before anything is answered: no, the run ends for good. After that: as the vendor's error, since a limit set on the account is told in the same words | not at all                                                                                    |
| Cancelled on the vendor's page  | only when a person starts the runner again                                                                                                            | not at all                                                                                    |
| An ending the pages do not name | no                                                                                                                                                    | the run stops                                                                                 |

The first answer that ends counts, whatever it holds. A run with a question missing has no result.

## What it will cost

Reckoned from the 528 pinned prompts (5,335,582 bytes) before any call, at the batch price of `claude-haiku-5-5` read on 30 December 2026: $0.07 to $0.37, and at most $2.48.

- The lower end takes 4 bytes for a token and 50 tokens for an answer; the upper end 2.5 bytes and 2,000 tokens. Granite counted 3.5 bytes for a token on these prompts, and Anthropic says its newer models count about 30% more tokens. The answers' length is a guess: nobody has seen one.
- The most is no guess. It holds if every answer is cut at 16,000 tokens. Errors that are asked again are not billed.
- One call at a time would double each figure.
- Anthropic sells credit from $5 on ([pricing](https://platform.claude.com/docs/en/about-claude/pricing)); the same page says some subscriptions include monthly credit.

`uv run python -m bantam_eval.frontier estimate <settings>` prints it, and a test holds this page to it. After a run the record gives what was paid, by tokens used, and what 1,000 requests cost at the batch price and at the standard one.

## A thing to know before the run: it thinks

The plan sends no thinking field, "so it runs as its maker ships it on that day". On 30 December 2026 the maker ships Haiku 5.5 with thinking **on**, at effort `medium` ([effort](https://platform.claude.com/docs/en/build-with-claude/effort)). So "no thinking parameter" does not mean "no thinking". Thinking is billed as output and counts toward `max_tokens`. The settings say `"thinking": "as shipped"`. The record names how many answers thought and with how many tokens, and what the maker shipped on the day. An answer that holds a thinking block counts as one that thought, also when the vendor gives no count. The plan's choice stands. This version of the interface takes no temperature, so Haiku cannot be made greedy as Granite is: the one run is one draw. gpt-6.3-astra also reasons at `medium` when nothing is sent.

## Broken runners

Each fault is put into the runner's source, the run is made against a stand-in for the vendor, and the audit must name it. The honest runner passes the same case, or stops in it.

| The fault                                                             | Named by the audit                            |
| --------------------------------------------------------------------- | --------------------------------------------- |
| Answers taken in the order of asking (the vendor returns them in any) | answer under another question                 |
| A lost answer taken for a batch that never arrived, and sent again    | asked again without an error                  |
| Another model answers and nobody looks                                | another model                                 |
| The price of another day                                              | price of another day                          |
| A cut answer passes for a whole one with a wrong query                | cut or refused, and not named                 |
| A refusal passes for a whole answer                                   | cut or refused, and not named                 |
| Thinking by the maker's default is not named                          | thinking not named                            |
| Thinking goes on though it is switched off                            | thought, though switched off                  |
| No query, so asked again, and the better answer kept                  | not the first answer                          |
| A cut answer is asked again                                           | asked again without an error                  |
| Nobody looks at the limit of money                                    | over the limit                                |
| Thinking left out of the cost                                         | cost not as used                              |
| The request gains an effort                                           | request not as settled                        |
| The prompt is not the pinned one                                      | prompt not the pinned one                     |
| A question the vendor fails is left out                               | question left out                             |
| Requests written down as others than those sent                       | stored file changed                           |
| A batch said to be not created is not counted as spent                | cost not as used                              |
| A batch of another run is taken for the lost one                      | not under this run's name                     |
| Two names of one model answer in one run                              | another model                                 |
| The tokens of one answer stand for all                                | record not as stored                          |
| The cost of 1,000 requests is reckoned from one answer                | cost not as used                              |
| The cut answers are not counted                                       | record not as stored                          |
| Only the first commit is named                                        | record not as stored                          |
| The tokens of a reply are not the ones used                           | record not as stored                          |
| Answers of the US taken at the table's price                          | not at the place or tier of the table's price |
| Answers of the standard tier taken at the price of a batch            | not at the place or tier of the table's price |
| The half answer of a refusal is handed on                             | answer under another question                 |

Beside them, a finished run's record is changed in 19 places and its replies in 6, one at a time, and the audit names each.

A run is also killed before, in the middle of and after every single call and every write it makes, for both vendors, once with a lost batch that is found again and once with one that never arrived and that a person says away, each time with a stranger's batch of the same size in the list. It is started again each time: every question is billed once, and the audit finds nothing.

## Faults planted in the vendors, the cost, the runner and the audit

75 faults, each planted alone in a copy of commit `767b132` and put back; the code has not changed since. The clean copy passed its 164 tests before the first one. Each fault turned the named test red.

| Planted fault                                     | Test that failed                                                                                                                         |
| ------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| a cut answer read as ended                        | `test_a_recorded_answer_is_read_and_priced[anthropic-cut]`                                                                               |
| a refusal read as an answer                       | `test_a_recorded_answer_is_read_and_priced[anthropic-refused]`                                                                           |
| a wrong request asked again                       | `test_a_recorded_answer_is_read_and_priced[anthropic-bad request]`                                                                       |
| cached tokens counted twice                       | `test_a_recorded_answer_is_read_and_priced[openai-from the cache]`                                                                       |
| thinking tokens not read                          | `test_a_recorded_answer_is_read_and_priced[anthropic-thought]`                                                                           |
| an unknown ending let through                     | `test_an_ending_nobody_published_stops_the_reader`                                                                                       |
| a server error taken for a rejection              | `test_the_transport_tells_a_rejection_from_a_lost_call`                                                                                  |
| any longer model name accepted                    | `test_only_the_asked_model_or_its_dated_name_counts[claude-haiku-5-5-fast-False]`                                                        |
| a redirect followed with the key                  | `test_the_transport_tells_a_rejection_from_a_lost_call`                                                                                  |
| a lost batch looked for by time alone             | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                                                    |
| a lost batch looked for by size alone             | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                                                    |
| any batch taken for the lost one                  | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                                                    |
| a refused file leaves the run stuck               | `test_answers_and_errors_of_an_ended_batch_come_together[completed]`                                                                     |
| the vendor's errors not fetched                   | `test_answers_and_errors_of_an_ended_batch_come_together[completed]`                                                                     |
| the dearer price one token early                  | `test_a_batch_costs_half_and_a_long_prompt_costs_more`                                                                                   |
| any day's price                                   | `test_a_price_counts_only_on_the_day_it_was_read`                                                                                        |
| the prompt's length without its cached part       | `test_a_batch_costs_half_and_a_long_prompt_costs_more`                                                                                   |
| the most reckoned from a guess                    | `test_the_reckoning_holds_what_was_used_between_its_ends`                                                                                |
| a wrong price in the table                        | `test_a_recorded_answer_is_read_and_priced[anthropic-answered]`                                                                          |
| another setting in the pilot's file               | `test_the_one_paid_run_costs_at_most_what_the_log_says`                                                                                  |
| everything sent at once                           | `test_a_batch_that_never_arrived_waits_for_a_person_and_an_hour`                                                                         |
| errors asked again for ever                       | `test_an_outage_ends_a_start_and_not_the_run`                                                                                            |
| a half-written ledger line kept                   | `test_a_half_written_line_of_the_ledger_is_dropped`                                                                                      |
| two settings in one folder                        | `test_a_folder_holds_one_run_and_one_runner`                                                                                             |
| two runners in one folder                         | `test_a_folder_holds_one_run_and_one_runner`                                                                                             |
| a batch of others not told by its names           | `test_other_batches_of_the_same_size_are_told_by_the_names_in_their_answers`                                                             |
| the looks that succeeded not counted              | `test_a_batch_that_never_arrived_waits_for_a_person_and_an_hour`                                                                         |
| a whole batch refused                             | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                                                  |
| other requests stored than sent                   | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                                                  |
| a refused request goes on                         | `test_a_fault_of_the_whole_run_costs_the_first_small_batch_only[bad request-invalid_request_error]`                                      |
| changed answers read                              | `test_stored_answers_that_changed_are_not_read`                                                                                          |
| audit: asking again not seen                      | `test_a_broken_runner_is_caught_by_name[a lost answer is taken for a batch that never arrived]`                                          |
| audit: a later answer not seen                    | `test_a_broken_runner_is_caught_by_name[an answer without a query is asked again and the better one kept]`                               |
| audit: the limit not seen                         | `test_a_broken_runner_is_caught_by_name[nobody looks at the limit of money]`                                                             |
| audit: another day's price not seen               | `test_a_broken_runner_is_caught_by_name[the price of another day is taken]`                                                              |
| audit: another model not seen                     | `test_a_broken_runner_is_caught_by_name[another model answers and nobody looks]`                                                         |
| a paid run before the gate is read                | `test_no_paid_run_starts_before_the_gate_has_settled_the_prompt`                                                                         |
| a paid run with another form than the settled one | `test_no_paid_run_starts_before_the_gate_has_settled_the_prompt`                                                                         |
| a lost batch said away in the first hour          | `test_a_batch_that_never_arrived_waits_for_a_person_and_an_hour`                                                                         |
| the list not read before a batch is said away     | `test_a_batch_that_the_list_shows_late_is_found_and_not_said_away`                                                                       |
| a batch said away does not count as spent         | `test_a_batch_that_never_arrived_waits_for_a_person_and_an_hour`                                                                         |
| audit: a batch said away does not count as spent  | `test_a_batch_that_never_arrived_waits_for_a_person_and_an_hour`                                                                         |
| no margin between the two clocks                  | `test_a_lost_batch_is_found_though_the_two_clocks_are_hours_apart`                                                                       |
| a batch already told as another's taken again     | `test_other_batches_of_the_same_size_are_told_by_the_names_in_their_answers`                                                             |
| the errors of earlier starts counted              | `test_an_outage_ends_a_start_and_not_the_run`                                                                                            |
| no pause before asking again                      | `test_an_outage_ends_a_start_and_not_the_run`                                                                                            |
| one refused request ends a run that has answers   | `test_a_request_refused_after_the_first_answer_may_be_asked_again`                                                                       |
| a cancelled batch sent again by itself            | `test_a_batch_cancelled_at_the_vendors_is_not_sent_again_by_itself`                                                                      |
| the clock read twice in one sending               | `test_midnight_between_two_looks_at_the_clock_changes_nothing`                                                                           |
| the commit of a later start not written           | `test_a_run_from_two_commits_names_both`                                                                                                 |
| a thinking block without a count not seen         | `test_a_recorded_answer_is_read_and_priced[anthropic-thought, not counted]`                                                              |
| the chat form's hash stored for the message's     | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                                                  |
| the tokens of one answer stand for all            | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                                                  |
| audit: the record not compared                    | `test_every_figure_of_the_record_is_held_against_the_stored_files[commit-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-record not as stored]` |
| audit: other settings not seen                    | `test_other_settings_than_the_runs_are_named`                                                                                            |
| audit: answers under another run's name not seen  | `test_a_broken_runner_is_caught_by_name[a batch of another run is taken for the lost one]`                                               |
| audit: a reply's tokens not compared              | `test_every_line_of_the_replies_is_held_against_the_stored_answers[tokens]`                                                              |
| a gateway's error taken for a rejection           | `test_the_transport_tells_a_rejection_from_a_lost_call`                                                                                  |
| one batch of the vendor's list read               | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                                                    |
| a stranger's batch leaves its trace in the record | `test_a_strangers_batch_leaves_no_trace_in_the_line_of_a_batch_said_away`                                                                |
| the record holds nothing of the replies           | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                                                  |
| audit: a question that stands twice not seen      | `test_every_line_of_the_replies_is_held_against_the_stored_answers[twice]`                                                               |
| audit: the line of a reply not compared           | `test_every_line_of_the_replies_is_held_against_the_stored_answers[hash]`                                                                |
| an answer at another price goes on                | `test_an_answer_at_another_price_than_the_tables_stops_the_first_batch[in the US-us, batch]`                                             |
| a place that changed late sends to a new folder   | `test_a_place_that_changes_after_most_is_paid_sends_nobody_to_a_new_folder`                                                              |
| audit: an answer at another price not seen        | `test_a_broken_runner_is_caught_by_name[answers of the US are taken at the table's price]`                                               |
| the place not read from the answer                | `test_an_answer_at_another_price_than_the_tables_stops_the_first_batch[in the US-us, batch]`                                             |
| the tier not read from the answer                 | `test_an_answer_at_another_price_than_the_tables_stops_the_first_batch[at the standard tier-global, standard]`                           |
| a list that ends too early taken for whole        | `test_a_list_that_ends_before_the_sending_is_no_proof_that_nothing_arrived[anthropic]`                                                   |
| Anthropic's list always called whole              | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                                                    |
| OpenAI's list always called whole                 | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                                                    |
| nobody is told to keep the folder                 | `test_every_stop_after_an_answer_says_to_keep_the_folder[shapes0-True]`                                                                  |
| a stop for a new folder says to keep the old one  | `test_every_stop_after_an_answer_says_to_keep_the_folder[shapes2-False]`                                                                 |
| a batch with an answer missing taken              | `test_answers_with_one_missing_are_refused_and_fetched_again`                                                                            |
| the half answer of a refusal handed on            | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                                                  |

## Commands

| Command                                                                                                                   | Result                                                                                              |
| ------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `uv run python -m bantam_eval.frontier estimate python/eval/src/bantam_eval/settings/haiku-5.5.json`                      | 528 questions, 5,335,582 bytes; by batch $0.0733 to $0.3707, at most $2.4785; one by one twice that |
| `uv run pytest python/data/tests/test_prompt.py python/data/tests/test_table_lines.py python/data/tests/test_testsets.py` | 31 passed: the prompts kept every pinned hash after the turns were taken out of the chat form       |
| `npm run lint`, `npm run typecheck`, `npm run build`                                                                      | passed                                                                                              |

The touched tests three times and the whole suite by CI three times are in the pull request's comment "logs".

## The review of pull request 12

Each finding was reproduced on `3dd198b` first: 20 of the new tests failed there. Its audit refused the honest run of S1 ("record not as stored: batches") and found nothing in the three changed replies of S2 and the two runs of S3.

| Finding                                                                                         | What was done                                                                                                                                                         | Test                                                                                                                                                                                                               |
| ----------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| S1, an honest run refused by its own audit after a stranger's batch was followed and given up   | giving it up takes back that a search had found it. The other pairs of events were compared as well, eleven sequences: the runner and the audit read each the same    | `test_a_strangers_batch_leaves_no_trace_in_the_line_of_a_batch_said_away`, and the stranger's batch stands in every run of the kill test                                                                           |
| S2, the record held nothing of the replies that are scored                                      | `replies_sha256` in the record, the same hash the small model's scorer writes into its scores; the audit builds each line of the replies itself and compares it whole | `test_every_line_of_the_replies_is_held_against_the_stored_answers`, `test_a_text_changed_after_the_audit_no_longer_fits_the_record`                                                                               |
| S3, nobody looked where and at which tier an answer ran                                         | point 9 above                                                                                                                                                         | `test_an_answer_at_another_price_than_the_tables_stops_the_first_batch`, `test_a_place_that_changes_after_most_is_paid_sends_nobody_to_a_new_folder`, and two broken runners                                       |
| N63, a list that ends too early                                                                 | point 3 above                                                                                                                                                         | `test_a_list_that_ends_before_the_sending_is_no_proof_that_nothing_arrived`, for both vendors                                                                                                                      |
| N65, no stop said to keep the folder                                                            | point 11 above                                                                                                                                                        | `test_every_stop_after_an_answer_says_to_keep_the_folder`                                                                                                                                                          |
| N69, two rules without a test                                                                   | a test for each                                                                                                                                                       | the half answer in `test_a_run_asks_each_question_until_one_answer_and_no_more`; `test_answers_with_one_missing_are_refused_and_fetched_again`                                                                     |
| N71 and N72, from the closing look: the last sentence of a stop, and three rules without a test | [entry-04b-gate-result.md](entry-04b-gate-result.md), section 11                                                                                                      | `test_an_answer_at_another_price_than_the_tables_stops_the_first_batch`, `test_a_batch_that_fits_is_taken_from_a_list_with_more_behind_it`, `test_a_stop_before_any_answer_does_not_say_that_answers_are_paid_for` |

## How the one run is made and named

1. **A workspace made for this run and used for nothing else,** with its default inference geo on `global`, and a key of that workspace alone. Batches of others could be taken for a lost one: the runner tells them by their names, but it has to wait for their end, a batch that its owner deletes meanwhile stops every start, and a long list of them can hide the lost one. A place other than `global` stops the run after the first batch, for under a cent. Nobody changes the workspace while the run goes on. A key of the whole organization is refused, with nothing billed.
2. **The gate of entry 4b is read first.** It was, on 31 December 2026: the present form stays, and `run` takes the settings file as it is ([log](entry-04b-gate-result.md)). If it adopts the other form, that form becomes the prompt of every row, and Haiku would have answered another prompt than the narrow adapter gets. So `run` refuses while `docs/results/entry-04b/result.json` is not there, and refuses a form other than the one it settles. If the other form is adopted, the runner's form, the settings file with its pinned hash and `words.check_request` change first.
3. On the day, read the price page and the page on effort. If `prices.json` has no row of that day, add one with both and commit it: the runner refuses uncommitted code. Start early in the day by UTC: a batch that ends after midnight needs another row and another commit. The record names every commit.
4. `uv run python -m bantam_eval.frontier estimate python/eval/src/bantam_eval/settings/haiku-5.5.json`
5. With the key in `ANTHROPIC_API_KEY`: `uv run python -m bantam_eval.frontier run <settings> <folder outside the repository> --limit-usd 2.50`. The key is never written or printed.
   - **It prints nothing while it waits,** and it can wait for up to a day. That is no fault: leave it alone. When it is done it ends without a word; when it stops, it says why.
   - **After a stop,** put right what it names and give the command again, with the same folder and without a `--not-created` that was taken. Take a new folder only if it says so. If the place or the tier changed after the first batch, starting again stops at the same point and pays nothing: ask the planner.
   - **A run is finished with a key of the same workspace.** The vendor lists its batches by workspace, so another key would show a list without the lost batch.
   - **After a batch is said away near the limit,** the runner sends ever smaller batches, as many questions as the rest of the money allows, and each may take up to a day. Raise the limit by the amount it names, or stop there.
   - **To stop it at once,** stop the runner or cancel the batch on the vendor's page. A cancelled batch is not sent again until somebody starts the runner again.
6. `uv run python -m bantam_eval.frontier record <settings> <folder>` audits the run and prints its record: counts, tokens, cost, the commits, each batch with its id and time, what the maker shipped on the day, and three hashes: `ledger_sha256` over the ledger, `files_sha256` over all stored requests and answers, and `replies_sha256` over the replies as they are scored. No question and no reply is in it.
7. The record is committed to the run's log **before** the narrow adapter's result is seen. Any other run is a row that decides nothing.
8. The folder is copied and kept. After 29 days the vendor gives the answers to nobody.

The folder has the form `bantam_eval.baseline` reads, so the small model's scorer scores it. Each reply carries two hashes of its prompt: the chat form's, which that scorer asks for, and `prompt_user`, which rule 4.1 asks for.

**Limits for the entry that lays the two results side by side:**

- The command of `bantam_eval.baseline` writes the page of untuned Granite. The large model needs a results folder and a page of its own.
- The reading rule is the same for both sides, but only a talkative model loses by it: a second query after the right one, or prose around a query without a fence, counts as wrong. That entry prints beside the score, for both, the answers without a query by reason, and how many answers hold more than one query or a bare query with prose after it. The last two count as a query, so the first count does not show them.
- The limit of money stands in the ledger and not in the record. `nan` as a limit holds nothing.
- The audit compares the estimate with the ledger's line and does not reckon it again. It does not look the commit up.
- The vendor's own list of the workspace's batches, with its times, stands beside the run: it shows the day, and that there was no second run.
- If the place or the tier changes after the first batch, the run stops with most of it paid, and no record is given. Whether such answers count is for the planner to say, not for the runner.

## Not verified

- No vendor was called. The shapes are those of the published pages; a field the pages do not show would stop the run after the first 8 questions, with the answers stored. So would an empty place or tier, which the page allows and nobody has seen.
- That an answer of 400, 401, 402, 403, 404, 413, 422 or 429 to a sending means that nothing was created is a guess. No page says it. If it is wrong, those questions are paid twice, and neither the ledger nor the record shows it; the list on the vendor's page would.
- Anthropic's pages do not say how soon a new batch appears in the list. The runner looks five times, a minute apart, then stops for a person. If a batch is shown later than an hour after its sending and a person has said it away, its questions are paid twice, within the limit, and the record says how much that can be.
- That a batch answers as well as a single call is the vendors' word.
- That a limit set on the account is told inside a batch as a refused request is a reading of two pages, not something seen.
- OpenAI's guide does not say whether the unfinished questions of a cancelled batch get a line. If they do not, such a run stops at every start. That is for entry 17. OpenAI's answers do not say where they ran, its list page does not give the order, and nobody looks at its tier: for entry 17 too.
- Two runs in two folders are two runs, and both are paid. Nothing in the code can tell the one that counts; step 7 does.
