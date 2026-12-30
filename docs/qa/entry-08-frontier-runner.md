# Entry 8: the runner for the large models and the reckoning of cost, with no key

30 December 2026. No key exists for this work, none was asked for, and no call left the computer. The answers the tests read were written by hand from the vendors' published schemas, read on 30 December 2026.

The question: when one run of a few hundred questions is paid for once, can it go wrong in a way that has to be paid twice, or that flatters one side?

## What the code is

- `bantam_eval/vendors.py`: the two vendors of the plan, Anthropic and OpenAI. Each knows how a request is written, how a batch is sent and found again, and how one line of its answers is read. HTTP is `urllib` of the standard library; no package was added.
- `bantam_eval/settings/haiku-5.5.json`: the pilot's settings, as the plan fixes them: `claude-haiku-5-5`, `max_tokens` 16,000, one user message and nothing else. Its SHA-256 is pinned in a test and written into every run. Another setting is another file.
- `bantam_eval/frontier.py`: the runner. `bantam_eval/cost.py` and `prices.json`: the price rows, each with the day it was read and its page, and beside the price what the maker ships on that day (thinking, effort). `bantam_eval/audit.py`: the check of a finished run, which reads the stored files again; it shares the reading of an answer and the price arithmetic with the runner, and nothing else.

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
2. The first batch holds 8 questions. A wrong model, a refused field or thinking that should be off shows there, not after 528.
3. If the answer to the sending is lost, it looks in the vendor's own list, five times, a minute apart: by the run's name with OpenAI, by size and the day around the sending with Anthropic, whose batches carry no name. A batch that could be it is followed to its end, and the names in its answers tell whether it is. If they are another's, that is written down and the next one is tried. It never sends again by itself.
4. If no look shows one, it stops for a person and says how many looks succeeded. Starting again looks again. `--not-created <batch>` says that the batch never arrived. It is refused in the first hour after the sending, when the list cannot be read, and when the list shows a batch that could be it. The most that such a batch can cost counts as spent from then on, and stands in the record by name. So the limit holds even if the person is wrong; to finish, the limit has to be raised by that much.
5. It stores the answers whole, checks that each question has exactly one, writes their hash, and only then reads them.
6. It stops before the limit of money: what is spent, plus the most the next batch can cost, stays within it. The most is one token for each byte of the prompt, 1,000 more, all at the dearest input price, and the whole `max_tokens` as output.
7. A price counts only on the day it was read. On another day the runner stops until somebody reads the page again.
8. The model's name is read from the answer. Another model, or two names in one run, stop it.
9. An outage ends a start and not the run. In one start a question gets three tries, with a pause of 15 and then 30 minutes; a new start has three again. Errors are not billed.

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

| The fault                                                             | Named by the audit            |
| --------------------------------------------------------------------- | ----------------------------- |
| Answers taken in the order of asking (the vendor returns them in any) | answer under another question |
| A lost answer taken for a batch that never arrived, and sent again    | asked again without an error  |
| Another model answers and nobody looks                                | another model                 |
| The price of another day                                              | price of another day          |
| A cut answer passes for a whole one with a wrong query                | cut or refused, and not named |
| A refusal passes for a whole answer                                   | cut or refused, and not named |
| Thinking by the maker's default is not named                          | thinking not named            |
| Thinking goes on though it is switched off                            | thought, though switched off  |
| No query, so asked again, and the better answer kept                  | not the first answer          |
| A cut answer is asked again                                           | asked again without an error  |
| Nobody looks at the limit of money                                    | over the limit                |
| Thinking left out of the cost                                         | cost not as used              |
| The request gains an effort                                           | request not as settled        |
| The prompt is not the pinned one                                      | prompt not the pinned one     |
| A question the vendor fails is left out                               | question left out             |
| Requests written down as others than those sent                       | stored file changed           |
| A batch said to be not created is not counted as spent                | cost not as used              |
| A batch of another run is taken for the lost one                      | not under this run's name     |
| Two names of one model answer in one run                              | another model                 |
| The tokens of one answer stand for all                                | record not as stored          |
| The cost of 1,000 requests is reckoned from one answer                | cost not as used              |
| The cut answers are not counted                                       | record not as stored          |
| Only the first commit is named                                        | record not as stored          |
| The tokens of a reply are not the ones used                           | record not as stored          |

Beside them, a finished run's record is changed in 18 places, one at a time, and the audit names each.

A run is also killed before, in the middle of and after every single call and every write it makes, for both vendors, once with a lost batch that is found again and once with one that never arrived and that a person says away. It is started again each time: every question is billed once, and the audit finds nothing.

## Faults planted in the vendors, the cost, the runner and the audit

59 faults, each planted alone in a copy of the committed code and put back. The clean copy passed its 138 tests before the first one. Each fault turned the named test red. One made the runner go round for ever instead of failing; the stand-in vendor now ends such a run after 2,000 calls, and the fault is caught.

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
| a batch already told as another's taken again     | `test_a_broken_runner_is_caught_by_name[a batch of another run is taken for the lost one]`                                               |
| the errors of earlier starts counted              | `test_an_outage_ends_a_start_and_not_the_run`                                                                                            |
| no pause before asking again                      | `test_an_outage_ends_a_start_and_not_the_run`                                                                                            |
| one refused request ends a run that has answers   | `test_a_request_refused_after_the_first_answer_may_be_asked_again`                                                                       |
| a cancelled batch sent again by itself            | `test_a_batch_cancelled_at_the_vendors_is_not_sent_again_by_itself`                                                                      |
| the clock read twice in one sending               | `test_midnight_between_two_looks_at_the_clock_changes_nothing`                                                                           |
| the commit of a later start not written           | `test_a_run_from_two_commits_names_both`                                                                                                 |
| a thinking block without a count not seen         | `test_a_recorded_answer_is_read_and_priced[anthropic-thought, not counted]`                                                              |
| the chat form's hash stored for the message's     | `test_the_pilots_settings_are_the_plans`                                                                                                 |
| the tokens of one answer stand for all            | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                                                  |
| audit: the record not compared                    | `test_every_figure_of_the_record_is_held_against_the_stored_files[commit-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-record not as stored]` |
| audit: other settings not seen                    | `test_other_settings_than_the_runs_are_named`                                                                                            |
| audit: answers under another run's name not seen  | `test_a_broken_runner_is_caught_by_name[a batch of another run is taken for the lost one]`                                               |
| audit: a reply's tokens not compared              | `test_a_broken_runner_is_caught_by_name[the small model's tokens are not the ones used]`                                                 |
| a gateway's error taken for a rejection           | `test_the_transport_tells_a_rejection_from_a_lost_call`                                                                                  |
| one batch of the vendor's list read               | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                                                    |

## Commands

| Command                                                                                                                   | Result                                                                                              |
| ------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `uv run python -m bantam_eval.frontier estimate python/eval/src/bantam_eval/settings/haiku-5.5.json`                      | 528 questions, 5,335,582 bytes; by batch $0.0733 to $0.3707, at most $2.4785; one by one twice that |
| `uv run pytest python/data/tests/test_prompt.py python/data/tests/test_table_lines.py python/data/tests/test_testsets.py` | 31 passed: the prompts kept every pinned hash after the turns were taken out of the chat form       |
| `npm run lint`, `npm run typecheck`, `npm run build`                                                                      | passed                                                                                              |

The touched tests three times and the whole suite once are in the pull request's comment "logs".

## How the one run is made and named

1. **The gate of entry 4b is read first.** If it adopts the other form, that form becomes the prompt of every row, and Haiku would have answered another prompt than the narrow adapter gets. So `run` refuses while `docs/results/entry-04b/result.json` is not there, and refuses a form other than the one it settles. If the other form is adopted, the runner's form, the settings file with its pinned hash and `words.check_request` change first.
2. On the day, read the price page and the page on effort. If `prices.json` has no row of that day, add one with both and commit it: the runner refuses uncommitted code. Start early in the day by UTC: a batch that ends after midnight needs another row and another commit. The record names every commit.
3. `uv run python -m bantam_eval.frontier estimate python/eval/src/bantam_eval/settings/haiku-5.5.json`
4. With the key in `ANTHROPIC_API_KEY`: `uv run python -m bantam_eval.frontier run <settings> <folder outside the repository> --limit-usd 2.50`. The key is never written or printed. If it stops, it says why, and the same command goes on.
   - **Which key:** one of a single workspace, best a new one used for nothing else. A key of the whole organization is refused, with nothing billed. The workspace's inference is global: one set to the US costs 1.1 times the prices here, and the limit would not hold.
   - **A run is finished with a key of the same workspace.** The vendor lists its batches by workspace, so another key would show a list without the lost batch.
   - **To stop it at once,** stop the runner or cancel the batch on the vendor's page. A cancelled batch is not sent again until somebody starts the runner again.
5. `uv run python -m bantam_eval.frontier record <settings> <folder>` audits the run and prints its record: counts, tokens, cost, the commits, each batch with its id and time, what the maker shipped on the day, and two hashes: `ledger_sha256` over the ledger and `files_sha256` over all stored requests and answers. No question and no reply is in it.
6. The record is committed to the run's log **before** the narrow adapter's result is seen. Any other run is a row that decides nothing.
7. The folder is copied and kept. After 29 days the vendor gives the answers to nobody.

The folder has the form `bantam_eval.baseline` reads, so the small model's scorer scores it. Each reply carries two hashes of its prompt: the chat form's, which that scorer asks for, and `prompt_user`, which rule 4.1 asks for.

**Limits for the entry that lays the two results side by side:**

- The command of `bantam_eval.baseline` writes the page of untuned Granite. The large model needs a results folder and a page of its own.
- The reading rule is the same for both sides, but only a talkative model loses by it: a second query after the right one, or prose around a query without a fence, counts as wrong. That entry prints the answers without a query by reason beside the score, for both.

## Not verified

- No vendor was called. The shapes are those of the published pages; a field the pages do not show would stop the run after the first 8 questions, with the answers stored.
- Anthropic's pages do not say how soon a new batch appears in the list. The runner looks five times, a minute apart, then stops for a person. If a batch is shown later than an hour after its sending and a person has said it away, its questions are paid twice, within the limit, and the record says how much that can be.
- That a batch answers as well as a single call is the vendors' word.
- That a limit set on the account is told inside a batch as a refused request is a reading of two pages, not something seen.
- OpenAI's guide does not say whether the unfinished questions of a cancelled batch get a line. If they do not, such a run stops at every start. That is for entry 17.
- Two runs in two folders are two runs, and both are paid. Nothing in the code can tell the one that counts; step 6 does.
