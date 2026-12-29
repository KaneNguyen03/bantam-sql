# Runbook: the first evening on the card (plan entry 9)

One process loads untuned Granite 4.1-3B once and answers 4,096 prompts in a fixed order. Each batch's answers are saved the moment the batch ends. A stop loses at most the running batch, and starting again goes on where it stopped. The numbers count even if the evening ends after forty minutes.

`<python>` below is the Python of the training environment built from `training/uv.lock` (entry 2). Commands run in the repository folder, on the commit named in the request. Use one checkout for a run folder from start to end.

## The day before (no card needed)

1. **The prompts.** Run `uv run python -m bantam_data prompts`. Where uv is not used, run any Python 3.12 with `PYTHONPATH=python/data/src` and `-m bantam_data prompts`. It prints the full path of `.data/evening-prompts.jsonl` and 4096.
2. **The check.** Run `<python> -I training/generate.py --prompts .data/evening-prompts.jsonl --run-dir <run folder> --slot-file <slot file> --check`. It prints `CHECK 4096 prompts, every hash in the manifest` and the count of each part.
3. **The model.** It must be in the local cache at revision `c0650403e44e78ec0262dab1c90914c65b196c4e`, as in entry 2. Set `HF_HOME` to the folder that holds that cache before every command that runs `<python>`. The script sets `HF_HUB_OFFLINE=1` and `USE_HUB_KERNELS=NO` itself, but not `HF_HOME`; without it, the load fails.
4. **The tokens.** With the real tokenizer, the 4,096 prompts come to 10,776,446 tokens, the longest to 5,412, and the longest reference query to 1,016. An answer may be 1,280 tokens.

The run folder must be outside the repository; the script refuses one inside it. Use a new folder for a new evening, and the same folder to go on.

## What must be free

- **The card:** nothing else on it.
- **The system drive:** 67 GB free. The model's load grows the page file by up to 17 GB, and the script will not load below that. Read it before the evening:
  - Windows PowerShell: `Get-PSDrive C`.
  - Linux: `df -h /`.
- **Memory:** 8 GB available. The run stops if less than 2 GB stays available for 30 s.
- **The queue's slot file:** free. The script takes it and gives it back.
- **Time:** about three hours. The script will not load if the end time is less than six minutes away.

## Start

`<python> -I training/generate.py --prompts .data/evening-prompts.jsonl --run-dir <run folder> --slot-file <slot file> --end-by HH:MM`

The first minutes are the measurement:

1. `CHECK`.
2. `CALIBRATED`: the longest prompt once at the full 1,280 tokens, and the batch size that fits with room to spare.
3. `PROGRESS` after every block.
4. After about 100 answers, `ALONE`: twenty of them answered again one at a time, and how many replies differ from the batched ones.
5. Then `FORECAST by 40 min: … | by 90 min: … | by 180 min: … | all by N min`. It is given again every ten minutes.

## While it runs

- **Do not open** `run.json`, the slot file or `replies.jsonl` in a tool that keeps a file open or saves it (an editor, a viewer that follows the file). The script retries a few times and writes `run-unsaved-<time>.json` if it cannot save, but do not rely on it.
- **After ten minutes, look at:**
  - The `FORECAST` line: how far the evening will get.
  - `OUT OF MEMORY` and `SLOW batch` lines. Each is handled: the batch is halved or the batch size lowered, and it grows back after ten calm batches. If they keep coming, stop.
  - `replies.jsonl` in the run folder: it grows.

## Stop

- **To stop:** create an empty file named `STOP`, or `STOP.txt`, in the run folder. The run stops within seconds and exits with 21. Ctrl+C also works. Either way the slot is given back.
  - Windows PowerShell: `New-Item <run folder>\STOP`.
  - Linux: `touch <run folder>/STOP`.
- **It stops by itself:** a minute before `--end-by`; when the slot file is not its own on two reads in a row; when memory stays low; or when the system drive falls under 50 GB.
- **To go on later:**
  1. Copy `replies.jsonl` somewhere safe.
  2. Delete `STOP`.
  3. Run the same command with the same run folder.
  - If the settings changed, it refuses (23).
  - If `replies.jsonl` was damaged, the script keeps every whole line, keeps a copy of the file as it was, and says `REPAIRED`.
- **A slot file left behind:** if the slot file's first line reads `job=bantam-generate` with the process number of a run that has ended, delete it. The script says `SLOT FILE NOT REMOVED` when it could not.
- **Exit codes:**
  - 0: all done.
  - 20: the slot was busy, and nothing was loaded.
  - 21: stopped by `STOP`, by `--end-by` (before or after the load) or by Ctrl+C.
  - 22: stopped by a guard (memory, drive, slot lost, no prompt fitting the card) or by an error. The last line names it: `STOP error: <kind>: <message>`.
  - 23: refused (a prompt not in the manifest, other settings, a folder inside the repository, or a model revision that is not the pinned one).
  - 1: a crash the script could not catch, with a traceback. Send the traceback.

## After the evening (no card needed)

1. Once: `uv run python -m bantam_data databases`. That is BIRD's databases, about 1.3 GB.
2. `uv run python -m bantam_eval.baseline <run folder> --name evening-1`. It writes `docs/results/entry-09/evening-1/scores.json`, `results.json` and `README.md`.
   - The page counts the rows the 120 s wall stopped. Those are run again on a second machine before the figures are final.

## What to send back

- `docs/results/entry-09/`.
- `run.json` from the run folder.
- The last 50 lines of the console.

Never send or commit `replies.jsonl`, `alone.jsonl` or `.data/evening-prompts.jsonl`. They hold BIRD's text, and replies quoting it. Keep `replies.jsonl`: the scores can be checked and made again only from it.

## Decided at the card

- The end time.
- Whether to stop early if `OUT OF MEMORY` or `SLOW batch` lines keep coming.
- Whether to go on another evening if the order is not finished.
- Whether to set the driver's "CUDA - Sysmem Fallback Policy" to "Prefer No Sysmem Fallback" for this Python. With it, a batch too big for the card fails fast and is halved, instead of slowing everything. Entry 2 did not test that setting.
