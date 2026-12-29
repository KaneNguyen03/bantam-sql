import argparse
import ctypes
import datetime as dt
import hashlib
import importlib
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MANIFEST = ROOT / "testsets" / "manifest.json"
MODEL = "ibm-granite/granite-4.1-3b"
REVISION = "c0650403e44e78ec0262dab1c90914c65b196c4e"
ANSWER_LIMIT = 1280
MAX_ROWS = 16
ROOM = 256
MARGIN = 0.7
RESERVE_BYTES = 1 << 30
SLOW = 3.0
GROW_AFTER = 10
GROWTH = 1.25
RETRIES = 5
RETRY_SECONDS = 1.0
COUNT_CHUNK = 256
ALONE = 20
SLOT_MISSES = 2
MIN_MINUTES_BEFORE_LOAD = 5.0
CALIBRATION_PROMPTS = 100
FORECAST_MINUTES = (40, 90, 180)
EXIT_DONE = 0
EXIT_BUSY = 20
EXIT_STOPPED = 21
EXIT_ABORTED = 22
EXIT_REFUSED = 23
MEM_FLOOR_GB = 2.0
MEM_LOW_SECONDS = 30.0
DRIVE_FLOOR_GB = 25.0
LOAD_DROP_GB = 16.6
DRIVE_LOW_SECONDS = 30.0
MEMORY_FRACTION = 0.85
AWAKE = 0x80000001
JOB_TAG = "job=bantam-generate"
WINDOWS_DLL = "windll"
FORM_KEYS = {
    "no examples": "prompt",
    "worked examples": "prompt_examples",
    "full template": "prompt_full_template",
    "table lines": "prompt_table_lines",
}
SETTINGS = ("model", "revision", "answer_limit", "max_rows", "prompts", "manifest")


@dataclass
class Prompt:
    part: str
    form: str
    set: str
    id: int
    block: int
    position: int
    hash: str
    text: str
    reference: str
    tokens: int = 0

    @property
    def key(self) -> tuple[str, str, int]:
        return (self.form, self.set, self.id)


@dataclass(frozen=True)
class Reply:
    text: str
    tokens_out: int
    finish: str


@dataclass(frozen=True)
class Health:
    memory_gb: float
    drive_gb: float


class Stopped(Exception):
    pass


class Engine(Protocol):
    out_of_memory: type[BaseException]

    def count(self, texts: Sequence[str]) -> list[int]: ...

    def generate(
        self,
        texts: Sequence[str],
        limit: int,
        stop: Callable[[], bool],
        force: bool = False,
    ) -> list[Reply]: ...

    def free_and_total(self) -> tuple[int, int]: ...

    def allocated(self) -> int: ...

    def peak(self) -> int: ...

    def reset(self) -> None: ...

    def describe(self) -> dict[str, Any]: ...


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def retried(action: Callable[[], None]) -> OSError | None:
    failure: OSError | None = None
    for _ in range(RETRIES):
        try:
            action()
            return None
        except OSError as error:
            failure = error
            time.sleep(RETRY_SECONDS)
    return failure


def stop_requested(stop_file: Path) -> bool:
    return stop_file.exists() or stop_file.with_name(stop_file.name + ".txt").exists()


def commit() -> str | None:
    git = ROOT / ".git"
    try:
        head = (git / "HEAD").read_text("utf-8").strip()
        if not head.startswith("ref: "):
            return head
        ref = head[5:]
        loose = git / ref
        if loose.exists():
            return loose.read_text("utf-8").strip()
        for line in (git / "packed-refs").read_text("utf-8").splitlines():
            if line.endswith(" " + ref):
                return line.split()[0]
    except OSError:
        return None
    return None


def load_prompts(path: Path) -> list[Prompt]:
    fields = Prompt.__dataclass_fields__
    prompts = []
    for line in path.read_text("utf-8").splitlines():
        record = json.loads(line)
        prompts.append(Prompt(**{k: v for k, v in record.items() if k in fields}))
    return prompts


def check_hashes(prompts: list[Prompt], rows: list[dict[str, Any]]) -> list[str]:
    pinned = {(r["set"], r["id"]): r for r in rows}
    problems = [] if prompts else ["the prompts file holds no prompt"]
    seen = set()
    for p in prompts:
        row = pinned.get((p.set, p.id))
        expected = row.get(FORM_KEYS.get(p.form, "")) if row else None
        actual = hashlib.sha256(p.text.encode()).hexdigest()[:16]
        if expected is None or expected != p.hash or actual != p.hash:
            problems.append(f"{p.part} {p.id}: hash {actual} is not the manifest's")
        if p.key in seen:
            problems.append(f"{p.part} {p.id}: twice in the prompts file")
        seen.add(p.key)
    return problems


def blocks(prompts: list[Prompt]) -> Iterator[list[Prompt]]:
    current: list[Prompt] = []
    for p in prompts:
        if current and (p.part, p.block) != (current[0].part, current[0].block):
            yield current
            current = []
        current.append(p)
    if current:
        yield current


def batches(
    block: list[Prompt], budget: int, limit: int, rows: int = MAX_ROWS
) -> list[list[Prompt]]:
    room = min(limit, ROOM)
    out: list[list[Prompt]] = []
    current: list[Prompt] = []
    for p in sorted(block, key=lambda p: (p.tokens, p.position)):
        widest = max([q.tokens for q in current] + [p.tokens])
        if current and (
            len(current) + 1 > rows or (len(current) + 1) * (widest + room) > budget
        ):
            out.append(current)
            current = []
        current.append(p)
    if current:
        out.append(current)
    return out


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.records = self.repair()

    def repair(self) -> list[dict[str, Any]]:
        self.repaired: dict[str, Any] | None = None
        if not self.path.exists():
            return []
        data = self.path.read_bytes()
        records = []
        dropped = 0
        for line in data.decode("utf-8-sig", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                dropped += 1
                continue
            if isinstance(record, dict) and {"form", "set", "id"} <= record.keys():
                records.append(record)
            else:
                dropped += 1
        kept = b"".join(
            json.dumps(r, ensure_ascii=False).encode() + b"\n" for r in records
        )
        if kept != data:
            copy = self.path.with_name(
                f"{self.path.stem}.before-repair-{time.time_ns()}{self.path.suffix}"
            )
            shutil.copy2(self.path, copy)
            self.path.write_bytes(kept)
            self.repaired = {
                "kept": len(records),
                "dropped": dropped,
                "copy": copy.name,
            }
        return records

    def done(self) -> set[tuple[str, str, int]]:
        return {(r["form"], r["set"], r["id"]) for r in self.records}

    def write(self, records: list[dict[str, Any]]) -> None:
        failure = retried(lambda: self.path.open("a", encoding="utf-8").close())
        if failure is not None:
            raise failure
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            for r in records:
                handle.write(json.dumps(r, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        self.records.extend(records)


class Slot:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.line: str | None = None

    def first_line(self) -> str | None:
        try:
            with self.path.open(encoding="utf-8") as handle:
                return handle.readline().rstrip("\r\n")
        except FileNotFoundError:
            return None
        except OSError:
            return ""

    def take(self) -> bool:
        line = f"{JOB_TAG} started={now()} pid={os.getpid()}"
        try:
            with self.path.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(line + "\n")
        except FileExistsError:
            return False
        self.line = line
        return True

    def ours(self) -> bool:
        return self.line is not None and self.first_line() == self.line

    def release(self) -> bool:
        if not self.ours():
            return False
        failure = retried(lambda: self.path.unlink(missing_ok=True))
        if failure is not None:
            say(f"SLOT FILE NOT REMOVED ({failure}): delete {self.path} by hand")
            return False
        self.line = None
        return True


class Guard:
    def __init__(
        self,
        stop_file: Path,
        slot: Slot,
        deadline: float | None,
        health: Callable[[], Health],
        poll: float = 2.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.stop_file = stop_file
        self.slot = slot
        self.deadline = deadline
        self.health = health
        self.poll = poll
        self.clock = clock
        self.reason: str | None = None
        self.misses = 0
        self.low_since: float | None = None
        self.drive_low_since: float | None = None
        self.lowest = Health(1e9, 1e9)
        self.event = threading.Event()
        self.thread = threading.Thread(target=self.watch, daemon=True)

    def check(self) -> str | None:
        if self.reason:
            return self.reason
        state = self.health()
        self.lowest = Health(
            min(self.lowest.memory_gb, state.memory_gb),
            min(self.lowest.drive_gb, state.drive_gb),
        )
        moment = self.clock()
        if state.drive_gb < DRIVE_FLOOR_GB:
            self.drive_low_since = (
                self.drive_low_since if self.drive_low_since is not None else moment
            )
        else:
            self.drive_low_since = None
        if state.memory_gb < MEM_FLOOR_GB:
            self.low_since = self.low_since if self.low_since is not None else moment
        else:
            self.low_since = None
        self.misses = 0 if self.slot.ours() else self.misses + 1
        if stop_requested(self.stop_file):
            self.reason = "stop-file"
        elif self.misses >= SLOT_MISSES:
            self.reason = "slot-lost"
        elif self.deadline is not None and moment >= self.deadline:
            self.reason = "deadline"
        elif (
            self.drive_low_since is not None
            and moment - self.drive_low_since >= DRIVE_LOW_SECONDS
        ):
            self.reason = "disk"
        elif self.low_since is not None and moment - self.low_since >= MEM_LOW_SECONDS:
            self.reason = "memory"
        if self.reason:
            self.event.set()
        return self.reason

    def watch(self) -> None:
        while not self.event.wait(self.poll):
            self.check()

    def start(self) -> "Guard":
        self.check()
        self.thread.start()
        return self

    def stopped(self) -> bool:
        return self.event.is_set()

    def close(self) -> None:
        self.event.set()


@dataclass
class Timing:
    observed: list[tuple[float, float, float]] = field(default_factory=list)

    def add(self, batch: list[Prompt], replies: list[Reply], seconds: float) -> None:
        prefill = len(batch) * max(p.tokens for p in batch)
        steps = max(r.tokens_out for r in replies)
        self.observed.append((float(prefill), float(steps), seconds))

    def fit(self) -> tuple[float, float, float] | None:
        if len(self.observed) < 3:
            return None
        ys = [s for *_, s in self.observed]
        full = least_squares([(1.0, a, b) for a, b, _ in self.observed], ys)
        if full is not None and min(full) >= 0:
            return (full[0], full[1], full[2])
        pair = least_squares([(a, b) for a, b, _ in self.observed], ys)
        if pair is not None and min(pair) >= 0:
            return (0.0, pair[0], pair[1])
        steps = sum(b for _, b, _ in self.observed) or 1.0
        return (0.0, 0.0, sum(ys) / steps)

    def mean_steps(self) -> float:
        return sum(b for _, b, _ in self.observed) / max(len(self.observed), 1)

    def predict(self, batch: list[Prompt], steps: float | None = None) -> float | None:
        fitted = self.fit()
        if fitted is None:
            return None
        c, a, b = fitted
        decoding = self.mean_steps() if steps is None else steps
        return c + a * len(batch) * max(p.tokens for p in batch) + b * decoding


@dataclass
class Budget:
    calibrated: int
    tokens: int
    calm: int = 0

    def floor(self, prompts: list[Prompt]) -> int:
        return max(p.tokens for p in prompts) + ROOM

    def shrink(self, to: int, prompts: list[Prompt]) -> None:
        self.tokens = max(min(self.tokens, to), self.floor(prompts))
        self.calm = 0

    def settle(self) -> None:
        self.calm += 1
        if self.calm >= GROW_AFTER and self.tokens < self.calibrated:
            self.tokens = min(self.calibrated, int(self.tokens * GROWTH))
            self.calm = 0


def least_squares(xs: list[tuple[float, ...]], ys: list[float]) -> list[float] | None:
    n = len(xs[0])
    m = [
        [sum(x[i] * x[j] for x in xs) for j in range(n)]
        + [sum(x[i] * y for x, y in zip(xs, ys, strict=True))]
        for i in range(n)
    ]
    scale = max(abs(v) for row in m for v in row[:n]) or 1.0
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-9 * scale:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(n):
            if r != col:
                factor = m[r][col] / m[col][col]
                m[r] = [x - factor * y for x, y in zip(m[r], m[col], strict=True)]
    return [m[i][n] / m[i][i] for i in range(n)]


def forecast(
    prompts: list[Prompt],
    done: set[tuple[str, str, int]],
    timing: Timing,
    budget: int,
    limit: int,
    spent: float,
) -> dict[str, Any]:
    total: dict[str, int] = {}
    answered: dict[str, int] = {}
    for p in prompts:
        total[p.part] = total.get(p.part, 0) + 1
        answered[p.part] = answered.get(p.part, 0) + (p.key in done)
    clock = spent
    marks = [m * 60.0 for m in FORECAST_MINUTES]
    reached = []
    for block in blocks([p for p in prompts if p.key not in done]):
        for batch in batches(block, budget, limit):
            clock += timing.predict(batch) or 0.0
            while marks and clock > marks[0]:
                reached.append(
                    {"minutes": marks.pop(0) / 60, "answered": dict(answered)}
                )
            answered[batch[0].part] += len(batch)
    reached += [{"minutes": m / 60, "answered": dict(answered)} for m in marks]
    return {"marks": reached, "total": total, "all_by_minutes": round(clock / 60, 1)}


def readable(found: dict[str, Any]) -> str:
    lines = []
    for mark in found["marks"]:
        reached = "; ".join(
            f"{part} {n} of {found['total'][part]}"
            for part, n in mark["answered"].items()
            if n
        )
        lines.append(f"by {mark['minutes']:g} min: {reached or 'nothing'}")
    lines.append(f"all by {found['all_by_minutes']} min")
    return " | ".join(lines)


def attempt(
    engine: Engine,
    batch: list[Prompt],
    limit: int,
    stop: Callable[[], bool],
    again: bool = False,
) -> tuple[list[tuple[Prompt, Reply, float, int]], int | None]:
    started = time.monotonic()
    replies: list[Reply] | None = None
    try:
        replies = engine.generate([p.text for p in batch], limit, stop)
    except Stopped:
        raise
    except engine.out_of_memory:
        pass
    if replies is None:
        engine.reset()
        if len(batch) == 1:
            if not again:
                return attempt(engine, batch, limit, stop, again=True)
            return [(batch[0], Reply("", 0, "out_of_memory"), 0.0, 1)], None
        failed = len(batch) * (max(p.tokens for p in batch) + min(limit, ROOM))
        half = len(batch) // 2
        first, low = attempt(engine, batch[:half], limit, stop)
        second, other = attempt(engine, batch[half:], limit, stop)
        return first + second, min(x for x in (failed, low, other) if x is not None)
    if stop():
        raise Stopped
    seconds = time.monotonic() - started
    return [
        (p, r, seconds, len(batch)) for p, r in zip(batch, replies, strict=True)
    ], None


def alone(
    engine: Engine,
    store: Store,
    prompts: list[Prompt],
    limit: int,
    stop: Callable[[], bool],
    run_dir: Path,
) -> dict[str, Any]:
    by_key = {p.key: p for p in prompts}
    batched = [r for r in store.records if r["batch_rows"] > 1 and r["finish"] == "eos"]
    step = max(len(batched) // ALONE, 1)
    chosen = batched[::step][:ALONE]
    differing = []
    lines = []
    failed = 0
    for r in chosen:
        prompt = by_key[(r["form"], r["set"], r["id"])]
        replies: list[Reply] | None = None
        try:
            replies = engine.generate([prompt.text], limit, stop)
        except engine.out_of_memory:
            pass
        if replies is None:
            engine.reset()
            failed += 1
            continue
        reply = replies[0]
        if stop():
            raise Stopped
        same = reply.text == r["text"]
        if not same:
            differing.append([r["part"], r["id"]])
        lines.append(
            {"part": r["part"], "id": r["id"], "same": same, "text": reply.text}
        )
    with (run_dir / "alone.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
        handle.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in lines)
    return {
        "compared": len(lines),
        "differ": len(differing),
        "differing": differing,
        "out_of_memory": failed,
    }


def calibrate(
    engine: Engine, probes: list[Prompt], limit: int, stop: Callable[[], bool]
) -> dict[str, Any]:
    engine.reset()
    weights = engine.allocated()
    free, total = engine.free_and_total()
    tried = []
    for probe in probes:
        started = time.monotonic()
        fitted = False
        try:
            engine.generate([probe.text], limit, stop, force=True)
            fitted = True
        except engine.out_of_memory:
            pass
        if not fitted:
            engine.reset()
            tried.append({"part": probe.part, "id": probe.id, "tokens": probe.tokens})
            continue
        if stop():
            raise Stopped
        extra = max(engine.peak() - weights, 1)
        per_token = extra / (probe.tokens + limit)
        budget = int(max(free - RESERVE_BYTES, 0) / per_token * MARGIN)
        engine.reset()
        return {
            "probe": {"part": probe.part, "id": probe.id, "tokens": probe.tokens},
            "out_of_memory_alone": tried,
            "probe_seconds": round(time.monotonic() - started, 2),
            "card_total_bytes": total,
            "free_after_load_bytes": free,
            "weights_bytes": weights,
            "probe_extra_bytes": extra,
            "bytes_per_token": round(per_token),
            "budget_tokens": budget,
        }
    raise Stopped


def gpu_query() -> dict[str, Any]:
    try:
        out = (
            subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.used,memory.total,driver_version",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                check=False,
            )
            .stdout.strip()
            .splitlines()[0]
        )
        name, used, total, driver = (x.strip() for x in out.split(","))
        return {
            "name": name,
            "used_mib": int(used),
            "total_mib": int(total),
            "driver": driver,
        }
    except (OSError, IndexError, ValueError, subprocess.SubprocessError) as error:
        return {"error": f"{type(error).__name__}: {error}"}


def system_health() -> Health:
    if sys.platform == "win32":
        fields = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)]
        names = (
            "total",
            "avail",
            "page",
            "avail_page",
            "virtual",
            "avail_virtual",
            "ext",
        )
        status = type(
            "MemoryStatus",
            (ctypes.Structure,),
            {"_fields_": fields + [(n, ctypes.c_ulonglong) for n in names]},
        )()
        status.dwLength = ctypes.sizeof(status)
        getattr(ctypes, WINDOWS_DLL).kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        memory = status.avail / 2**30
        drive = os.environ.get("SystemDrive", "C:") + "\\"
    else:
        memory = 1e9
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                memory = int(line.split()[1]) / 2**20
        drive = "/"
    return Health(memory, shutil.disk_usage(drive).free / 2**30)


def below_normal_priority() -> None:
    if sys.platform == "win32":
        kernel = getattr(ctypes, WINDOWS_DLL).kernel32
        kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00004000)
        kernel.SetThreadExecutionState(AWAKE)


class Card:
    def __init__(self, model: str, revision: str) -> None:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("USE_HUB_KERNELS", "NO")
        self.torch = importlib.import_module("torch")
        self.transformers = importlib.import_module("transformers")
        started = time.monotonic()
        self.tokenizer = self.transformers.AutoTokenizer.from_pretrained(
            model, revision=revision
        )
        self.tokenizer.padding_side = "left"
        self.torch.cuda.set_per_process_memory_fraction(MEMORY_FRACTION)
        self.model = self.transformers.AutoModelForCausalLM.from_pretrained(
            model, revision=revision, dtype=self.torch.bfloat16, device_map="cuda"
        ).eval()
        self.load_seconds = round(time.monotonic() - started, 2)
        self.out_of_memory: type[BaseException] = self.torch.OutOfMemoryError
        self.eos = int(self.tokenizer.eos_token_id)
        pad = self.tokenizer.pad_token_id
        self.pad = self.eos if pad is None else int(pad)
        hub = importlib.import_module("huggingface_hub")
        found = hub.try_to_load_from_cache(model, "config.json", revision=revision)
        self.revision = Path(found).parent.name if isinstance(found, str) else None

    def count(self, texts: Sequence[str]) -> list[int]:
        counted = []
        for start in range(0, len(texts), COUNT_CHUNK):
            chunk = list(texts[start : start + COUNT_CHUNK])
            encoded = self.tokenizer(chunk, add_special_tokens=False)["input_ids"]
            counted += [len(ids) for ids in encoded]
        return counted

    def halt(self, stop: Callable[[], bool]) -> Any:
        torch = self.torch

        def call(_: Any, input_ids: Any, scores: Any, **kwargs: Any) -> Any:
            return torch.full(
                (input_ids.shape[0],), stop(), dtype=torch.bool, device=input_ids.device
            )

        kind = type("Halt", (self.transformers.StoppingCriteria,), {"__call__": call})
        return self.transformers.StoppingCriteriaList([kind()])

    def generate(
        self,
        texts: Sequence[str],
        limit: int,
        stop: Callable[[], bool],
        force: bool = False,
    ) -> list[Reply]:
        batch = self.tokenizer(
            list(texts), add_special_tokens=False, return_tensors="pt", padding=True
        ).to("cuda")
        with self.torch.inference_mode():
            out = self.model.generate(
                **batch,
                max_new_tokens=limit,
                min_new_tokens=limit if force else None,
                do_sample=False,
                num_beams=1,
                temperature=None,
                top_p=None,
                top_k=None,
                pad_token_id=self.pad,
                eos_token_id=self.eos,
                stopping_criteria=self.halt(stop),
            )
        if stop():
            raise Stopped
        replies = []
        for ids in out[:, batch["input_ids"].shape[1] :].tolist():
            if self.eos in ids:
                end = ids.index(self.eos)
                text = self.tokenizer.decode(ids[:end], skip_special_tokens=False)
                replies.append(Reply(text, end + 1, "eos"))
            else:
                text = self.tokenizer.decode(ids, skip_special_tokens=False)
                replies.append(Reply(text, len(ids), "length"))
        return replies

    def free_and_total(self) -> tuple[int, int]:
        free, total = self.torch.cuda.mem_get_info()
        capped = int(total * MEMORY_FRACTION) - int(self.torch.cuda.memory_reserved())
        return min(int(free), capped), int(total)

    def allocated(self) -> int:
        return int(self.torch.cuda.memory_allocated())

    def peak(self) -> int:
        return int(self.torch.cuda.max_memory_allocated())

    def reset(self) -> None:
        self.torch.cuda.empty_cache()
        self.torch.cuda.reset_peak_memory_stats()

    def describe(self) -> dict[str, Any]:
        versions = {
            name: importlib.metadata.version(name)
            for name in ("torch", "transformers", "tokenizers", "safetensors")
        }
        return {
            "model_revision_loaded": self.revision,
            "tokenizer": type(self.tokenizer).__name__,
            "dtype": "bfloat16",
            "attention": getattr(self.model.config, "_attn_implementation", None),
            "device": self.torch.cuda.get_device_name(0),
            "cuda": self.torch.version.cuda,
            "load_seconds": self.load_seconds,
            "memory_fraction": MEMORY_FRACTION,
            "versions": versions,
        }


class Record:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.data: dict[str, Any] = (
            json.loads(path.read_text("utf-8")) if path.exists() else {}
        )

    def save(self) -> None:
        text = json.dumps(self.data, indent=1, ensure_ascii=False) + "\n"
        temporary = self.path.with_suffix(".tmp")

        def write() -> None:
            temporary.write_text(text, "utf-8")
            temporary.replace(self.path)

        failure = retried(write)
        if failure is not None:
            aside = self.path.with_name(
                f"{self.path.stem}-unsaved-{time.time_ns()}.json"
            )
            aside.write_text(text, "utf-8")
            say(f"RUN RECORD NOT SAVED ({failure}): written to {aside.name} instead")


def deadline_from(max_minutes: float, end_by: str | None, start: float) -> float:
    deadline = start + max_minutes * 60
    if end_by:
        hours, minutes = (int(x) for x in end_by.split(":"))
        moment = dt.datetime.fromtimestamp(start).replace(
            hour=hours, minute=minutes, second=0, microsecond=0
        )
        if moment.timestamp() <= start:
            moment += dt.timedelta(days=1)
        deadline = min(deadline, moment.timestamp())
    return deadline


def parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="generate")
    parser.add_argument("--prompts", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--slot-file", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--max-minutes", type=float, default=180.0)
    parser.add_argument("--end-by")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--revision", default=REVISION)
    parser.add_argument("--limit", type=int, default=ANSWER_LIMIT)
    parser.add_argument("--check", action="store_true")
    return parser.parse_args(argv)


def say(message: str) -> None:
    print(f"{now()} {message}", flush=True)


def run(
    argv: Sequence[str] | None = None,
    engine_factory: Callable[[str, str], Engine] | None = None,
    health: Callable[[], Health] = system_health,
    poll: float = 2.0,
) -> int:
    args = parse(argv)
    prompts = load_prompts(args.prompts)
    manifest_rows = json.loads(MANIFEST.read_text("utf-8"))["rows"]
    problems = check_hashes(prompts, manifest_rows)
    if problems:
        for problem in problems[:20]:
            say(f"REFUSED {problem}")
        return EXIT_REFUSED
    settings = {
        "model": args.model,
        "revision": args.revision,
        "answer_limit": args.limit,
        "max_rows": MAX_ROWS,
        "prompts": sha256_file(args.prompts),
        "manifest": sha256_file(MANIFEST),
        "greedy": True,
        "order": "the prompts file's order: parts, then drawn blocks of questions",
    }
    run_dir: Path = args.run_dir.resolve()
    if run_dir.is_relative_to(ROOT):
        say("REFUSED the run folder is inside the repository; replies stay outside it")
        return EXIT_REFUSED
    run_dir.mkdir(parents=True, exist_ok=True)
    record = Record(run_dir / "run.json")
    before = record.data.get("settings")
    if before and any(before.get(k) != settings[k] for k in SETTINGS):
        say("REFUSED this run folder was started with other settings; use a new folder")
        return EXIT_REFUSED
    counts: dict[str, int] = {}
    for p in prompts:
        counts[p.part] = counts.get(p.part, 0) + 1
    say(f"CHECK {len(prompts)} prompts, every hash in the manifest: {counts}")
    if args.check:
        return EXIT_DONE
    stop_file: Path = args.stop_file or run_dir / "STOP"
    if stop_requested(stop_file):
        say(f"STOP file present ({stop_file}): not starting")
        return EXIT_STOPPED
    start = time.time()
    try:
        deadline = deadline_from(args.max_minutes, args.end_by, start)
    except ValueError:
        say(f"REFUSED --end-by {args.end_by!r} is not HH:MM")
        return EXIT_REFUSED
    slot = Slot(args.slot_file)
    if not slot.take():
        say(f"BUSY {args.slot_file} exists: not starting")
        return EXIT_BUSY
    session: dict[str, Any] = {
        "start": now(),
        "deadline": dt.datetime.fromtimestamp(deadline).isoformat(timespec="seconds"),
    }
    record.data.setdefault("settings", settings)
    record.data.setdefault("commit", commit())
    record.data.setdefault("sessions", []).append(session)
    record.save()
    guard = Guard(stop_file, slot, deadline - 60, health, poll)
    status = EXIT_DONE
    try:
        if deadline - time.time() < (MIN_MINUTES_BEFORE_LOAD + 1) * 60:
            guard.reason = "deadline"
            raise Stopped
        state = health()
        session["health_before_load"] = asdict(state)
        session["platform"] = platform.platform()
        session["card_before_load"] = gpu_query()
        if state.drive_gb < DRIVE_FLOOR_GB + LOAD_DROP_GB:
            session["stop"] = "disk-before-load"
            need = DRIVE_FLOOR_GB + LOAD_DROP_GB
            say(
                f"ABORT the system drive has {state.drive_gb:.1f} GB free, "
                f"{need} needed"
            )
            status = EXIT_ABORTED
            return status
        below_normal_priority()
        engine = (engine_factory or Card)(args.model, args.revision)
        session["engine"] = engine.describe()
        loaded = session["engine"].get("model_revision_loaded")
        if loaded != args.revision:
            session["stop"] = "wrong-revision"
            say(f"ABORT the loaded model is revision {loaded}, not {args.revision}")
            status = EXIT_REFUSED
            return status
        for p, n in zip(prompts, engine.count([p.text for p in prompts]), strict=True):
            p.tokens = n
        reference_tokens = sorted(
            engine.count(list({(p.set, p.id): p.reference for p in prompts}.values()))
        )
        session["references"] = {
            "max_tokens": reference_tokens[-1],
            "over_limit": sum(n + 8 > args.limit for n in reference_tokens),
        }
        session["prompt_tokens"] = {
            part: sum(p.tokens for p in prompts if p.part == part) for part in counts
        }
        guard.start()
        by_length = sorted(prompts, key=lambda p: p.tokens)
        probes = [by_length[-1], by_length[len(by_length) // 2]]
        try:
            session["calibration"] = calibrate(
                engine, probes, args.limit, guard.stopped
            )
        except Stopped:
            if not guard.stopped():
                guard.reason = "out-of-memory-at-calibration"
            raise
        budget = Budget(*[int(session["calibration"]["budget_tokens"])] * 2)
        say(f"CALIBRATED {json.dumps(session['calibration'])}")
        record.save()
        store = Store(run_dir / "replies.jsonl")
        if store.repaired:
            session["replies_repaired"] = store.repaired
            say(f"REPAIRED replies.jsonl: {json.dumps(store.repaired)}")
        done = store.done()
        remaining = [p for p in prompts if p.key not in done]
        timing = Timing()
        answered = 0
        forecast_at = None
        earlier = sum(float(x.get("seconds", 0)) for x in record.data["sessions"][:-1])
        for block in blocks(remaining):
            todo = list(block)
            while todo:
                batch = batches(todo, budget.tokens, args.limit)[0]
                todo = [p for p in todo if p not in batch]
                if guard.check():
                    raise Stopped
                predicted = timing.predict(batch)
                if predicted is not None and time.time() + predicted > deadline - 60:
                    guard.reason = "deadline"
                    raise Stopped
                pairs, failed = attempt(engine, batch, args.limit, guard.stopped)
                if failed is not None:
                    budget.shrink(int(failed * 0.75), batch)
                    say(f"OUT OF MEMORY at {failed} tokens: budget now {budget.tokens}")
                missed = [p for p, r, _, _ in pairs if r.finish == "out_of_memory"]
                if missed:
                    count = session.get("out_of_memory_rows", 0) + len(missed)
                    session["out_of_memory_rows"] = count
                    say(f"NOT ANSWERED, out of memory: {len(missed)} ({count} now)")
                fits = not session["calibration"]["out_of_memory_alone"]
                if fits and len(missed) == len(pairs):
                    guard.reason = "out-of-memory"
                    raise Stopped
                records = []
                for p, reply, seconds, rows in pairs:
                    if reply.finish == "out_of_memory":
                        continue
                    records.append(
                        {
                            "part": p.part,
                            "form": p.form,
                            "set": p.set,
                            "id": p.id,
                            "hash": p.hash,
                            "text": reply.text,
                            "tokens_in": p.tokens,
                            "tokens_out": reply.tokens_out,
                            "finish": reply.finish,
                            "batch_rows": rows,
                            "batch_seconds": round(seconds, 3),
                            "session": len(record.data["sessions"]),
                            "time": now(),
                        }
                    )
                store.write(records)
                answered += len(records)
                done_pairs = [
                    (p, r) for p, r, s, _ in pairs if r.finish != "out_of_memory"
                ]
                if failed is None and done_pairs:
                    seconds = pairs[0][2]
                    steps = max(r.tokens_out for _, r in done_pairs)
                    own = timing.predict([p for p, _ in done_pairs], steps)
                    if own and seconds > SLOW * own:
                        budget.shrink(budget.tokens // 2, batch)
                        say(
                            f"SLOW batch {seconds:.1f} s, {own:.1f} s expected for its "
                            f"{steps} steps: budget now {budget.tokens}"
                        )
                    else:
                        budget.settle()
                        timing.add(
                            [p for p, _ in done_pairs],
                            [r for _, r in done_pairs],
                            seconds,
                        )
                if "alone" not in record.data and answered >= CALIBRATION_PROMPTS:
                    record.data["alone"] = alone(
                        engine, store, prompts, args.limit, guard.stopped, run_dir
                    )
                    say(f"ALONE {json.dumps(record.data['alone'])}")
                if (forecast_at is None and answered >= CALIBRATION_PROMPTS) or (
                    forecast_at is not None and time.time() - forecast_at > 600
                ):
                    forecast_at = time.time()
                    spent = earlier + time.time() - start
                    session["forecast"] = forecast(
                        prompts, store.done(), timing, budget.tokens, args.limit, spent
                    )
                    session["speed"] = {
                        "batches": len(timing.observed),
                        "fit": timing.fit(),
                        "mean_steps": timing.mean_steps(),
                    }
                    say(f"FORECAST {readable(session['forecast'])}")
                    record.save()
            finished = store.done()
            part = block[0].part
            got = sum(p.key in finished for p in prompts if p.part == part)
            say(f"PROGRESS {part}: {got} of {counts[part]}, budget {budget.tokens}")
        session["stop"] = "done"
    except Stopped:
        session["stop"] = guard.reason or "stopped"
        planned = guard.reason in ("stop-file", "deadline")
        status = EXIT_STOPPED if planned else EXIT_ABORTED
        say(f"STOP {session['stop']}: the running batch is not stored")
    except KeyboardInterrupt:
        session["stop"] = "interrupted"
        status = EXIT_STOPPED
    except Exception as error:
        session["stop"] = f"error: {type(error).__name__}: {error}"[:500]
        status = EXIT_ABORTED
        say(f"STOP {session['stop']}")
    finally:
        guard.close()
        session["end"] = now()
        session["seconds"] = round(time.time() - start, 1)
        session["lowest"] = asdict(guard.lowest)
        session["slot_released"] = slot.release()
        record.save()
        say(f"END {session.get('stop')} status={status}")
    return status


if __name__ == "__main__":
    sys.exit(run())
