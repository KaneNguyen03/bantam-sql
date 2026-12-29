# Runbook: the first evening on the card (plan entry 9)

One process loads untuned Granite 4.1-3B once and answers 4,096 prompts in a fixed order. Each answer is saved the moment its batch ends. A stop loses at most the running batch, and starting again goes on where it stopped. The numbers count even if the evening ends after forty minutes.

`<python>` below is the Python of the training environment built from `training/uv.lock` (entry 2). Commands run in the repository folder, on the commit named in the request.

## The day before (no card needed)

1. `uv run python -m bantam_data prompts`. It prints `.data/evening-prompts.jsonl 4096`.
2. `<python> -I training/generate.py --prompts .data/evening-prompts.jsonl --run-dir <run folder> --slot-file <slot file> --check`. It prints `CHECK 4096 prompts, every hash in the manifest`.
3. The model is in the local cache at revision `c0650403e44e78ec0262dab1c90914c65b196c4e`, as in entry 2. The script sets `HF_HUB_OFFLINE=1` and `USE_HUB_KERNELS=NO` itself.

The run folder must be outside the repository; the script refuses one inside it. Use a new folder for a new evening, and the same folder to go on.

## What must be free

- **The card:** nothing else on it.
- **The system drive:** 67 GB free. The model's load grows the page file by up to 17 GB, and the script will not load below that.
- **Memory:** 8 GB available. The run stops if less than 2 GB stays available for 30 s.
- **The queue's slot file:** free. The script takes it and gives it back.
- **Time:** about three hours.

## Start

`<python> -I training/generate.py --prompts .data/evening-prompts.jsonl --run-dir <run folder> --slot-file <slot file> --end-by HH:MM`

The first five minutes are the measurement:

1. `CHECK`.
2. `CALIBRATED`: the longest prompt once at the full 1,024 tokens, and the batch size that fits with room to spare.
3. A `PROGRESS` line after every block.
4. After about 100 answers, `FORECAST by 40 min: … | by 90 min: … | by 180 min: … | all by N min`. It is said again every ten minutes.

## After ten minutes, look at

- The `FORECAST` line: how far the evening will get.
- `OUT OF MEMORY` or `SLOW batch` lines. One is handled: the batch is halved, or the batch size lowered. If they keep coming, stop.
- `replies.jsonl` in the run folder: it grows.

## Stop

- **To stop:** create a file named `STOP` in the run folder. The run stops within seconds and exits with 21. Ctrl+C also works. Either way the slot is given back.
- **It stops by itself:** a minute before `--end-by`; when the slot file is no longer its own; when memory stays low; or when the system drive falls under 50 GB.
- **To go on later:** delete `STOP` and run the same command with the same run folder. If the settings changed, it refuses (23).
- **Exit codes:**
  - 0: all done.
  - 20: the slot was busy, and nothing was loaded.
  - 21: stopped by `STOP`, `--end-by` or Ctrl+C.
  - 22: stopped by a guard (memory, drive, slot lost, or no prompt fitting the card).
  - 23: refused (a prompt not in the manifest, other settings, a folder inside the repository, or another model revision).

## After the evening (no card needed)

1. Once: `uv run python -m bantam_data databases`. That is BIRD's databases, about 1.3 GB.
2. `uv run python -m bantam_eval.baseline <run folder> --name evening-1`. It writes `docs/results/entry-09/evening-1/scores.json`, `results.json` and `README.md`.

## What to send back

- `docs/results/entry-09/`.
- `run.json` from the run folder.
- The last 50 lines of the console.

Never send or commit `replies.jsonl` or `.data/evening-prompts.jsonl`. They hold BIRD's text, and replies quoting it. Keep `replies.jsonl`: the scores can be checked and made again only from it.

## Decided at the card

- The end time.
- Whether to stop early if `OUT OF MEMORY` or `SLOW batch` lines keep coming.
- Whether to go on another evening if the order is not finished.
- Whether to set the driver's "CUDA - Sysmem Fallback Policy" to "Prefer No Sysmem Fallback" for this Python. With it, a batch too big for the card fails fast and is halved, instead of slowing everything. Entry 2 did not test that setting.
