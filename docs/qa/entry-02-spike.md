# Entry 2: the training trial and the choice of the base model

Plan entry 2 (plan section 7.2). The trial ran on 28 December 2026 on a home computer with an RTX 4070, 12 GB, native Windows 11 (no Linux subsystem). This log was written on 29 December 2026 from the text files the trial exported. Nothing in this pull request ran on a graphics card, and nothing was trained for it.

Three kinds of number appear below, and each is marked:

- **Recomputed.** `training/test_spike.py` renders the tables, the arithmetic block of section 7 and a list of sentences (`log_fragments()` and `plan_fragments()`) from the files in `training/results/spike/` and `training/uv.lock`, and fails when a number in one of them is changed, here or in the plan. Section 15 shows it failing. Numbers and number words elsewhere in the prose, such as "more than half the rows", "two do not", "three hours" and the model revision, are not read by it (corrected 29 December 2026, after review).
- **From the trial's report.** A few numbers come only from the trial's own report or launcher log, which are not in this repository. Each is labelled "report". CI cannot recompute them.
- **Counted by hand.** The zero-shot counts in section 5, counted from a log that is not published.

## 1. The decision

On 29 December 2026 Kane was told that Granite 4.1-3B had been shown to train inside the card at the p95 prompt length, and that Qwen3.5-4B was still undecided because its first training step did not end before the computer's memory ran out. He chose Granite: "Granite, đi tiếp ngay" (Granite, go on now). This is Owner decision 2 in the plan. The plan's amendments are listed in section 10.

## 2. The computer, the software and the settings

- **Card.** NVIDIA RTX 4070 with 12,282 MiB in total, as the card reported in every step. The operating system is native Windows 11 (report).
- **Model.** `ibm-granite/granite-4.1-3b` at revision `c0650403e44e78ec0262dab1c90914c65b196c4e`, Apache 2.0. Its `config.json` at that revision names the dense `granite` architecture, 40 layers, a vocabulary of 100,352 and a `logits_scaling` of 10.0. Its `chat_template.jinja` at that revision has no thinking mode. Both files were read on Hugging Face on 29 December 2026.
- **Software.** Python 3.12.16 (report). The packages are the 57 packages of variant A in `training/uv.lock`, among them torch 2.15.0+cu132, triton-windows 3.9.0.post30, transformers 5.27.1, peft 0.22.0, trl 1.20.0, accelerate 1.16.0, datasets 5.2.0, tokenizers 0.23.3, flash-linear-attention 0.6.2, fla-core 0.6.2, kernels 0.19.3.
- **Environment variables.** `HF_HUB_OFFLINE=1`, and `USE_HUB_KERNELS=NO`. Without the second, transformers tries to fetch `kernels-community/rotary` from the Hub and fails offline.

**LoRA and training settings, exactly as run.** The arguments in both runs' event logs are the same except the length: `lora_r` 16, `lr` 0.0001, `seed` 1234, `save_every` 5, `keep_checkpoints` 2, `loss_chunk` 1024, `max_len` 8192. The trial's training script sets the rest:

- PEFT `LoraConfig`: `r` 16, `lora_alpha` 32 (twice `r`), `lora_dropout` 0.0, `target_modules="all-linear"`, `task_type="CAUSAL_LM"`, `bias` at its default (none). That gives 31,129,600 trainable parameters.
- Base weights in bf16, frozen, loaded straight to the card (`device_map="cuda"`). `use_cache` off. Gradient checkpointing on the base model with `use_reentrant=False`.
- AdamW at the constant `lr` above: no warm-up, no schedule, `weight_decay` 0.0, default betas.
- Batch 1 with no gradient accumulation, so a step is one micro-batch.
- A checkpoint every `save_every` steps (adapter weights, optimizer, random states and step), keeping the last `keep_checkpoints`.

**The loss, computed in chunks.** The full logits over the vocabulary never exist for the whole sequence at once:

1. The decoder's last hidden states are shifted by one against the labels. Only answer tokens carry labels; prompt tokens are -100.
2. The positions are cut into chunks of 1,024 (`loss_chunk`). Each chunk with at least one label goes through `torch.utils.checkpoint`. Inside it, logits are `F.linear(h, lm_head.weight)`, cast to float32 and multiplied by 1 / `logits_scaling`, which is 0.1 for Granite. Cross entropy is summed with `ignore_index=-100`.
3. The loss is the sum over the chunks divided by the number of answer tokens.

**Fixed-length examples.** For timing, the trial built examples of one fixed length. It kept only the sampled rows whose prompt and answer together reach the length and whose answer is shorter than half of it. It then cut each prompt **from the left** so that the total is exactly the length. So the system line and the start of the schema can be cut off. That is right for timing and wrong for training (section 12).

## 3. The two Granite runs

| Run              | Tokens a step | Steps    | Examples | Load (s) | Step 1 (s) | Seconds a step after step 5: mean (min to max) | Tokens a second after step 5 | Peak allocated (MiB) | Peak reserved (MiB) | Card used before load (MiB) | Peak card used (MiB) |
| ---------------- | ------------- | -------- | -------- | -------- | ---------- | ---------------------------------------------- | ---------------------------- | -------------------- | ------------------- | --------------------------- | -------------------- |
| granite-p50      | 658           | 30 of 30 | 100      | 11.46    | 1.954      | 0.49844 (0.466 to 0.671)                       | 1,320.1                      | 7,746                | 8,218               | 1,264                       | 9,639                |
| granite-p95-6615 | 6,615         | 15 of 30 | 10       | 7.39     | 6.005      | 5.739 (5.455 to 6.256)                         | 1,152.6                      | 9,688                | 10,468              | 1,225                       | 11,791               |

- "Tokens a second" is the length divided by the mean seconds a step. Steps 1 to 5 are left out because the first step is slow.
- "Peak allocated" and "Peak reserved" are PyTorch's peaks since the load. "Peak card used" is the whole card as `nvidia-smi` reports it, so it includes what the desktop and other programs used. "Card used before load" is that figure just before the model loaded.
- The p95 run was stopped by the stop test before its planned last step (section 4).
- No step of either run used a Gated DeltaNet path: Granite has no such layers.

**Loss.** At batch 1 each step is one example, so the loss moves with the example, not only with learning. **It is not a learning curve.**

| Run              | Loss at step 1 | Loss at the last step | Mean loss of each block of 5 steps             |
| ---------------- | -------------- | --------------------- | ---------------------------------------------- |
| granite-p50      | 2.9646         | 0.4635                | 1.1118, 0.5731, 0.5322, 0.5120, 0.5096, 0.5363 |
| granite-p95-6615 | 1.6740         | 0.1893                | 1.0084, 0.3258, 0.1976                         |

At p50, each step is a different example. The p95 run had only 10 examples, so steps 11 to 15 repeat the examples of steps 1 to 5. Their losses, first time then second time: 1.6740 then 0.0729, 1.2202 then 0.0815, 0.9796 then 0.3713, 0.6027 then 0.2726, 0.5655 then 0.1893. That shows the adapter fits examples it has already seen. It says nothing about questions it has not seen.

## 4. The stop test

In the p95 run, the launcher wrote the stop file as soon as the step log reached the step planned for the stop. The trainer checks for the file before each step. Its event log shows the stop before step 16, after the checkpoint at step 15, and the run ended with status 10 (stopped). No step started after the file was written.

The launcher's log, which was not exported, gives the process's exit 2.08 s after the stop file was written, and the card back to its level before the load (within 300 MiB) 2.15 s after it (report).

## 5. Qwen3.5-4B: what was tried

- **Zero-shot.** 5 prompts per model, where the plan asked for 20. The post-trained Qwen3.5-4B ran with `enable_thinking=False`.

  | Model                                   | Valid SQL | Invalid | Not scorable | Think blocks leaked |
  | --------------------------------------- | --------- | ------- | ------------ | ------------------- |
  | Qwen3.5-4B (post-trained, thinking off) | 4         | 0       | 1            | 0                   |
  | Qwen3.5-4B-Base                         | 3         | 1       | 1            | 0                   |
  - "Valid" means SQLite accepted `EXPLAIN` of the answer on the example's schema. It does not mean the answer was right.
  - The not-scorable row is the same row for both: SQLite refused to build its schema (`object name reserved for internal use: sqlite_sequence`).
  - These counts were counted by hand from the trial's answer log, which is not published: it holds the questions and answers of a dataset whose card has no licence line (section 13).

- **Training at its p50 length.** The model loaded straight to the card. Its first step had not ended when the launcher stopped it, by its rule that the computer's free memory must not stay under 2 GB for 30 s (report). The card did not run out; the computer's memory did. Its speed and memory in training are unknown. The report calls a first-step Triton compile on Windows a likely cause; that is not shown.
- **Not run for Qwen:** the p95 run, the stop, the kill and resume, and the comparison of the fla kernels against the PyTorch path.

## 6. The lengths of the training prompts

Counted in Granite's tokens: the prompt with Granite's chat template (`add_generation_prompt=True, enable_thinking=False`), plus the reference SQL and the end token. The source is the Hugging Face dataset `xu3kev/BIRD-SQL-data-train` at revision `9122256f9d14752ed80fb9b7d158e21d9f9261aa`, 9,428 rows, file `data/train-00000-of-00001-fe8894d41b7815be.parquet`. The 200 sampled rows are `random.Random(20261225).sample(range(9428), 200)`, sorted; the test draws them again from the seed.

| Granite tokens                      | p50   | p95     | Max   | Min          | Mean         | Total        |
| ----------------------------------- | ----- | ------- | ----- | ------------ | ------------ | ------------ |
| 200 sampled rows, prompt and answer | 657.5 | 6,614.6 | 6,698 | 201          | 1,140.7      | not exported |
| 200 sampled rows, prompt only       | 618.0 | 6,602.2 | 6,637 | not recorded | not recorded | not exported |
| all 9,428 rows, prompt and answer   | 645   | 6,607   | 6,791 | not exported | 1,103.9      | 10,407,876   |

- In the sample, 21 of the 200 exceed 2,048 tokens, 11 exceed 4,096 and 10 exceed 6,615.
- The runs used the sample's p50 and p95, rounded up to 658 and 6,615 tokens.
- The sample's percentiles interpolate between neighbours. The all-rows median is the upper middle value and its p95 is the value at the 95% position, with no interpolation, as the trial's script counted them.
- The longest of the 9,428 rows has 6,791 tokens, 176 more than the p95 run. **No run used it.**
- The all-rows figures were printed by the trial's script. The counts for each row were not exported, so the test checks the arithmetic on these figures, not the counting.

## 7. The time of one epoch, as arithmetic

An epoch here is one pass over all the rows of section 6 at batch 1. Entry 4 fixes the training set; the time scales with its total tokens. Both ways start from the two measured step times:

```text
t50 = 0.49844 s a step at L50 = 658 tokens (mean of steps 6 to 30)
t95 = 5.739 s a step at L95 = 6,615 tokens (mean of steps 6 to 15)
N = 9,428 rows, T = 10,407,876 tokens

Way 1, a straight line through the two measured step times:
b = (t95 − t50) / (L95 − L50) = 5.24056 / 5,957 = 0.00087973 s a token
epoch = N × t50 + b × (T − N × L50)
      = 9,428 × 0.49844 + 0.00087973 × (10,407,876 − 6,203,624)
      = 4,699 + 3,699 = 8,398 s = 2.33 h

Way 2, every token at one measured rate:
r50 = L50 / t50 = 1,320.1 tokens a second; r95 = L95 / t95 = 1,152.6 tokens a second
epoch = T / r50 = 7,884 s = 2.19 h
epoch = T / r95 = 9,030 s = 2.51 h
```

- **One epoch fits an evening of three hours,** with about 30 minutes to spare at the slower rate.
- **Two do not, at batch 1.** Two epochs take 4.38 to 5.02 h by way 2 and 4.67 h by way 1.
- The time must count the real lengths, through T. Counting every row at the length of one run gives a wrong answer, because the lengths are skewed (section 6).

**Limits.** Neither way is a bound:

- No row shorter than the p50 run was timed, and more than half the rows are. The rate there may be lower than at the p50 length, since a short step keeps the card less busy.
- Way 1's line has a negative intercept (a step of 0 tokens would take less than 0 s), so it is only a fit through two points.
- Neither way counts loading, checkpoint saving or evaluation.
- No whole epoch was run.

## 8. The plan's steps: run, run in part, not run

| Step of plan section 7.2                                                 | Status      | What happened                                                                                                                                                                                                                   |
| ------------------------------------------------------------------------ | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Write both lock files with hashes; install variant A                  | Run in part | Variant A's lock was written with hashes and installed. Variant B was not approved, so its lock was not written.                                                                                                                |
| 2. Qwen3.5-4B zero-shot, 20 answers per model; choose the variant        | Run in part | 5 answers per model (section 5). The post-trained model was ahead, 4 valid to 3. Granite's choice made the Qwen variant moot.                                                                                                   |
| 3. Tokenise 200 prompts; record p50, p95 and the maximum; set the length | Run in part | Recorded (section 6). `max_seq_length` was not set.                                                                                                                                                                             |
| 4. Qwen3.5-4B: 30 steps at p50 and 30 at p95                             | Run in part | p50: loaded, and step 1 did not end. p95: not run.                                                                                                                                                                              |
| 5. Compare the fla and PyTorch kernel paths on one batch                 | Not run     | Qwen never finished a step. Granite has no Gated DeltaNet layers, so it needs no comparison.                                                                                                                                    |
| 6. Stop file at step 15; kill at step 20; resume                         | Run in part | The stop ran for Granite at p95 (section 4). No kill and no resume ran on the card, on either model. A kill and resume were run on the CPU with a tiny model on 28 December (report).                                           |
| 7. Variant B: steps 4 to 6 again                                         | Not run     | Variant B was not approved.                                                                                                                                                                                                     |
| 8. Control: steps 3 to 6 with Granite 4.1-3B                             | Run in part | Step 3: run. Step 4: both runs (section 3); the p95 run ended at the stop test, before its planned last step. Step 5: not needed. Step 6: the stop ran; the kill and resume did not. The last checkpoint stays on the computer. |

## 9. The four pass conditions

1. **"No spill and no out-of-memory error at p95 length, with peak dedicated VRAM of 11.5 GB or less."**
   - No out-of-memory error: **shown** for Granite at the p95 length, over the steps of section 3. It was not shown at the longest row (section 6).
   - No spill into system memory: **not shown.** The trial did not read the card's shared-memory counter. The step times after step 5 stayed between 5.455 and 6.256 s, and the card peaked 491 MiB short of the card's 12,282 MiB. That fits no spill but does not prove it.
   - Peak dedicated memory of 11.5 GB or less: the plan does not define "dedicated". The trainer's own peak reserved memory was 10,468 MiB (10.98 GB): within the limit. The whole card peaked at 11,791 MiB (12.36 GB, 11.51 GiB), over 11.5 in either unit, of which 1,225 MiB was in use before the load.
   - Because no out-of-memory error occurred, the driver setting "Prefer No Sysmem Fallback" was **not tested.**
2. **"The stop lands within one micro-batch."** **Shown** for Granite at p95 (section 4): no step started after the stop file. Not shown for Qwen.
3. **"The resume continues the loss curve."** **Not shown.** No kill and no resume ran on the card. They were run only on the CPU, with a tiny model (report). Note also that at batch 1 each step is one example, so a resume has to be judged step by step against a run that was not stopped.
4. **"The two kernel paths agree."** **Not shown:** no comparison ran. Granite has no Gated DeltaNet layers, so it needs none.

## 10. What changed in the plan

Each amendment is marked "Amended 29 December 2026 (entry 2)" with its reason. The plan's words on the test sets and the training data are not changed; a check of them was under way on 29 December, and any change it brings comes with entry 4.

- The opening paragraph: a model of about 3B parameters, Granite 4.1-3B. A new section, "Changes on 29 December 2026, after entry 2", lists the changes.
- Section 2.2: Granite 4.1-3B chosen; the variant; no thinking mode to settle for Granite; Granite's zero-shot answers not yet tried.
- Section 2.3: Qwen's result, short; the measured time replaces the estimate of 5.3 to 9.5 hours; the fallback ladder.
- Section 2.4: the prompt-caching limit of hybrid models does not apply to Granite.
- Section 7.1, entry 10: the CI smoke model becomes a Granite GGUF, with two candidates.
- Section 7.2: what the trial ran is in this log; the step logs are now in the repository.
- Section 8: decision 2 taken; decision 3b names Granite's licence notice; decision 12 notes that only variant A ran.
- Section 9: the spill setting untested, Qwen's result, two risks the trial raised (the computer's drive and memory; the longest example), and the resume shown only on the CPU.
- Section 10: the lines the trial answered, each marked with what is still not verified.

## 11. The environment in the repository

`training/pyproject.toml` and `training/uv.lock` are the package set that ran: variant A, for native Windows with CUDA. `training/` is where entry 12 trains.

- The lock is byte for byte the trial's, SHA-256 `3efafa025e1408a434e482149543bfbe0a1bc9788be53be977419f8391e604f9`. It holds every package of section 2 and the project, each package with its hashes. It has no NVIDIA package of its own: the CUDA libraries come with the torch wheel or the computer, which was not checked.
- The `pyproject.toml` is the trial's with one line added, its `description`. Its project name, `text2sql-spike`, is the trial's: renaming it would change the lock.
- `training/` is not a member of the root uv workspace (`python/*`), so `uv sync` at the root does not read it, and CI never installs it. A test checks that no member glob matches it, that the root lock holds none of its packages, and that CI does not name it. A second test runs `uv lock --check --offline` on it, which fails when the lock no longer matches its `pyproject.toml`.
- No training script enters now. Entry 12 brings one, reviewed. It starts from the trial's `spike_train.py` (the LoRA setup, the chunked loss, checkpoints with random states, the stop check before each step), `spike_prompts.py` (the template) and `spike_launch.py` (the launcher with the stop file and the memory rule). They stay on the training computer. The trial's `test_chunked_loss.py` compares the chunked loss with the model's own loss on two tiny CPU models; its output was not exported, so that match is not shown.

**What the trial's author would change for a run of three hours:**

- Run the whole job in one process, so the model loads once.
- Before the run, check the free space on the system drive, and hold the computer's queue slot for the whole window.
- Test once on the card first: one step at the longest row, and a kill and resume.
- Train on whole examples, never cut from the left: cap the length at 6,800 tokens and drop longer rows (none of the rows of section 6 is longer).
- Shuffle with a fixed seed and group by length. Try packing or a batch above 1 for the short half; the room for it was not measured.
- Use a warm-up and cosine schedule, and gradient accumulation to an effective batch of about 16, in place of the constant rate at batch 1.
- Save a checkpoint every 15 to 20 minutes and keep the last 3. Hold out about 200 questions and score SQL validity on them at every checkpoint.

## 12. What later entries must know

- **The prompts were cut from the left** to reach a fixed length (section 2). That is right for timing and wrong for training: the system line and the start of the schema can be lost. Entry 4 writes whole examples.
- **The system drive.** Each model load took 13 to 18 GB of free space on the system drive while Windows grew its page file, and gave most of it back afterwards (report). So a run loads the model once, and starts only with well over that space free.
- **The computer's memory, not the card, ended Qwen's run.** A run needs an empty card (the trainer refused to start with less than 8,192 MiB of the card free) and enough free system memory.
- **The longest row was never run** (section 6). Entry 12 runs one step at that length before the real run.
- **`USE_HUB_KERNELS=NO` is needed offline,** or transformers tries to fetch a kernel from the Hub and the run fails at once.
- **`max_seq_length` is not set.** The trial's author proposes 6,800; it was not run on the card. Entry 12 sets it (plan 2.3, amended after review).
- **The resume was not shown on the card.** Entry 12 tests a kill and a resume before it relies on them.

Limits the review of this entry found, for entry 12 (added 29 December 2026):

- `uv lock --check` does not read artifact URLs: before installing from `training/uv.lock`, check that every artifact comes from `files.pythonhosted.org` or the PyTorch download host.
- The test does not tie the token file's tokenizer revision and `enable_thinking` flag to the model, and does not check that step times are in order: entry 12's own logs need both checks.
- The pass-condition words of section 9 are not read by any test: entry 12's log states its own pass and fail words.

## 13. What is not in the repository, and why

- The questions, answers and SQL of the ten zero-shot tries, and the whole example prompt. They come from `xu3kev/BIRD-SQL-data-train`, whose card has no licence line. Only counts are given.
- The trial's scripts. Entry 12 brings a training script, reviewed.
- The launcher logs and the memory and disk monitor. They name the computer's other activity. The few numbers taken from them are labelled "report".
- The checkpoints, the weights and the Qwen token statistics.
- Cleaning: the two step logs are copied unchanged. In the two event logs, the model's local path became its Hub name and revision, and the process number, the run folder, an empty tokenizer field and the queue flag were removed. Nothing else changed.

## 14. Numbers that differ from the trial's reports

- **Tokens a second.** The report uses the means of the steps' own rates, 1,329 and 1,155 tokens a second, which give 7,831 s and 9,011 s for an epoch. An epoch's time is the sum of its step times, so the rate that counts is tokens over total seconds: this log divides each run's length by its mean step time (section 7).
- **Way 1.** The report rounds t50 to 0.498 and b to 0.000880 before multiplying, which gives 8,395 s. Unrounded, it is the figure in section 7.
- **Peak card used.** One report gives step 1's 9,637 MiB as the p50 run's card peak; the peak over the steps is in section 3. It gives 11,792 MiB for the p95 run, which matches no step (report).
- **"Each step is a different example."** True at p50, not at p95, where the later steps repeat the first examples (section 3).

## 15. Gates and planted faults

Run on 29 December 2026 on Linux (arm64) with Node 26.13.1, npm 11.20.0, uv 0.14.0 and Python 3.12.16, with `UV_LOCKED=1` as in CI. Output is trimmed to the decisive lines; `<scratch>` is a scratch folder outside the checkout.

| Command             | Result                                                                              |
| ------------------- | ----------------------------------------------------------------------------------- |
| `npm run lint`      | pass; `ruff` and `tools/no_comments.py` read `training/test_spike.py`               |
| `npm run typecheck` | pass; `mypy` (strict) now also reads `training/`                                    |
| `npm test`          | pass: Vitest 158 tests, pytest 123 tests, of which 10 are the new `training/` tests |
| `npm run build`     | pass                                                                                |

The whole suite was then run three times in a row on the pull request's head; the result is in the pull request's "logs" comment.

**`uv sync` at the root, with `training/` present.** It does not touch the training files and creates no environment there:

```text
$ sha256sum training/pyproject.toml training/uv.lock > <scratch>/sums.txt
$ uv sync
Resolved 14 packages in 7ms
Checked 13 packages in 15ms
$ sha256sum -c <scratch>/sums.txt
training/pyproject.toml: OK
training/uv.lock: OK
$ ls -A training
__pycache__  pyproject.toml  results  test_spike.py  uv.lock
$ uv lock --check --offline --project training
Resolved 58 packages in 0.93ms
```

(`__pycache__` is pytest's, and git ignores it.)

**The attacks.** Each fault was planted in the committed tree, `uv run pytest training` was run, and the tree was then restored with `git checkout`. Every one turns the tests red.

| Planted fault                                                                                 | Tests that failed                                                                                                                                                   |
| --------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A number in this log changed by one digit: `9,688` to `9,689` in the p95 row                  | the log test                                                                                                                                                        |
| The epoch in this log changed by one digit: `8,398 s` to `8,399 s`                            | the log test                                                                                                                                                        |
| A number in the plan changed: `about 2.2 to 2.5 hours` to `2.2 to 2.6`                        | the plan test                                                                                                                                                       |
| A step taken out of a log: step 7 of the p50 run                                              | the log and plan tests, the whole-run test, the planned-steps test                                                                                                  |
| The last step taken out of a log: step 15 of the p95 run                                      | the same four                                                                                                                                                       |
| A log of another run under the same name: the p95 step log as the p50 one                     | the same four                                                                                                                                                       |
| Another run's event log under the same name                                                   | the same four, and the test that the p95 run is the longer                                                                                                          |
| The epoch counted with the wrong length in this log: every row at the p95 step time           | the log test                                                                                                                                                        |
| The epoch counted with the wrong length in the data: the total set to 9,428 × the sample mean | the log and plan tests, and the test that the total agrees with the mean                                                                                            |
| One step time edited in a step log: `0.671` to `0.571`                                        | the log and plan tests, and the whole-run test (the step's rate no longer matches its time)                                                                         |
| `training` added to the root workspace members                                                | `uv` refuses before any test runs (`Workspace members differ; added: text2sql-spike`). Run from the environment directly, the workspace test and the lock test fail |
| The lock changed without its `pyproject.toml`: numpy `2.5.5` to `2.5.6`                       | the lock test (`uv` finds a wheel with an inconsistent version) and the log test (the SHA-256)                                                                      |
| One hash in the lock changed, nothing else                                                    | the log test only (the SHA-256): `uv lock --check` does not read hashes                                                                                             |
| The `pyproject.toml` changed without its lock: torch `2.15.0+cu132` to `2.15.1+cu132`         | the lock test (`uv` has to resolve again and cannot, offline)                                                                                                       |

The first fault, as the test reports it:

```text
E   AssertionError: assert ['| granite-p...5 | 11,791 |'] == []
E     Left contains one more item: '| granite-p95-6615 | 6,615 | 15 of 30 | 10 | 7.39 | 6.005 | 5.739 (5.455 to 6.256) | 1,152.6 | 9,688 | 10,468 | 1,225 | 11,791 |'
```

**Limits of the test.**

- It holds the numbers it renders. Numbers marked "report" or "counted by hand" are not recomputed, and the Hugging Face facts of section 2 and the plan's candidates for entry 10 were read online once, on 29 December 2026.
- A change made to the data and to this log together, consistently, passes. So does a new lock committed with its new SHA-256 here. Both show in review.
- It checks that each step's rate matches its time and that each log is one whole run, but it cannot tell a real log from a careful forgery.
