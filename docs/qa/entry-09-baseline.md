# Entry 9, first part: what the first evening on the card needs

Plan entry 9, 29 December 2026. Kane will be asked for one evening of the card, about three hours, to see what untuned Granite 4.1-3B does on the public questions. No training happens, so nothing here waits for Anthropic. This part builds everything that evening needs; the evening's scores and their page come in the second part. The runbook for the person at the card is [../runbook-evening.md](../runbook-evening.md).

## 1. What is built

- **`training/generate.py`.** It runs in the locked environment of `training/`, which exists only on the training computer.
  - It loads the pinned model once and takes the prompts by their hashes. It answers greedily, in batches of like length.
  - Each batch's replies are stored the moment the batch ends: the text, tokens in and out, seconds, why the reply ended, and the prompt's hash. A stop loses at most the running batch, and a new start goes on where the last one stopped.
  - It keeps a run record (`run.json`) and computes no score.
- **The evening's order** (`bantam_data/evening.py`). It is shared by the generator, which follows the prompts file, and the scorer, which counts the fair part.
- **`uv run python -m bantam_data prompts`.** It renders the 4,096 prompts into `.data/evening-prompts.jsonl`, which git ignores, and checks each against its pinned hash.
- **`uv run python -m bantam_eval.baseline <run folder>`.** One command: stored replies in; scores, intervals, slices and a page out, into `docs/results/entry-09/`. CI recomputes every figure from the stored scores.
- **The runbook** and the plan's amendments, each marked "Amended 29 December 2026 (entry 9, first part)":
  - a section at the top;
  - the stored replies (4);
  - the memorisation probe (4);
  - entry 9 split in two (7.1);
  - one risk (9) and one "Not verified" line (10).

## 2. The order

Every cut must leave whole answers to whole questions, and a cut part must be a fair part.

| Step | Part                                                     | Prompts | Pinned hash            |
| ---- | -------------------------------------------------------- | ------- | ---------------------- |
| 1    | the known questions, no examples                         | 528     | `prompt`               |
| 2    | the unknown questions, no examples                       | 1,006   | `prompt`               |
| 3    | the October set, no examples                             | 500     | `prompt`               |
| 4    | the known questions, worked examples                     | 528     | `prompt_examples`      |
| 5    | the unknown questions, worked examples                   | 1,006   | `prompt_examples`      |
| 6    | the extra row: the known questions, BIRD's full template | 528     | `prompt_full_template` |

- **The draw.** Within a part, questions are ordered by the SHA-256 of `bantam-evening-v1:<set>:<question id>`, not by database. The first block of 64 known questions spans all three known databases.
- **The same rank in every form.** A question has the same rank in every form. So when worked examples are cut, they cover a prefix of the questions already answered without examples, and the gain is paired on the same questions.
- **Blocks.** Questions run in blocks of 64 in that order. Within a block they are sorted by length and packed into batches.
- **What is counted.** The figures count only whole blocks from the start of a part. A cut part is reported as "264 of 528, a drawn part"; answers beyond the last whole block are stored but not counted. The bias is limited to one block: within a block, short prompts run first.

## 3. How the generator answers

**The model and settings.**

- `ibm-granite/granite-4.1-3b` at `c0650403e44e78ec0262dab1c90914c65b196c4e`, bf16, straight to the card. Its tokenizer is at the same revision.
- `HF_HUB_OFFLINE=1` and `USE_HUB_KERNELS=NO` are set by the script itself. Entry 2 needed the second, or the run failed at once.
- Greedy decoding (`do_sample=False`, one beam), left padding.
- The prompt is the rendered text, already in Granite's chat form, tokenised without extra special tokens. If the loaded model's commit is not the pinned one, the script refuses.

**The answer's limit: 1,024 tokens.**

- The longest reference query of either set is 3,690 characters (dev 188), with heavy indentation. The answer form is one code block and nothing else.
- At the 3.3 to 4 characters a token assumed for indented SQL, 1,024 tokens hold every reference.
- The script counts every reference in the model's tokens at the start and records how many would not fit with a fence. A reply cut at the limit ends with `length`; the reading rule then finds an unclosed fence and calls it no answer.

**Batches.**

- A batch takes at most 16 prompts of a block, shortest first, while (prompts) × (longest prompt + 256) stays within the token budget.
- 256 tokens is the room kept for each answer. A reply longer than that uses the margin left by the budget.

**The budget is measured, not set.**

- Before any real batch, the longest of the 4,096 prompts runs once with its answer forced to the full 1,024 tokens. That probe is not stored.
- From its peak memory comes the memory a token costs. The budget is the card's free memory after the load, less 1 GiB, at 70%.
- If even that prompt does not fit, the probe tries the median one.

**What can go wrong in a batch.**

- _It runs out of memory:_ it is halved and retried, down to one prompt, and the budget drops to 75% of the size that failed.
- _One prompt alone does not fit:_ it is stored as `out_of_memory` and scores as no answer.
- _A batch takes three times its forecast:_ likely a spill into system memory on Windows. The budget is halved.

**The guards.** Taken over from the trial's `spike_common.py` and `spike_launch.py`, reviewed; their numbers are kept.

- **The queue's slot file.** It is taken by exclusive create, with a line naming this job, the time and the process. The script holds it while its first line is that line. It gives the file back only if it is still its own, and never takes over another job's file.
- **The stop file.** A watcher thread checks it every 2 s. The model's own stopping criterion asks the watcher at every decoding step, so a stop lands within seconds: at most the prefill of the running batch plus one step.
- **`--end-by` and `--max-minutes`.** No batch starts that its forecast says would end within a minute of the end.
- **Memory and drive.**
  - The run stops if less than 2 GB of memory stays available for 30 s, or if the system drive falls under 50 GB.
  - It does not load the model with less than 66.6 GB free on the system drive. Entry 2 saw each load take 13 to 18 GB while the page file grew.
- **Priority.** Below normal on Windows.

What changed from the trial's scripts:

- **One process.** No launcher and child: the trial's author advised loading the model once.
- **The slot line** names this job only.
- **The slot file's path** is an argument.
- **No adopting** a slot left behind.
- **No path** of that computer.

**What is stored, in the run folder,** which must be outside the repository (the script refuses one inside):

- **`replies.jsonl`.** One line a reply: part, form, set, id, prompt hash, text, tokens in and out, the batch's size and seconds, the session, the time, and how it ended (`eos`, `length` or `out_of_memory`). Each batch is flushed and `fsync`ed. A torn last line is cut off at the next start, and its batch answered again.
- **`run.json`.**
  - The settings: model, revision, the answer limit, at most 16 prompts a batch, the prompts file's SHA-256 and the manifest's.
  - The commit, read from `.git`.
  - Each session: start, end, seconds, why it stopped, the library and CUDA versions, the card, the load time, the calibration, the reference token count, the forecast, and the lowest memory and drive seen.
  - A run folder started with other settings is refused.

## 4. How long, expected, and why

There are no generating figures from the trial. These estimates are arithmetic, and the first five minutes of the evening replace them.

**The inputs.**

- **Prompt length, measured:** the 4,096 prompts hold 38,668,499 characters. By part: known 5.38 M, unknown 7.68 M, October 4.33 M, known with examples 6.15 M, unknown with examples 9.66 M, extra row 5.47 M. The median known prompt is 10,833 characters, and the longest prompt 18,731.
- **Characters a token, not measured:** 3.3 to 4.0 assumed. The script counts the real tokens at the start.
- **Prefill speed:**
  - Entry 2 trained at 1,320 tokens a second at 658 tokens, and 1,153 at 6,615.
  - With LoRA, a training step is about three forward passes (forward, recompute, backward through the activations).
  - So a forward pass alone does about 3,500 to 4,000 tokens a second; 3,000 is the low case.
- **Memory:**
  - Granite's config at the pinned revision: 40 layers, 8 key-value heads of 64, bf16. That is 80 KiB of cache a token, and 3.4 billion parameters, 6.8 GB of weights.
  - The card has 12,282 MiB, of which about 1.25 GB was in use before entry 2's loads.
  - That leaves about 3.2 GB after the reserve, and a budget near 18,000 tokens at about 120 KiB a token with the prefill's activations: five or six prompts a batch.
- **Decoding:**
  - Each step reads the 6.8 GB of weights: at least 13.5 ms at the card's 504 GB/s, so 25 to 40 ms with the library's overhead.
  - A batch decodes as long as its longest reply: about 150 to 250 steps if replies are a query of 50 to 100 tokens and runaways are rare, and 1,024 when one runs away.

| Case        | Characters a token | Prefill (tokens/s) | Budget (tokens) | A step | Steps a batch | All done | By 40 min                               | By 90 min                                          | By 180 min                                         |
| ----------- | ------------------ | ------------------ | --------------- | ------ | ------------- | -------- | --------------------------------------- | -------------------------------------------------- | -------------------------------------------------- |
| optimistic  | 4.0                | 4,000              | 22,000          | 25 ms  | 180           | 89 min   | steps 1 and 2 whole, October 384 of 500 | everything                                         | everything                                         |
| middle      | 3.6                | 3,500              | 18,000          | 30 ms  | 240           | 150 min  | known 528, unknown 588 of 1,006         | steps 1 to 3 whole, known with examples 464 of 528 | everything                                         |
| pessimistic | 3.3                | 3,000              | 14,000          | 40 ms  | 350           | 332 min  | known 448 of 528                        | known whole, unknown 672 of 1,006                  | steps 1 to 3 whole, known with examples 295 of 528 |

Each case includes 2.5 minutes for the load, the token count and the probe. The deciding rows of the pilot are steps 1 and 4: version 1 and version 2 on the known questions.

- **After 40 minutes**, the evening very likely has the 528 known questions without examples. That is the first half of the comparison, and a figure with its interval on its own.
- **After 90 minutes**, it likely has all three sets without examples, and most of the known questions with examples. That is a paired gain on the questions both reached.
- **After 180 minutes**, everything but the extra row in the middle case, and all of it in the optimistic one.

The biggest unknown is how often untuned Granite writes past its query: every runaway holds its whole batch to 1,024 steps.

**The first five minutes as the measurement.**

1. The load and the token count of every prompt and reference.
2. The probe at the longest prompt: its memory, and the budget that fits with room to spare.
3. The first 100 answers: the first blocks of step 1, which count. Over all lengths, since the draw ignores length.
4. A fit of seconds per batch against padded prompt tokens and decoding steps. The fit gives `FORECAST` for 40, 90 and 180 minutes and the time for everything, and is given again every ten minutes. It also feeds the deadline rule.

## 5. What is committed, and why

BIRD is CC BY-SA 4.0; this project keeps BIRD's text out of the repository (`docs/testsets.md`).

- **The prompts:** never committed. They are rendered on the computer from the pinned files.
- **The replies:** a reply is the model's text, but it quotes BIRD's: the table and column names, the question's values, sometimes the question. So no reply text is committed.
- **What is committed** (`docs/results/entry-09/<run>/scores.json`), for each reply:
  - the prompt's hash and the SHA-256 of the reply's text;
  - the tokens, and how the reply ended;
  - the reading rule's verdict, the execution status and steps;
  - the official, strict and tolerant scores, Soft-F1, validity, refusal, and the error kinds of a wrong answer.
- **The header** carries:
  - the model, revision, settings and commit, and the start and end;
  - the card, CUDA and library versions;
  - the scorer's limits.
- **Not committed:** the run folder's memory and drive readings, and the card's use before the load. They tell what else runs on that computer.
- **The replies stay with Kane.** Anybody holding them can check them against the hashes and score them again. A test checks that a scores file holds no SQL or reply text.

Scoring needs BIRD's databases, about 1.3 GB. They are fetched once on the computer that holds the replies, after the evening, with no card. This entry's rule of "databases only on a GitHub runner" was for the build computer.

## 6. From replies to results

`uv run python -m bantam_eval.baseline <run folder> --name evening-1` does four things in turn:

1. **It checks the replies.** Every reply's prompt hash must be the manifest's.
2. **It counts the fair part:** whole blocks, as in section 2.
3. **It scores** each counted reply with entry 6's reading rule, execution and scores (4 workers).
4. **It writes** `scores.json`, then `results.json` and the page, `README.md`, for every stored run.

The page gives, for each part:

- the questions counted out of the part's total;
- official, strict and tolerant EX, with their 95% bootstrap interval (10,000 resamples, seed 20261229) and the interval over databases;
- Soft-F1, valid SQL, and no answer;
- the slices by length band, shape and evidence, on the official score.

The gains are worked examples minus none, on the known and on the unknown questions, and the extra row minus none on the known. Each is paired on the questions counted in both, with its paired interval, database interval and McNemar's p. These are pilot rows: no verdict word.

`python/eval/tests/test_baseline.py` runs the whole path on made replies to real question ids, on the made database:

- a perfect model: 100 [100, 100];
- an all-wrong model: 0, with its errors named "filter value";
- one cut after four and a half blocks: 256 counted of 288 answered, "256 of 528, a drawn part";
- a gain of 100 points paired on 192 questions.

It also checks that a reply to a prompt not in the manifest is refused, and that no text reaches the scores. A last test recomputes `results.json` and `README.md` from every committed `scores.json`; none is committed yet.

## 7. The memorisation probe waits

It is not worth its minutes on this evening, for four reasons:

1. **There is nothing to compare it with.** The plan's probe compares public questions with the private ones, and those exist only after the pilot's decision (4.1).
2. **A rate on public questions alone says little.** An exact completion of a short query can be skill as well as memory.
3. **Its prompt is not pinned.** The question plus 30% of the reference would be a new prompt form, with no hash in the manifest.
4. **It would come last.** In the middle case the evening barely finishes the rows that decide; in the pessimistic case it does not reach them.

It runs on the untuned model when the private questions exist, beside entry 17's probe of the frontier models.

## 8. Tests

**Where the stand-in is kinder than the real library:**

- **Tokens:** it counts one token per four characters, at once.
- **Memory:**
  - It runs out at a fixed token count, never by fragmentation, and leaves nothing behind.
  - The real cache grows with each reply's actual length; the stand-in charges every row the full limit.
- **Stops:** it checks the stop at every step from the first. The real model checks only after the prefill, which can take seconds for a large batch.
- **Speed:** its seconds are near zero, so the forecast's fit is tested on made timings.
- **What it does not show:**
  - a spill into system memory;
  - the page file;
  - the model's cache at a revision;
  - `torch.OutOfMemoryError`;
  - the numerical drift of batched greedy decoding: a reply can differ in a late token with the batch it ran in.

`training/test_generate.py`, 26 tests, with the stand-in in place of `torch` and `transformers`, which CI does not install:

- **The order:**
  - the six parts in order, with their counts;
  - the first block spans the three known databases;
  - the same order of questions in every form;
  - the same order from any order of the manifest.
- **A whole run** answers every prompt once, part by part, and gives the slot back.
- **Stops and resumes:**
  - a stop after 1, 2, 5, 9, 17 or 30 batches, then a new start: the stored lines are kept, every prompt is answered once, and the sessions read "stop-file" then "done";
  - a torn last line is cut off and its batch answered again;
  - the stop lands within 2 s, after one step.
- **Memory:**
  - a batch out of memory is halved, the budget lowered, and every prompt answered;
  - a prompt too long for the card alone is stored as `out_of_memory`;
  - the budget is the one the probe gives;
  - a system drive too full for the load means no load.
- **The limit:** a reply that never ends stops at the limit, as `length`.
- **The slot file:** a busy one means no load; a slot taken over mid-run stops it and is left alone.
- **Refusals:** a prompt whose hash is not in the manifest is refused before any slot or load; so is a run folder started with other settings, and a run folder inside the repository.
- **The run record:** it holds the settings, sessions, calibration, forecast and references.
- **The guards:** low memory for 30 s stops the run, but a dip does not.
- **Timing:** the deadline stops before a batch; the forecast says how far each mark gets; a block is packed by length under the budget and at most 16 a batch.
- **The runbook** names only flags and exit codes the script has, and the pinned revision.

`python/data/tests/test_evening.py`, 3 tests:

- the first prompts render to their pinned hashes;
- a prompt that does not match the manifest stops the file;
- the blocks hold 64 questions and the last one the rest.

`python/eval/tests/test_baseline.py`, 7 tests: section 6.

## 9. What the person at the card decides

- **The end time** (`--end-by`).
- **Whether to stop early** if `OUT OF MEMORY` or `SLOW batch` lines keep coming.
- **Whether to go on** another evening if the order is not finished. The same command with the same folder goes on.
- **The driver setting.** Whether to set "CUDA - Sysmem Fallback Policy" to "Prefer No Sysmem Fallback" for that Python, so an overfull batch fails and is halved instead of slowing everything. Entry 2 did not test it.

What the person does not decide: the order, the limit, the settings. They are fixed in the script and recorded.

## 10. Departures

- **The memorisation probe is not on this evening** (section 7).
- **The replies' text is not committed;** their hashes and scores are (section 5). Plan entry 9's "stored predictions" are therefore stored scores.
- **The replies are scored on the computer that holds them,** with BIRD's databases fetched there.
- **The scorer opens a database by its file URI** (`Path.as_uri()`), not `file:<path>`, so that a Windows path with backslashes, spaces or `#` opens. The entry 6 tests pass unchanged.
- **The generator and the scorer share the order** through `bantam_data/evening.py`. `generate.py` follows the prompts file and checks every hash against the manifest.
- **`--check`** checks the prompts and stops before the slot and the load.
- **The plan's "half a set" is "a drawn part" on the page,** with its count. A part cut inside a block counts the whole blocks before it.

## 11. Not verified

- **Any figure of generating on the card:** speed, memory at the longest prompt, the batch that fits, how often an untuned reply runs to its limit, characters a token.
- **The generator with the real model and library.** Every path was tested with a stand-in. In particular:
  - `transformers`' `StoppingCriteria` with a boolean tensor;
  - `dtype=` in `from_pretrained` at transformers 5.27.1;
  - `min_new_tokens` in the probe;
  - `model.config._commit_hash` as the loaded revision.
- **The scorer and `bantam_data databases` on Windows.**
- **That batched greedy decoding gives the same reply as one prompt at a time.** It need not, in bf16, and the stored batch size says which batch each reply ran in.
- **That 1,024 tokens hold every reference in Granite's tokens.** The script counts that at the start.

## 12. Gates and attacks

Run on 29 December 2026 on Linux (arm64), uv 0.14.0, Python 3.12.16, with `UV_LOCKED=1` as in CI, each command under `nice -n 10`, one at a time. While working, only the touched test files ran.

| Command             | Result                                                                         |
| ------------------- | ------------------------------------------------------------------------------ |
| `npm run lint`      | pass; `ruff`, `ruff format` and `tools/no_comments.py` read the new files      |
| `npm run typecheck` | pass; `mypy` (strict) reads 42 source files, `training/generate.py` among them |
| `npm test`          | pass: Vitest 158 tests; pytest 364 tests, of which 36 are entry 9's            |
| `npm run build`     | pass                                                                           |

The whole suite then ran three times in a row on the head; the results go in the pull request's "logs" comment.

**Attacks.** Each fault was planted in the committed tree, the named tests run, and the file restored with `git checkout`.

| Fault                                              | Result                                                             |
| -------------------------------------------------- | ------------------------------------------------------------------ |
| a new start ignores what is stored                 | red: `test_a_stop_at_any_point_resumes_where_it_stopped`           |
| a torn last line left in the file                  | red: `test_a_torn_last_line_is_dropped_and_answered_again`         |
| no halving out of memory                           | red: `test_a_batch_out_of_memory_is_halved_and_the_budget_lowered` |
| hashes not checked                                 | red: `test_a_prompt_whose_hash_is_not_in_the_manifest_is_refused`  |
| the slot file given back when another job holds it | red: `test_a_slot_lost_mid_run_stops_it_and_is_not_removed`        |
| the order sorted by database                       | red: `test_the_order_puts_whole_parts_in_the_plans_order`          |
| each form drawn on its own                         | red: the same test                                                 |
| a partial block counted                            | red: `test_a_model_cut_off_halfway_counts_only_whole_blocks`       |
| the reply's text kept in the scores                | red: `test_the_scores_hold_no_reply_or_query_text`                 |

- **A fault no test here can catch:** the stop not passed to the real model's `generate`. That line runs only with `torch` and `transformers`, which CI does not install. The stand-in checks the stop itself, so the test of the stop holds for the stand-in only. The evening's own end shows the real stop: the run record gives the moment of the stop and the last stored reply.
- **A fault that was not one:** keeping the torn bytes before parsing. The parser drops the torn line anyway; what matters is cutting it from the file, the attack above.
