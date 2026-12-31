# Bantam SQL: a small text-to-SQL model against the big ones on one job

Status: approved by Kane on 25 December 2026, with these choices: training runs natively on Windows on Kane's home computer; variant A of the spike's package table (section 7.2) is approved, variant B is not; the frontier budget is decided at entry 17 and the demo host at entry 19; pull requests are merged by the coordinator bot after an independent review passes, and `main` requires green CI and a `qa-review` status.

Bantam SQL shows when not to use a large frontier model. An open-weights model of about 3B parameters, Granite 4.1-3B (Owner decision 2, amended 29 December 2026), is fine-tuned with LoRA for one narrow task: writing SQLite queries from English questions. It is quantised to GGUF and served on a CPU-only host behind a clean endpoint. The site compares it with large frontier models on accuracy, latency and cost, using the same questions, and says "beats", "matches", "trails" or "inconclusive" only as the statistics allow.

Every link in this plan was read on 2026-12-25. Prices, limits and versions are as published on that date. Section 10 lists what could not be confirmed.

Rules carried from the first entry: a design track with real data and early screenshots; a golden dataset, guardrails, CI and independent QA behind every quality claim; test logs in `docs/qa/`; all documents in `docs/`, indexed in `docs/README.md`; no code comments; free tiers or self-hosting by default. Anything that spends the owner's money, publishes under the owner's name, opens the site to the public or cannot be undone is an **Owner** step.

## Changes since the first draft

An independent review found the first draft sound after corrections. Kane then decided three things: the review comes before any building (done); the frontier budget is decided when that step arrives; the demo host is decided once a model exists. This version builds all of that in.

- **The Windows spike is now entry 2,** before any data work. It has new checks and pass and fail rules, and one approval table (section 7.2).
- **The Windows status is corrected.** No working native-Windows Qwen3.5 training run has been found. Unsloth 2026.12.16 needs `torch<2.15` and `transformers<=5.18.0`, so it gets its own environment.
- **Versions changed.** The plain stack moves to torch 2.15.0, because triton-windows guarantees 2.15 with Triton 3.9 and does not list 2.16.
- **The fallback ladder is corrected.** Qwen3.5-2B is not a fallback (same hybrid layers). Granite 4.1-3B is the only fallback without custom kernels.
- **The memory arithmetic is corrected.** 4B bf16 LoRA is tight at 2,048 tokens and needs a chunked loss.
- **Model facts are corrected.** Qwen publishes no quantised 4B; the GGUFs are third-party. Qwen3.5-4B thinks by default. The spike chooses between the post-trained and `-Base` variants and fixes the thinking mode.
- **Entries are split.** Nothing before entry 17 needs the frontier budget, and nothing before entry 19 needs the demo host.
- **The verdict gains "inconclusive",** with an interval table; site wording follows it. The two test sets are reported separately, and the headline "650 unseen questions" is gone.
- **Reference queries are checked by a person** (Owner decision 7). The drafting model family is recorded per item, and the fresh set stays private until every frontier run is done.
- **Later corrections are applied at their entries:** pinned mini-dev revision, stricter scoring variants, zero-shot frontier runs, latency split into cold, cache miss and warm, a llama.cpp build tag, edge rate-limit keys, and a legal read before the licence choice.

## Changes on 29 December 2026, after entry 2

Entry 2's trial ran on 28 December 2026; its log is [qa/entry-02-spike.md](qa/entry-02-spike.md). On 29 December Kane took Owner decision 2: Granite 4.1-3B. Each change below follows from that decision or from the trial's measurements, and is marked "Amended 29 December 2026 (entry 2)" where it stands. The words on the test sets and the training data are not changed here; a check of them was under way, and any change it brings comes with entry 4.

- **The base model is Granite 4.1-3B** (2.2, decision 2), with no thinking mode to settle. Qwen3.5-4B's result stays, short, as what was tried.
- **The training time is measured,** and replaces the estimate (2.3).
- **The fallback ladder, the CI smoke model and the licence read** follow the choice (2.3, entry 10, decision 3b), as does the note on prompt caching (2.4).
- **The spike's step logs are in the repository** (7.2), so that CI recomputes the log's numbers.
- **Risks and "Not verified" lines** that the trial answered are updated (9, 10).

## Changes on 29 December 2026, after the test was checked (entry 4a)

The plan's test did not hold. Section 4 pinned the October 2026 mini-dev as "an update", but it is another exam: 13 of its 500 questions stand in the 2025 one, 460 are "challenging", and 30.0% of its reference queries begin with WITH, where BIRD's training set has none ([qa/entry-04-tests.md](qa/entry-04-tests.md), recomputed from the pinned files). The nearest published case, a tuned 4B model, scores 59.1 on the 2025 set and 9.0 on the October one ([Cero-1 card](https://huggingface.co/konic-labs/cero-1-ttsql), self-reported, read 29 December 2026). On 29 December Kane chose, on his project's item: "Thu hẹp về ba cơ sở dữ liệu, thử trước rồi mới làm tiếp" (narrow to three databases, try it first, then go on). Each change below is marked "Amended 29 December 2026 (entry 4a)" where it stands, and what it replaces stays readable. Links added here were read on 29 December 2026.

- **The job becomes "questions about three known databases"** (1, 2.1, decision 1). The October set stays, shown beside it, as the limit: "hard questions on databases it has never seen" (4).
- **The order is: the pilot on public questions, which costs Kane no hour; then the decision; then the private questions** (4.1, entries 5, 9, 12).
- **Training is held** until Kane has Anthropic's written answer, and no text written by a Claude model ever enters training data (4.1, decision 13, `AGENTS.md` rules 8 and 9).
- **Entries change** as 4.1 lists, with what goes on now, what waits for Anthropic and what waits for Kane.
- **Risks and "Not verified" lines** follow (9, 10).
- **After the closing review of pull request 5,** marked "Amended 29 December 2026 (closing review of pull request 5)": the old answer form marked as replaced (2.2); the four choices the rule for going on still left open, fixed (4.1); the extra row's prompts pinned; the licence beside the quoted sentences; the fifteen near copies named.
- **After the review of pull request 5,** each change marked "Amended 29 December 2026 (review of pull request 5)": one form of answer for every model, and the prompt less BIRD's two sentences that ask for steps (2.2); no worked example with the same query skeleton, and what version 2 shows (4.1); the rule for going on, whole (4.1, decision 14); one owner for the length limit, and entry 9's worked examples on BIRD dev only (7.1); decision 3a's options.

## Changes on 29 December 2026, with the scorer (entry 6)

Entry 6 built the scorer, the statistics and the verdict words; its log is [qa/entry-06-scorer.md](qa/entry-06-scorer.md). On 29 December, before anybody had seen a number, Kane answered two questions: sqlglot may be used, and the pilot's limit is ten points. Each change below is marked "Amended 29 December 2026 (entry 6)" where it stands.

- **Kane's two answers** stand in 4 (sqlglot), and in 4.1 and decision 14 (ten points, measured as the planner decided after the review of pull request 5; entry 6's proposal to hold the interval's lower end against them is withdrawn).
- **Scoring** gets a written rule for reading an answer, a time limit counted in SQLite steps instead of seconds, a score that tolerates extra columns, and the queue of suspected references (4).
- **The word** is drawn from strict EX, as entry 6 proposes; the official EX stands beside it (4).
- **A word needs 75 questions,** on a whole set and on a slice; the design brief's 30 is not taken (4).
- **Risks and "Not verified" lines** follow (9, 10).

## Changes on 29 December 2026, before the first evening on the card (entry 9, first part)

Entry 9's first part builds what the first evening on the card needs, before the evening; its log is [qa/entry-09-baseline.md](qa/entry-09-baseline.md) and the runbook for the person at the card is [runbook-evening.md](runbook-evening.md). Each change below is marked "Amended 29 December 2026 (entry 9, first part)" where it stands.

- **The evening's order** is fixed, so that a cut leaves whole answers to a drawn part of each set (7.1, entry 9).
- **The replies' text is not committed:** it quotes BIRD's text. The repository holds each reply's hash and its scores (4).
- **The memorisation probe waits** for the private questions it is to be compared with (4).
- **Risks and "Not verified" lines** follow (9, 10).

## Changes on 29 December 2026, with the untuned model's scores (entry 9, second part)

The card answered all 4,096 prompts in one run, and the replies are scored. The figures, each with its interval, are on [the results page](results/entry-09/README.md), which CI recomputes; how they were checked is in [qa/entry-09-results.md](qa/entry-09-results.md). Each change below is marked "Amended 29 December 2026 (entry 9, second part)".

- **These are the starting point, not a verdict.** The pilot's rule (4.1) is untouched and no part of it is decided.
- **Worked examples lower the untuned model's score,** on the known and on the unknown questions. They were three questions of the same database, never like the one asked (7.1, entry 9).
- **The walled rows** ran again alone on the same computer with a longer wall, not on a second machine (7.1, entry 9).
- **Two limits for later entries,** from the review of pull request 7 (7.1, entries 12 and 14).
- **A gate before the first training pair,** from the review of pull request 8: one more untuned run, with one other form of the schema (7.1, entry 4b). Its form is pinned and its rule made tight after the closing review of pull request 8, and the command that reads the run stands before the run, after the review of pull request 9. **Read 31 December 2026: not adopted,** so the present form of the prompt stays (7.1, entry 4b).

## 1. What a visitor can do and see

The demo in two minutes:
1. **0:00, landing.** One sentence and the headline numbers, generated from stored results. The fresh-set and mini-dev results are shown separately, each as accuracy with its 95% interval, beside median latency and cost per 1,000 requests, with the hardware named. Frontier columns read "pending" until entries 17 and 18 run. The page is static and never waits for the endpoint.
2. **0:20, playground.** Pick a demo database (real BIRD data), then a test question or your own. A schema browser shows the tables. Amended 29 December 2026 (entry 4a): the playground offers the three known databases of entry 5, the ones the small model is trained for.
3. **0:40, side by side.** Two columns show the SQL, the result table, a check against the reference, the latency and the cost. Precomputed answers are the main path. Live answers from the small model arrive in entry 22, behind a timeout, a health check and a status banner. SQL runs in the visitor's browser on a read-only copy.
4. **1:20, scorecard.** Accuracy by difficulty with intervals and verdict words; latency at p50 and p95 for cold, cache-miss and warm requests; cost per 1,000 requests; quantisation size against accuracy. Every number links to its stored predictions, date and commit.
5. **1:40, error gallery.** Failures by category, each with the question, the reference SQL, the predicted SQL as a diff, and both result tables.

Amended 29 December 2026 (entry 4a): the headline is the private questions on the three known databases; the October 2026 mini-dev is shown beside it as the limit, "hard questions on databases it has never seen"; the pilot on public BIRD questions (4.1) gets no verdict word on the site.

Four things prove the skill: a held-out set the base model cannot have seen, a fair cost and latency method, the quantisation trade-off, and an honest "where it loses" page.

## 2. Architecture, with reasons and what was rejected

### 2.1 The task

| | Text-to-SQL (SQLite) | Medical triage | Strict JSON extraction |
|---|---|---|---|
| Data and licence | [BIRD](https://bird-bench.github.io/), CC BY-SA 4.0: BIRD23-train-filtered keeps 6,601 of 9,428 pairs. The [mini-dev](https://huggingface.co/datasets/birdsql/bird_mini_dev) set has 500 SQLite items over 11 databases (update of 28 Oct 2026). [SynSQL-2.5M](https://huggingface.co/datasets/seeklhy/SynSQL-2.5M) is Apache 2.0 and synthetic. | Real data is credentialed, and [PhysioNet](https://physionet.org/news/post/llm-responsible-use/) bars sending it to third-party LLMs without zero retention. The open [KTAS set](https://api.figshare.com/v2/articles/9779267) is CC BY 4.0, small and from 2019. | Easy to build synthetically. |
| Metric | Execution accuracy (EX). | Macro-F1 against expert labels. | Exact match on fields. |
| Small model can compete? | A 3B RL-tuned model reports up to 67.73% on BIRD ([FINER-SQL](https://arxiv.org/abs/2605.03465)). BIRD's single-model track reaches 80.04 on test. | Unknown. | Yes. |
| Collision | None. | None. | **Collides** with another planned portfolio project. |

**Recommendation: text-to-SQL.** It has open data, an objective metric, no overlap with Contact Sheet or another planned portfolio project, and no duty of care.

**Narrowed 29 December 2026 (entry 4a, Owner decision 1):** the job is questions about three known databases, built in entry 5. A small model trained for a fixed set of databases is the case the site's sentence names; the October mini-dev shows where that stops. The pilot (4.1) tests the idea on public questions first.

Triage was rejected because its duty of care is too much for a portfolio demo. It would need clinician labels, clinical review of errors, a bias audit, an analysis under the FDA's [Clinical Decision Support guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-decision-support-software) (final, January 2026), no patient text sent to APIs, and crisis routing for public input.

### 2.2 The base model

| Model | Facts read today | Fits 12 GB? |
|---|---|---|
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) (and `-Base`) | Apache 2.0. Hybrid: 24 Gated DeltaNet and 8 attention layers, plus a vision encoder ([config](https://huggingface.co/Qwen/Qwen3.5-4B/raw/main/config.json)). Thinks by default. Training-data cutoff not stated. | Tight with bf16 LoRA (2.3). Unsloth calls QLoRA "not recommended" ([guide](https://unsloth.ai/docs/models/qwen3.5/fine-tune)). |
| [Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B) | Apache 2.0. Same hybrid layout, "6 × (3 × (Gated DeltaNet → FFN) → 1 × (Gated Attention → FFN))". Non-thinking by default. | Yes, but it carries the same kernel risk. |
| [Granite 4.1-3B](https://huggingface.co/ibm-granite/granite-4.1-3b) | Apache 2.0. Released 29 Apr 2026. "Decoder-only dense transformer", 128K context. | Yes; no custom kernels. |

Rejected, from the first draft's reading: Gemma 4 E4B (LoRA needs 17 GB); Llama 3.2 3B (naming and "Built with Llama" terms); Ministral 3 3B and Phi-4-mini (older, no advantage).

Qwen publishes FP8 and GPTQ builds only for 27B and larger, and no quantised 4B or 2B model ([Hub listing](https://huggingface.co/api/models?author=Qwen&search=Qwen3.5&limit=100)). The GGUFs are third-party: [unsloth](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF) Q4_K_M is 2.74 GB, and ggml-org's is 3.03 GB. Bantam SQL makes its own GGUF from its own merged weights.

**Recommendation: Qwen3.5-4B if entry 2 passes; Granite 4.1-3B if it fails.**

**Decided: Granite 4.1-3B** (Owner decision 2). Amended 29 December 2026 (entry 2), because the trial showed Granite 4.1-3B training inside the card at the p95 prompt length and left Qwen3.5-4B undecided: Qwen3.5-4B loaded, but its first training step did not end before the computer's memory ran out. The model is the post-trained `ibm-granite/granite-4.1-3b` at revision `c0650403e44e78ec0262dab1c90914c65b196c4e`, the one the trial trained.

Variant and thinking mode are settled in entry 2, and the choice is fixed before entry 4 writes the training format (amended 29 December 2026, review of pull request 5: entry 4b). The default is the post-trained model with `enable_thinking=False`, emitting SQL only (replaced 29 December 2026, review of pull request 5: the form of the answer below). Entry 2 tests it against `-Base` on 20 prompts and switches if think blocks leak or the format drifts. Entry 9 reports the untuned model with thinking off as the baseline, and thinking on as a labelled extra row, because thinking is its default.

Amended 29 December 2026 (entry 2), for Granite 4.1-3B:
- **The variant** is the post-trained model. `granite-4.1-3b-base` was not tried.
- **There is no thinking mode to settle.** Granite's chat template at that revision has none. The answer is the SQL and the end token, with nothing before it (replaced 29 December 2026, review of pull request 5: the form of the answer below), and entry 9 has no thinking row.
- **Granite's zero-shot answers were not tried** in entry 2, which tried only Qwen3.5-4B's. Entry 9 is the first to see whether Granite's untuned answers drift from the format.

Amended 29 December 2026 (review of pull request 5, decided by the planner): **the form of the answer.** One form for every model and every version: the query in one code block and nothing else. The frozen prompt is BIRD's `prompt_template.txt` less its two sentences that ask for steps ("Before generating the final SQL query, please think through the steps of how to write the query." and "Take a deep breath and think step by step to find the correct SQL query.", BIRD's text, CC BY-SA 4.0); every word that stays is BIRD's, and a test says exactly that.
- **Why:** a tuned model answers without steps; some 3,500 replies with steps would not fit one card evening; and two forms would measure the form.
- **What it costs:** an untuned small model may do better with steps. So entry 9 names one extra row, untuned with BIRD's full template, on the 528 known questions, labelled as that and used in no rule, if the evening allows; its 528 prompts are pinned like the others, as `prompt_full_template` in `testsets/manifest.json` (amended 29 December 2026, closing review of pull request 5). And this project's figures on the October set are not laid beside the maintainers' table, whose prompt asks for steps.
- **Reading the answer:** how the query is read out of a reply is entry 6's rule, fixed before any run.

### 2.3 The training stack on native Windows (no Linux subsystem)

**Status: unknown for Qwen3.5.** No primary or secondary report of a working native-Windows Qwen3.5 training run has been found. Amended 29 December 2026 (entry 2): tried and still unknown. On variant A, Qwen3.5-4B loaded straight to the card and the fla path was chosen, but its first training step did not end before the computer's free memory fell under the launcher's floor; the cause is not shown. Granite 4.1-3B trained on variant A at the p95 length. The facts read before the trial:
- **Unsloth.** Its [Windows page](https://unsloth.ai/docs/get-started/install/windows-installation) offers Conda, Docker or WSL. Docker GPU needs the WSL 2 backend ([Docker](https://docs.docker.com/desktop/features/gpu/)), which Kane ruled out. That leaves a plain environment. The page's only Windows log is Gemma 3 270M in 4-bit.
- **Unsloth's pins.** Resolving Unsloth 2026.12.16 today shows it needs `torch<2.15.0`, `transformers<=5.18.0` and `datasets<5` ([PyPI](https://pypi.org/pypi/unsloth/2026.12.16/json)). So it gets its own environment (variant B).
- **Kernels.** `causal-conv1d` 1.7.0 ships only a source tarball ([PyPI](https://pypi.org/pypi/causal-conv1d/json)), and a "failed to build" report sits in [Unsloth #4688](https://github.com/unslothai/unsloth/issues/4688), so the plan never installs it. `flash-linear-attention` 0.6.2 is a pure-Python wheel; its Windows status is unknown.
- **The fallback path.** Transformers 5.27.1 has pure-PyTorch versions of `chunk_gated_delta_rule` and `causal_conv1d_fn`, used when no Hub kernel replaces them ([modeling_qwen3_5.py](https://raw.githubusercontent.com/huggingface/transformers/v5.27.1/src/transformers/models/qwen3_5/modeling_qwen3_5.py)). So Qwen3.5 can probably run, at an unknown speed.
- **Watch list.** [fla #2074](https://github.com/fla-org/flash-linear-attention/issues/2074) (open, 10 Dec 2026) reports silent divergence of the fla backward pass under gradient checkpointing. [Unsloth #12737](https://github.com/unslothai/unsloth/issues/12737) (NaN loss, closed) and [#4188](https://github.com/unslothai/unsloth/issues/4188) (memory, closed) also concern Qwen3.5.
- **Triton.** [triton-windows](https://github.com/triton-lang/triton-windows) pairs torch 2.15 with Triton 3.9 and torch 2.14 with 3.8, and does not list 2.16. It bundles TinyCC and a minimal CUDA toolchain, and needs the MSVC runtime (vcredist).

**Memory for Qwen3.5-4B bf16 LoRA.** The review's estimate, checked against the config: hidden size 2560, 32 layers, FFN 9216, vocabulary 248,320, tied embeddings.
- Text weights are about 4.2B parameters, about 8.4 GB in bf16. The vision tower (about 0.3B) is left out by loading text-only.
- LoRA at rank 16 on all linear layers is about 30M parameters; with AdamW states, about 0.5 GB.
- Checkpointed hidden states are about 0.34 GB at 2,048 tokens.
- Logits at 2,048 tokens are 1.0 GB in bf16 and 2.0 GB in fp32 before their gradient, rising to 4.1 GB at 4,096 tokens.
- The CUDA context plus the Windows desktop add perhaps 1 to 1.5 GB.

So the run is tight at 2k tokens even with a chunked loss, and over 12 GB without one. Unsloth's "4B: 10GB" states no sequence length. Entry 2 measures prompt lengths with the real template and sets `max_seq_length` from them. Amended 29 December 2026 (review of entry 2): entry 2 measured the lengths but did not set `max_seq_length`, and the trial's proposal of 6,800 tokens was not run on the card. Entry 12 sets it, after one step at the longest training example on the card; until then no entry relies on a value.

**Fallback ladder,** taking the first rung that passes entry 2:
1. The Unsloth stack in its own environment (variant B; it has a chunked loss built in).
2. Transformers + PEFT on the PyTorch Gated DeltaNet path, with a chunked loss written in the training code (variant A).
3. Granite 4.1-3B.
4. Colab or a paid cloud GPU, by Owner decision.

Amended 29 December 2026 (entry 2): entry 2 ended on rung 3. Rung 1 was not tried, because variant B is not approved, and rung 2 did not pass, because Qwen3.5-4B's first step did not end. Granite 4.1-3B on variant A is now the base. If its full run fails in entry 12, rung 4 is next. Qwen3.5-4B comes back only if its first training step is shown to end on the card.

Plain bitsandbytes does not help here: an 8-bit optimiser saves almost nothing on about 30M LoRA parameters.

**The shared machine.**
- Every run happens only in a slot granted by the machine's queue.
- Everything lives under one folder: the environment, caches and outputs.
- `train --max-minutes N` saves a checkpoint about every 15 minutes, sized from step times measured in entry 2.
- A stop file is checked at `on_substep_end`, after each micro-batch ([callbacks](https://huggingface.co/docs/transformers/main/en/main_classes/callback)). On a stop, the trainer sets `should_save` and `should_training_stop`.
- A hard kill resumes from the last periodic checkpoint, because the computer can be needed for something else before the stop file is seen.
- Each run writes a manifest: seed, commit, lock hash, driver, CUDA version, tokens per second, and peak dedicated memory.

**Hours per run, measured for Granite 4.1-3B.** Amended 29 December 2026 (entry 2): the measurement replaces the estimate made here before the trial, which was 5.3 to 9.5 hours for two epochs of Qwen3.5-4B, from a FLOP count and an assumed utilisation of 25 to 45%.
- At batch 1, Granite ran at 1,153 to 1,320 tokens a second, measured at 658 and 6,615 tokens.
- One epoch over all 9,428 rows of the BIRD train set, as the trial tokenised them, takes about 2.2 to 2.5 hours; two take 4.4 to 5.0 hours. **So one epoch fits an evening of three hours, and two do not, at batch 1.** Entry 4 fixes the training set (amended 29 December 2026, review of pull request 5: entry 4b), and the time scales with its tokens.
- The arithmetic, its two ways of counting and its limits are in the entry 2 log, section 7. Rows shorter than 658 tokens were not timed, and no whole epoch was run.

### 2.4 Quantisation and serving

**Format and runtime.** Merge the adapter, convert it with llama.cpp's `convert_hf_to_gguf.py`, and quantise with [`llama-quantize`](https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md) to Q8_0, Q5_K_M and Q4_K_M. Keep the smallest quantisation whose paired interval of the drop stays within 2 EX points.

Serve with `llama serve` ([README](https://github.com/ggml-org/llama.cpp)), which exposes an OpenAI-compatible API. GitHub marks v1.2.0 (16 Dec) as the latest release, but it carries only a tag file. Binaries ship on build tags such as b13710 (25 Dec) ([releases](https://github.com/ggml-org/llama.cpp/releases)), so pin a build tag.

**Prompt caching on a hybrid model.** With a hybrid model, "a prompt that differs before the end can only be reused from a checkpoint". `--checkpoint-min-step` defaults to 8192 tokens ([server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)). So the schema goes first and the question in the last user message, with the spacing lowered and the server log checked for full re-processing. Amended 29 December 2026 (entry 2): Granite 4.1-3B is a dense transformer, not a hybrid, so this limit does not apply to it. The layout stays, because any prefix cache reuses a shared schema.

**Host: decided at entry 19, once a model exists** (Owner decision 5). The options as read today:
- **Oracle Always Free A1:** 2 OCPU, 12 GB, 10 TB a month of outbound data. Idle instances are reclaimed only if p95 CPU, network and memory are all below 20% over 7 days. A card is needed at sign-up for identity checks ([limits](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), [FAQ](https://www.oracle.com/cloud/free/faq/)).
- **Hugging Face:** Docker and Gradio Spaces need PRO at $9 a month. Free hardware is 2 vCPU and 16 GB, and "will go to sleep" when unused. CPU Upgrade is 8 vCPU and 32 GB for $0.03 an hour ($22 a month) ([overview](https://huggingface.co/docs/hub/spaces-overview), [pricing](https://huggingface.co/pricing)).
- **Rejected:** ZeroGPU (Gradio and PyTorch only; per-visitor quotas of 2 to 5 minutes a day); in-browser wllama (a 2.7 GB download per visitor); Workers AI LoRA (only `mistral`, `gemma` or `llama` bases) ([ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu), [Workers AI](https://developers.cloudflare.com/workers-ai/features/fine-tunes/loras/)).

**Speed is unmeasured.** The only third-party figure is generation speed for Qwen2.5-3B Q4_K_M: 10.57 tokens per second on a 4-core A1 ([benchmark](https://tiffena.me/blog/ai-infrastructure/benchmark-cpu-only-llm-inference-oracle-ampere-a1-llama.cpp-ollama-docker/), Nov 2025). Prefill is unmeasured: a cold 2,500-token prompt is about 2.1 × 10¹³ FLOPs on 2 cores. Entry 11 measures a 2-thread proxy at home before the host decision.

**Edge and site.** A Cloudflare Worker (`/api/sql`) handles [Turnstile](https://developers.cloudflare.com/turnstile/plans/) (free, unlimited challenges), rate limits and size caps. The [rate-limit binding](https://developers.cloudflare.com/workers/runtime-apis/bindings/rate-limit/) counts per location and calls IP keys "not recommended", so keys are Turnstile-verified session IDs.

The 100,000 requests a day are per account, but static assets are free and unlimited ([limits](https://developers.cloudflare.com/workers/platform/limits/), [assets](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/)), so only `/api/*` uses the quota. Demo databases must be 25 MiB or less and run in [sql.js](https://www.npmjs.com/package/sql.js) 1.17.0 (MIT); [sqlglot](https://pypi.org/project/sqlglot/) 30.41.0 (MIT) parses SQL for checks.

## 3. Where it runs and what it costs

| Part | Where | Free limit (source) | Is free enough? |
|---|---|---|---|
| Training, spike, baselines, local latency | Home RTX 4070, queue slots | $0 | Yes. Electricity is not counted. |
| CI | GitHub runners | Free for public repositories; 4 CPU, 16 GB, 14 GB SSD, no GPU ([docs](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)) | Yes, with a CPU smoke model. |
| Site and edge Worker | Cloudflare Workers | Assets unlimited; 100,000 `/api` requests a day; 10 ms CPU | Yes. Deployment waits for Owner decision 11. |
| Model endpoint | Decided at entry 19 | Oracle A1 is $0; HF is $9 a month, or $31 with CPU Upgrade, for always-on | Unknown until entry 11's proxy is measured. |
| Weights | Hugging Face Hub | Public storage "best-effort" ([limits](https://huggingface.co/docs/hub/storage-limits)) | Yes, at about 10 to 20 GB. |
| Frontier comparison | Vendor APIs, decided at entry 17 | No free tier ([Claude](https://platform.claude.com/docs/en/about-claude/pricing) needs a $5 minimum purchase) | **No.** About $15 to $170 one-off at today's prices. |
| Fresh-set checking | A person | Kane's time, or a paid annotator | See Owner decision 7. |

**Frontier prices today,** per million tokens, input / output; the Batch API halves them. All are re-read at entry 17.
- [Claude](https://platform.claude.com/docs/en/about-claude/pricing): Opus 5.6 $4 / $20, Haiku 5.5 $0.10 / $0.50.
- [OpenAI](https://developers.openai.com/api/docs/pricing): gpt-6.3-astra $8 / $40.
- [Gemini](https://aistudio.google.com/docs/pricing): Carbon $4 / $20.

**Estimate** for one run over 650 to 800 items, at about 2,500 input and 150 output tokens each: Opus 5.6 about $8.45 to $10.40; gpt-6.3-astra about $16.90 to $20.80; Haiku 5.5 under $0.30. Zero-shot plus 3-shot doubles this, reasoning output multiplies it, and the latency subset adds under $10.

## 4. Evaluation

**Datasets.**
- **Train:** BIRD23-train-filtered. A verified sample of BIRD train needed corrections in 61% of instances ([ReViSQL](https://arxiv.org/abs/2603.20004)). Optionally a SynSQL subset (Owner decision 3a). Amended 29 December 2026 (entry 4a): held until Anthropic answers (4.1). Then BIRD's training set trains the general adapter, and pairs for the three known databases from a local open-licence model train the narrow one; no pair is written by Claude.
- **Mini-dev:** the 500-item SQLite set, pinned to the 28 Oct 2026 revision. Expert review found errors in 52.8% of the original mini-dev ([Jin et al.](https://arxiv.org/abs/2601.08778)), so older results are not comparable and errors remain possible. Amended 29 December 2026 (entry 4a): the October 2026 set (release "Mini-Dev 1024", Hugging Face revision `5b256b5a`) is another exam, not an update of the 2025 one, and it runs on its own October 2026 databases, which differ from the 2024 packages. It is the limit, shown beside the headline as "hard questions on databases it has never seen".
- **Fresh set:** 300 questions (150 at minimum) on 3 new SQLite databases built from open data published after February 2026. It is the headline evidence. It stays private until entries 17 and 18 finish; later re-runs are labelled "possibly contaminated". Amended 29 December 2026 (entry 4a): the private questions are on the three known databases the model is trained for, written after the pilot's decision and frozen before any training pair for them exists; size, mix and authors are entry 5's decisions (4.1).
- **Pilot set** (added 29 December 2026, entry 4a): BIRD dev, 2025-11-06 revision, 1,534 questions on 11 databases, for the pilot of 4.1. No verdict word.
- **Guardrail set:** 50 off-topic questions and 30 injection prompts, each expecting `-- CANNOT_ANSWER`.

**How the fresh set is made.**
- Both model families draft questions, half each, and each writes reference SQL for every question without seeing the other's.
- The drafters are the build agents (Claude family) and a local open model from a family not in the comparison, run in a home slot; for example Gemma 4 12B, whose Q4_0 weights take 6.7 GB ([Google](https://gemma.ai/models/gemma-4/)).
- Each item records the question drafter, both SQL drafters and the adjudication.
- Every reference returns a non-empty result that tells answers apart.
- A person checks meaning as Owner decision 7 sets. Results are also reported by question drafter.

**Contamination.**
- Zero train/test overlap (exact and normalised SQL, near-duplicate questions); CI fails on any. Amended 29 December 2026 (entry 4a): for the public sets against BIRD's published training questions, CI fails on a shared database, an exact normalised question or query, or a near copy on the same database; near copies across databases are listed (entry 4a log).
- A memorisation probe: the model gets the question plus the first 30% of the reference SQL, and exact completions are counted. It runs on the base model (entry 9) and on the frontier models (entry 17), on mini-dev against the fresh set.
  - Amended 29 December 2026 (entry 9, first part): the probe does not run on the first evening. It compares public questions with the private ones, which do not exist until after the pilot's decision (4.1); a rate on public questions alone cannot tell memory from skill on short queries; its prompt form (the question and 30% of the reference) is not pinned; and it would take minutes the evening needs for the rows that decide the pilot. It runs on the untuned model when the private questions exist, beside entry 17's probe of the frontier models.

**Scoring (entry 6).**
- Amended 29 December 2026 (entry 9, first part): **stored replies of the BIRD questions.** A reply quotes BIRD's text (its table and column names, the question's values), so the repository holds, for each reply, the hash of its prompt and of its text, its tokens, how it ended, its reading and its scores (`docs/results/entry-09/`), and no text. The replies themselves stay with Kane, and anybody holding them can check them against the hashes and score them again. They are scored where they are, with BIRD's databases fetched there; CI recomputes every figure from the stored scores.
- The official BIRD EX is `set(predicted) == set(reference)`, with a 30 s timeout, and every error scores 0 ([evaluation_ex.py](https://raw.githubusercontent.com/bird-bench/mini_dev/main/evaluation/evaluation_ex.py)). It is kept for agreement with the official scorer.
- Added: a strict variant (multiset comparison, order-sensitive when the reference has `ORDER BY`); EX with empty-reference items excluded; Soft-F1; valid-SQL rate; refusal accuracy; and a "suspected reference error" adjudication queue.
- The SQLite version is pinned, and `sqlite_version()` is recorded in CI and in sql.js, because the browser's 5 s limit can disagree with the scorer's 30 s.
- Error categories by sqlglot rules: syntax, unknown table or column, join, aggregation or GROUP BY, filter value, unused evidence, extra or missing columns, ordering or limit, timeout. Approved 29 December 2026 by Kane: "Được, dùng" (yes, use it), for sqlglot 30.41.0 (MIT) on the home computer and in CI. It is pinned with its hashes in `uv.lock` and brings no other package.
- Amended 29 December 2026 (entry 6): **reading the answer,** one rule for every model, written before any real answer was scored. The answer is the last fenced block tagged `sql` or `sqlite`; with none so tagged, the last fenced block; with no fence, the whole reply. A fence opened and never closed is no answer, and so is a block with no statement, with more than one statement, or with a statement that does not begin with `SELECT` or `WITH`. A reply that holds `CANNOT_ANSWER` and no query is a refusal. No answer and a refusal score 0 on every right-or-wrong score and stay in n. The log lists each kind of reply with its fixtures. Amended 29 December 2026 (review of pull request 6): the plan stands and the code follows it: a reply whose last fence is never closed is no answer, whatever stood before it, and so is a fence on one line.
- Amended 29 December 2026 (entry 6): **execution.** Each query runs in its own process on a read-only connection (`mode=ro`, `query_only`, and an authoriser that allows reading only), with a 1 GiB heap limit and a 1,000,000-row limit (the largest reference, dev 384, returns 228,765 rows). The time limit is counted in steps of SQLite's progress handler, which are the same on every computer for one SQLite version and one database: `STEP_LIMIT` in `python/eval` is 2,500,000,000 steps. On a GitHub runner it sorts the 2,034 reference queries as BIRD's 30 s did there: every reference that took under 30 s takes fewer steps, and dev 518 (85.6 s, 3.03 billion steps) takes more. The runner did 21 to 107 million steps a second depending on the query, so the limit is no fixed number of seconds (entry 6 log). A wall-clock limit of 120 s stays as a backstop for work that SQLite does not count as steps; a query it stops is marked apart, because that depends on the computer. Amended 29 December 2026 (review of pull request 6): temporary data stays in memory (`temp_store = MEMORY`) under the heap limit, so a sort of everything ends at a limit and not at a full disk; the rows sent back stop at 64 MiB. A stored run records the SQLite version and the step limit, and each answer its status, so a run at home and one in CI agree.
- Amended 29 December 2026 (entry 6): **the scores.** The official EX is BIRD's, kept to agree with BIRD's code and its published numbers. Strict EX compares rows as a multiset, and as a list when the reference ends in a top-level `ORDER BY`, read by sqlglot; a question whose reference returns nothing, does not finish, or reads the clock leaves n, so strict EX is also the "EX with empty-reference items excluded". A reference that reads the clock gives another answer at another moment (dev 178 fails against itself), so no stored answer to it can stay right; the official EX keeps BIRD's rule and scores what the moment gives. Amended 30 December 2026 (entry 4b): **runs laid beside each other are scored as of one instant,** 2026-12-29 12:00:00 UTC, the day the stored results of entry 9 were scored. Scored again on 30 December, the same reply to dev 1235 turned from wrong to right. This holds for every later entry that scores a run (9 with the tuned rows, 12, 13, 17 and 23). Amended 30 December 2026 (entry 6, one instant and one test): the scorer itself does it now (`python/eval/src/bantam_eval/clock.py`), so whoever scores, scores as of that instant and in UTC. A stored result names the instant (`as_of`), and two results are laid beside each other only if it is the same. The strict EX still leaves out a question whose reference reads the clock: with the instant it could count them, but that would move stored results, and the official EX counts them already. Two commands stand outside it: the replay of BIRD's own code pins the instant but not the zone, and entry 4a's check of the references (`bantam_data references`) reads the real clock, as its stored report did. The tolerant score is strict EX that also allows columns nobody asked for, the asked ones in their order. Soft-F1 is BIRD's with its known faults, so that it agrees with theirs, and it never gives a word. Every score compares floats exactly, as BIRD does.
- Amended 29 December 2026 (entry 6): **suspected references** go to a queue for a person (`words.suspects`): those reported to BIRD (`testsets/known-issues.json`), the ten worst of entry 4a (`testsets/worst-references.json`; no score accepts another row from a tie or another five of "at least five", so a person decides), those that read the clock, those that return nothing or do not finish, and those that every model answered and none matched.
- Amended 29 December 2026 (entry 6): sqlglot parses all 2,034 reference queries, but not a double-quoted `ESCAPE` string, which SQLite runs; it parses `DISTINCT ON`, `REGEXP` and `MATCH`, which SQLite refuses. An answer it cannot parse gets the kind "not parsed by sqlglot", and one answer can get two kinds (log).

**Statistics and the verdict.** Δ is small-model EX minus frontier EX, with a paired bootstrap 95% interval [L, U] (10,000 resamples, fixed seed). p is McNemar's exact two-sided p, compared before it is rounded. Amended 30 December 2026: until then the interval alone gave the word (below).

| Verdict | Rule |
|---|---|
| beats | L > 0 and p < 0.05 |
| trails | U < 0 and p < 0.05 |
| matches | −3 ≤ L and U ≤ +3, and not "beats" or "trails" |
| inconclusive | anything else: the interval reaches beyond ±3 points, and it holds 0 or p is not below 0.05 |

95% half-widths in EX points. The single-model column is at p = 0.6. The paired columns are at zero difference, where d is the share of items on which the two models disagree. My calculations, matching the review's.

| n | single model | paired, d=10% | d=20% | d=30% |
|---|---|---|---|---|
| 150 | ±7.8 | ±5.1 | ±7.2 | ±8.8 |
| 300 | ±5.5 | ±3.6 | ±5.1 | ±6.2 |
| 500 | ±4.3 | ±2.8 | ±3.9 | ±4.8 |
| 650 | ±3.8 | ±2.4 | ±3.4 | ±4.2 |

"Matches" is out of reach on the fresh set unless the models disagree on few items. The site therefore always prints the interval beside the word, and the generator emits "inconclusive" whenever the rules give nothing else. At 80% power, 150 items detect gaps of about 7 to 12.5 points.

Amended 30 December 2026 (entry 6, one instant and one test; decided by the planner):
- **"Beats" and "trails" need both** the interval and the exact test: the word speaks of the interval, and the interval alone is too kind at the edge. Of 500 questions, 5 won and none lost put its lower end above zero, and five coin tosses fall that way or all the other in one case of sixteen (p 0.0625). That pair now gives "matches", since its interval lies within ±3 points; 48 won and 30 lost gives "inconclusive" (p 0.0535) and 49 and 30 gives "beats" (p 0.0422).
- **When it was decided:** nobody had seen an answer of a tuned model or of a large one. What had been seen are the untuned model's rows of entry 9, which get no word.
- Kane's limit of ten points in the pilot is another rule and stays as it is.

Amended 29 December 2026 (entry 6):
- **The score.** The word is drawn from strict EX, as entry 6 proposes, because the official EX counts a list in the wrong order and a lost duplicate as right. The official EX is printed beside it. Amended 29 December 2026 (review of pull request 6, decided by the planner): this stands, and every number on the site names its score, "strict EX" or "BIRD's official EX" (entries 14 and 16). The pilot is decided by the official EX instead, as 4.1 fixes.
- **The interval.** The percentile interval of 10,000 paired resamples with seed 20261229, rounded to two decimals before the rule is applied. Beside it stand the interval that resamples whole databases and the p of McNemar's exact test, which decides with it.
- **The minimum.** A word needs at least 75 paired questions, on a whole set and on a slice; below that the site prints the interval and no word. At 30, the design brief's proposal, the half-width at zero difference is about ±16 points when the models disagree on 20% of questions; at 75 it is about ±10 (normal approximation, computed by entry 6).
- **Slices** are only those fixed before any run: the length band, the shape of the reference query, whether evidence is given, and the known or unknown group (`words.SLICES`). Any other is refused.
- **Gaps in the runs.** A missing answer counts 0 and stays in n. A question that both runs leave out leaves n; one that only one run leaves out stops the comparison. A model against itself gives [0, 0] and "matches". Amended 29 December 2026 (review of pull request 6, decided by the planner): "leave out" means a row whose score is set aside, as a reference that returns nothing. A question that neither run holds at all stops the comparison with a message that names it; nothing is dropped in silence. A stored run must hold every question of the set it names.

**Fair comparison.**
- Every model sees the same schema, evidence and question. The tuned model runs zero-shot; frontier models run zero-shot and 3-shot (fixed train examples), and both are reported.
- Reasoning settings, temperature and model IDs are fixed and stored.
- Latency is split into cold (process and model load), schema-cache miss and warm, at concurrency 1. Repeats of one item are labelled exact cache hits.
- Frontier latency comes from one client in one region, network included. Small-model latency comes from the RTX 4070 and the 2-thread proxy (entry 11), then from the real host (entry 20), each labelled.
- Cost is the tokens used × the list price on the run date. The small model's paid-equivalent cost is the measured host's published price ÷ requests per hour, assuming 100% utilisation; owned hardware is labelled with no price.

**Never claimed:** state of the art; SQL skill beyond SQLite and these schemas; frontier models being "worse" in general; "faster" on hardware not measured. Training electricity and engineering time are excluded from the cost, and the page says so.

**CI thresholds** (no GPU in CI):
- The scorer agrees 100% with BIRD's script on fixtures, and the published numbers equal those recomputed from stored predictions.
- Every word on the site and in the README equals the generator's verdict, and train/test overlap is zero.
- The quantisation drop's paired interval stays within 2 points.
- The deployed model has a valid-SQL rate of at least 97% and refusal accuracy of at least 90%.
- A tiny GGUF runs 10 items end to end on the CPU runner.

CI cannot prove that the stored predictions came from the published GGUF; the QA in entry 25 re-runs 20 items live.

### 4.1 The pilot, the decision and the private questions

Added 29 December 2026 (entry 4a), after Kane chose to narrow the job and to try it first.

**The training hold (Owner decision 13).** Anthropic's Usage Policy, effective 8 December 2026, lists as prohibited: "Use outputs to train an AI model (e.g., "model scraping" or "model distillation") without prior authorization from Anthropic" ([policy](https://www.anthropic.com/legal/aup)). Kane is asking for that authorization in writing. Until he has the answer: no training run, no builder of training data, no training pair. Whatever the answer, no text written by a Claude model, Claude Code included, ever enters a training prompt or answer: not a question, not a query, not a description of a column. So the frozen prompt of entry 4a uses only BIRD's own wording (`prompt_template.txt`, `schemas/sqlite.json`) and Granite's chat tokens; the descriptions of entry 5's databases come from their publishers or from a person; and training pairs come from a local model with an open licence. These are `AGENTS.md` rules 8 and 9.

**1. The pilot, on public questions; it costs Kane no hour.**
- **The questions:** BIRD dev as revised on 6 November 2025: 1,534 questions on 11 databases. Three are the "known" databases, `card_games`, `formula_1` and `thrombosis_prediction`, with 528 questions (191, 174 and 163). The other eight are "unknown", with 1,006. The files, their counts and a hash of every prompt are pinned in `testsets/manifest.json`.
- **Four versions of Granite 4.1-3B:**
  1. untuned;
  2. untuned, with three worked examples in its prompt, drawn by the rule entry 4a fixes (other questions of the same database, never the question itself, a question with the same reference query or a near copy);
     - Amended 29 December 2026 (review of pull request 5): never a question whose reference query has the same skeleton, with string and number literals masked and aliases dropped, which three draws had. The examples are other questions of the same test set, with that set's reference queries, so they can give part of an answer away: 156 questions share a quoted value of four characters or more with one of their examples. Version 2 is a row for comparison, not a claim.
     - Amended 29 December 2026 (closing review of pull request 5): after the skeleton rule, 15 dev questions still get an example whose query shares 80% or more of its tokens with their own (231, 250, 261, 447, 534, 538, 578, 638, 748, 782, 927, 1158, 1356, 1420 and 1462; the reviewer's count, 18 before). They stay, and are named here.
  3. tuned on BIRD's training set (the general adapter);
  4. the general adapter, tuned further on pairs for the three known databases (the narrow adapter).
- **What counts:** each version's gain over the untuned model inside each group, paired, with its 95% interval. Never the raw difference between the groups: they differ in difficulty (18.5% of the unknown group's reference queries are nested, against 8.9% of the known group's).
- **The rule for going on, written before any run:** go on only if (a) the 95% interval of the narrow adapter's gain over the general adapter, on the 528 known-database questions, stands above zero; and (b) the narrow adapter's gap to a cheap large model on the same 528 questions stays within a limit that Kane sets in writing before he sees any number (Owner decision 14).
  - Amended 29 December 2026 (review of pull request 5, decided by the planner, because the interval, the gap and the force of the rule were open), the rule whole:
    - **(a)** The paired bootstrap over questions, two-sided 95%, on the 528 known-database questions: its lower end is above zero. Replaced 30 December 2026 (decided by the planner; nobody had seen an answer of a tuned model or of a large one): on those 528 questions the narrow adapter wins more than it loses against the general adapter, **and** McNemar's exact two-sided p is below 0.05, compared before it is rounded. The interval is printed and decides nothing. By the interval alone, 4 won and none lost would have passed. It is the rule of the gate (entry 4b), by the same code (`stats.sure_gain`).
    - **(b)** Kane's answer, "10 điểm" (ten points), given 29 December 2026 before any number existed: the measured gap, the large model's EX less the narrow adapter's on the same 528 questions, is at most 10.0 points. Its interval is printed beside it. The large model is Haiku 5.5, named by its exact model id at the time of the run, with the same prompt and no examples, since the narrow adapter gets none.
    - **Force:** if either part fails, the pilot stops there; only Kane's written word goes past it.
    - **One comparison,** registered beforehand, so no correction for many comparisons applies. The interval over whole databases is shown in the other tables and not used here: three databases are too few.
  - Amended 29 December 2026 (closing review of pull request 5, decided by the planner as the plan's keeper, before any number exists, because the rule still left four choices to somebody who has seen the numbers):
    1. **The score that decides** is BIRD's official execution accuracy. The strict score stands beside it and decides nothing.
    2. **Haiku 5.5 is called with no thinking parameter at all,** so it runs as its maker ships it on that day, and the request is stored whole. Any other setting is a row of its own that decides nothing.
    3. **One narrow adapter:** its data, its settings and its seed are frozen and hashed before the general adapter's result on the known questions is looked at. A second one is a second pilot, and the site and the log say that it is the second.
    4. **The bootstrap:** 10,000 resamples, seed 20261229, in the code.
  - Amended 29 December 2026 (review of pull request 6, decided by the planner before any number exists, because the large model's run and the general adapter still left choices to somebody who wants to go on):
    1. **Haiku 5.5's request** sends no thinking parameter, no effort and no temperature, and `max_tokens` 16,000, so that no answer is cut and nobody can win by cutting one. `words.pilot` refuses a run of the large model without its stored request, or with any of those sent, or with another `max_tokens`. Amended 29 December 2026 (closing review of pull request 6): the stored request holds `model`, `max_tokens` and `messages` and nothing else, so no `stop_sequences`, no `system` prompt, no sampling or thinking field; `model` is `claude-haiku-5-5`; `max_tokens` is exactly 16,000; `messages` is one user message holding the pinned prompt, whose hash each stored answer carries and the manifest pins (`prompt_user`: BIRD's prompt less its two step sentences, with no chat tokens).
    2. **One run** of Haiku 5.5, its request and its answers stored whole. Every other run of it is a row that decides nothing.
    3. **One general adapter as well as one narrow adapter,** each frozen and hashed before the other's result on the known questions is seen. A second pair is a second pilot, and the site and the log call it that.
- **No verdict word.** Large models may have seen these public questions, so the pilot gets no verdict word on the site. Its numbers go to `docs/qa/` with their intervals.
  - Amended 29 December 2026 (entry 6): `words.pilot` computes each version's gain over the untuned model inside each group, and the two gains of the rule with its decision, by the official EX as the rule says, and gives no word.
- **What it needs:** versions 1 and 2 need one card evening and no training. Versions 3 and 4 need the training hold lifted. The cheap large model needs a small spend (decision 4).

**2. The decision.** Kane reads the pilot against the rule and chooses: go on to the private questions, or stop. Amended 29 December 2026 (review of pull request 5): if the rule fails, the pilot stops, unless Kane writes otherwise. If he stops, the general adapter and the untuned rows stay, and the site reports the October limit and the pilot's lesson.

**3. The private questions (entry 5).** On the three known databases of entry 5, written after the decision, then frozen and hashed before any training pair for those databases exists. Their size, their mix and their authors are entry 5's decisions. What the research of 29 December 2026 says about each:
- **Size.** A half-width of ±3 points at zero difference needs about 427 questions if the models disagree on 10% of them, and about 854 at 20%; 300 give about ±5 at 20% (normal approximation, computed by the researchers). "Matches" is almost out of reach.
- **Mix by length.** On the October set, Haiku 5.5 is right on 79.3% of questions of 25 words or fewer and about 58% of longer ones (computed by the researchers from [published verdicts](https://github.com/AlessandroTrimarco/bird-minidev-sql)). The mix can decide the verdict, so it is fixed before anyone drafts.
- **Mix by difficulty.** A difficulty label carries little: 162 of the October set's 460 "challenging" questions use a single SELECT. Slice by question length and by the shape of the reference query instead.
- **Mix by database.** An equal share per database keeps a database-clustered interval honest.
- **Who writes which part.** If Claude drafts questions and writes references, and Claude models are then compared on them, the large models may be favoured: report results by drafter. Kane's own questions make the test more believable. Test questions are not training data, so rule 9 does not bar Claude from drafting them; it bars them from ever becoming training pairs.

**What goes on now, and what waits:**

| Entry | Now | Waits for Anthropic's answer | Waits for Kane |
|---|---|---|---|
| 4a, test files (this entry) | yes | | |
| 4b, training data builder | | yes | decision 3a |
| 5a, three databases | | | topics and licences |
| 5b, private questions | | | the pilot decision; decision 7 |
| 6, scorer | yes | | |
| 7, guardrails | yes | | |
| 8, frontier runner, no key | yes | | |
| 9, baselines | untuned rows | tuned rows | a card evening |
| 10, smoke model | the code | | |
| 11, latency harness | the code | | a card evening |
| 12, training | | yes | slots |
| 13 to 25 | | after 12 | as before |

## 5. Safety, abuse and privacy

- Visitors ask only about fixed demo databases; input is capped at 300 characters and output at 256 tokens. Turnstile and per-session limits apply, and the endpoint key stays a Worker secret.
- SQL runs only in the visitor's browser, read-only, in a Web Worker stopped after 5 s, with a row limit. Only a single `SELECT` or `WITH` is accepted.
- Output is shown as code text, never as HTML. The model has no tools and no secrets; the guardrail set measures refusals.
- No IP addresses or question text are logged by default (Owner decision 10). Frontier keys sit behind spend caps. BIRD's CC BY-SA attribution appears on the site and the data card.

## 6. Design

**The look.** A data lab notebook: warm off-white paper with dark ink, plus a dark theme. A serif for headings, a sans-serif for text, monospace for SQL and tables. Two accents, distinct for colour-blind viewers: one for the small model, one for frontier models. Real tables, no illustrations.

**The screens.** Landing; playground (database picker, schema browser, two columns); scorecard (intervals, verdict words, latency strip plots, quantisation chart); error gallery; method page (data card, model card, what is never claimed).

**Real data from the start.** Entry 3's mock-ups use real BIRD rows and reference SQL. Screens switch to stored predictions as soon as they exist. Phone (390 px) and desktop screenshots go to the owner at entry 3 and again at entries 14 to 16. All site entries before entry 25 are built and screenshotted in CI, not deployed.

## 7. Pull-request plan

### 7.1 Entries

Each entry is one pull request, reviewed independently and merged after QA.

**Phase A: foundations and the go/no-go**
1. **Scaffold and CI.** A Python (uv) workspace; a TypeScript site and Worker; CI jobs `lint`, `types`, `test`; a no-comments check; the `docs/` index; `docs/qa/`.
   - Verifiable: all three jobs pass on main. Depends on: none.
2. **Windows training spike** (7.2). It chooses the base model, the variant, the thinking mode and `max_seq_length` (amended 29 December 2026: entry 12 sets `max_seq_length`, see 2.3). **Owner** approves the table and grants the slot.
   - Verifiable: a `docs/qa/` report with dedicated VRAM, tokens per second, stop latency, the resume curve, the kernel-path comparison and the decision. Depends on: 1, Owner decision 12.
3. **Design brief and mock-ups** with real BIRD rows; screenshots to the owner. **Owner** approves.
   - Verifiable: screenshots in `docs/design/` and the approval recorded. Depends on: 1.
4. **Dataset builder and data card.** BIRD23-train-filtered; mini-dev pinned to 28 Oct 2026; SynSQL subset if chosen; SHA-256 manifest; prompt-length statistics; demo-database sizes against 25 MiB.
   - Verifiable: a rebuild reproduces the hashes, and the overlap test passes. Depends on: 2, Owner decision 3a.
   - Amended 29 December 2026 (entry 4a): split in two. **4a, now:** the test files: BIRD dev 2025-11-06 and the October mini-dev pinned by revision and SHA-256, their databases pinned by checksum, the manifest, every reference query run read-only, the frozen prompt and its worked examples, and the overlap with BIRD's published training questions. **4b, after Anthropic's answer (4.1):** the training data builder, the token limit, the data card and the pairs for the known databases, from a local open-licence model. Amended 29 December 2026 (review of pull request 5): entry 12 owns the length limit (`max_seq_length`, 2.3); 4b builds the data under it and reports the lengths.
   - Amended 29 December 2026 (review of pull request 8, decided by the planner): **a gate for 4b, before the first training pair is built.** The training pairs carry the prompt, so one question comes first: does another layout of the schema lift the untuned model? If it does, a part of every later gain would be the repair of our prompt. On the known questions, 101 of 528 untuned replies ask a table for a column of another table ([qa/entry-09-results.md](qa/entry-09-results.md), section 4).
     - Amended 29 December 2026 (closing review of pull request 8): the form is pinned, and the rule is made tight. The reasons for the form are in [qa/entry-04b-prompt-form.md](qa/entry-04b-prompt-form.md).
     - **The form:** the present prompt, whole, and right before the question BIRD's own heading "Database Schema:" once more, with one line for each table: its name, its columns and its keys, in the schema text's own words. `testsets/manifest.json` holds the hash of each of its 528 prompts (`prompt_table_lines`). The commit that pins them is on `main` before the card is asked for.
     - **The run:** one run of the untuned model on the 528 known questions, paired with entry 9's "known, no examples" (`card-1`). A run that was stopped goes on in the same folder and is still that one run. Nothing is scored before all 528 are answered.
     - **The rule:** the form is adopted only if the paired 95% interval on official EX lies wholly above zero. The interval is the one the results page computes (10,000 resamples, seed 20261229). Replaced 30 December 2026: more questions won than lost and an exact two-sided McNemar p below 0.05 decide, and not the interval (below). A better figure alone adopts nothing, and no other score decides. If the form is adopted, it becomes the prompt of every row, tuned and untuned, and all base rows are measured again with it before anything is tuned. Else the present form stays.
     - **What decides nothing:** a second run, or a second form.
     - Amended 30 December 2026 (review of pull request 9, decided by the planner): **how the run is read,** fixed before anybody has a reply of it. `uv run python -m bantam_eval.gate` reads it, and the card is asked for only after that command is on `main`.
       - **What is compared:** the 528 rows of the new run with the stored `card-1` rows of "known, no examples", by question. The old replies are not scored again. The difference is new less present.
       - **A row the 120 s wall stops** is run once more, alone, with 900 s, and once only. What is still stopped is wrong. Amended 30 December 2026 (closing review of pull request 10): so is a row whose process died.
       - **Read once.** Added 30 December 2026 (the same review): the first finished reading counts, and the command reads no run after it. A reading it refuses shows no verdict and is told on the page.
       - **As of one instant.** A query that asks for today's date gets 2026-12-29 12:00:00 UTC, on both sides and in both goes, whenever the run is read. The stored rows were scored on that day, and an age counted by days can agree with one counted by year on one day and not on the next. This instant is part of the rule, as the seed is.
       - **The scorer must be the one of `card-1`:** the same limits, the same SQLite and the same code that reads, runs and scores an answer. If one differs, the command refuses. Amended 30 December 2026 (entry 6, one instant and one test): the instant moved from this command into the scorer, so two of the four pinned hashes moved too, those of `clock.py` and `execute.py`. That is no new choice: the instant and the zone are the ones fixed above, the command already ran that code, and every stored row of `card-1` whose reply or reference asks for now comes back in every field through the scorer as it is now ([log](qa/entry-06-instant-and-test.md), section 3).
       - **The two runs must be made alike:** the model, its revision, the answer's limit, the rows of a batch, the libraries, CUDA and the driver in the two `run.json` are compared before a reply is read. If one differs, the command stops and names it. The generator is another by design: its two pinned hashes are allowed and no other.
       - **The rule, amended 30 December 2026** (review of pull request 10, decided by the planner; nobody had a reply of the run when it was made): the form is adopted if more questions are won than lost **and** the exact two-sided McNemar p is below 0.05, compared before it is rounded. The interval stays on the page and decides nothing. The reason: by the interval alone, 4 questions won and none lost would have adopted the form, and four coin tosses fall that way in one case of sixteen. The exact test asks for 6 there, and it holds no random draw.
       - **Refused:** more or fewer than 528 replies, a question answered twice, a reply whose prompt is not the pinned one of its question, and the first run's replies given as the new ones.
     - **The result, 31 December 2026: not adopted.** 24 questions won, 20 lost, exact two-sided McNemar p 0.65; +0.76 points on the 528 known questions, 95% interval [-1.70, 3.22], one run on the RTX 4070 at commit `f57a2d0` ([page](results/entry-04b/README.md), [log](qa/entry-04b-gate-result.md)). So the present form stays the prompt of every later row: the training pairs, both adapters, and Haiku 5.5. No base row is measured again.
     - **When:** it waited for the card. As before, no training, no builder of training data and no training pair begins before Kane's word (4.1, decision 13).
5. **Fresh held-out set** (private), drafted, checked and adjudicated as in section 4. **Owner** (checking, home slot).
   - Verifiable: every reference runs and returns a non-empty result, and the adjudication log is in `docs/qa/`. Depends on: 4, Owner decision 7.
   - Amended 29 December 2026 (entry 4a): split in two. **5a:** the three known databases, from open data, each 25 MiB or less, with descriptions from the publisher or a person (rule 9); Kane approves the topics. **5b:** the private questions, after the pilot's decision, frozen before any training pair for those databases; their size, mix and authors are decided here (4.1). Amended 29 December 2026 (closing review of pull request 6): limit for 5b: `words.load` reads only the sets in `testsets/manifest.json`, so the private questions' ids go into a manifest it reads before any run of them can be scored.

**Phase B: evaluation before what it judges**

6. **Scorer, statistics and verdict generator,** including "inconclusive".
   - Verifiable: 100% agreement with BIRD's script on fixtures, and verdict fixtures for all four words. Depends on: 4.
   - Amended 29 December 2026 (entry 4a): adds the length bands, a score that tolerates extra columns beside the strict one, intervals that resample whole databases, the pilot's paired gains inside each group, and the ten worst reference queries of entry 4a as fixtures. Goes on now.
   - Amended 29 December 2026 (entry 6): built as section 4 says. The agreement with BIRD's code on published answers and the scores of the ten worst references were run on a GitHub runner; the report is `docs/results/entry-06-scorer-check.json`.
7. **Guardrail set and refusal scorer.**
   - Verifiable: the fixtures pass. Depends on: 6.
8. **Frontier runner and cost calculator, with no key.** Tested on recorded API responses; zero-shot and 3-shot templates; a reasoning-settings field.
   - Verifiable: recorded fixtures produce the expected predictions and costs. Depends on: 6.
   - Amended 29 December 2026 (entry 4a): goes on now, with no key. Its worked examples come by the rule of entry 4a, so the large models see what the small one sees; the cheap large model of the pilot uses it.
   - Amended 29 December 2026 (closing review of pull request 6): limit for this entry: the large model's one run is named in its log, with the hash of its stored request and answers, before the narrow adapter's result is seen. Nothing in the code can tell that run from another.
   - Amended 30 December 2026 (entry 8): built with no key and no call, on answers written from the vendors' published schemas. What the entry settles, before anybody has seen an answer ([log](qa/entry-08-frontier-runner.md)):
     1. **Only the batch interface.** The vendors' pages name no key that makes a repeated single call safe, so a lost one may be paid twice. A batch can be found again for 29 days, and costs half. Latency is measured apart (entry 18).
     2. **The first answer that ends counts.** A cut answer, a refusal and an answer without a query are not asked again. A refusal counts as wrong; a cut answer is read by the same reader as the small model's. Only the vendor's own errors are asked again, three times in one start of the runner, and a run with a question missing has no result. A batch cancelled on the vendor's page is not sent again until a person starts the runner.
     3. **The price is read on the day of the run,** and a run stops before the limit of money given to it. A batch that a person says was never created counts with the most it can cost. An answer that ran at another place or tier than the table's price stops the run.
     4. **The one run is named** by its record, which holds the hashes over the ledger, over all stored requests and answers and over the replies as they are scored, names every commit it ran from, and is committed before the narrow adapter's result is seen.
     5. **Haiku 5.5 thinks unless told not to.** Its maker ships it with thinking on at effort `medium` (read 30 December 2026). The request of 4.1 stays as it is, with no thinking field; the record names how many answers thought.
     6. **The run waits for the gate of 4b.** The gate settles the prompt of every row, so the runner refuses a paid run before the gate's result is stored, and a form other than the one it settles. The other form is added to the runner only if the gate adopts it. Settled 31 December 2026: the present form stays, and the settings file holds it already.
9. **Base-model baseline and contamination probe** on both test sets. **Owner** (slot).
   - Verifiable: stored predictions and a probe report in `docs/results/`. Depends on: 2, 5, 6.
   - Amended 29 December 2026 (entry 4a): the untuned rows go on now, in one card evening: untuned Granite, without and with worked examples, on all 1,534 BIRD dev questions and on the October set. Amended 29 December 2026 (review of pull request 5): worked examples on BIRD dev only, since the October set has none (entry 4a log); and the length of a card evening for these replies is not measured. The tuned rows wait for 12. It no longer waits for 5.
   - Amended 29 December 2026 (entry 9, first part): split in two. **The first part, now:** `training/generate.py` (the model loaded once, greedy, replies stored as they come, a stop loses at most the running batch, a new start goes on), the evening's order, the first minutes as a measurement, the command from stored replies to results (`uv run python -m bantam_eval.baseline`), and the runbook. **The second part, after the evening:** the stored scores, the results and the page, and the plan's figures. The order of the evening, each part whole before the next, each drawn by question so that a cut part is a fair sample: the 528 known questions; the 1,006 unknown; the October 500; the 528 known with worked examples; the 1,006 unknown with worked examples; last the extra row, the 528 known with BIRD's full template. A reply may be 1,024 tokens long, above every reference query of both sets. Amended 29 December 2026 (rehearsal of entry 9 on the training computer): 1,280 tokens. The longest reference, dev 55, takes 1,021 of Granite's tokens as an answer, so 1,024 held it with three to spare. Amended 29 December 2026 (review of pull request 6): the verdict and the page count the rows the 120 s wall stopped, and those rows are run again on a second machine before the figures are final. Amended 29 December 2026 (entry 9, second part): they ran again on the same computer, alone and with a 900 s wall, and none is stopped by the wall any more. The second part is done: `docs/results/entry-09/card-1/`. Examples chosen for likeness, or laid out otherwise, were not tried. Whether another layout of the schema helps is the gate at entry 4b.
   - Amended 30 December 2026 (entry 4b): limit for this entry: every run it scores is scored as of 2026-12-29 12:00:00 UTC, the day of the stored results of entry 9, before it is laid beside another run (section 4, "the scores").
10. **CI smoke model.** `ggml-org/Qwen3.5-0.8B-GGUF`, which the llama.cpp README lists, or a Granite equivalent if entry 2 fails. Amended 29 December 2026 (entry 2): a Granite GGUF, because Granite 4.1-3B is the base model. As read on 29 December 2026, IBM publishes no Granite 4.1 GGUF smaller than [granite-4.1-3b-GGUF](https://huggingface.co/ibm-granite/granite-4.1-3b-GGUF) (Q4_K_M 2.10 GB). The smallest Granite GGUF is [granite-4.0-350m-GGUF](https://huggingface.co/ibm-granite/granite-4.0-350m-GGUF) (Apache 2.0, Q4_K_M 237 MB), whose config names another architecture (`granitemoehybrid`). Entry 10 chooses between them against its 10-minute limit.
    - Verifiable: the CI job passes in under 10 minutes, which is unmeasured until then. Depends on: 2, 6.
    - Amended 29 December 2026 (entry 4a): the code goes on now.
11. **Results schema and local latency harness.** RTX 4070, plus llama.cpp held to 2 CPU threads as a labelled host proxy; cold, miss and warm. **Owner** (slot).
    - Verifiable: tables are rebuilt from stored JSON in CI. Depends on: 2, 6.
    - Amended 29 December 2026 (entry 4a): the code goes on now; the measurements wait for a card evening.

**Phase C: training**

12. **Full fine-tuning run.** Config, seeds, checkpoints, adapter, stored predictions, draft model card. **Owner** (slots). Amended 29 December 2026 (review of entry 2): before the real run, one step at the longest training example and a kill and resume, both on the card; it also sets `max_seq_length`.
    - Verifiable: CI scores the stored predictions. Depends on: 2, 4, 6, 9, Owner decision 9.
    - Amended 29 December 2026 (entry 4a): waits for Anthropic's answer (decision 13). Then it splits in three: the general adapter (BIRD's training set); the pilot's narrow adapter (pairs for the three BIRD databases, discarded after the pilot); and, if the pilot passes, the narrow adapter for entry 5's databases.
    - Amended 29 December 2026 (closing review of pull request 6): limit for this entry: the two adapters' hashes are named in its log, the general adapter's before the narrow adapter's result on the known questions is seen and the narrow adapter's before the general one's; nothing in the code checks them.
    - Amended 29 December 2026 (review of pull request 7): limit for this entry: before `training/generate.py` answers for a tuned model, it stores four more things: a batch number, each batch's padded length, each batch's peak memory, and the Python version. In entry 9's run the batches can only be inferred from the time, the seconds and the batch size.
    - Amended 30 December 2026 (entry 4b): limit for this entry: every run it scores is scored as of 2026-12-29 12:00:00 UTC, the day of the stored results of entry 9, before it is laid beside another run (section 4, "the scores").
13. **Quantisation sweep:** predictions, size and RAM for each quantisation.
    - Verifiable: CI checks the paired interval of the drop. Depends on: 11, 12.
    - Amended 30 December 2026 (entry 4b): limit for this entry: every run it scores is scored as of 2026-12-29 12:00:00 UTC, the day of the stored results of entry 9, before it is laid beside another run (section 4, "the scores").

**Phase D: the site, built in CI only (no host, no budget)**

14. **Site shell and scorecard,** static, with frontier columns "pending".
    - Verifiable: CI fails when wording and verdicts disagree, and screenshots go to the owner. Depends on: 3, 9, 11.
    - Amended 29 December 2026 (entry 4a): shows the known databases and the October limit side by side; the pilot has no verdict word.
    - Amended 29 December 2026 (review of pull request 6): limits for this entry. Name the score at every number ("strict EX", "BIRD's official EX"). Decide before the first word is printed whether "beats" and "trails" also need McNemar's exact p under 0.05: at the edge the percentile bootstrap gives a word the exact tests do not support (528 questions, 5 against 0: lower end 0.19, McNemar p 0.0625). Closed 30 December 2026 (section 4): both words need the interval and the exact test.
    - Amended 30 December 2026 (review of pull request 11): limit for this entry and for 16: "matches" says beside itself what it means, "within 3 points". Where its interval leaves out zero, as for 5 to 0, the page adds that the difference leans to one side and is not sure. The interval alone does not say that to a stranger.
    - Amended 29 December 2026 (review of pull request 7): limit for this entry: the generator of the page checks each stored run's limits and SQLite version against the constants in `execute.py`. Today `words.py` compares them only between two runs, so two runs scored under the same other step limit still give a word.
15. **Playground** with precomputed answers from the small and base models; SQL runs in sql.js.
    - Verifiable: an end-to-end test and screenshots. Depends on: 13, 14.
16. **Error gallery and method page.**
    - Verifiable: each card links to a prediction ID, and the accessibility check passes. Depends on: 13, 14.
    - Amended 29 December 2026 (review of pull request 6): limit for this entry: the method page names the score at every number, strict EX for the word and BIRD's official EX beside it, and says why (49 of 70 answers with the order flipped and 12 of 404 real frontier answers right only as sets count as right under the official EX, by the review's count).
    - Amended 30 December 2026 (review of pull request 11): limit for this entry: the method page explains "matches" as entry 14 has it.

**Phase E: frontier comparison, gated on the budget**

17. **Paid frontier run.** Prices and data terms re-read; zero-shot and 3-shot; reasoning fixed; memorisation probe. **Owner.** First entry that needs the budget.
    - Verifiable: predictions for every item, and cost within 5% of the console. Depends on: 5, 7, 8, Owner decision 4.
    - Amended 30 December 2026 (entry 4b): limit for this entry: every run it scores is scored as of 2026-12-29 12:00:00 UTC, the day of the stored results of entry 9, before it is laid beside another run (section 4, "the scores").
18. **Frontier latency,** filling the frontier columns and regenerating the wording. **Owner** (small spend).
    - Verifiable: tables are rebuilt in CI. Depends on: 11, 17.

**Phase F: serving, gated on the host**

19. **Inference endpoint** on the chosen host: pinned build tag, cache-friendly prompt layout, health check. **Owner.** First entry that needs the host.
    - Verifiable: entry 11's harness runs against the public URL. Depends on: 13, Owner decision 5.
20. **Host latency,** replacing the proxy figures, with a paid-equivalent price.
    - Verifiable: labelled tables in CI. Depends on: 11, 19.
21. **Edge Worker:** Turnstile, session-keyed limits, size caps, CORS, no text logs.
    - Verifiable: a test for each limit and an abuse log in `docs/qa/`. Depends on: 7, 19.
22. **Live small-model path:** timeout, health check, status banner, fall back to the precomputed answer.
    - Verifiable: an end-to-end test with the endpoint down shows the fallback. Depends on: 15, 20, 21, Owner decision 10.
23. **Live frontier column** under a monthly cap (optional). **Owner.**
    - Verifiable: the cap is enforced and the quota card shows. Depends on: 17, 22, Owner decision 6.

**Phase G: release**

24. **Legal read, then publish the adapter, the GGUF and both cards.** **Owner** (published under the owner's name).
    - Verifiable: the card numbers equal `docs/results/`. Depends on: 13, 16, Owner decisions 3b and 8.
25. **Publish the fresh set, independent QA, deploy and launch.** **Owner.**
    - Verifiable: the QA rebuild matches, 20 live items pass, and zero blockers are open. Depends on: 17, 18 and all earlier entries, Owner decision 11.

### 7.2 Entry 2 in detail: the Windows spike

**Where it runs.** On the home computer, natively on Windows, only in a slot granted by the machine's queue. Everything sits in one folder: the environment, the Python, the caches and the outputs. It installs nothing outside that folder. Specifically:
- uv comes as a zip unpacked into the folder, not through an installer.
- These variables point inside the folder: `UV_PYTHON_INSTALL_DIR`, `UV_CACHE_DIR`, `HF_HOME`, `TRITON_HOME`, `TEMP` and `TMP`.
- `UV_PYTHON_INSTALL_BIN=0` and `UV_PYTHON_INSTALL_REGISTRY=0` stop uv from placing executables elsewhere or writing to the registry ([uv variables](https://docs.astral.sh/uv/reference/environment/)).
- If the MSVC runtime is missing, the three DLLs are copied into the folder's Python, as the triton-windows README allows, rather than installed.
- The driver must be 546.01 or later for the setting below. A driver update is not part of this entry.

**The one system setting it changes.** In NVIDIA Control Panel → Manage 3D settings → Program Settings, add the folder's `python.exe` and set "CUDA - Sysmem Fallback Policy" to "Prefer No Sysmem Fallback" ([NVIDIA](https://nvidia.custhelp.com/app/answers/detail/a_id/5490/~/system-memory-fallback-for-stable-diffusion)). It applies to that `python.exe` only, never to other programs. **Undo:** in the same place, set that program back to "Driver Default", or remove it, then click Apply.

**Approval table** (versions resolved for Windows and Python 3.12 today; licences as declared on PyPI):

| Package | Version | Licence | What it is for |
|---|---|---|---|
| uv (Windows x86-64 zip) | 0.14.0 | MIT or Apache-2.0 | Creates the Python and the environments inside the folder |
| CPython (python-build-standalone 20261215) | 3.12.16 | PSF-2.0; build scripts MPL-2.0 | The interpreter, stored in the folder |
| **Variant A: plain stack (57 packages)** | | | |
| torch (CUDA 13.2 wheel, PyTorch index) | 2.15.0+cu132 | BSD/Apache/MIT components per PyPI; bundles NVIDIA CUDA libraries under NVIDIA's terms | Training on the GPU |
| triton-windows | 3.9.0.post30 | MIT | GPU kernel compiler; the pair guaranteed for torch 2.15 |
| transformers | 5.27.1 | Apache-2.0 | Model code, including the PyTorch Gated DeltaNet path |
| peft · trl · accelerate | 0.22.0 · 1.20.0 · 1.16.0 | Apache-2.0 | LoRA, the SFT trainer, device handling |
| datasets | 5.2.0 | Apache-2.0 | Loads the 200 sample prompts |
| flash-linear-attention · fla-core | 0.6.2 · 0.6.2 | MIT | Triton Gated DeltaNet kernels, compared against the PyTorch path |
| kernels | 0.19.3 | Apache-2.0 | Pulled in by Transformers; may fetch compiled kernels from the Hub into `HF_HOME`; the spike records whether it does |
| 47 supporting libraries | numpy 2.5.5, safetensors 0.8.0, tokenizers 0.23.3, huggingface-hub 2.8.0, hf-xet 1.8.2, pyarrow 27.0.0, pandas 3.1.2, pydantic 2.14.4, regex 2026.12.23, psutil 7.2.2, sympy 1.14.0, networkx 3.7, jinja2 3.1.6, fsspec 2026.9.0, rich 15.0.0, typer 0.29.5, tqdm 4.70.2 and 30 smaller ones (full lock in the pull request) | MIT, BSD, Apache-2.0, ISC, PSF-2.0; tqdm MPL-2.0 and MIT | Their dependencies |
| **Variant B: Unsloth stack, separate folder (90 packages)** | | | |
| unsloth · unsloth-zoo | 2026.12.16 · 2026.12.13 | Apache-2.0 · LGPL-3.0-or-later | Fast LoRA with a chunked loss |
| torch · triton-windows | 2.14.1+cu130 · 3.8.0.post29 | as above | The pair Unsloth allows (`torch<2.15`) |
| transformers · datasets · huggingface-hub | 5.18.0 · 4.8.5 · 1.33.0 | Apache-2.0 | The versions Unsloth allows |
| xformers · bitsandbytes · torchvision · diffusers | 0.0.36 · 0.51.0 · 0.29.2 · 0.43.0 | BSD · MIT · BSD · Apache-2.0 | Unsloth's required dependencies |
| torchao · cut-cross-entropy · hf-transfer · mslk | 0.18.0 · 25.1.1 · 0.1.9 · 1.3.0+cu130 | **Not stated on PyPI** (mslk comes from the PyTorch index; its purpose is unknown) | Unsloth's dependencies. **Check before approving variant B.** |
| 28 more supporting libraries | aiohttp 3.14.5, requests 2.34.2, pillow 13.0.0, protobuf 7.37.1, sentencepiece 0.2.3, certifi 2026.11.20 and others; fsspec 2026.2.0 and typer 0.28.0 replace A's versions (full lock in the pull request) | MIT, MIT-CMU, BSD, Apache-2.0, PSF-2.0; certifi MPL-2.0 | Their dependencies |

Never installed: `causal-conv1d` (source only, needs a compiler), Docker, WSL, Conda. Conda is replaced by uv so that nothing is installed outside the folder; Unsloth's Windows page says `pip install unsloth` can be enough once PyTorch works.

**Steps.**
1. Write both lock files with hashes; install variant A into the folder.
2. Load Qwen3.5-4B text-only in bf16, both the post-trained model with `enable_thinking=False` and `-Base`. Generate 20 zero-shot answers each and record think-block leaks and SQL validity. Choose the variant.
3. Tokenise 200 BIRD train prompts with the real template. Record p50, p95 and the maximum, and set `max_seq_length` (amended 29 December 2026: entry 12 sets it, see 2.3).
4. Train with LoRA r=16 on all linear layers, batch 1, gradient checkpointing and a chunked loss: 30 steps at p50 length and 30 at p95. Log peak dedicated VRAM, tokens per second, and the Gated DeltaNet path that ran (fla Triton or PyTorch).
5. Compare the loss and gradients on one fixed batch between the fla path and the PyTorch path.
6. Drop the stop file at step 15 and time how long the GPU takes to free. Kill the process at step 20. Resume from the last checkpoint and check that the loss curve continues.
7. Only if variant B is approved: repeat steps 4 to 6 in its own folder.
8. Control: repeat steps 3 to 6 with Granite 4.1-3B in the passing variant.

**Pass:**
- No spill and no out-of-memory error at p95 length, with peak dedicated VRAM of 11.5 GB or less.
- The stop lands within one micro-batch.
- The resume continues the loss curve.
- The two kernel paths agree.

If it passes, the measured tokens per second replace the estimate in 2.3. **Fail:** switch to Granite 4.1-3B before entry 4 writes the prompt format; Qwen3.5-2B does not avoid the kernel risk.

Raw outputs stay on the training computer. The report in `docs/qa/` names no machine or path.

Amended 29 December 2026 (entry 2): the trial ran on 28 December 2026. What ran, what ran in part and what did not, and each pass condition, are in [qa/entry-02-spike.md](qa/entry-02-spike.md). The two Granite step logs and the token statistics, cleaned of paths and machine names, are in `training/results/spike/`, because a number stands only when CI recomputes it from committed results (`AGENTS.md`). The checkpoints, the launcher logs and the dataset text stay on the training computer.

## 8. Owner decisions

1. **Task** (now). Options: text-to-SQL, triage, JSON extraction.
   - Recommended: **text-to-SQL.** Open data, an objective metric, no overlap.
   - **Narrowed 29 December 2026 by Kane:** "Thu hẹp về ba cơ sở dữ liệu, thử trước rồi mới làm tiếp" (narrow to three databases, try it first, then go on). He was told that the October mini-dev is another exam on which a tuned 4B model scored 9.0. The job is questions about three known databases, with the October set as the limit beside it (2.1, 4.1).
2. **Base model** (end of entry 2). Options: Qwen3.5-4B, or Granite 4.1-3B.
   - Recommended: **whichever passes entry 2, Qwen first.** The spike's evidence decides, not opinion.
   - **Decided: Granite 4.1-3B,** by Kane on 29 December 2026: "Granite, đi tiếp ngay" (Granite, go on now). He was told that Granite 4.1-3B had been shown to train inside the card, and that Qwen3.5-4B was undecided because its first training step did not end before the computer's memory ran out. Not every pass condition of entry 2 was shown for Granite; the log answers each (section 9 there).
3a. **Training data** (entry 4). Options: BIRD23-train-filtered plus a SynSQL subset; filtered BIRD only; SynSQL only.
   - Recommended: **BIRD plus SynSQL.** It is in-distribution, and the choice is reversible by retraining.
   - Amended 29 December 2026 (entry 4a): decided after Anthropic's answer (decision 13). The options become BIRD's training set for the general adapter, plus pairs for the three known databases from a local open-licence model. No pair is written or filtered by Claude, whatever the answer.
   - Amended 29 December 2026 (review of pull request 5): the options are BIRD's filtered training set (BIRD23-train-filtered) for the general adapter, plus pairs for the three known databases from a local open-licence model. SynSQL is set aside for the first run, not dropped. No pair contains text written by Claude (rule 9); the words "or filtered" above go beyond rule 9 and are withdrawn.
3b. **Licence of the weights** (entry 24, after a legal read). The read covers whether trained weights are "Adapted Material" ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en)), serving BIRD databases to browsers, the fresh set's source-data licences, and keeping Qwen's Apache 2.0 notice (amended 29 December 2026, entry 2: Granite's Apache 2.0 notice, since Granite 4.1-3B is the base model). Options: CC BY-SA 4.0 or Apache 2.0.
   - Recommended: **CC BY-SA 4.0** unless the read says otherwise. It is the cautious choice.
4. **Frontier models and budget** (entry 17). Options: Opus 5.6 + gpt-6.3-astra + Haiku 5.5; Claude only; add Gemini Carbon.
   - Recommended: **the first, capped at about $60,** re-priced then. Two vendors' largest models make the claim credible, and a cheap model keeps it honest.
5. **Endpoint host** (entry 19). Options: Oracle A1 ($0); HF PRO ($9 a month, sleeps); HF PRO + CPU Upgrade (about $31 a month).
   - Recommended: **Oracle,** if entry 11's 2-thread proxy shows a warm answer within 10 s. It is the only free always-on option.
6. **Live frontier answers** (entry 23). Options: precomputed only, or live under a monthly cap such as $10.
   - Recommended: **precomputed first.** It costs nothing, and the playground stays complete.
7. **Checking the fresh set's reference queries** (entry 5). Hours are my estimate: about 4 minutes to check one reference.

   | Option | 150 items | 300 items |
   |---|---|---|
   | (a) Kane checks the meaning of every reference | about 10 h, $0 | about 20 h, $0 |
   | (b) Paid annotator checks every reference (median advertised SQL rate $35/h, [Upwork Insights](https://www.upworkinsights.com/rates), index of 25 Dec 2026; fees not checked; needs a confidentiality agreement) | about $350 | about $700 |
   | (c) Two independent drafters; Kane resolves every disagreement (assumed 30%, 5 minutes each) and checks 30 agreed items (zero errors bounds the agreed-item error rate at ≤9.5%, 95%) | about 6 h + one GPU slot, $0 | about 12 h, $0 |

   - Recommended: **(c) with 300 items.** A person still sees every disputed reference, the drafter families are recorded, and it halves Kane's hours against (a). With 150 items, the claim is stated only as an interval.
   - Amended 29 December 2026 (entry 4a): the set is now on the three known databases, and its size and mix are fixed in entry 5 with what 4.1 lists; the hours above assume 300 items.
8. **Publishing on Hugging Face and launching** (entries 24 and 25).
   - Recommended: **yes, after entry 25's QA.** It cannot be undone.
9. **Training runs in the queue** (entry 12). Options: a queue job, or manual starts.
   - Recommended: **queue job,** so there is one heavy job at a time.
10. **Logging visitor questions** (entry 22). Options: counts only, or text kept 30 days.
    - Recommended: **counts only.** No personal data.
11. **Site deployment and address** (entry 25). Options: a path under the personal site, or its own subdomain on Cloudflare Workers.
    - Recommended: **its own subdomain.** Separate traffic and limits.
12. **Approval of entry 2's table and setting** (before entry 2). Options: variant A only; A and B.
    - Recommended: **A now; B only after its four packages with unstated licences are checked.** It keeps the approval clean.
   - Amended 29 December 2026 (entry 2): only variant A ran. With Granite 4.1-3B chosen, no planned step needs variant B. Variant A's `pyproject.toml` and lock are in `training/`.
13. **Training with outputs of Claude** (added 29 December 2026, entry 4a; now). Anthropic's Usage Policy forbids using outputs to train a model without prior authorization. Kane asks Anthropic in writing.
   - Until the answer: no training run, no builder of training data, no training pair (`AGENTS.md` rule 8). Whatever the answer: no text written by a Claude model in any training prompt or answer (rule 9).
14. **The pilot's limit to a cheap large model** (added 29 December 2026, entry 4a; before any pilot number). The largest gap, in EX points on the 528 known-database questions, between the narrow adapter and a cheap large model at which the pilot still passes (4.1).
   - Set in writing before any pilot number exists, and not changed after.
   - **Decided 29 December 2026 by Kane:** "10 điểm" (ten points), on his project's item, before any number existed. The gap is measured as 4.1 says.

## 9. Risks

- **Wrong reference answers dominate the result.** At 150 items, a few wrong references move EX more than the gap being claimed. Owner decision 7 and the adjudication queue address it.
- **The data cannot support "matches" or a small "beats".** The verdict reads "inconclusive", and the interval is always printed.
- **Silent spill to system memory** can turn an evening's run into days with no error (amended 29 December 2026: the pre-trial run length is gone; one measured epoch is in 2.3). The NVIDIA setting and the dedicated-VRAM check guard against it. Amended 29 December 2026 (entry 2): the setting is untested, because no out-of-memory error occurred, and the trial did not read the card's shared-memory counter. At the p95 length Granite's whole card came close to full.
- **The Windows stack fails for Qwen3.5.** Entry 2 runs the ladder; Granite 4.1-3B is the tested control. Amended 29 December 2026 (entry 2): it did not pass for Qwen3.5-4B, whose first step did not end, and Granite 4.1-3B is the base model.
- **The computer, not the card, limits a run.** Added 29 December 2026 (entry 2): in the trial, each model load took many gigabytes of the system drive while Windows grew its page file, and Qwen3.5-4B's run ended when the computer's free memory ran low. A run loads the model once, and starts only with that space and memory free.
- **The longest example was never run.** Added 29 December 2026 (entry 2): entry 12 runs one step at the longest training example, and a kill and resume, on the card before the real run.
- **Unsloth's version caps** (`torch<2.15`, `transformers<=5.18.0`) lag the plain stack and may block variant B.
- **Slow prefill on a free host.** A schema-cache miss may take tens of seconds. Entry 11 measures the proxy first, and precomputed answers stay the main path.
- **Self-preference bias** in Claude-drafted items scored against Claude. The second drafter family, per-drafter results and adjudication address it.
- **Contamination after publication.** The set is published only after entry 18, and later runs carry a label.
- **Thinking defaults and price changes** (some Gemini prices double on 1 Jan 2027) inflate cost and latency. Reasoning settings are fixed and reported for every model; prices and data terms are re-read at entry 17.
- **The home computer is often off.** Slots, 15-minute checkpoints, and resume after a kill. Amended 29 December 2026 (entry 2): the resume after a kill was shown only on the CPU with a tiny model, not on the card.
- **The pilot flatters.** Added 29 December 2026 (entry 4a): its questions are public, so a large model, or the local model that writes the pilot's pairs, may already know them, and three BIRD databases are not entry 5's. Entry 4b checks the pilot's pairs for near copies of BIRD dev with entry 4a's overlap code, and the pilot gets no verdict word.
- **Narrowing gains little.** Added 29 December 2026 (entry 4a): the rule of 4.1 stops the plan before Kane writes or checks a question.
- **Published numbers depend on the computer that scored them.** Added 29 December 2026 (entry 6): BIRD's script stops a query after 30 s of wall time, so the same answers score differently on a slower computer (entry 6 log). This project's numbers use the step limit, and its official EX is labelled with it.
- **The evening is cut short.** Added 29 December 2026 (entry 9, first part): one evening on the card, one try. The order puts the untuned rows on the known questions first (corrected after the review of pull request 7): they are the base of each version's gain. They decide no part of the pilot's rule, which compares the narrow adapter with the general one and with Haiku. The figures count only whole blocks of a drawn order, so a cut gives a fair part. An untuned model that writes far past its query holds its whole batch to the 1,024-token limit; the first minutes measure how often, and the forecast says how far the evening gets.
- **Anthropic's answer is no, or never comes.** Added 29 December 2026 (entry 4a): no training happens, entries 12 and 13 do not run, and the site can show only untuned and large-model rows. Rule 9 holds either way.
- **The test material comes from the hand that writes the code.** Added 29 December 2026 (entry 4a): the public sets avoid it; entry 5's private questions need other authors, and results by drafter.

## 10. Not verified

- Any native-Windows Qwen3.5 training run with these pins, successful or not. Whether fla's kernels run under triton-windows, and whether the `kernels` package fetches Windows builds, or how to force each path.
  - Amended 29 December 2026 (entry 2): a run was tried and did not finish its first step, so a successful one is still not verified. fla imported and its path was chosen, but whether its kernels run is not shown. The `kernels` package does try to fetch a kernel from the Hub (`kernels-community/rotary`), and `USE_HUB_KERNELS=NO` stops it; whether Windows builds exist there is not verified.
- That torch 2.15.0+cu132 bundles the CUDA libraries. I inferred this from its having no NVIDIA package dependencies on PyPI.
  - Amended 29 December 2026 (entry 2): the trial trained on the card from a lock with no NVIDIA package, but did not check whether the libraries came from the wheel or from the computer.
- Whether `TRITON_HOME` and `TORCHINDUCTOR_CACHE_DIR` keep every cache inside the folder on Windows. The triton-windows README names the default folders but no variable.
- The licences and the purpose of torchao, cut-cross-entropy, hf-transfer and mslk.
- The training time (amended 29 December 2026, review of entry 2: the pre-trial estimate and its figures are gone with their derivation in 2.3).
  - Amended 29 December 2026 (entry 2): replaced by the measurement in 2.3. Still not verified: a whole epoch, and the speed on rows shorter than the p50 run.
- Prefill speed on 2 OCPU A1, and the cache hit rate for the planned prompt layout.
- BIRD prompt lengths with the real template; the demo databases' sizes against 25 MiB; whether the mini-dev databases are disjoint from the training databases; the error rate left after the 28 Oct 2026 mini-dev update.
  - Amended 29 December 2026 (entry 2): the BIRD prompt lengths were measured with Granite's template (entry 2 log, section 6). The rest of this line stands.
  - Amended 29 December 2026 (entry 4a): no BIRD dev or mini-dev database is among the 69 training databases. Every reference query of BIRD dev 2025-11-06 and of the October set was run read-only on the pinned databases (entry 4a log), which names the failures; whether each reference answers its question is not verified. The October set runs on its own October 2026 databases, not on the 2024 packages.
- The time to check one reference (4 minutes) and the disagreement rate (30%): both are my estimates, measured in entry 5. Upwork platform fees and annotator availability.
- Whether the Workers rate-limit binding is on the Free plan.
- Frontier model names, prices, cutoffs and data terms at the time of entry 17.
- Added 29 December 2026 (entry 4a): Anthropic's answer on training (decision 13); whether a gain on three BIRD databases carries to entry 5's databases; what Granite 4.1-3B scores on any BIRD set, untuned or tuned.
- The legal status of weights trained on CC BY-SA data; that needs a lawyer, not this plan.
- Added 29 December 2026 (entry 6): how many seconds the step limit means on the home computer; the agreement with BIRD's code on answers of the models this project will run, since it was shown on other models' published answers; whether sqlglot's error kinds match a person's reading beyond the fixtures.
- Added 29 December 2026 (entry 9, first part): any figure of generation on the card: speed, memory at the longest prompt, the batch that fits, how often an untuned reply runs to its limit; the estimates in the entry 9 log are arithmetic from the trial's training speed. Also the generator with the real model and library (it was tested with a stand-in), and the scorer on Windows. Amended 29 December 2026 (rehearsal): the generator ran with the real libraries on a tiny random Granite on a processor, and every argument and call held; the token counts are measured (10,776,446 prompt tokens). Still not verified: anything on the card. Amended 29 December 2026 (entry 9, second part): the generator ran on the card with the real model, 4,087 replies in 5,804 s in its second start, and 2 of 4,096 replies reached the limit. Not verified: the scorer on Windows.
- That the 10-minute CI smoke limit holds; FINER-SQL's BIRD split; the ggml-org GGUF size.
