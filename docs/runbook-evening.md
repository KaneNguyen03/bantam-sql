# Runbook: the measuring runs on the card (plan entries 9 and 4b)

One process loads untuned Granite 4.1-3B once and answers 4,096 prompts in a fixed order. Each batch's answers are saved the moment the batch ends. A stop loses at most the running batch, and starting again goes on where it stopped. The numbers count even if the run ends after forty minutes.

`<python>` below is the Python of the training environment built from `training/uv.lock` (entry 2). Commands run in the repository folder, on the commit named in the request. Use one checkout for a run folder from start to end.

The run of entry 9 is done. The next one is [the gate's run](#the-gates-run-plan-entry-4b), at the end; it follows the same steps with another prompts file.

## Before the run (no card needed)

1. **The prompts.** Run `uv run python -m bantam_data prompts`. Where uv is not used, run any Python 3.12 with `PYTHONPATH=python/data/src` and `-m bantam_data prompts`. It prints the full path of `.data/evening-prompts.jsonl` and 4096.
2. **The check.** Run `<python> -I training/generate.py --prompts .data/evening-prompts.jsonl --run-dir <run folder> --slot-file <slot file> --check`. It prints `CHECK 4096 prompts, every hash in the manifest` and the count of each part.
3. **The model.** It must be in the local cache at revision `c0650403e44e78ec0262dab1c90914c65b196c4e`, as in entry 2. Set `HF_HOME` to the folder that holds that cache before every command that runs `<python>`. The script sets `HF_HUB_OFFLINE=1` and `USE_HUB_KERNELS=NO` itself, but not `HF_HOME`; without it, the load fails.
4. **The tokens.** With the real tokenizer, the 4,096 prompts come to 10,776,446 tokens, the longest to 5,412, and the longest reference query to 1,016. An answer may be 1,280 tokens.

The run folder must be outside the repository, and outside any synced or backed-up folder; the script refuses one inside the repository. Use a new folder for a new run, and the same folder to go on.

## The checks, before the start

1. **The card:** `nvidia-smi` twice, a minute apart. Both times under 1,500 MiB used and under 5% busy.
2. **Memory:** 8 GB available.
3. **The system drive:** 55 GB free (`Get-PSDrive C`): the 25 GB floor, the 17 GB the load can take, and 13 GB that other programs moved during the rehearsal. The script will not load below 41.6 GB, and during the run it stops if the drive stays under 25 GB for 30 s.
4. **No restart of Windows pending,** and updates paused until the end time.

## The start

1. **Not from a pane that can take the run with it.** A window that belongs to Orca or to an agent puts its processes in its job object, and they die with it; `Start-Process` from there is not enough. Start either from a PowerShell window opened from the Start menu, or through WMI (`Win32_Process.Create`) as below.
2. **First a harmless sleeper, started the same way.** For example, a command file holding `ping -n 600 127.0.0.1 > nul` (ten minutes; `timeout` needs a console and ends at once without one). Close the pane you started it from, and check in Task Manager that it still runs. Only then start the run.
3. **A small command file with full paths,** one per start, each with its own output files (`out-1.txt` and `err-1.txt` for the first start, `out-2.txt` and `err-2.txt` for the next). A path with spaces needs quotes inside the quotes. For example, `start-1.cmd`:

   `set "HF_HOME=<full path of the model cache>"`

   `cd /d "<full path of the repository>"`

   `"<full path of python.exe>" -I -X utf8 training\generate.py --prompts "<full path>\.data\evening-prompts.jsonl" --run-dir "<run folder>" --slot-file "<slot file>" --end-by HH:MM --max-minutes <minutes to the end time> > "<run folder>\out-1.txt" 2> "<run folder>\err-1.txt"`

   - `-X utf8`: `-I` ignores `PYTHONIOENCODING`, and a redirected output would otherwise use the Windows code page.
   - `--max-minutes` on the first start too, as the minutes until the end time. Without it, the run ends after 180 minutes whatever `--end-by` says.
   - The end time is the one given when the run starts.

4. **Started through WMI,** from any PowerShell window: `Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'cmd.exe /c ""<full path of start-1.cmd>""' }`. The doubled quotes keep a path with spaces whole.
5. **In `out-1.txt`, `CALIBRATED`:**
   - `probe_seconds` about 35 to 55, and above 70, stop.
   - Under the 85% cap, a healthy `budget_tokens` is 16,000 to 19,000; under 12,000, stop.
   - `out_of_memory_alone` must be empty.
6. **In `out-1.txt`, `ALONE`:** twenty compared, and the smaller part different.

The script keeps Windows awake while it runs, and caps its own share of the card at 85%. Nobody touches the driver's sysmem fallback setting.

Then `PROGRESS` comes after every block, and `FORECAST by 40 min: … | by 90 min: … | by 180 min: … | all by N min` every ten minutes.

## While it runs

- **Do not open** `run.json`, the slot file or `replies.jsonl` in a tool that keeps a file open, saves it, reads it whole or hashes it. Follow the start's `out-<n>.txt`, or the size of `replies.jsonl` in a directory listing. The script retries a few times; if it cannot save `run.json`, it writes `run-unsaved-<time>.json`.
- **After ten minutes, look at:**
  - The `FORECAST` line: how far the run will get by the end time.
  - `OUT OF MEMORY` and `SLOW batch` lines. Each is handled: the batch is halved or the batch size lowered, and it grows back after ten calm batches. If they keep coming, stop.
  - `NOT ANSWERED, out of memory` lines. Those prompts are not stored, and the same command asks them again. A batch with no prompt answered at all ends the run (22).

## Stop

- **To stop:** create an empty file named `STOP`, or `STOP.txt`, in the run folder. The run stops within seconds and exits with 21, and the slot is given back.
  - Windows PowerShell: `New-Item <run folder>\STOP`.
  - Linux: `touch <run folder>/STOP`.
- **It stops by itself:**
  - a minute before `--end-by`;
  - when the slot file is not its own on two reads in a row;
  - when memory stays low;
  - when the system drive stays under 25 GB;
  - when a batch has no prompt answered after the longest prompt fitted.
- **To go on later:**
  1. Copy `replies.jsonl` somewhere safe.
  2. Delete `STOP`.
  3. Start as above, with the same run folder, a new command file with its own output files, and `--max-minutes` the minutes left.
  - If the settings changed, it refuses (23).
  - If `replies.jsonl` was damaged, the script keeps every whole line, keeps a copy of the file as it was, and says `REPAIRED`.
- **A slot file left behind:** if the slot file's first line reads `job=bantam-generate` with the process number of a run that has ended, delete it. The script says `SLOT FILE NOT REMOVED` when it could not.
- **Exit codes:**
  - 0: all done, but only if no `NOT ANSWERED` line came and 4,096 replies are stored (after the end, count the lines of `replies.jsonl`). Otherwise it is not finished: start again with the same folder.
  - 20: the slot was busy, and nothing was loaded.
  - 21: stopped by `STOP`, by `--end-by` (before or after the load) or by Ctrl+C.
  - 22: stopped by a guard (memory, drive, slot lost, out of memory, no prompt fitting the card) or by an error. The last line names it: `STOP error: <kind>: <message>`.
  - 23: refused (a prompt not in the manifest, other settings, a folder inside the repository, an end time not written HH:MM, or a model revision that is not the pinned one).
  - 1: a crash the script could not catch, with a traceback in that start's `err-<n>.txt`. Send it.

## After the run (no card needed)

1. Once: `uv run python -m bantam_data databases`. It downloads three packages: the dev zip (346 MB), the 2024 mini-dev zip (801 MB) and eleven October database images, each holding one SQLite file. It writes three folders. The two that the scoring reads, `dev-zip-2024` and `minidev-2026`, take about 1.5 GB each, and the third takes more.
2. `uv run python -m bantam_eval.baseline <run folder> --name card-1`. It writes `docs/results/entry-09/card-1/scores.json`, `results.json` and `README.md`.
   - The page counts, part by part, the replies cut at 1,280 tokens, and the rows the 120 s wall stopped. Run them once more, alone and with a longer wall, when the computer is quiet: the same command with `--again`.
   - On a small disk, score one set at a time: `--sets dev-20251106`, then `--sets minidev-2026`. The second call joins the first one's rows. Run `--again --sets <set>` before the set's databases are removed.
   - When the results are told, the count of replies cut at 1,280 tokens stands beside the part with BIRD's full template.

## What to send back

- `docs/results/entry-09/`.
- `run.json` from the run folder.
- The last 50 lines of each `out-<n>.txt`, and each `err-<n>.txt`.

Never send or commit `replies.jsonl`, `alone.jsonl` or `.data/evening-prompts.jsonl`. They hold BIRD's text, and replies quoting it. Keep `replies.jsonl`: the scores can be checked and made again only from it.

## Decided at the card

- Whether to stop early if `OUT OF MEMORY`, `SLOW batch` or `NOT ANSWERED` lines keep coming.
- Whether to go on in a later run, with the same folder, if the order is not finished.

## The gate's run (plan entry 4b)

One more run of the untuned model: the 528 known questions with the other form of the prompt. It decides whether that form is adopted, by the rule at plan entry 4b. The same script, model, revision and settings; only the prompts file is another. Everything above holds, with these differences:

1. **The script is a new one.** The copy on the home computer is the first run's. Take the commit named in the request and check the script's SHA-256, counted with LF line ends (Windows may have checked it out with CRLF, so `Get-FileHash` can differ):

   `<python> -c "import hashlib, pathlib; print(hashlib.sha256(pathlib.Path('training/generate.py').read_bytes().replace(b'\r\n', b'\n')).hexdigest())"`

   - It must print `568e68eaf36230f2cd1a09a2bf49239b3262dbb8b815064cbbc781f6cd7cfb72`.
   - The first run's was `d4adbbc2c07e948ac652aeb51a0c3f421924ad7f50facd5eb1426764b4521327`. That one refuses these prompts.

2. **The prompts.** `uv run python -m bantam_data prompts --gate`, or any Python 3.12 as in step 1 above. It prints the full path of `.data/gate-prompts.jsonl` and 528.
3. **The check.** `<python> -I training/generate.py --prompts .data/gate-prompts.jsonl --run-dir <run folder> --slot-file <slot file> --check`. It prints `CHECK 528 prompts, every hash in the manifest: {'known, table lines': 528}`.
4. **A new run folder.** The first run's folder refuses these prompts (23).
5. **Before the start and at the start:** the checks, the sleeper, the command file and the start through WMI as above. In the command file, `--prompts` names `gate-prompts.jsonl`, and the time is `--max-minutes 30`.
6. **How long:** about 13 minutes. One for the load, the count and the probe, 11 for the 528 replies, and one for the twenty asked alone. The 11 are reckoned from the first run's batch times. Ask for a slot of 30 minutes: replies that run to 1,280 tokens cost up to 45 s for each batch that holds one.
7. **What the lines say:** `CALIBRATED` as above. The longest prompt has 4,608 tokens, below the 5,412 the card held in the first run.
8. **Where the replies go:** `replies.jsonl` in the run folder, as before. They hold BIRD's text: never in the repository, a pull request or a log. Send back what "What to send back" names, without `docs/results/`; the replies go to the computer that scores them the way the first run's did.
9. **To stop it:** the file `STOP` in the run folder, as above. A start in the same folder goes on, and it is still the same run. It is finished when `replies.jsonl` has 528 lines.
10. **One run.** Do not start it again in another folder, whatever it shows: a second run decides nothing.
