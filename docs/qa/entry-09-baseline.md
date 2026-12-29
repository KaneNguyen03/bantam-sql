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
- The prompt is the rendered text, already in Granite's chat form, tokenised without extra special tokens. The loaded revision is read from the path of the cached `config.json` (`huggingface_hub.try_to_load_from_cache`): `model.config._commit_hash` is always empty in transformers 5.27.1, the rehearsal found. If the revision is not the pinned one, or cannot be read, the script refuses.

**The answer's limit: 1,280 tokens.** Raised from 1,024 after the rehearsal.

- The rehearsal counted every reference with the real tokenizer. The longest is dev 55: 1,016 tokens (3,388 characters), and 1,021 as an answer with its fence and end token. So 1,024 held it with three to spare.
  - Next come dev 188 (995 tokens; the longest in characters), 183 (908), 146 (902) and 111 (863). The median is 56, and the 99th percentile 667.
- 1,280 holds the longest with 259 to spare, so a right answer written a quarter longer than the reference is not cut.
- **The cost falls on runaways only,** each holding its batch to the limit. In the middle case of section 4, the whole order takes:
  - with no runaways, 114 min at any limit;
  - with 2% of replies running away, 148 min at 1,024, 158 at 1,280 and 168 at 1,536;
  - with 5%, 193, 216 and 239 min.
- 1,536 would cost the deciding rows at 90 minutes more than it buys, so it is not taken.
- The script counts every reference in the model's tokens at the start and records how many would not fit with a fence. A reply cut at the limit ends with `length`; the reading rule then finds an unclosed fence and calls it no answer.

**Batches.**

- A batch takes at most 16 prompts of a block, shortest first, while (prompts) × (longest prompt + 256) stays within the token budget.
- 256 tokens is the room kept for each answer. A reply longer than that uses the margin left by the budget.

**The budget is measured, not set.**

- Before any real batch, the longest of the 4,096 prompts (5,412 tokens) runs once with its answer forced to the full 1,280 tokens. That probe is not stored.
- From its peak memory comes the memory a token costs. The budget is the card's free memory after the load, less 1 GiB, at 70%.
- If even that prompt does not fit, the probe tries the median one.

**What can go wrong in a batch.**

- _It runs out of memory:_ it is halved and retried, down to one prompt, and the budget drops to 75% of the size that failed. The budget never falls below what the largest prompt of that batch needs alone.
- _One prompt alone does not fit:_ it is tried once more, since a failure can be passing. If it fails again, it is not stored: it is counted in the session (`out_of_memory_rows`), and the next start asks it again. A batch with no prompt answered, after the longest prompt fitted alone in the calibration, ends the run as `out-of-memory` (22). Before the rehearsal, one passing failure lowered the budget to one prompt a batch for the rest of the night.
- _A batch takes three times what its own decoding steps predict:_ likely a spill into system memory on Windows. The budget is halved, and that batch stays out of the speed fit.
  - Before the rehearsal, a batch was judged by the mean steps. A batch holding one reply at the limit then looked slow, and with 1 to 3% runaways the budget fell to one prompt a batch, the rehearsal's simulation showed.
- _The budget grows back:_ after ten calm batches it grows by a quarter, up to the measured budget.

**The guards.** Taken over from the trial's `spike_common.py` and `spike_launch.py`, reviewed; their numbers are kept.

- **The queue's slot file.**
  - It is taken by exclusive create, with a line naming this job, the time and the process.
  - The script holds it while its first line is that line; two failed reads in a row, not one, mean it is lost (a tool holding the file open reads as empty).
  - It gives the file back only if it is still its own, retrying five times if the file is held open, and never takes over another job's file.
- **The stop file.** `STOP`, or `STOP.txt`, which a file manager makes when extensions are hidden. A watcher thread checks it every 2 s. The model's own stopping criterion asks the watcher at every decoding step, so a stop lands within seconds: at most the prefill of the running batch plus one step.
- **`--end-by` and `--max-minutes`.** They are looked at before the load: with less than six minutes left, nothing is loaded. No batch starts that its forecast says would end within a minute of the end.
- **Memory and drive.**
  - The run stops if less than 2 GB of memory stays available for 30 s, or if the system drive stays under 25 GB for 30 s.
  - It does not load the model with less than 41.6 GB free on the system drive (25 GB plus the 16.6 GB the load may take). Entry 2 saw each load take 13 to 18 GB while the page file grew.
  - Decided 29 December 2026 by the planner, before the run: the floor is 25 GB, not the trial's 50 GB, which was the trial's own margin. 25 GB left after the page file has grown is enough for Windows, and the guard keeps watching. The training computer's drive had 37 to 51 GB free in the rehearsal, under the old 66.6 GB.
- **Priority.** Below normal on Windows.
- **Errors.** Any error, a failed load among them, ends as a named stop (`error: <kind>: <message>`, exit 22). The slot is given back and `run.json` saved. Before the rehearsal such an error printed "END None status=0" and then a traceback.
- **Saving.** `run.json` is saved through a temporary file, retried five times if it is held open. If it still cannot be saved, it is written beside it as `run-unsaved-<time>.json`.

What changed from the trial's scripts:

- **One process.** No launcher and child: the trial's author advised loading the model once.
- **The slot line** names this job only.
- **The slot file's path** is an argument.
- **No adopting** a slot left behind.
- **No path** of that computer.

**What is stored, in the run folder,** which must be outside the repository (the script refuses one inside):

- **`replies.jsonl`.** One line a reply: part, form, set, id, prompt hash, text, tokens in and out, the batch's size and seconds, the session, the time, and how it ended (`eos` or `length`). A row that ran out of memory is not stored. Each batch is flushed and `fsync`ed. At the next start every whole line is kept and any broken one dropped. A copy of the file as it was is kept first, and a byte-order mark is read. A torn last line's batch is answered again. Before the rehearsal, a byte-order mark emptied the file, and a broken middle line dropped every line after it.
- **`run.json`.**
  - The settings: model, revision, the answer limit, at most 16 prompts a batch, the prompts file's SHA-256 and the manifest's. The hashes are taken with line ends made LF, so a checkout with CRLF line ends does not change them.
  - The commit, read from `.git`.
  - Each session: start, end, seconds, why it stopped, the library and CUDA versions, the card, the load time, the calibration, the reference token count, the forecast, and the lowest memory and drive seen.
  - A run folder started with other settings is refused.
- **`alone.jsonl` and `alone` in `run.json`.** After the first 100 answers, twenty replies that ran in a batch are generated again one at a time, and their texts compared. In bf16 the logits drift by about 0.01 between a prompt alone and in a batch, the rehearsal measured, so a reply can depend on its batch. The count of differing replies says how much; each stored reply keeps its batch size. A prompt that runs out of memory alone is counted apart and skipped: the check never ends the run.

## 4. How long, expected, and why

There are no generating figures from the trial. These estimates are arithmetic, and the first five minutes of the evening replace them. The token counts are now measured: the rehearsal counted every prompt with the real tokenizer.

**The inputs.**

- **Prompt length, measured:** the 4,096 prompts hold 38,668,499 characters. By part: known 5.38 M, unknown 7.68 M, October 4.33 M, known with examples 6.15 M, unknown with examples 9.66 M, extra row 5.47 M. The median known prompt is 10,833 characters, and the longest prompt 18,731.
- **Tokens, measured by the rehearsal:** 10,776,446, or 3.588 characters a token. By part: known 3.521 (median 2,904 tokens), unknown 3.571 (2,098), October 3.577 (2,174), known with examples 3.595 (3,242), unknown with examples 3.672 (2,481, the longest 5,412), extra row 3.537 (2,940).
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
  - A batch decodes as long as its longest reply: about 150 steps if replies are a query of 50 to 100 tokens, and the limit, 1,280, when one runs away.
  - The share of replies that run away is not known, so the table gives 0%, 2% and 5%.

Measured tokens, a limit of 1,280; minutes for the whole order, then what each mark reaches (K known, U unknown, O October, KE and UE with worked examples, F the extra row):

| Case        | Prefill (tokens/s) | Budget (tokens) | A step | Runaways | All done | By 40 min   | By 90 min           | By 180 min           |
| ----------- | ------------------ | --------------- | ------ | -------- | -------- | ----------- | ------------------- | -------------------- |
| optimistic  | 4,000              | 22,000          | 25 ms  | 0%       | 90       | K, U, O 380 | everything          | everything           |
| optimistic  | 4,000              | 22,000          | 25 ms  | 2%       | 126      | K, U 800    | K, U, O, KE, UE 379 | everything           |
| middle      | 3,500              | 18,000          | 30 ms  | 0%       | 114      | K, U 959    | K, U, O, KE, UE 697 | everything           |
| middle      | 3,500              | 18,000          | 30 ms  | 2%       | 158      | K, U 500    | K, U, O, KE 336     | everything           |
| middle      | 3,500              | 18,000          | 30 ms  | 5%       | 216      | K, U 192    | K, U, O 235         | all but UE 128 and F |
| pessimistic | 3,000              | 14,000          | 40 ms  | 2%       | 225      | K, U 175    | K, U, O 179         | K, U, O, KE, UE 743  |
| pessimistic | 3,000              | 14,000          | 40 ms  | 5%       | 306      | K 495       | K, U 714            | K, U, O, KE 412      |

Each case includes 2.5 minutes for the load, the token count and the probe, and leaves out the two minutes of the alone check. K and KE are version 1 and version 2 on the known questions. K is the base of each version's gain, and KE is a row for comparison; neither decides a part of the pilot's rule.

- **After 40 minutes**, the evening has the 528 known questions without examples in every case but the worst. That is the first half of the comparison, and a figure with its interval on its own.
- **After 90 minutes**, it has the three sets without examples in most cases, and part or all of the known questions with examples. That gives a paired gain on the questions both reached.
- **After 180 minutes**, everything in the middle case with up to 2% runaways.

The biggest unknown is still how often untuned Granite writes past its query.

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

Scoring needs BIRD's databases, about 1.5 GB for each of the two sets it reads. They are fetched once on the computer that holds the replies, after the evening, with no card. This entry's rule of "databases only on a GitHub runner" was for the build computer.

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
- the slices by length band, shape and evidence, on the official score;
- the rows the 120 s wall stopped, part by part. The wall depends on the computer, so those rows are run again on a second machine before the figures are final (the review of pull request 6, N2). `words.verdict` counts them too (`walled`).

The gains are worked examples minus none, on the known and on the unknown questions, and the extra row minus none on the known. Each is paired on the questions counted in both, with its paired interval, database interval and McNemar's p. These are pilot rows: no verdict word.

`python/eval/tests/test_baseline.py` runs the whole path on made replies to real question ids, on the made database:

- a perfect model: 100 [100, 100];
- an all-wrong model: 0, with its errors named "filter value";
- one cut after four and a half blocks: 256 counted of 288 answered, "256 of 528, a drawn part";
- a gain of 100 points paired on 192 questions.

It also checks that a reply to a prompt not in the manifest is refused, that no text reaches the scores, and that the page counts the rows the wall stopped. A last test recomputes `results.json` and `README.md` from every committed `scores.json`; none is committed yet.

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
  - Its passing failure comes once, on the prompt the test names; a real one comes when it likes.
- **Stops:** it checks the stop at every step from the first. The real model checks only after the prefill, which can take seconds for a large batch.
- **Speed:** its seconds come from a made clock that grows with the steps and the prefill, exactly linear. Real batches scatter around their forecast.
- **Files held open:** a held file is made by refusing `unlink` and `replace` a set number of times. Windows holds a file for as long as the other program keeps it.
- **What it does not show:**
  - a spill into system memory;
  - the page file;
  - the model's cache at a revision;
  - `torch.OutOfMemoryError`;
  - the numerical drift of batched greedy decoding: a reply can differ in a late token with the batch it ran in.

`training/test_generate.py`, 49 tests, with the stand-in in place of `torch` and `transformers`, which CI does not install:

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
- **What the rehearsal found:**
  - replies at the limit do not shrink the budget;
  - a slow batch halves it, and it grows back;
  - the budget never falls below one prompt;
  - a one-row failure is tried once more;
  - a late error and a load error end as named stops;
  - a loaded revision that is not the pinned one, or none, is refused;
  - an end time too near stops before the load;
  - one unreadable read of the slot file is not a loss;
  - the slot and the run record survive a file held open, and a file held for good is reported, with nothing lost;
  - the store reads a byte-order mark, keeps every whole line and a copy;
  - `STOP.txt` stops the run;
  - twenty prompts are answered alone and compared, with and without a drift;
  - the manifest's hash is the same with either line end;
  - a load starts at 41.7 GB free on the system drive and not at 41.5;
  - an out of memory in the alone check does not end the run.

`python/data/tests/test_evening.py`, 3 tests:

- the first prompts render to their pinned hashes;
- a prompt that does not match the manifest stops the file;
- the blocks hold 64 questions and the last one the rest.

`python/eval/tests/test_baseline.py`, 8 tests: section 6.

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
- **An answer may be 1,280 tokens,** not 1,024 (section 3).
- **The computer-specific parts of the rehearsal** stay out of the repository: the folders, the drives and their free space, and what else uses the card. They went to the coordinator in a note.

## 11. Not verified

- **Anything on the card:**
  - the 6.8 GB load and the page file's growth;
  - real CUDA out-of-memory errors and fragmentation;
  - the probe's real peak and the budget it gives;
  - prefill and step speeds, and the forecast's fit;
  - how often untuned Granite runs away;
  - the bf16 drift on real logits;
  - the stop during a long prefill;
  - Ctrl+C during generation;
  - the memory guard under a real load;
  - the driver's fallback setting.
- **What the rehearsal did show, on the training computer.** It ran the generator with the real libraries, a tiny random Granite and the real tokenizer, on a processor, without the card. What held:
  - `dtype=`, `min_new_tokens` and the boolean `StoppingCriteria`;
  - left padding and the mask;
  - the hashes on Windows, and a checkout with CRLF line ends;
  - the stops, the resume and the refusals.

  What it found is fixed above. Rows of one batch ending at different steps, and the stop latency during a prefill, were not shown.

- **The revision read from the cache path** (`try_to_load_from_cache`) is not run here; the rehearsal's finding that `_commit_hash` is empty is.
- **The scorer and `bantam_data databases` on Windows.**

## 12. Gates and attacks

Run on 29 December 2026 on Linux (arm64), uv 0.14.0, Python 3.12.16, with `UV_LOCKED=1` as in CI, each command under `nice -n 10`, one at a time. While working, only the touched test files ran.

| Command             | Result                                                                         |
| ------------------- | ------------------------------------------------------------------------------ |
| `npm run lint`      | pass; `ruff`, `ruff format` and `tools/no_comments.py` read the new files      |
| `npm run typecheck` | pass; `mypy` (strict) reads 43 source files, `training/generate.py` among them |
| `npm test`          | pass: Vitest 158 tests; pytest 421 tests, of which 60 are entry 9's            |
| `npm run build`     | pass                                                                           |

The whole suite then ran three times in a row on the head; the results go in the pull request's "logs" comment.

**Attacks.** Each fault was planted in the committed tree, the named tests run, and the file restored with `git checkout`.

| Fault                                                                   | Result                                                                                  |
| ----------------------------------------------------------------------- | --------------------------------------------------------------------------------------- |
| a new start ignores what is stored                                      | red: `test_a_stop_at_any_point_resumes_where_it_stopped`                                |
| a torn last line left in the file                                       | red: `test_a_torn_last_line_is_dropped_and_answered_again`                              |
| no halving out of memory                                                | red: `test_a_batch_out_of_memory_is_halved_and_the_budget_lowered`                      |
| hashes not checked                                                      | red: `test_a_prompt_whose_hash_is_not_in_the_manifest_is_refused`                       |
| the slot file given back when another job holds it                      | red: `test_a_slot_lost_mid_run_stops_it_and_is_not_removed`                             |
| the order sorted by database                                            | red: `test_the_order_puts_whole_parts_in_the_plans_order`                               |
| each form drawn on its own                                              | red: the same test                                                                      |
| a partial block counted                                                 | red: `test_a_model_cut_off_halfway_counts_only_whole_blocks`                            |
| the reply's text kept in the scores                                     | red: `test_the_scores_hold_no_reply_or_query_text`                                      |
| After the rehearsal: a batch judged by the mean steps                   | red: `test_replies_that_run_to_the_limit_do_not_shrink_the_budget`                      |
| the budget never grows back                                             | red: `test_a_slow_batch_halves_the_budget_and_it_grows_back`, and the budget's own test |
| a one-row out of memory not tried again                                 | red: `test_a_one_row_out_of_memory_is_tried_once_more`                                  |
| the budget below one prompt                                             | red: `test_the_budget_never_falls_below_one_prompt_and_grows_back_after_calm`           |
| other errors not caught                                                 | red: `test_a_late_error_ends_as_a_named_stop`, `test_a_load_error_ends_as_a_named_stop` |
| the end time looked at only after the load                              | red: `test_an_end_time_too_near_stops_before_the_load`                                  |
| one unreadable read is a lost slot                                      | red: `test_one_unreadable_read_of_the_slot_is_not_a_loss`                               |
| the slot release not retried                                            | red: `test_the_slot_and_the_record_survive_a_file_held_open`                            |
| the run record's save not retried                                       | red: the same test                                                                      |
| the store reads no byte-order mark                                      | red: `test_repair_reads_a_bom_keeps_good_lines_and_a_copy`                              |
| `STOP.txt` not looked at                                                | red: `test_stop_txt_stops_the_run_as_stop_does`                                         |
| no alone check                                                          | red: `test_twenty_prompts_are_answered_alone_and_compared`                              |
| a revision that cannot be read passes                                   | red: `test_a_loaded_revision_that_is_not_the_pinned_one_is_refused`                     |
| the manifest hashed with its line ends                                  | red: `test_the_manifest_hash_is_the_same_from_either_line_ending`                       |
| After the review of pull request 6: the verdict does not count the wall | red: `test_the_verdict_counts_the_rows_the_wall_stopped`                                |
| the page does not count the wall                                        | red: `test_the_page_counts_the_rows_the_wall_stopped`                                   |
| Before the run: the trial's 50 GB floor back                            | red: `test_the_drive_floor_lets_a_load_start_at_forty_two_gigabytes`                    |
| an out of memory in the alone check not caught                          | red: `test_an_out_of_memory_in_the_alone_check_does_not_end_the_run`                    |

- **A fault no test here can catch:** the stop not passed to the real model's `generate`. That line runs only with `torch` and `transformers`, which CI does not install. The stand-in checks the stop itself, so the test of the stop holds for the stand-in only. The evening's own end shows the real stop: the run record gives the moment of the stop and the last stored reply.
- **A fault that was not one:** keeping the torn bytes before parsing. The parser drops the torn line anyway; what matters is cutting it from the file, the attack above.

## 13. The rehearsal, and the review of pull request 6

- **The review of pull request 6** came first and was taken in from branch 6: its reading rule, the both-missing rule, the stored request, the alternatives as edits, temporary data in memory and the byte cap. Its N2 is in this entry: the verdict and the page count the rows the 120 s wall stopped, and the plan says they run again on a second machine.
- **The rehearsal.** On 29 December 2026 the coordinator rehearsed this script on the training computer, with the real libraries and a tiny random Granite, without the card. Its findings are fixed here, each with a test against the stand-in:
  1. **The slow-batch rule:** judged by the batch's own steps, the budget growing back.
  2. **Out of memory:** a one-row failure tried once more, the budget never under one prompt.
  3. **The limit:** 1,280, with what it costs.
  4. **Nothing lost:**
     - a named stop for any error;
     - the end time looked at before the load;
     - two reads before a slot is lost;
     - the release and the save surviving a file held open;
     - the store keeping a copy and reading a byte-order mark.
  5. **The revision:** from the cache path.
  6. **`STOP.txt`.**
  7. **The runbook:** by the rehearsal's list, as far as it holds for any computer.
  8. **Twenty prompts alone against batched.**
  9. **The time:** from the measured tokens.
- **Also from the rehearsal:**
  - the tokens are counted 256 prompts at a time (one call for all 4,096 took about 1.5 GB);
  - the manifest's hash does not change with line ends.

## 14. Before the run: the drive floor and the attack on the script

On 29 December 2026, before the measuring run, the planner set the drive floor at 25 GB (section 3). Three readers then attacked the script at `950b2b4`, each claim tried by a second reader. Seven changes came out of it, in the last commit before the run.

1. **Recovery after an out-of-memory error runs after the `except`,** in `attempt`, `calibrate` and the alone check. Inside it, the failed call's cache was still held by the exception while the halves ran, so a whole batch could end as empty answers. The stand-in now holds its memory as live objects in the failing call. With the recovery inside the `except`, three tests failed; with it after, they pass (`test_the_halves_run_after_the_failed_batch_has_let_go_of_its_memory`).
2. **An out-of-memory row is not an answer:** not stored, counted, and asked again at the next start. A batch with no row answered ends the run.
3. **A cap on the card:** `torch.cuda.set_per_process_memory_fraction(0.85)` before the load, recorded in `describe()`, and the budget measured under it. At the cap PyTorch releases its cached blocks and tries again, instead of spilling slowly into shared memory.
4. **Windows kept awake:** `SetThreadExecutionState(0x80000001)` beside the priority. It ends with the process.
5. **The drive's guard** has the 30 seconds of grace that memory has. The runbook asks for 55 GB before the start.
6. **The append to `replies.jsonl`** waits, as the other writes do, until the file can be opened.
7. **The end time is read before the slot is taken,** and one not written HH:MM is refused (23).
8. **The page** counts the replies cut at 1,280 tokens, part by part.

The runbook gives the start in the attack's order: detached and hidden with both outputs in files, `-X utf8`, the card's two looks, memory, no restart pending, the drive, the calibration's figures, the alone check, and `--max-minutes` on every further start.

Points 3 and 4 run only on the card and on Windows, so no test here covers them. The others each have a test against the stand-in, red with the change taken out.

## 15. The closing review of pull request 6

Pull request 6 was merged with one condition and notes, which are fixed in this pull request's first commit after taking `main` in.

- **R1:** the large model's stored request may hold `model`, `max_tokens` and `messages` and nothing else.
  - `model` is `claude-haiku-5-5`, now named in plan 4.1.
  - `max_tokens` is exactly 16,000.
  - `messages` is one user message holding the pinned prompt. Each stored answer carries the hash of the prompt it was sent, which must equal the manifest's new `prompt_user`: BIRD's prompt less its two step sentences, with no chat tokens, for all 2,034 questions. Nothing else in the manifest moved.
  - Red first, each alone: a stop sequence, a system prompt, another model, no model, other messages, 4,096 and 32,000 tokens, and a wrong prompt hash in one row. On the reviewer's own runs, a stop sequence that cut every known answer had turned a stop into "go on"; now the run is refused.
- **Which other field of a stored run can change the word without being checked?**
  - Checked now:
    - the set, which must be held whole and once (N11);
    - the step limit, the byte limit, `temp_store` and the SQLite version, which must be equal between the two runs (N13);
    - the large model's request and prompt hashes.
  - Not checkable from the stored run:
    - the scores themselves, which CI recomputes only where the stored predictions exist (entry 9's stored scores keep each reply's hash);
    - the small model's prompt in a stored run of `words.load`, which has no prompt hash;
    - which run of the large model and which adapters are the ones registered.

  The last two are limits for entries 8 and 12, in the plan: name the run and the adapter hashes in the log before the other result is seen.

- **N10:** a complete answer followed by prose that mentions the fence marks is no answer; it is in the entry 6 log's table, with a fixture.
- **N11:** a stored run with two rows for one question is refused.
- **N12:** limit for entry 5b, in the plan.
- **N13:** the byte limit and `temp_store` stand in the report's header and in a stored run's settings. Dev 154's one-grain change is in the entry 6 log.
- **N14:** the byte cap is tested with a text result too.
- **N15:** the parenthesis is closed, entry 16's limit stands under entry 16, and N2's limit is in plan entry 9.
- **The runbook** was corrected in the commit before: the start through WMI or a window from the Start menu after a sleeper, the checks first, `--max-minutes` on the first start, the budget under the cap, and what a finished run is. `training/generate.py` keeps its hash, `d4adbbc2…`: the run uses `cebb533`.
