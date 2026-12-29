# Entry 4b, the gate: one other form of the prompt, pinned before the run

Plan entry 4b, 29 December 2026. The training pairs carry the prompt, so one question comes before the first pair: does the untuned model skip joins because of the way our prompt shows the tables? One run on the 528 known questions answers it, paired with the run of entry 9. This log records the form, chosen on paper before any reply to it exists. No card was used, no reply was made, and nothing here is training data.

No question, evidence, SQL or schema text of BIRD is in this log.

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

1. A join needs the tables' keys, and adding foreign keys to a prompt with one line for each table raised execution accuracy on Spider from 71.8 to 73.1 for Codex and from 69.1 to 71.2 for ChatGPT ([Chang and Fosler-Lussier, 2023](https://arxiv.org/abs/2305.11853), section 5.1).
2. The lines stand right before the question because models use best what stands at the beginning or the end of a long input ([Liu et al., 2023](https://arxiv.org/abs/2307.03172)), while in the present prompt each key is the last line of a table's block, behind all its descriptions and example values.
3. The lines are added and replace nothing, because example values help too (2.0 points for Codex and 1.7 for ChatGPT in the first study): a shorter form without them could lose by that loss, and the run would not tell us what the layout did.
4. Saying a thing twice is known to help models that answer without reasoning, in 47 of 70 tests with none worse, where padding to the same length did not ([Leviathan et al., 2025](https://arxiv.org/abs/2512.14982)); those were seven large models, no test was text-to-SQL, and repeating only a part is named there as not yet tried.
5. The lines leave out types, descriptions and example values, which stay above them in the same prompt; and the gain is not sure, since for an open model, Vicuna-33B, foreign keys helped some forms and hurt others, among them the one with one line for each table ([Gao et al., 2023](https://arxiv.org/abs/2308.15363)).

**No word of ours.** If the form is adopted, it goes into the training prompts, where no text written by a Claude model may stand (rule 9). So the added block holds only BIRD's heading and the names and key lines of BIRD's schema text, copied by a program, with brackets and commas between them. A test checks it for all eleven schemas.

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
- **The command that scores the gate's run** and computes the paired interval across two runs. It is not built; it comes with the run's results, and the plan fixes what it computes.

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
