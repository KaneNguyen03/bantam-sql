# Runbook: the measuring runs on the card (plan entries 9 and 4b)

One process loads untuned Granite 4.1-3B once and answers 4,096 prompts in a fixed order. Each batch's answers are saved the moment the batch ends. A stop loses at most the running batch, and starting again goes on where it stopped. The numbers count even if the run ends after forty minutes.

`<python>` below is the Python of the training environment built from `training/uv.lock` (entry 2). Commands run in the repository folder, on the commit named in the request. Use one checkout for a run folder from start to end.

Both runs are done: entry 9's on 29 December 2026 and [the gate's](#the-gates-run-plan-entry-4b), at the end, on 31 December ([what came of it](qa/entry-04b-gate-result.md)). The gate's steps are the ones to follow for a next run on this card. Two operators did them once, and what they reported is worked in; a line that nobody has tried says so.

## Before the run (no card needed)

1. **The prompts.** Run `uv run python -m bantam_data prompts`. Where uv is not used, run any Python 3.12 with `PYTHONPATH=python/data/src` and `-m bantam_data prompts`. It prints the full path of `.data/evening-prompts.jsonl` and 4096.
2. **The check.** Run `<python> -I training/generate.py --prompts .data/evening-prompts.jsonl --run-dir <run folder> --slot-file <slot file> --check`. It prints `CHECK 4096 prompts, every hash in the manifest` and the count of each part.
3. **The model.** It must be in the local cache at revision `c0650403e44e78ec0262dab1c90914c65b196c4e`, as in entry 2. Set `HF_HOME` to the folder that holds that cache before every command that runs `<python>`. The script sets `HF_HUB_OFFLINE=1` and `USE_HUB_KERNELS=NO` itself, but not `HF_HOME`; without it, the load fails.
4. **The tokens.** With the real tokenizer, the 4,096 prompts come to 10,776,446 tokens, the longest to 5,412, and the longest reference query to 1,016. An answer may be 1,280 tokens.

The run folder must be outside the repository, and outside any synced or backed-up folder; the script refuses one inside the repository. Use a new folder for a new run, and the same folder to go on.

## The checks, before the start

1. **The card:** 30 readings two seconds apart, all under 2,000 MiB used. Of the 30 busy shares the middle is under 5%, at most ten are at 10% or more, and none is over 50%. Step 11 of the gate's run has the lines.
   - Until 31 December 2026 the page asked for two readings, a minute apart, under 1,500 MiB and 5%. A desktop in use fails that by chance: it draws for a moment, and a single reading shows 25 to 30%. Thirty readings tell that from a game or another job. The busy share touches the speed of a run and not its answers.
   - The command prints these two numbers and nothing else; without its options it also lists what the owner of the computer has open, which is nobody's business here.
2. **Memory:** 6 GB available. That is what the first run had: 7.1 and 6.0 GB before its two loads. It went down to 2.5 GB, and the script stops when the memory stays under 2.0 GB for 30 s.
   - **Commit memory: 16 GB free.** Windows promises memory to programs before they use it, and when nothing is left to promise, programs fail although memory looks free. The gate's run had 22.3 GB free before the start and 8.5 GB at its lowest, 97 s into the run, with other programs on the computer: so the load may take about 14 GB. The first run started with 11.9 and 12.3 GB, and once 0.7 GB were left.
   - **Three readings, a minute apart,** not one: on 31 December other programs took 32 GB of it within three minutes.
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
5. **Switch Windows' throttling off for this one process:** the script of [the next section](#windows-slows-a-hidden-run) waits for the slot file from before the start. Do it at every start.
6. **In `out-1.txt`, `CALIBRATED`:**
   - `probe_seconds` about 35 to 55. Above 70, stop, and look first at [Windows slowing the run](#windows-slows-a-hidden-run). Start once more in the same folder. If it is above 70 a second time, stop and give the slot back.
   - Under the 85% cap, a healthy `budget_tokens` is 16,000 to 19,000; under 12,000, stop.
   - `out_of_memory_alone` must be empty.
7. **In `out-1.txt`, `ALONE`:** twenty compared, and the smaller part different.

The script keeps Windows awake while it runs, and caps its own share of the card at 85%. Nobody touches the driver's sysmem fallback setting.

Then `PROGRESS` comes after every block, and `FORECAST by 40 min: … | by 90 min: … | by 180 min: … | all by N min` every ten minutes.

### Windows slows a hidden run

**What happened.** Windows 11 slowed the first run's first start, because it was a hidden background process. Its probe took 134 s. The card drew 44 W of its 200 W and was 34% busy, and the reason it gave for not running faster was "idle": it was waiting for the processor. For the second start, throttling was switched off for that one process, right after it took the slot, and the probe took 38 s.

**What to do.** Windows has a call for it, `SetProcessInformation` with `ProcessPowerThrottling` ([Microsoft's page](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setprocessinformation), the example "HighQoS"). A process that does not say what it wants is slowed by Windows' own guess. The call says: do not slow this one. It belongs to that process and ends with it. It changes no setting of Windows or of the driver, and nothing in the generator.

The call is in `training/full-speed.ps1`. It waits for the slot file, takes the process number the generator writes into it, and switches the throttling off for that process. Have it waiting **before** the start, in a PowerShell window of the same user (opened as administrator if the run is started from such a window), and again at every start:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<full path of the repository>\training\full-speed.ps1" -Slot "<slot file>"
```

`-NoProfile` keeps the user's own PowerShell profile out, which may print the computer's name before the script's line.

- It prints one line: the number that stands in the slot file, the process's name, which must be the Python that runs the script, and `True`.
- **Anything but `True` means that nothing was changed.** `NOT DONE` says why; so does an error in red. A process that is not named `python` is left alone: a slot file left behind can hold a number that Windows has since given to somebody else's program.
- It waits 15 minutes for the slot file. A slot file of another job ends it at once.
- With `-Number <process number>` in place of `-Slot`, it takes that process, if it is a `python`. That is for the stub alone, which has no slot file, and only while the stub runs.
- It ends no process, and neither does anything else in this runbook: a run is stopped by its `STOP` file, and the stub ends by itself.
- The numbers in it: 4 is `ProcessPowerThrottling`, the fifth name in [Microsoft's list](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/ne-processthreadsapi-process_information_class), which counts from 0; version 1 is the current one; mask 1 is `PROCESS_POWER_THROTTLING_EXECUTION_SPEED`; state 0 switches it off; 12 is the size of three 4-byte numbers.
- **Try it first on a stub,** as the gate's step 8 says.
- **It works.** It was written from Microsoft's pages and ran on Windows for the first time on 30 December 2026. On a loop that never rests, a round went from about 4.2 to 1.1 ms, twice. The gate's run had it, and its probe took 41 s. The first run used the operator's own start script, which is not in this repository.

## While it runs

- **Do not open** `run.json`, the slot file or `replies.jsonl` in a tool that keeps a file open, saves it, reads it whole or hashes it. Follow the start's `out-<n>.txt`, or the size of `replies.jsonl` in a directory listing. The script retries a few times; if it cannot save `run.json`, it writes `run-unsaved-<time>.json`.
- **After ten minutes, look at:**
  - The `FORECAST` line: how far the run will get by the end time.
  - `OUT OF MEMORY` and `SLOW batch` lines. Each is handled: the batch is halved or the batch size lowered, and it grows back after ten calm batches. If they keep coming, stop.
  - `NOT ANSWERED, out of memory` lines. Those prompts are not stored, and the same command asks them again. A batch with no prompt answered at all ends the run (22).

## Stop

- **To stop:** create an empty file named `STOP`, or `STOP.txt`, in the run folder. The run stops within seconds and exits with 21, and the slot is given back.
  - Windows PowerShell: `New-Item -ItemType File "<run folder>\STOP"`.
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

One more run of the untuned model: the 528 known questions with the other form of the prompt. It decides whether that form is adopted, by the rule at plan entry 4b. The same script, model, revision and settings; only the prompts file is another. It took 13 minutes and 26 seconds on the card.

The steps are in the order they are done, once, by one person. They were done so on 30 and 31 December 2026, in Windows PowerShell 5.1, but for these: the files of step 6 were written by a script and not in Notepad, step 14 was followed without `-Wait`, and 15 and 16 were not needed. Nobody has tried those. Boxes are for Windows PowerShell, in the repository folder. The `&` before a path in quotes is PowerShell's way to run it. Fill in first, every path a full one:

- `<commit>`, `<slot file>` and whom to ask for the slot: the request names them.
- `<repository>`: a new folder, for step 1.
- `<python>`: `python.exe` of the environment the first run used. Do not build a new one.
- `<cache>`: the folder that holds `hub`, with the model in it. It is `HF_HOME` of the first run.
- `<run folder>`: a new folder, outside the repository and outside any synced or backed-up folder. The first run's folder refuses these prompts (23).
- `<report folder>`: a new folder beside it, for what is sent back.

### Before the slot is asked for (no card needed)

1. **A git clone at that commit.** A git worktree does not do, and neither does a copy without git: there the script stores no commit, and the command that reads the run refuses it after it is spent.

   ```powershell
   git clone https://github.com/KaneNguyen03/bantam-sql "<repository>"
   Set-Location "<repository>"
   git checkout <commit>
   ```

2. **The script is a new one.** The first run's script refuses these prompts. Its SHA-256 is counted with LF line ends (Windows may have checked it out with CRLF, so `Get-FileHash` can differ):

   ```powershell
   & "<python>" -c "import hashlib, pathlib; print(hashlib.sha256(pathlib.Path('training/generate.py').read_bytes().replace(b'\r\n', b'\n')).hexdigest())"
   ```

   It must print `568e68eaf36230f2cd1a09a2bf49239b3262dbb8b815064cbbc781f6cd7cfb72`.

3. **The computer must be the first run's.** Ask the script for the commit and the driver, then for the libraries, and look for the model:

   ```powershell
   & "<python>" -I -c "import runpy; m = runpy.run_path('training/generate.py'); print(m['commit'](), m['gpu_query']())"
   & "<python>" -I -c "import importlib.metadata as m; print([m.version(n) for n in ('torch', 'transformers', 'tokenizers', 'safetensors')])"
   Test-Path "<cache>\hub\models--ibm-granite--granite-4.1-3b\snapshots\c0650403e44e78ec0262dab1c90914c65b196c4e\config.json"
   ```

   - The first prints the 40 digits of `<commit>` and `'driver': '610.88'`.
   - The second prints `['2.15.0+cu132', '5.27.1', '0.23.3', '0.8.0']`.
   - The third prints `True`.
   - With `None`, an `error`, `False` or another version, **do not start tonight:** a run made otherwise is not read.

4. **The prompts:**

   ```powershell
   $env:PYTHONPATH = 'python/data/src'
   & "<python>" -m bantam_data prompts --gate
   Remove-Item Env:PYTHONPATH
   ```

   It prints the full path of `.data\gate-prompts.jsonl` and 528.

5. **The folders.** The first line prints a small table. The second must print `True`: the slot file's folder is there. Nobody makes the slot file itself by hand: the script makes it when it starts, and with one already there it says `BUSY` and does not start.

   ```powershell
   New-Item -ItemType Directory "<run folder>", "<report folder>"
   Test-Path (Split-Path "<slot file>")
   ```

6. **The command file of the first start,** `<run folder>\start-1.cmd`. Write it in Notepad, with "Save as type: All files" and the encoding UTF-8; a file that PowerShell writes with `>` cannot be read by `cmd`. (On 30 December a script wrote the `.cmd` files instead, UTF-8 without a mark at the start; nobody has tried Notepad.) If a path has letters that are not English, the first line of every `.cmd` file, here and in steps 7 and 8, is `chcp 65001 > nul`. If a path has a `%`, write `%%` for it in every `.cmd` file.

   ```bat
   set "HF_HOME=<cache>"
   set "PYTHONPATH="
   cd /d "<repository>"
   "<python>" -I -X utf8 training\generate.py --prompts "<repository>\.data\gate-prompts.jsonl" --run-dir "<run folder>" --slot-file "<slot file>" --max-minutes 30 > "<run folder>\out-1.txt" 2> "<run folder>\err-1.txt"
   ```

7. **The same once without the card.** Write a second file, `<run folder>\check.cmd`, whole as it stands here. It has `--check`, so it cannot start the run:

   ```bat
   set "HF_HOME=<cache>"
   set "PYTHONPATH="
   cd /d "<repository>"
   "<python>" -I -X utf8 training\generate.py --check --prompts "<repository>\.data\gate-prompts.jsonl" --run-dir "<run folder>" --slot-file "<slot file>" > "<run folder>\out-0.txt" 2> "<run folder>\err-0.txt"
   dir /b "%HF_HOME%\hub\models--ibm-granite--granite-4.1-3b\snapshots\c0650403e44e78ec0262dab1c90914c65b196c4e" > "<run folder>\model.txt" 2>&1
   nvidia-smi --query-gpu=driver_version --format=csv,noheader > "<run folder>\driver.txt" 2>&1
   ```

   Start it the way the run will be started:

   ```powershell
   Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'cmd.exe /c ""<run folder>\check.cmd""'; ProcessStartupInformation = (New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }) }
   ```

   No window opens. It prints `ReturnValue` 0, beside a number that is `cmd`'s and is not needed. The file loads nothing and takes no slot. After a few seconds:

   ```powershell
   Get-Content "<run folder>\out-0.txt"
   Get-Content "<run folder>\err-0.txt"
   Get-Content "<run folder>\model.txt"
   Get-Content "<run folder>\driver.txt"
   ```

   - `out-0.txt`: after the time, `CHECK 528 prompts, every hash in the manifest: {'known, table lines': 528}`;
   - `err-0.txt`: nothing;
   - `model.txt`: the names of the model's files, `config.json` among them. Anything else, such as `File Not Found`, means that `HF_HOME` is wrong, and the load would fail in the slot. Set it right in both files, and do this step again;
   - `driver.txt`: `610.88`. With anything else the run would record no driver and could not be read: do not start.

8. **The sleeper and the stub.** They show, before the slot is spent, that a process started this way lives on without your window, and that `full-speed.ps1` works here. Write `<run folder>\stub.cmd`, one line. It counts for three minutes and ends by itself. It writes its process number and then the milliseconds of each round:

   ```bat
   "<python>" -u -c "import os, time; print(os.getpid()); f = lambda s: (sum(range(200000)), time.perf_counter() - s)[1]; [(print(round(f(time.perf_counter()) * 1000, 1)), time.sleep(1)) for _ in range(180)]" > "<run folder>\stub.txt"
   ```

   Start it:

   ```powershell
   Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'cmd.exe /c ""<run folder>\stub.cmd""'; ProcessStartupInformation = (New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }) }
   ```

   Then close the PowerShell window you typed in. In a new one, half a minute later, and before the three minutes are over:

   ```powershell
   Set-Location "<repository>"
   $number = [int](Get-Content "<run folder>\stub.txt" -TotalCount 1)
   Get-Content "<run folder>\stub.txt" -Tail 5
   powershell -NoProfile -ExecutionPolicy Bypass -File training\full-speed.ps1 -Number $number
   Start-Sleep 10
   Get-Content "<run folder>\stub.txt" -Tail 5
   ```

   The rounds went on after your window was closed, and `full-speed.ps1` prints the number, `python` and `True`. `True` decides, and the rounds need not get faster: this loop rests a second after each, and on 30 December its middle round took 15.8 ms before the call and 13.4 ms after. If the three minutes were over, it says that there is no such process, or `NOT DONE`: start the stub again. Nothing has to be ended. Without `True`, do not ask for a slot of 30 minutes: a slowed run is a good run, but it takes three to four times as long.

9. **Memory, drive, restart, updates.** They come now, because making room or restarting would eat the slot. [The checks, before the start](#the-checks-before-the-start) say why these numbers.

   ```powershell
   $o = Get-CimInstance Win32_OperatingSystem
   $m = $o.FreePhysicalMemory / 1MB; $c = $o.FreeVirtualMemory / 1MB; $d = (Get-PSDrive C).Free / 1GB
   "{0:HH:mm:ss} memory {1:N2} GB, commit free {2:N2} GB, C: {3:N2} GB" -f (Get-Date), $m, $c, $d
   Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'
   Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending'
   ```

   - The first three lines print one: memory 6 GB or more, commit free 16 GB or more, the drive 55 GB or more. Give them three times, a minute apart; all three must hold. (`FreeVirtualMemory` is the free commit memory in spite of its name.)
   - **If a limit is missed, do not ask for the slot.** Make room, or wait, and read again. Nobody ends another person's program for it.
   - The last two print `False`. With `True`, Windows waits for a restart: restart first, and then step 3 again.
   - Pause the updates in Settings, under Windows Update.

### The slot and the start

10. **Ask for a slot of 30 minutes** on the shared card. The run needs about 13: one and a half for the load, the count and the probe, 11 for the 528 replies, and one for the twenty asked alone. Replies that run to 1,280 tokens cost up to 45 s for each batch that holds one.

11. **When the slot is yours,** note the time: the 30 minutes run from here. The card, 30 times, two seconds apart:

    ```powershell
    $r = 1..30 | ForEach-Object { nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits; Start-Sleep 2 }
    $r -join '; '
    ($r | ForEach-Object { [int]($_ -split ',')[1] } | Sort-Object) -join ' '
    ```

    - The first line it prints holds memory and busy share of each reading: every memory under 2,000. The second holds the 30 busy shares, smallest first: the 15th and the 16th under 5, at most ten at 10 or more, the last not over 50. These three lines were written after the run and have not been tried; the operator took the readings with a script of their own.
    - Then the first three lines of step 9, three times, a minute apart, with the same limits.
    - **If a limit is missed: do not start, and give the slot back.** Nothing is spent, and the run waits for another slot.
    - Then, in `start-1.cmd`, set `--max-minutes` to what is left of the 30, rounded down, so that the run cannot reach into the next person's slot.

12. **Let `full-speed.ps1` wait** for the slot file, as a hidden process that writes into a file:

    ```powershell
    $slot = '<slot file>'
    $rep = '<report folder>'
    $fs = Start-Process powershell -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', '"<repository>\training\full-speed.ps1"', '-Slot', "`"$slot`"" -WindowStyle Hidden -RedirectStandardOutput "$rep\full-speed.txt" -RedirectStandardError "$rep\full-speed-err.txt" -PassThru
    Start-Sleep 2
    ```

    It prints nothing. The inner quotes keep a path with a space whole. On 31 December the lines ran without them, on paths that had none; with them nobody has tried it. This process may end with the window it was started from, so leave the window open until step 13 has printed its line.

13. **In the same window, start the run,** and read what `full-speed.ps1` said:

    ```powershell
    Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'cmd.exe /c ""<run folder>\start-1.cmd""'; ProcessStartupInformation = (New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }) }
    [void]$fs.WaitForExit(20000)
    "full-speed: $(Get-Content "$rep\full-speed.txt") $(Get-Content "$rep\full-speed-err.txt")"
    ```

    It prints `ReturnValue` 0, and within 20 seconds `full-speed:` with the run's number, `python` and `True`.
    - Nothing after `full-speed:`: read `err-1.txt` and `out-1.txt`. `BUSY` means that another job holds the slot: stop here.
    - Anything but `True` while the run goes on: the lines of step 12 again, at once, and then the last two lines of this step. The slot file is there now. The run need not start again.

14. **Follow it.** Ctrl+C here ends only the display, not the run. (On 31 December the file was read again and again instead; nobody has tried `-Wait`.)

    ```powershell
    Get-Content "<run folder>\out-1.txt" -Wait
    ```

    - `CALIBRATED` comes after about a minute. `probe_seconds` is about 35 to 55, `budget_tokens` 16,000 to 19,000, and `out_of_memory_alone` is empty.
    - `probe_seconds` above 70: stop it (step 15), look at what `full-speed.ps1` printed, and start once more (step 16). A second time above 70: stop, and give the slot back. The replies stored so far stay, and the run goes on in another slot.
    - `budget_tokens` under 12,000, or something in `out_of_memory_alone`: stop, and give the slot back.
    - Then it is silent for a minute or two, until the first 64 replies are stored and `PROGRESS` comes. It is silent once more while the twenty are asked alone; then `ALONE` comes, and `FORECAST`, which says by when all will be answered. `FORECAST` comes again every ten minutes.
    - `err-1.txt` is not empty on a good run: the bar of the model's loading goes there.
    - `END` with another word than `done`, after `CALIBRATED`: the line before it says why, for example too little memory. If there is time left in the slot, step 16; else give the slot back. The replies stored so far stay.
    - `END` without `CALIBRATED`: the line before it says why (`REFUSED`, `BUSY`, `ABORT` or `STOP`), and the exit codes under [Stop](#stop) say what it means.
    - The longest prompt has 4,608 tokens, below the 5,412 the card held in the first run.

15. **To stop it,** at any time. It ends within seconds, or when the load ends if it is still loading:

    ```powershell
    New-Item -ItemType File "<run folder>\STOP"
    ```

16. **To start once more,** in the same folder. It goes on where it stopped, and it is still the same run:

    1. Wait for the `END` line. Then the slot file is gone: `Test-Path "<slot file>"` prints `False`. After a crash without `END` it is still there. Delete it only if its first line names the number that step 13 printed, and `Get-Process -Id <that number>` says that there is no such process.
    2. Only then delete `STOP`, if you made it: `Remove-Item "<run folder>\STOP"`. With the file there, it does not start.
    3. `Copy-Item "<run folder>\start-1.cmd" "<run folder>\start-2.cmd"`. In the copy, change `out-1.txt` and `err-1.txt` to `out-2.txt` and `err-2.txt`, and `--max-minutes` to what is left of the 30, rounded down. With six minutes or less it stops before the load: ask for another slot.
    4. **In another slot, step 3 comes first again.** A start with another driver is stored in `run.json`, and then the whole run is not read.
    5. Steps 12 to 14 again, with `start-2.cmd` and `out-2.txt`.

17. **Before the slot is given back, look at what is stored.** The script deletes its slot file by itself when it ends, so tell the others that the card is yours until step 18. When `out-1.txt` says `END done status=0`:

    ```powershell
    & "<python>" -I -c "import json, pathlib, sys; f = pathlib.Path(sys.argv[1]); r = json.loads((f / 'run.json').read_text('utf-8')); print((f / 'replies.jsonl').read_bytes().count(b'\n'), r['commit'], [(s.get('card_before_load') or {}).get('driver') for s in r['sessions'] if 'engine' in s])" "<run folder>"
    ```

    It must print 528, the 40 digits, and `610.88` at least once.
    - Fewer than 528: step 16.
    - No driver at any start (`[None]`): step 16 too. The new start records the driver and asks nothing. Without a driver the run is not read.

18. **Give the slot back** to whoever gave it. `Test-Path "<slot file>"` prints `False`.

### After it

19. **One run.** Do not start it again in another folder, whatever it shows: a second run decides nothing.
20. **What to send back:** `run.json`, the last 50 lines of each `out-<n>.txt` (`Get-Content "<run folder>\out-1.txt" -Tail 50`), and each `err-<n>.txt`, copied into the report folder. `replies.jsonl` goes only to the computer that scores it, by a direct copy between the two computers, as after the first run. It, `alone.jsonl` and `.data\gate-prompts.jsonl` hold BIRD's text: never in the repository, a pull request, a chat or a log. Nobody opens a reply before it is read.
21. **How it is read,** on the computer that scores, with the dev databases there: `uv run python -m bantam_eval.gate <run folder> --first-run <first run's folder>`. That computer runs Linux or macOS: Windows has no `tzset`, so nobody has shown that a query's process there counts in UTC, as the rule asks.
    - It writes `docs/results/entry-04b/result.json` and `README.md`, or says `REFUSED` with the reason.
    - **It is started once, by one person.** The command looks for a finished reading when it begins, not when it writes: of two begun at the same time, the later one would write over the earlier.
    - It asks a query for `now` before each go and refuses another instant. It does not ask for the zone, so nothing there would show a scorer that does not count in UTC.
    - **The first finished reading counts.** Once `result.json` stands, the command refuses a run folder. Without one, it draws the page again from the stored result.
    - Run it when that computer is quiet. A reply that is stopped twice, by the wall or because its process died, counts as wrong. A reference that is stopped twice, though it finished for `card-1`, makes the command refuse.
    - A reading refused after the scoring began shows no verdict and spends no run: it can be read again. Its reason goes into `refused-readings.json` beside the result, and the page says how often the run was read and why.
