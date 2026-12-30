# Entry 8: the runner for the large models and the reckoning of cost, with no key

30 December 2026. No key exists for this work, none was asked for, and no call left the computer. The answers the tests read were written by hand from the vendors' published schemas, read on 30 December 2026.

The question: when one run of a few hundred questions is paid for once, can it go wrong in a way that has to be paid twice, or that flatters one side?

## What the code is

- `bantam_eval/vendors.py`: the two vendors of the plan, Anthropic and OpenAI. Each knows how a request is written, how a batch is sent and found again, and how one line of its answers is read. HTTP is `urllib` of the standard library; no package was added.
- `bantam_eval/settings/haiku-5.5.json`: the pilot's settings, as the plan fixes them: `claude-haiku-5-5`, `max_tokens` 16,000, one user message and nothing else. Its SHA-256 is pinned in a test and written into every run. Another setting is another file.
- `bantam_eval/frontier.py`: the runner. `bantam_eval/cost.py` and `prices.json`: the price rows, each with the day it was read and its page. `bantam_eval/audit.py`: the check of a finished run, which reads the stored files again; it shares the reading of an answer and the price arithmetic with the runner, and nothing else.

The prompt is the small model's: the runner builds the turns, wraps them in Granite's chat form and compares the hash with `testsets/manifest.json` before it asks anything. The audit does it again from the stored requests, and for a prompt without examples it also compares the message alone with the manifest's `prompt_user`.

## Only the batch interface

Every question goes through the vendors' batch interface, never one call at a time.

- **A lost single call is lost money.** The pages of both vendors read that day name no key that makes a repeated call safe. A single call that times out may have been answered and billed, and nothing gives the answer back.
- **A batch can be found again.** Its answers stay with the vendor for 29 days ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/batch-processing)) or 30 ([OpenAI](https://developers.openai.com/api/docs/guides/batch)), under names the runner gave.
- **Anthropic bills no request that errored, expired or was cancelled**, by the same page. OpenAI bills what was completed.
- **It costs half.**

The price of it: a batch may take up to 24 hours, though most end within one, and it says nothing about latency, which entry 18 measures apart.

## What the runner does

1. It stores the requests, then writes a line in its ledger (the question ids, the requests' hash, the most they can cost, the limit, the price row), and only then sends. The ledger only grows, and each line is on the disk before the next step.
2. The first batch holds 8 questions. A wrong model, a refused field or thinking that should be off shows there, not after 528.
3. If the answer to the sending is lost, it looks in the vendor's own list: by the run's name with OpenAI, by time and size with Anthropic, whose batches carry no name. Exactly one match is taken. None or several stop the run for a person, and so does a list that cannot be read. It never sends again by itself.
4. It stores the answers whole, checks that each question has exactly one, writes their hash, and only then reads them.
5. It stops before the limit of money: what is spent, plus the most the next batch can cost, stays within it. The most is one token for each byte of the prompt, 1,000 more, all at the dearest input price, and the whole `max_tokens` as output.
6. A price counts only on the day it was read. On another day the runner stops until somebody reads the page again.
7. The model's name is read from the answer. Another model, or two names in one run, stop it.

| The answer                             | Asked again?             | How it counts                                                                                 |
| -------------------------------------- | ------------------------ | --------------------------------------------------------------------------------------------- |
| Ended by itself                        | no                       | read by the small model's reader                                                              |
| Ended by itself, no query in it        | no                       | wrong                                                                                         |
| Cut at the limit                       | no                       | read by the same reader as the small model's cut replies; an open fence is no query, so wrong |
| Refused, also half way                 | no                       | wrong, its text is not read                                                                   |
| The vendor's error, expired, cancelled | yes, three times at most | not at all; the run stays unfinished                                                          |
| The request itself is refused          | no                       | the run stops                                                                                 |
| An ending the pages do not name        | no                       | the run stops                                                                                 |

The first answer that ends counts, whatever it holds. A run with a question missing has no result.

## What it will cost

Reckoned from the 528 pinned prompts (5,335,582 bytes) before any call, at the batch price of `claude-haiku-5-5` read on 30 December 2026: $0.07 to $0.37, and at most $2.48.

- The lower end takes 4 bytes for a token and 50 tokens for an answer; the upper end 2.5 bytes and 2,000 tokens. Granite counted 3.5 bytes for a token on these prompts, and Anthropic says its newer models count about 30% more tokens. The answers' length is a guess: nobody has seen one.
- The most is no guess. It holds if every answer is cut at 16,000 tokens. Errors that are asked again are not billed.
- One call at a time would double each figure.
- Anthropic sells credit from $5 on ([pricing](https://platform.claude.com/docs/en/about-claude/pricing)); the same page says some subscriptions include monthly credit.

`uv run python -m bantam_eval.frontier estimate <settings>` prints it, and a test holds this page to it. After a run the record gives what was paid, by tokens used, and what 1,000 requests cost at the batch price and at the standard one.

## A thing to know before the run: it thinks

The plan sends no thinking field, "so it runs as its maker ships it on that day". On 30 December 2026 the maker ships Haiku 5.5 with thinking **on**, at effort `medium` ([effort](https://platform.claude.com/docs/en/build-with-claude/effort)). So "no thinking parameter" does not mean "no thinking". Thinking is billed as output and counts toward `max_tokens`. The settings say `"thinking": "as shipped"`, and the record names how many answers thought and with how many tokens. The plan's choice stands. gpt-6.3-astra also reasons at `medium` when nothing is sent.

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

Beside them, a run is killed before and after every single call it makes, for both vendors, and started again: every question is billed once, and the audit finds nothing. Where the kill fell between the ledger's line and the sending, the runner stops for a person, as it should.

## Faults planted in the vendors, the cost, the runner and the audit

36 faults, each planted alone in a copy of the committed code and put back. The clean copy passed its 88 tests before the first one. Each fault turned the named test red.

| Planted fault                               | Test that failed                                                                                           |
| ------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| a cut answer read as ended                  | `test_a_recorded_answer_is_read_and_priced[anthropic-cut]`                                                 |
| a refusal read as an answer                 | `test_a_recorded_answer_is_read_and_priced[anthropic-refused]`                                             |
| a wrong request asked again                 | `test_a_recorded_answer_is_read_and_priced[anthropic-bad request]`                                         |
| cached tokens counted twice                 | `test_a_recorded_answer_is_read_and_priced[openai-from the cache]`                                         |
| thinking tokens not read                    | `test_a_recorded_answer_is_read_and_priced[anthropic-thought]`                                             |
| an unknown ending let through               | `test_an_ending_nobody_published_stops_the_reader`                                                         |
| a server error taken for a rejection        | `test_the_transport_tells_a_rejection_from_a_lost_call`                                                    |
| any longer model name accepted              | `test_only_the_asked_model_or_its_dated_name_counts[claude-haiku-5-5-fast-False]`                          |
| a redirect followed with the key            | `test_the_transport_tells_a_rejection_from_a_lost_call`                                                    |
| a lost batch looked for by time alone       | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                      |
| a lost batch looked for by size alone       | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                      |
| any batch taken for the lost one            | `test_a_lost_batch_is_looked_for_by_its_time_and_size_or_by_its_name`                                      |
| a refused file leaves the run stuck         | `test_answers_and_errors_of_an_ended_batch_come_together[completed]`                                       |
| the vendor's errors not fetched             | `test_answers_and_errors_of_an_ended_batch_come_together[completed]`                                       |
| the dearer price one token early            | `test_a_batch_costs_half_and_a_long_prompt_costs_more`                                                     |
| any day's price                             | `test_a_price_counts_only_on_the_day_it_was_read`                                                          |
| the prompt's length without its cached part | `test_a_batch_costs_half_and_a_long_prompt_costs_more`                                                     |
| the most reckoned from a guess              | `test_the_reckoning_holds_what_was_used_between_its_ends`                                                  |
| a wrong price in the table                  | `test_a_recorded_answer_is_read_and_priced[anthropic-answered]`                                            |
| another setting in the pilot's file         | `test_the_one_paid_run_costs_at_most_what_the_log_says`                                                    |
| everything sent at once                     | `test_two_batches_that_could_be_the_lost_one_wait_for_a_person`                                            |
| errors asked again for ever                 | `test_a_question_the_vendor_fails_three_times_leaves_the_run_unfinished`                                   |
| a half-written ledger line kept             | `test_a_half_written_line_of_the_ledger_is_dropped`                                                        |
| two settings in one folder                  | `test_a_folder_holds_one_run_and_one_runner`                                                               |
| two runners in one folder                   | `test_a_folder_holds_one_run_and_one_runner`                                                               |
| one of several batches taken                | `test_two_batches_that_could_be_the_lost_one_wait_for_a_person`                                            |
| an unread list taken for an empty one       | `test_a_list_that_cannot_be_read_is_no_proof_that_nothing_arrived`                                         |
| a whole batch refused                       | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                    |
| other requests stored than sent             | `test_a_run_asks_each_question_until_one_answer_and_no_more[anthropic]`                                    |
| a refused request goes on                   | `test_a_fault_of_the_whole_run_costs_the_first_small_batch_only[bad request-invalid_request_error]`        |
| changed answers read                        | `test_stored_answers_that_changed_are_not_read`                                                            |
| audit: asking again not seen                | `test_a_broken_runner_is_caught_by_name[a lost answer is taken for a batch that never arrived]`            |
| audit: a later answer not seen              | `test_a_broken_runner_is_caught_by_name[an answer without a query is asked again and the better one kept]` |
| audit: the limit not seen                   | `test_a_broken_runner_is_caught_by_name[nobody looks at the limit of money]`                               |
| audit: another day's price not seen         | `test_a_broken_runner_is_caught_by_name[the price of another day is taken]`                                |
| audit: another model not seen               | `test_a_broken_runner_is_caught_by_name[another model answers and nobody looks]`                           |

## Commands

| Command                                                                                                                   | Result                                                                                              |
| ------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `uv run python -m bantam_eval.frontier estimate python/eval/src/bantam_eval/settings/haiku-5.5.json`                      | 528 questions, 5,335,582 bytes; by batch $0.0733 to $0.3707, at most $2.4785; one by one twice that |
| `uv run pytest python/data/tests/test_prompt.py python/data/tests/test_table_lines.py python/data/tests/test_testsets.py` | 31 passed: the prompts kept every pinned hash after the turns were taken out of the chat form       |
| `npm run lint`, `npm run typecheck`, `npm run build`                                                                      | passed                                                                                              |

The touched tests three times and the whole suite once are in the pull request's comment "logs".

## How the one run is made and named

1. On the day, read the price page. If `prices.json` has no row of that day, add one and commit it: the runner refuses uncommitted code, because the run names its commit.
2. `uv run python -m bantam_eval.frontier estimate python/eval/src/bantam_eval/settings/haiku-5.5.json`
3. With the key in `ANTHROPIC_API_KEY`: `uv run python -m bantam_eval.frontier run <settings> <folder outside the repository> --limit-usd 2.50`. The key is never written or printed. If it stops, the same command goes on.
4. `uv run python -m bantam_eval.frontier record <settings> <folder>` audits the run and prints its record: counts, tokens, cost and `run_sha256`, the hash over all stored requests and answers. No question and no reply is in it.
5. The record is committed to the run's log **before** the narrow adapter's result is seen. Any other run is a row that decides nothing.

The folder has the form `bantam_eval.baseline` reads, so the small model's scorer scores it.

## Not verified

- No vendor was called. The shapes are those of the published pages; a field the pages do not show would stop the run after the first 8 questions, with the answers stored.
- Anthropic's pages do not say how soon a new batch appears in the list. The runner looks five times, a minute apart, then stops for a person.
- That a batch answers as well as a single call is the vendors' word.
- Another program that sends a batch of the same size in the same account within the same minutes could be taken for the lost one. Its answers carry other names, so the runner stops when they come.
- Two runs in two folders are two runs, and both are paid. Nothing in the code can tell the one that counts; step 5 does.
